import contextlib, io, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck


# Python 3.14 argparse adds ANSI colour when FORCE_COLOR is set (NO_COLOR wins over it),
# which breaks the help/usage assertions below. Test-only; works on every Python.
_COLOR_VARS = ("FORCE_COLOR", "PYTHON_COLORS", "NO_COLOR")
_saved_env = {}


def setUpModule():
    for k in _COLOR_VARS:
        _saved_env[k] = os.environ.pop(k, None)
    os.environ["NO_COLOR"] = "1"


def tearDownModule():
    for k, v in _saved_env.items():
        os.environ.pop(k, None)
        if v is not None:
            os.environ[k] = v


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


class SetMode(unittest.TestCase):
    def test_all_good(self):
        rc, out, _ = run("--set", fx("good.png"), fx("good.png"))
        self.assertEqual(rc, 0)
        self.assertTrue(out.endswith("SET TILES\n"))
        self.assertNotIn("first map", out)

    def test_first_bad_named(self):
        rc, out, _ = run("--set", fx("good.png"), fx("bad.png"), fx("bad.png"))
        self.assertEqual(rc, 1)
        self.assertIn("first map that breaks the tile: " + fx("bad.png"), out)
        self.assertTrue(out.endswith("SET DOES NOT TILE\n"))

    def test_quiet(self):
        rc, out, _ = run("--set", fx("bad.png"), "--quiet")
        self.assertEqual((rc, out), (1, "SET DOES NOT TILE\n"))

    def test_missing_file_exit_2(self):
        rc, out, err = run("--set", fx("good.png"), fx("nope.png"))
        self.assertEqual(rc, 2)
        self.assertEqual(out, "%s: tiles (%s)\n" % (fx("good.png"), out.split("(")[1].split(")")[0]))
        self.assertNotIn("SET", out)
        self.assertIn("cannot read", err)

    def test_missing_file_first_prints_nothing(self):
        rc, out, _ = run("--set", fx("nope.png"), fx("good.png"))
        self.assertEqual((rc, out), (2, ""))

    def test_missing_file_quiet_prints_nothing(self):
        rc, out, _ = run("--set", fx("good.png"), fx("nope.png"), "--quiet")
        self.assertEqual((rc, out), (2, ""))

    def test_help_mentions_set(self):
        rc, out, _ = run("--help")
        self.assertEqual(rc, 0)
        self.assertIn("--set MAP [MAP ...]", out)

    def test_unsupported_option_exit_2(self):
        rc, _, _ = run("--set", fx("good.png"), "--fix", "x.png")
        self.assertEqual(rc, 2)

    def test_size_note(self):
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a.png"), os.path.join(d, "b.png")
            Image.new("RGB", (8, 8), (9, 9, 9)).save(a)
            Image.new("RGB", (16, 8), (9, 9, 9)).save(b)
            rc, out, _ = run("--set", a, b)
            self.assertEqual(rc, 0)
            self.assertIn("maps differ in size", out)
            rc, out, _ = run("--set", a, a)
            self.assertIn("all 2 maps are 8x8", out)

    def test_one_file_grammar(self):
        rc, out, _ = run("--set", fx("good.png"))
        self.assertIn("the map is ", out)
        self.assertNotIn("all 1 maps", out)

    def test_bad_ratio_set_banner(self):
        rc, _, err = run("--set", fx("good.png"), "--ratio", "0")
        self.assertEqual(rc, 2)
        self.assertIn("usage: seamcheck --set", err)

    def test_single_image_unchanged(self):
        rc, out, _ = run(fx("good.png"))
        self.assertEqual(rc, 0)
        self.assertNotIn("SET", out)
        self.assertIn("-> ok", out)


if __name__ == "__main__":
    unittest.main()
