import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_quiet import run, fx
from PIL import Image


def stepped(path, step=30, n=128):
    """Horizontal gradient with a jump of `step` levels between columns n/2-1 and n/2."""
    im = Image.new("RGB", (n, n))
    im.putdata([(min(255, x + (step if x >= n // 2 else 0)),) * 3
                for y in range(n) for x in range(n)])
    im.save(path)


class FixCentre(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.d.cleanup)

    def p(self, n):
        return os.path.join(self.d.name, n)

    def test_known_step_warns(self):
        src = self.p("s.png")
        stepped(src)
        rc, out, err = run(src, "--fix", self.p("o.png"))
        lines = [l for l in err.splitlines() if "centre step" in l]
        self.assertEqual(len(lines), 1, err)
        self.assertIn("centre step left/right", lines[0])
        self.assertNotIn("top/bottom", lines[0])
        self.assertNotIn("centre step", out)
        rc2, _, err2 = run(src)
        self.assertEqual(rc, rc2)  # exit code still describes the input

    def test_64px_jump_no_edge_claim(self):
        src = self.p("s64.png")
        stepped(src, step=60, n=64)
        rc, out, err = run(src, "--fix", self.p("o.png"))
        self.assertIn("centre step left/right", err)
        self.assertNotIn("edges tile", err)
        self.assertTrue(err.rstrip().endswith("after --fix"), err)

    def test_good_fixture_silent(self):
        rc, out, err = run(fx("good.png"), "--fix", self.p("o.png"))
        self.assertNotIn("centre step", err + out)
        self.assertEqual(rc, 0)

    def test_without_fix_silent(self):
        src = self.p("s.png")
        stepped(src)
        self.assertNotIn("centre step", run(src)[2])

    def test_quiet_silent(self):
        src = self.p("s.png")
        stepped(src)
        rc, out, err = run(src, "--fix", self.p("o.png"), "--quiet")
        self.assertEqual((out, err), ("DOES NOT TILE\n", ""))

    def test_escaped_name(self):
        src = self.p("s.png")
        stepped(src)
        _, _, err = run(src, "--fix", self.p("o\x1b[31m.png"))
        self.assertNotIn("\x1b", err)
        self.assertIn("\\x1b", err)


if __name__ == "__main__":
    unittest.main()
