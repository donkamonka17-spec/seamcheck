import contextlib, io, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck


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


BAD = ("0", "-1", "nan", "inf")


class BadRatio(unittest.TestCase):
    def check(self, prefix, v):
        # "--ratio=-1" form so argparse does not read -1 as an option
        rc, out, err = run(*prefix, "--ratio=" + v)
        self.assertEqual(rc, 2, v)
        self.assertEqual(out, "", v)
        self.assertIn("--ratio must be a number above 0", err, v)
        last = err.strip().splitlines()[-1]
        self.assertEqual(len(err.strip().splitlines()[-1:]), 1)
        self.assertTrue(last.endswith("--ratio must be a number above 0"), v)

    def test_main_parser(self):
        for v in BAD:
            with self.subTest(v=v):
                self.check((fx("good.png"),), v)

    def test_set(self):
        for v in BAD:
            with self.subTest(v=v):
                self.check(("--set", fx("good.png")), v)

    def test_error_is_one_line(self):
        for prefix in ((fx("good.png"),), ("--set", fx("good.png"))):
            for v in BAD:
                with self.subTest(prefix=prefix[0], v=v):
                    _, _, err = run(*prefix, "--ratio=" + v)
                    self.assertEqual(
                        [l for l in err.splitlines() if "error:" in l].__len__(), 1)
                    self.assertNotIn("Traceback", err)

    def test_good_ratio_still_ok(self):
        rc, _, _ = run(fx("good.png"), "--ratio=2.5")
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
