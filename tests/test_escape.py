"""Text taken from file names is escaped before it is printed (output injection)."""
import contextlib, io, os, shlex, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import seamcheck
import seamcheck_hook
import check_folder

_saved_env = {}


def setUpModule():
    # Python 3.14 argparse colours its output when FORCE_COLOR is set; test-only.
    for k in ("FORCE_COLOR", "PYTHON_COLORS", "NO_COLOR"):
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


GOOD = os.path.join(ROOT, "fixtures", "good.png")
# stem, printed form of the stem (what esc() must give)
ODD = [
    ("lf", "a\nSET TILES\nb", "a\\x0aSET TILES\\x0ab"),
    ("cr", "a\rSET TILES\rb", "a\\x0dSET TILES\\x0db"),
    ("esc", "a\x1b[2Jb", "a\\x1b[2Jb"),
    ("bel", "a\x07b", "a\\x07b"),
    ("high", os.fsdecode(b"a\xff\xfeb"), "a\\xff\\xfeb"),
    ("uni", "a‮b\U0001F600", "a\\u202eb\\U0001f600"),
]


def printable(text):
    return all(ch == "\n" or 0x20 <= ord(ch) <= 0x7E for ch in text)


class EscHelper(unittest.TestCase):
    def test_table(self):
        self.assertEqual(seamcheck.esc("plain name-1_.png \\ ~"), "plain name-1_.png \\ ~")
        self.assertEqual(seamcheck.esc("a\nb\rc\x1bd\x07e\x7ff\tg"),
                         "a\\x0ab\\x0dc\\x1bd\\x07e\\x7ff\\x09g")
        self.assertEqual(seamcheck.esc("é‮\U0001F600"), "\\xe9\\u202e\\U0001f600")
        self.assertEqual(seamcheck.esc(os.fsdecode(b"\xff")), "\\xff")


