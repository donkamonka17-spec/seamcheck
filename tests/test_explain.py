import contextlib, io, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck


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


def plain(out):
    return [l for l in out.splitlines() if not l.startswith("  ")]


class Explain(unittest.TestCase):
    def test_default_output_unchanged_when_stripped(self):
        for name in ("good.png", "bad.png"):
            for extra in ((), ("--exact",), ("--lenient",)):
                rc0, out0, _ = run(fx(name), *extra)
                rc1, out1, _ = run(fx(name), "--explain", *extra)
                self.assertEqual(rc0, rc1)
                self.assertEqual(out0.splitlines(), plain(out1))

    def test_bad_suggests_next_step(self):
        rc, out, _ = run(fx("bad.png"), "--explain")
        self.assertEqual(rc, 1)
        self.assertIn("--fix", out)
        self.assertIn("--lenient", out)
        self.assertIn("interior mean", out)

    def test_good_explained(self):
        rc, out, _ = run(fx("good.png"), "--explain")
        self.assertEqual(rc, 0)
        self.assertIn("--preview", out)
        self.assertNotIn("--fix", out)
        self.assertIn("within the limit", out)
        self.assertIn("one-pixel", out)
        self.assertNotIn("own steps", out)

    def test_exact_wording(self):
        rc, out, _ = run(fx("bad.png"), "--explain", "--exact")
        self.assertEqual(rc, 1)
        self.assertIn("identical", out)

    def test_no_arrow_in_explain_lines(self):
        _, out, _ = run(fx("bad.png"), "--explain")
        for l in out.splitlines():
            if l.startswith("  "):
                self.assertNotIn("->", l)

    def test_with_quiet_is_exit_2(self):
        rc, out, err = run(fx("good.png"), "--explain", "--quiet")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("--explain", err)

    def test_other_flags_still_write(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "f.png")
            rc, _, _ = run(fx("bad.png"), "--explain", "--fix", f)
            self.assertEqual(rc, 1)
            self.assertTrue(os.path.getsize(f) > 0)


if __name__ == "__main__":
    unittest.main()
