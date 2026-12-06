import contextlib, io, os, sys, tempfile, unittest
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


def rgba(path, seam_alpha, colour_seam=False, size=16):
    """Smooth colour ramp that tiles in colour; alpha is a constant 255, except
    with seam_alpha the left half is opaque and the right half transparent."""
    im = Image.new("RGBA", (size, size))
    px = im.load()
    for x in range(size):
        for y in range(size):
            c = 100 if not colour_seam else x * 15
            al = (255 if x < size // 2 else 0) if seam_alpha else 255
            px[x, y] = (c, 100, 100, al)
    im.save(path)


class Alpha(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def p(self, n):
        return os.path.join(self.d, n)

    def test_default_identical_rgb_and_rgba(self):
        # expected text was captured from the code before --alpha existed
        flat = ("left/right: seam mean 0.00 max 0, interior mean 0.00, limit 2.00 -> ok\n"
                "top/bottom: seam mean 0.00 max 0, interior mean 0.00, limit 2.00 -> ok\n"
                "TILES\n")
        bad = ("left/right: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM\n"
               "top/bottom: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM\n"
               "DOES NOT TILE\n")
        rgba(self.p("a.png"), seam_alpha=True)  # alpha seam, colour fine
        Image.open(self.p("a.png")).convert("RGB").save(self.p("r.png"))
        self.assertEqual(run(self.p("a.png")), (0, flat, ""))
        self.assertEqual(run(self.p("r.png")), (0, flat, ""))
        bad_a = Image.open(os.path.join(ROOT, "fixtures", "bad.png")).convert("RGBA")
        bad_a.save(self.p("ba.png"))
        self.assertEqual(run(self.p("ba.png")), (1, bad, ""))
        self.assertEqual(run(os.path.join(ROOT, "fixtures", "bad.png")), (1, bad, ""))
        self.assertEqual(run(self.p("a.png"), "--quiet"), (0, "TILES\n", ""))

    def test_alpha_flag_on_rgb_changes_stdout_and_exit_nothing(self):
        Image.new("RGB", (8, 8), (9, 9, 9)).save(self.p("r.png"))
        base = run(self.p("r.png"))
        rc, out, err = run(self.p("r.png"), "--alpha")
        self.assertEqual((rc, out), (base[0], base[1]))
        self.assertIn("no alpha channel", err)

    def test_alpha_seam_fails(self):
        rgba(self.p("a.png"), seam_alpha=True)
        rc, out, _ = run(self.p("a.png"), "--alpha")
        self.assertEqual(rc, 1)
        lines = out.splitlines()
        self.assertEqual([l.split(":")[0] for l in lines],
                         ["left/right", "top/bottom", "alpha left/right",
                          "alpha top/bottom", "DOES NOT TILE"])
        self.assertTrue(lines[2].endswith("-> SEAM"))
        self.assertTrue(lines[3].endswith("-> ok"))

    def test_alpha_ok(self):
        rgba(self.p("a.png"), seam_alpha=False)
        rc, out, _ = run(self.p("a.png"), "--alpha")
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines()[-1], "TILES")
        self.assertEqual(sum("->" in l for l in out.splitlines()), 4)

    def test_quiet_and_explain(self):
        rgba(self.p("a.png"), seam_alpha=True)
        self.assertEqual(run(self.p("a.png"), "--alpha", "--quiet")[:2],
                         (1, "DOES NOT TILE\n"))
        rc, out, _ = run(self.p("a.png"), "--alpha", "--explain")
        self.assertEqual(rc, 1)
        self.assertIn("--fix does not repair alpha", out)
        plain = [l for l in out.splitlines() if not l.startswith("  ")]
        self.assertEqual(plain, run(self.p("a.png"), "--alpha")[1].splitlines())

    def test_exact_applies_to_alpha(self):
        rgba(self.p("a.png"), seam_alpha=False)
        self.assertEqual(run(self.p("a.png"), "--alpha", "--exact")[0], 0)
        rgba(self.p("b.png"), seam_alpha=True)
        self.assertEqual(run(self.p("b.png"), "--alpha", "--exact")[0], 1)

    def test_palette_transparency_counts_as_alpha(self):
        im = Image.new("P", (8, 8), 0)
        im.putpalette([0, 0, 0, 255, 255, 255])
        im.putpixel((0, 0), 1)
        im.save(self.p("p.png"), transparency=0)
        rc, out, err = run(self.p("p.png"), "--alpha")
        self.assertNotIn("no alpha", err)
        self.assertIn("alpha left/right", out)

    def test_folder_tool_sees_alpha_lines(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_folder
        rgba(self.p("a.png"), seam_alpha=True)
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            rc = check_folder.main([self.d, "--args=--alpha"])
        self.assertEqual(rc, 1)
        self.assertIn("alpha left/right", o.getvalue())
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            rc = check_folder.main([self.d])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
