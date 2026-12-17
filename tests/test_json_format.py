import contextlib, io, json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck
from PIL import Image


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = seamcheck.main(list(args))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue(), err.getvalue()


def fx(n):
    return os.path.join(ROOT, "fixtures", n)


FIXTURES = ("good.png", "bad.png")


class JsonFormat(unittest.TestCase):
    def test_usage_text_shows_set_alternative(self):
        rc, out, err = run()
        self.assertEqual(rc, 2)
        self.assertIn("image | --set MAP [MAP ...]", err)

    def test_loads_and_shape(self):
        rc, out, err = run(fx("good.png"), "--format", "json")
        doc = json.loads(out)
        self.assertEqual(len(doc), 1)
        self.assertEqual(doc[0]["path"], fx("good.png"))
        self.assertEqual([e["name"] for e in doc[0]["edges"]],
                         ["left/right", "top/bottom"])
        self.assertEqual(out, json.dumps(doc, indent=2, sort_keys=True) + "\n")

    def test_repeat_identical(self):
        a = run(fx("bad.png"), "--format", "json")
        b = run(fx("bad.png"), "--format", "json")
        self.assertEqual(a, b)

    def test_verdict_and_exit_match_text(self):
        for name in FIXTURES:
            for extra in ((), ("--exact",), ("--lenient",), ("--ratio", "5")):
                trc, tout, _ = run(fx(name), *extra)
                jrc, jout, _ = run(fx(name), "--format", "json", *extra)
                self.assertEqual(trc, jrc)
                doc = json.loads(jout)[0]
                self.assertEqual(tout.splitlines()[-1], doc["verdict"])
                text_edges = [l.endswith("-> ok") for l in tout.splitlines()
                              if "->" in l]
                self.assertEqual(text_edges, [e["ok"] for e in doc["edges"]])

    def test_numbers_match_text(self):
        _, tout, _ = run(fx("bad.png"))
        doc = json.loads(run(fx("bad.png"), "--format", "json")[1])[0]
        for line, e in zip([l for l in tout.splitlines() if "->" in l],
                           doc["edges"]):
            self.assertIn("seam mean %.2f max %d, interior mean %.2f, limit %.2f"
                          % (e["seam_mean"], e["seam_max"], e["interior_mean"],
                             e["limit"]), line)

    def test_text_default_unchanged(self):
        self.assertEqual(run(fx("good.png")), run(fx("good.png"), "--format", "text"))
        self.assertNotIn("[", run(fx("good.png"))[1])

    def test_exact_and_ratio_reflected(self):
        d = json.loads(run(fx("good.png"), "--format", "json", "--exact")[1])[0]
        self.assertTrue(d["flags"]["exact"])
        self.assertFalse(d["flags"]["lenient"])
        self.assertTrue(all(e["limit"] is None for e in d["edges"]))
        d = json.loads(run(fx("good.png"), "--format", "json",
                           "--ratio", "3.5", "--lenient", "--alpha")[1])[0]
        self.assertEqual(d["flags"], {"exact": False, "ratio": 3.5,
                                      "lenient": True, "alpha": True})

    def test_bad_file_error(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            p = os.path.join(t, "nope.png")
            with open(p, "wb") as f:
                f.write(b"not an image")
            rc, out, err = run(p, "--format", "json")
            self.assertEqual(rc, 2)
            d = json.loads(out)[0]
            self.assertEqual(d["error"], "UnidentifiedImageError")
            self.assertNotIn("verdict", d)
            self.assertNotIn(t, out.replace(d["path"], ""))
            self.assertIn("cannot read", err)
            rc, out, err = run(os.path.join(t, "missing.png"), "--format", "json")
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(out)[0]["error"], "FileNotFoundError")

    def test_incompatible_refused(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            for extra in (("--quiet",), ("--explain",)):
                rc, out, err = run(fx("good.png"), "--format", "json", *extra)
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertIn("cannot be combined", err)
            rc, out, err = run("--set", fx("good.png"), "--format", "json")
            self.assertEqual((rc, out), (2, ""))
            self.assertIn("cannot be combined", err)

    def test_file_writing_flags_combine(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            o = os.path.join(t, "o.png")
            rc, out, _ = run(fx("bad.png"), "--format", "json", "--fix", o)
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(out)[0]["verdict"], "DOES NOT TILE")
            self.assertTrue(os.path.exists(o))

    def test_ratio_overflow_refused_both_modes(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as t:
            p = os.path.join(t, "n.png")
            im = Image.new("RGB", (8, 8))
            im.putdata([((x * 37) % 256, (x * 91) % 256, (x * 13) % 256)
                        for x in range(64)])
            im.save(p)
            rc, out, err = run(p, "--ratio", "1.7e308")
            self.assertEqual((rc, out), (2, ""))
            self.assertIn("--ratio too large for this image", err)
            rc, out, err = run(p, "--ratio", "1.7e308", "--format", "json")
            self.assertEqual(rc, 2)
            self.assertNotIn("Infinity", out)
            self.assertNotIn("NaN", out)
            d = json.loads(out, parse_constant=self.fail)[0]
            self.assertEqual(d["error"], "RatioOverflow")
            self.assertNotIn("verdict", d)
            self.assertIn("--ratio too large", err)

    def test_subprocess_runs_byte_identical(self):
        cmd = [sys.executable, "-I", "-B", os.path.join(ROOT, "seamcheck.py"),
               fx("bad.png"), "--format", "json", "--ratio", "3"]
        a = subprocess.run(cmd, capture_output=True)
        b = subprocess.run(cmd, capture_output=True)
        self.assertEqual(a.returncode, 1)
        self.assertEqual((a.returncode, a.stdout, a.stderr),
                         (b.returncode, b.stdout, b.stderr))
        self.assertTrue(a.stdout.endswith(b"]\n"))


if __name__ == "__main__":
    unittest.main()
