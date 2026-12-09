"""Exit codes and stdout/stderr split of the real command line.

Runs seamcheck.py as a subprocess so the process exit status (what CI and
shells see) is pinned, not just main()'s return value. Contract:
0 tiles, 1 does not tile, 2 any error (unreadable input, bad options).
"""
import os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "seamcheck.py")
GOOD = os.path.join(ROOT, "fixtures", "good.png")
BAD = os.path.join(ROOT, "fixtures", "bad.png")


def cli(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


class CliExitCodes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sc-cliexit-")
        cls.junk = os.path.join(cls.tmp, "junk.png")
        with open(cls.junk, "w") as f:
            f.write("not an image")
        cls.empty = os.path.join(cls.tmp, "empty.png")
        open(cls.empty, "w").close()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def assert_usage_error(self, rc, out, err):
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("usage:", err)
        self.assertIn("error:", err)

    def test_tiling_file_exits_0(self):
        rc, out, err = cli(GOOD)
        self.assertEqual(rc, 0)
        self.assertTrue(out.endswith("TILES\n"))
        self.assertNotIn("DOES NOT TILE", out)
        self.assertEqual(err, "")

    def test_seamed_file_exits_1(self):
        rc, out, err = cli(BAD)
        self.assertEqual(rc, 1)
        self.assertTrue(out.endswith("DOES NOT TILE\n"))
        self.assertIn("SEAM", out)
        self.assertEqual(err, "")

    def test_verdict_codes_same_with_quiet(self):
        self.assertEqual(cli(GOOD, "--quiet")[:2], (0, "TILES\n"))
        self.assertEqual(cli(BAD, "--quiet")[:2], (1, "DOES NOT TILE\n"))

    def test_missing_path_exits_2_on_stderr_only(self):
        missing = os.path.join(self.tmp, "nope.png")
        rc, out, err = cli(missing)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("seamcheck: cannot read", err)
        self.assertNotIn("Traceback", err)

    def test_non_image_file_exits_2(self):
        rc, out, err = cli(self.junk)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("cannot read", err)
        self.assertNotIn("Traceback", err)

    def test_empty_file_exits_2(self):
        rc, out, err = cli(self.empty)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("cannot read", err)

    def test_directory_as_image_exits_2(self):
        rc, out, err = cli(self.tmp)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("cannot read", err)

    def test_no_arguments_exits_2(self):
        rc, out, err = cli()
        self.assert_usage_error(rc, out, err)
        self.assertIn("required: image", err)

    def test_unknown_flag_exits_2(self):
        rc, out, err = cli(GOOD, "--bogus")
        self.assert_usage_error(rc, out, err)
        self.assertIn("unrecognized arguments: --bogus", err)

    def test_abbreviated_flag_rejected(self):
        # allow_abbrev=False: --rat must not be taken as --ratio
        rc, out, err = cli(GOOD, "--rat", "3")
        self.assert_usage_error(rc, out, err)
        self.assertIn("unrecognized arguments", err)
        rc, out, err = cli(GOOD, "--qui")
        self.assert_usage_error(rc, out, err)

    def test_non_numeric_ratio_exits_2(self):
        rc, out, err = cli(GOOD, "--ratio", "abc")
        self.assert_usage_error(rc, out, err)
        self.assertIn("invalid float value", err)

    def test_zero_ratio_exits_2(self):
        rc, out, err = cli(GOOD, "--ratio", "0")
        self.assert_usage_error(rc, out, err)

    def test_exact_with_lenient_exits_2(self):
        rc, out, err = cli(GOOD, "--exact", "--lenient")
        self.assert_usage_error(rc, out, err)
        self.assertIn("cannot be combined", err)

    def test_quiet_with_explain_exits_2(self):
        rc, out, err = cli(GOOD, "--quiet", "--explain")
        self.assert_usage_error(rc, out, err)
        self.assertIn("cannot be combined", err)

    def test_fix_onto_input_exits_2_and_leaves_input(self):
        copy = os.path.join(self.tmp, "copy.png")
        shutil.copyfile(GOOD, copy)
        with open(copy, "rb") as f:
            before = f.read()
        rc, out, err = cli(copy, "--fix", copy)
        self.assert_usage_error(rc, out, err)
        self.assertIn("name the same file", err)
        with open(copy, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_unwritable_fix_target_exits_2(self):
        target = os.path.join(self.tmp, "no-such-dir", "out.png")
        rc, out, err = cli(GOOD, "--fix", target)
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("cannot write", err)

    def test_help_exits_0_on_stdout(self):
        rc, out, err = cli("--help")
        self.assertEqual(rc, 0)
        self.assertIn("usage:", out)
        self.assertEqual(err, "")

    def test_error_leaves_verdict_off_stdout(self):
        for args in ([os.path.join(self.tmp, "nope.png")],
                     [GOOD, "--bogus"], [GOOD, "--ratio", "x"]):
            rc, out, err = cli(*args)
            self.assertNotIn("TILES", out)
            self.assertEqual(out, "")
            self.assertNotEqual(err, "")

    # --set mode, through the real command line

    def test_set_all_tile_exits_0(self):
        rc, out, err = cli("--set", GOOD, GOOD)
        self.assertEqual(rc, 0)
        self.assertTrue(out.endswith("SET TILES\n"))
        self.assertNotIn("DOES NOT TILE", out)
        self.assertIn("all 2 maps are 128x128", out)
        self.assertEqual(err, "")

    def test_set_with_seamed_member_exits_1(self):
        rc, out, err = cli("--set", GOOD, BAD)
        self.assertEqual(rc, 1)
        self.assertTrue(out.endswith("SET DOES NOT TILE\n"))
        self.assertIn("%s: tiles" % GOOD, out)
        self.assertIn("%s: does not tile" % BAD, out)
        self.assertIn("first map that breaks the tile: %s" % BAD, out)
        self.assertEqual(err, "")

    def test_set_quiet_prints_only_verdict(self):
        self.assertEqual(cli("--set", GOOD, "--quiet"), (0, "SET TILES\n", ""))
        self.assertEqual(cli("--set", BAD, GOOD, "--quiet"),
                         (1, "SET DOES NOT TILE\n", ""))

    def test_set_unreadable_member_exits_2_without_verdict(self):
        missing = os.path.join(self.tmp, "nope.png")
        rc, out, err = cli("--set", GOOD, missing)
        self.assertEqual(rc, 2)
        self.assertIn("seamcheck: cannot read", err)
        self.assertNotIn("Traceback", err)
        self.assertNotIn("SET", out)

    def test_set_unreadable_member_quiet_exits_2_with_empty_stdout(self):
        rc, out, err = cli("--set", GOOD, self.junk, "--quiet")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("cannot read", err)

    def test_set_usage_errors_exit_2(self):
        for args in (["--set"], ["--set", GOOD, "--bogus"],
                     ["--set", GOOD, "--ratio", "0"]):
            rc, out, err = cli(*args)
            self.assert_usage_error(rc, out, err)


if __name__ == "__main__":
    unittest.main()
