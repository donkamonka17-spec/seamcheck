import contextlib, io, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_folder
from PIL import Image


def _rd(p, mode="r"):
    with open(p, mode) as fh:
        return fh.read()


def _wr(p, data):
    with open(p, "w") as fh:
        fh.write(data)


def _size(p):
    with Image.open(p) as im:
        return im.size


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
        _wr(os.path.join(self.d, "x.png"), "junk")
        rc, out, _ = run(self.d)
        self.assertEqual(rc, 2)
        self.assertIn("x.png  ERROR", out)

    def test_seam_beats_error_in_exit_code(self):
        _wr(os.path.join(self.d, "x.png"), "junk"); self.put("b.png", "bad")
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

    def test_quiet_refused(self):
        self.put("a.png", "good")
        for opt in ("--quiet", "--qui", "--quiet --ratio 0.5"):
            rc, out, err = run(self.d, "--args=" + opt)
            self.assertEqual(rc, 2, opt)
            self.assertIn("not allowed", err)

    def test_help_in_args_refused(self):
        self.put("a.png", "bad")
        for opt in ("-h", "--help", "--ratio 2 -h", "-h --exact"):
            rc, out, err = run(self.d, "--args=" + opt)
            self.assertEqual(rc, 2, opt)
            self.assertNotIn("OK", out)
            self.assertEqual(len(err.strip().splitlines()), 1, opt)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads everything")
    def test_unreadable_subfolder_is_reported(self):
        self.put("a.png", "good")
        os.makedirs(os.path.join(self.d, "locked"))
        self.put("locked/b.png", "bad")
        os.chmod(os.path.join(self.d, "locked"), 0)
        self.addCleanup(os.chmod, os.path.join(self.d, "locked"), 0o755)
        rc, out, err = run(self.d)
        self.assertEqual(rc, 2)
        self.assertIn("1 checked, 0 with a seam, 1 could not be checked", out)
        self.assertIn("locked", out)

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
        for line in _rd(s).splitlines():
            self.assertFalse(line.startswith("::"), line)
        self.assertNotIn("\n::error::PWN", out)

    def test_args_with_space_before_dashed_value(self):
        self.put("a.png", "good")
        self.assertEqual(run(self.d, "--args", "--exact")[0], 1)
        self.assertEqual(run("--args", "--ratio 3", self.d)[0], run(self.d, "--args=--ratio 3")[0])

    def test_args_pass_through(self):
        self.put("a.png", "good")
        self.assertEqual(run(self.d)[0], 0)
        self.assertEqual(run(self.d, "--args=--exact")[0], 1)  # good fixture's edges differ

    def test_bad_option_is_error(self):
        self.put("a.png", "good")
        self.assertEqual(run(self.d, "--args=--ratio abc")[0], 2)

    def _bad_summary(self, kind, path, want_rc):
        rc, out, err = run(self.d, "--summary-file", path)
        self.assertEqual(rc, want_rc, kind)
        self.assertNotIn("Traceback", err)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertIn("cannot write summary file", err)

    def test_summary_file_missing_dir_keeps_verdict(self):
        self.put("a.png", "good")
        self._bad_summary("missing", os.path.join(self.d, "nodir", "s.md"), 0)

    def test_summary_file_is_directory_keeps_verdict(self):
        self.put("a.png", "good")
        self._bad_summary("dir", os.path.join(self.d, "sub"), 0)
        self.put("bad.png", "bad")
        self._bad_summary("dir seam", os.path.join(self.d, "sub"), 1)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root ignores permissions")
    def test_summary_file_read_only_dir(self):
        self.put("a.png", "good")
        ro = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, ro)
        os.chmod(ro, 0o500)
        self.addCleanup(os.chmod, ro, 0o700)
        self._bad_summary("ro", os.path.join(ro, "s.md"), 0)

    def test_summary_file(self):
        self.put("a.png", "good")
        s = os.path.join(self.d, "s.md")
        self.assertEqual(run(self.d, "--summary-file", s)[0], 0)
        self.assertIn("| `a.png` | OK |", _rd(s))

    def test_annotate_dir_one_png_per_failing_file_with_collisions(self):
        os.makedirs(os.path.join(self.d, "s1")); os.makedirs(os.path.join(self.d, "s2"))
        self.put("s1/bad.png", "bad"); self.put("s2/bad.png", "bad"); self.put("good.png", "good")
        before = {r: _rd(os.path.join(self.d, r), "rb") for r in ("s1/bad.png", "s2/bad.png", "good.png")}
        ad = os.path.join(self.d, "out", "deeper")  # absent, created
        rc, out, err = run(self.d, "--annotate-dir", ad)
        self.assertEqual(rc, 1, err)
        names = sorted(os.listdir(ad))
        self.assertEqual(len(names), 2)  # failing only, two distinct names
        for n in names:
            with Image.open(os.path.join(ad, n)) as im:
                self.assertGreater(im.size[0], 0)
        for r, b in before.items():
            self.assertEqual(_rd(os.path.join(self.d, r), "rb"), b)

    def test_annotate_dir_does_not_overwrite_existing_and_is_not_rechecked(self):
        self.put("bad.png", "bad")
        ad = os.path.join(self.d, "ann"); os.makedirs(ad)
        first = os.path.join(ad, "x")
        run(self.d, "--annotate-dir", ad)
        (n,) = os.listdir(ad)
        data = _rd(os.path.join(ad, n), "rb")
        rc, out, _ = run(self.d, "--annotate-dir", ad)  # ann/ is inside the folder
        self.assertIn("1 checked, 1 with a seam", out)  # own output not scanned
        self.assertEqual(len(os.listdir(ad)), 2)
        self.assertEqual(_rd(os.path.join(ad, n), "rb"), data)

    def test_annotate_dir_not_a_folder_and_args_annotate_refused(self):
        self.put("bad.png", "bad")
        f = os.path.join(self.d, "file"); _wr(f, "x")
        self.assertEqual(run(self.d, "--annotate-dir", f)[0], 2)
        for opt in ("--annotate o.png", "--annot=o.png", "--an o.png"):
            self.assertEqual(run(self.d, "--args=" + opt)[0], 2, opt)
        self.assertNotIn("o.png", os.listdir(self.d))

    def test_annotate_dir_all_good_creates_nothing(self):
        self.put("a.png", "good")
        ad = os.path.join(self.d, "never")
        self.assertEqual(run(self.d, "--annotate-dir", ad)[0], 0)
        self.assertFalse(os.path.exists(ad))

    def test_default_off_output_identical_on_50_files(self):
        for i in range(60):
            self.put("sub/f%02d.png" % i, "bad" if i % 3 == 0 else "good")
        rc1, out1, err1 = run(self.d)
        before = sorted(os.listdir(self.d)), sorted(os.listdir(os.path.join(self.d, "sub")))
        rc2, out2, err2 = run(self.d)
        self.assertEqual((rc1, out1, err1), (rc2, out2, err2))
        self.assertEqual(before, (sorted(os.listdir(self.d)), sorted(os.listdir(os.path.join(self.d, "sub")))))
        self.assertNotIn("annotated", out1)
        ad = os.path.join(self.d, "o")
        rc3, out3, _ = run(self.d, "--annotate-dir", ad)
        self.assertEqual(rc3, rc1)
        self.assertEqual(len(os.listdir(ad)), 20)
        self.assertEqual([l.split("; annotated")[0] for l in out3.splitlines()], out1.splitlines())



    def test_annotate_multibyte_long_name_fits_file_name_limit(self):
        name = "\u6f22" * 80 + ".png"  # 240 bytes + .png: the input fits, a naive output name would not
        shutil.copy(os.path.join(ROOT, "fixtures", "bad.png"), os.path.join(self.d, name))
        out_dir = os.path.join(self.d, "ann")
        rc, out, err = run("--annotate-dir", out_dir, self.d)
        self.assertEqual(rc, 1)
        self.assertEqual(err, "")
        made = os.listdir(out_dir)
        self.assertEqual(len(made), 1)
        self.assertLessEqual(len(made[0].encode("utf-8")), 255)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_fifo_named_png_is_reported_not_hung(self):
        import subprocess
        self.put("a.png", "good")
        os.mkfifo(os.path.join(self.d, "f.png"))
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "check_folder.py"), self.d],
                               capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("check_folder hung on a FIFO named .png")
        self.assertEqual(r.returncode, 2)
        self.assertIn("f.png  ERROR  not a regular file, skipped", r.stdout)
        self.assertIn("2 checked, 0 with a seam, 1 could not be checked", r.stdout)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_fifo_alone_is_not_no_png_found(self):
        os.mkfifo(os.path.join(self.d, "f.png"))
        rc, out, err = run(self.d, "--exclude", "nomatch")
        self.assertEqual(rc, 2)
        self.assertIn("not a regular file", out)

    @unittest.skipUnless(hasattr(os, "symlink"), "needs symlinks")
    def test_summary_file_naming_an_input_is_refused(self):
        self.put("a.png", "good")
        p = os.path.join(self.d, "a.png")
        before = open(p, "rb").read()
        rc, out, err = run(self.d, "--summary-file", p)
        self.assertEqual(rc, 2)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertEqual(open(p, "rb").read(), before)
        link = os.path.join(self.d, "sub", "l.md")
        os.symlink(p, link)
        self.assertEqual(run(self.d, "--summary-file", link)[0], 2)
        self.assertEqual(open(p, "rb").read(), before)

    def test_summary_file_elsewhere_still_appends(self):
        self.put("a.png", "good")
        s = os.path.join(tempfile.mkdtemp(), "s.md")
        self.addCleanup(shutil.rmtree, os.path.dirname(s))
        self.assertEqual(run(self.d, "--summary-file", s)[0], 0)
        self.assertIn("1 checked", open(s).read())

    def test_ascii_stdout_non_ascii_path_is_escaped(self):
        # no -I: it would ignore PYTHONIOENCODING
        import subprocess
        self.put("caf\u00e9.png", "bad")
        env = dict(os.environ, PYTHONIOENCODING="ascii", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_folder.py"), self.d],
                           capture_output=True, env=env, timeout=60)
        self.assertNotIn(b"Traceback", r.stderr)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(b"caf\\xe9.png", r.stdout)


if __name__ == "__main__":
    unittest.main()
