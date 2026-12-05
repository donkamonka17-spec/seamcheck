import contextlib, io, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_folder
from PIL import Image


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = check_folder.main(list(args))
    return rc, out.getvalue(), err.getvalue()


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "sub"))
        self.addCleanup(shutil.rmtree, self.d)

    def put(self, name, kind):
        shutil.copy(os.path.join(ROOT, "fixtures", kind + ".png"), os.path.join(self.d, name))

    def test_all_good(self):
        self.put("a.png", "good"); self.put("sub/b.PNG", "good")
        rc, out, _ = run(self.d)
        self.assertEqual(rc, 0)
        self.assertIn("2 checked, 0 with a seam, 0 could not be checked", out)

    def test_seam_names_the_file_and_continues(self):
        self.put("a.png", "good"); self.put("sub/bad.png", "bad"); self.put("z.png", "good")
        rc, out, _ = run(self.d)
        self.assertEqual(rc, 1)
        self.assertIn("::error file=sub/bad.png::", out)
        self.assertIn("z.png  OK", out)  # did not stop at the first failure

    def test_unreadable_is_error_not_pass(self):
        open(os.path.join(self.d, "x.png"), "w").write("junk")
        rc, out, _ = run(self.d)
        self.assertEqual(rc, 2)
        self.assertIn("x.png  ERROR", out)

    def test_seam_beats_error_in_exit_code(self):
        open(os.path.join(self.d, "x.png"), "w").write("junk"); self.put("b.png", "bad")
        self.assertEqual(run(self.d)[0], 1)

    def test_exclude(self):
        self.put("a.png", "good"); self.put("sub/bad.png", "bad")
        self.assertEqual(run(self.d, "--exclude", "sub/*")[0], 0)

    def test_no_pngs_and_missing_folder(self):
        self.assertEqual(run(self.d)[0], 2)
        self.assertEqual(run(os.path.join(self.d, "nope"))[0], 2)

    def test_fix_and_preview_refused(self):
        self.put("a.png", "good")
        for opt in ("--fix o.png", "--preview o.png", "--fix=o.png"):
            self.assertEqual(run(self.d, "--args=" + opt)[0], 2)
        self.assertEqual(os.listdir(self.d).count("o.png"), 0)

    def test_abbreviations_of_fix_and_preview_refused(self):
        self.put("a.png", "good")
        for opt in ("--fi o.png", "--pre o.png", "--prev=o.png", "--fix"):
            self.assertEqual(run(self.d, "--args=" + opt)[0], 2, opt)
        self.assertNotIn("o.png", os.listdir(self.d))

    def test_unbalanced_quote_is_error(self):
        self.put("a.png", "good")
        self.assertEqual(run(self.d, "--args=--ratio '3")[0], 2)

    def test_dash_folder_and_dash_exclude(self):
        dd = os.path.join(self.d, "-dash"); os.makedirs(dd)
        shutil.copy(os.path.join(ROOT, "fixtures", "good.png"), os.path.join(dd, "a.png"))
        shutil.copy(os.path.join(ROOT, "fixtures", "bad.png"), os.path.join(dd, "-bad.png"))
        cwd = os.getcwd(); os.chdir(self.d)
        try:
            self.assertEqual(run("--exclude=-bad.png", "--", "-dash")[0], 0)
        finally:
            os.chdir(cwd)

    def test_annotation_escaping(self):
        self.put("a:b,c.png", "bad")
        _, out, _ = run(self.d)
        self.assertIn("::error file=a%3Ab%2Cc.png::", out)

    def test_hostile_file_names_cannot_inject_commands(self):
        for name in ("x\n::error::PWN.png", "::stop-commands::.png", "y\r::warning::Z.png"):
            self.put(name, "bad")
        s = os.path.join(self.d, "s.md")
        rc, out, _ = run(self.d, "--summary-file", s)
        self.assertEqual(rc, 1)
        for line in out.splitlines():
            if line.startswith("::"):
                self.assertTrue(line.startswith("::error file="), line)
        for line in open(s).read().splitlines():
            self.assertFalse(line.startswith("::"), line)
        self.assertNotIn("\n::error::PWN", out)

    def test_args_pass_through(self):
        self.put("a.png", "good")
        self.assertEqual(run(self.d)[0], 0)
        self.assertEqual(run(self.d, "--args=--exact")[0], 1)  # good fixture's edges differ

    def test_bad_option_is_error(self):
        self.put("a.png", "good")
        self.assertEqual(run(self.d, "--args=--ratio abc")[0], 2)

    def test_summary_file(self):
        self.put("a.png", "good")
        s = os.path.join(self.d, "s.md")
        self.assertEqual(run(self.d, "--summary-file", s)[0], 0)
        self.assertIn("| `a.png` | OK |", open(s).read())


if __name__ == "__main__":
    unittest.main()
