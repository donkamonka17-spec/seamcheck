import contextlib, io, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck
from PIL import Image

HINT_KEY = "Colour stored under fully transparent pixels"


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = seamcheck.main(list(args))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue(), err.getvalue()


def sprite(path, dirty, size=32):
    """A round blob, opaque grey inside, alpha 0 outside (so the edges are fully
    transparent). dirty: random colour stored under alpha 0; else black."""
    im = Image.new("RGBA", (size, size))
    px = im.load()
    c = size / 2.0
    for x in range(size):
        for y in range(size):
            if (x - c) ** 2 + (y - c) ** 2 < (size * 0.3) ** 2:
                px[x, y] = (120 + x, 120 + y, 120, 255)
            elif dirty:
                px[x, y] = (x * 8, y * 8, 60, 0)  # smooth, not periodic
            else:
                px[x, y] = (0, 0, 0, 0)
    im.save(path)


def opaque_bad(path, size=32):
    """Fully opaque RGBA with a real colour seam."""
    im = Image.new("RGBA", (size, size))
    px = im.load()
    for x in range(size):
        for y in range(size):
            px[x, y] = (x * 8, 100, 100, 255)
    im.save(path)


class DirtyHint(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def p(self, n):
        return os.path.join(self.d, n)

    def test_dirty_sprite_gets_hint(self):
        sprite(self.p("d.png"), True)
        rc, out, err = run(self.p("d.png"), "--explain")
        self.assertEqual(rc, 1)
        self.assertIn("SEAM", out)
        self.assertIn(HINT_KEY, out)
        self.assertIn("reading-a-report.md", out)
        self.assertEqual(err, "")
        # also with --alpha, and the alpha lines stay ok
        rc, out, _ = run(self.p("d.png"), "--explain", "--alpha")
        self.assertEqual(rc, 1)
        self.assertIn(HINT_KEY, out)
        self.assertIn("alpha left/right: seam mean 0.00 max 0", out)

    def test_clean_sprite_no_hint(self):
        sprite(self.p("c.png"), False)
        rc, out, err = run(self.p("c.png"), "--explain")
        self.assertEqual(rc, 0)
        self.assertNotIn(HINT_KEY, out)

    def test_opaque_seam_no_hint(self):
        opaque_bad(self.p("o.png"))
        rc, out, err = run(self.p("o.png"), "--explain")
        self.assertEqual(rc, 1)
        self.assertIn("SEAM", out)
        self.assertNotIn(HINT_KEY, out)

    def test_rgb_and_no_alpha_unaffected(self):
        sprite(self.p("d.png"), True)
        Image.open(self.p("d.png")).convert("RGB").save(self.p("r.png"))
        rc, out, _ = run(self.p("r.png"), "--explain")
        self.assertNotIn(HINT_KEY, out)

    def test_default_output_byte_identical(self):
        # expected text captured from the code before the hint existed
        sprite(self.p("d.png"), True)
        rc, out, err = run(self.p("d.png"))
        want = ("left/right: seam mean 82.67 max 248, interior mean 3.86, limit 7.73 -> SEAM\n"
                "top/bottom: seam mean 82.67 max 248, interior mean 3.86, limit 7.73 -> SEAM\n"
                "DOES NOT TILE\n")
        self.assertEqual((rc, out, err), (1, want, ""))

    def test_explain_only_adds_lines(self):
        sprite(self.p("d.png"), True)
        _, plain, _ = run(self.p("d.png"))
        _, expl, _ = run(self.p("d.png"), "--explain")
        kept = [l for l in expl.splitlines() if not l.startswith("  ")]
        self.assertEqual("\n".join(kept) + "\n", plain)


if __name__ == "__main__":
    unittest.main()
