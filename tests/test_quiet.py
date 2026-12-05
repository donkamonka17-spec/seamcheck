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


class Quiet(unittest.TestCase):
    def test_good_one_line(self):
        rc, out, _ = run(fx("good.png"), "--quiet")
        self.assertEqual((rc, out), (0, "TILES\n"))

    def test_bad_one_line(self):
        rc, out, _ = run(fx("bad.png"), "--quiet")
        self.assertEqual((rc, out), (1, "DOES NOT TILE\n"))

    def test_error_to_stderr_exit_2(self):
        rc, out, err = run(fx("nope.png"), "--quiet")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("cannot read", err)

    def test_bad_option_exit_2(self):
        rc, out, _ = run(fx("good.png"), "--quiet", "--ratio", "0")
        self.assertEqual((rc, out), (2, ""))

    def test_without_flag_unchanged(self):
        self.assertGreater(len(run(fx("good.png"))[1].splitlines()), 1)

    def test_with_other_flags_silent(self):
        with tempfile.TemporaryDirectory() as d:
            f, a, p = (os.path.join(d, n) for n in ("f.png", "a.png", "p.png"))
            rc, out, _ = run(fx("bad.png"), "--quiet", "--fix", f,
                             "--annotate", a, "--preview", p, "--exact")
            self.assertEqual((rc, out), (1, "DOES NOT TILE\n"))
            for x in (f, a, p):
                self.assertTrue(os.path.getsize(x) > 0)
            rc, out, _ = run(fx("good.png"), "--quiet", "--lenient", "--ratio", "3")
            self.assertEqual((rc, out), (0, "TILES\n"))


if __name__ == "__main__":
    unittest.main()