class OddNames(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="esc_test_", dir=os.environ.get("TMPDIR") or os.getcwd())
        self.addCleanup(shutil.rmtree, self.d, True)

    def copy(self, stem):
        p = os.path.join(self.d, stem + ".png")
        shutil.copy(GOOD, p)
        return p

    def garbage(self, stem):
        p = os.path.join(self.d, stem + ".png")
        with open(p, "wb") as f:
            f.write(b"not a png at all")
        return p

    def test_set_lines_stay_one_per_file(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                a, b = self.copy(stem), self.copy("ok")
                rc, out, err = run("--set", a, b)
                self.assertEqual(rc, 0)
                self.assertTrue(printable(out), repr(out))
                lines = out.splitlines()
                self.assertEqual(len(lines), 4, lines)  # 2 maps, "all 2 maps", verdict
                self.assertEqual(lines[-1], "SET TILES")
                self.assertEqual(lines.count("SET TILES"), 1)
                self.assertIn(shown + ".png: tiles", lines[0])
                self.assertEqual(err, "")

    def test_set_failure_lines_and_size_note(self):
        stem = ODD[0][1]
        a = self.copy(stem)
        bad = os.path.join(ROOT, "fixtures", "bad.png")
        rc, out, err = run("--set", a, bad)
        self.assertEqual(rc, 1)
        self.assertTrue(printable(out), repr(out))
        lines = out.splitlines()
        self.assertEqual(lines[-1], "SET DOES NOT TILE")
        self.assertEqual(lines.count("SET DOES NOT TILE"), 1)
        self.assertEqual(sum(1 for l in lines if l.startswith("first map that breaks the tile: ")), 1)

    def test_set_error_names_are_escaped(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                a = self.garbage(stem)
                rc, out, err = run("--set", self.copy("ok"), a)
                self.assertEqual(rc, 2)
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(len(err.splitlines()), 1, err)
                self.assertIn(shown + ".png", err)
                self.assertNotIn("SET TILES", out.replace("tiles", ""))

    def test_single_image_error_names_are_escaped(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                rc, out, err = run(self.garbage(stem))
                self.assertEqual(rc, 2)
                self.assertEqual(out, "")
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(len(err.splitlines()), 1, err)
                self.assertTrue(err.startswith("seamcheck: cannot read "), err)
                self.assertIn(shown + ".png", err)

    def test_missing_file_and_unwritable_outputs(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                rc, out, err = run(os.path.join(self.d, stem + "_missing.png"))
                self.assertEqual(rc, 2)
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(len(err.splitlines()), 1, err)
                nodir = os.path.join(self.d, "no", stem + ".png")
                rc, out, err = run(GOOD, "--preview", nodir)
                self.assertEqual(rc, 2)
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(len(err.splitlines()), 1, err)
                self.assertIn("cannot write", err)
                self.assertIn(shown + ".png", err)

    def test_argparse_errors_are_escaped(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                for argv in ([GOOD, "--" + stem], ["--set", GOOD, "--" + stem],
                             [GOOD, "--ratio", stem]):
                    rc, out, err = run(*argv)
                    self.assertEqual(rc, 2)
                    self.assertTrue(printable(out) and printable(err), repr((out, err)))
                    if "--set" not in argv:  # a name with a space is a file name to --set
                        self.assertEqual(out, "")
                    last = err.strip().splitlines()[-1]
                    if "--set" not in argv or " " not in stem:
                        self.assertIn(": error: ", last)

    def test_ordinary_names_unchanged(self):
        a = self.copy("plain name-1_")
        rc, out, err = run("--set", a)
        self.assertEqual(out.splitlines()[0],
                         a + ": tiles (left/right ok, top/bottom ok)")
        rc, out, err = run(self.garbage("plain_bad"))
        self.assertTrue(err.startswith("seamcheck: cannot read " + os.path.join(self.d, "plain_bad.png") + ": "), err)

def run_mod(fn, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = fn(list(args))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue(), err.getvalue()


class HookAndFolder(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="esc_test_", dir=os.environ.get("TMPDIR") or os.getcwd())
        self.addCleanup(shutil.rmtree, self.d, True)

    def copy(self, stem, kind="good"):
        p = os.path.join(self.d, stem + ".png")
        shutil.copy(os.path.join(ROOT, "fixtures", kind + ".png"), p)
        return p

    def test_hook_headings_are_escaped(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                a = self.copy(stem)
                rc, out, err = run_mod(seamcheck_hook.main, a)
                self.assertEqual(rc, 0)
                self.assertTrue(printable(out), repr(out))
                heads = [l for l in out.splitlines() if l.startswith("== ")]
                self.assertEqual(heads, ["== " + os.path.join(self.d, shown + ".png")])
                self.assertEqual(out.splitlines()[-1], "TILES")

    def test_hook_missing_file_heading(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                rc, out, err = run_mod(seamcheck_hook.main, os.path.join(self.d, stem + ".png"))
                self.assertEqual(rc, 2)
                self.assertTrue(printable(out) and printable(err), repr((out, err)))
                self.assertEqual(len(out.splitlines()), 1, out)

    def test_hook_ordinary_heading_unchanged(self):
        a = self.copy("plain name-1_")
        rc, out, err = run_mod(seamcheck_hook.main, a)
        self.assertEqual(out.splitlines()[0], "== " + a)

    def test_folder_names_in_per_file_lines(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                sub = os.path.join(self.d, "f_" + shown.replace("\\", "_").replace("/", "_")[:8] + str(len(os.listdir(self.d))))
                os.makedirs(sub)
                shutil.copy(GOOD, os.path.join(sub, stem + ".png"))
                rc, out, err = run_mod(check_folder.main, sub)
                self.assertEqual(rc, 0)
                lines = out.splitlines()
                self.assertEqual(len(lines), 2, lines)  # the file, the summary
                self.assertIn("  OK  ", lines[0])
                self.assertEqual(err, "")

    def test_folder_argument_text_is_escaped(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                odd = os.path.join(self.d, stem)
                rc, out, err = run_mod(check_folder.main, odd)
                self.assertEqual(rc, 2)
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(err, "check_folder: not a folder: %s\n" % os.path.join(self.d, shown))
                empty = os.path.join(self.d, "empty_" + str(len(os.listdir(self.d))) + stem)
                os.makedirs(empty)
                rc, out, err = run_mod(check_folder.main, empty)
                self.assertEqual(rc, 2)
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(len(err.splitlines()), 1, err)
                self.assertIn("no PNG files found under ", err)
                good = self.copy("ok")
                folder = os.path.dirname(good)
                rc, out, err = run_mod(check_folder.main, folder, "--args=" + stem + "'")
                self.assertEqual(rc, 2)
                self.assertTrue(printable(err), repr(err))
                self.assertEqual(len(err.splitlines()), 1, err)
                rc, out, err = run_mod(check_folder.main, folder, "--args=--fix" + stem)
                self.assertTrue(printable(err), repr(err))

    def test_folder_args_refused_text(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                folder = os.path.dirname(self.copy("ok"))
                rc, out, err = run_mod(check_folder.main, folder, "--args=" + shlex.quote("-h" + stem))
                self.assertEqual(rc, 2)
                self.assertEqual(err, "check_folder: -h%s is not allowed here\n" % shown)

    def test_folder_summary_and_annotate_paths(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                folder = os.path.join(self.d, "w" + str(len(os.listdir(self.d))))
                os.makedirs(folder)
                shutil.copy(os.path.join(ROOT, "fixtures", "bad.png"), os.path.join(folder, stem + ".png"))
                blocker = self.copy("blocker_" + stem)
                rc, out, err = run_mod(check_folder.main, folder, "--summary-file",
                                       os.path.join(self.d, "no_" + stem, "s.md"))
                self.assertEqual(rc, 1)
                self.assertTrue(printable(err), repr(err))
                self.assertIn("cannot write summary file ", err)
                self.assertEqual(len(err.splitlines()), 1, err)
                rc, out, err = run_mod(check_folder.main, folder, "--annotate-dir",
                                       os.path.join(blocker, "sub"))
                self.assertEqual(rc, 1)
                self.assertTrue(printable(err), repr(err))
                self.assertIn("cannot annotate ", err)
                self.assertEqual(len(err.splitlines()), 1, err)
                rc, out, err = run_mod(check_folder.main, folder, "--summary-file",
                                       os.path.join(folder, stem + ".png"))
                self.assertEqual(rc, 2)
                self.assertEqual(err, "check_folder: --summary-file is an input file: %s\n"
                                 % os.path.join(folder, shown + ".png"))

    def test_folder_argparse_error_is_escaped(self):
        for _, stem, shown in ODD:
            with self.subTest(stem=shown):
                rc, out, err = run_mod(check_folder.main, self.d, "--" + stem)
                self.assertEqual(rc, 2)
                self.assertTrue(printable(out) and printable(err), repr((out, err)))

    def test_folder_ordinary_output_unchanged(self):
        folder = os.path.join(self.d, "plain dir")
        os.makedirs(folder)
        shutil.copy(GOOD, os.path.join(folder, "a b.png"))
        rc, out, err = run_mod(check_folder.main, folder)
        self.assertEqual(rc, 0)
        self.assertEqual(out.splitlines()[0].split("  ")[:2], ["a b.png", "OK"])
        rc, out, err = run_mod(check_folder.main, os.path.join(folder, "nope"))
        self.assertEqual(err, "check_folder: not a folder: %s\n" % os.path.join(folder, "nope"))


if __name__ == "__main__":
    unittest.main()
