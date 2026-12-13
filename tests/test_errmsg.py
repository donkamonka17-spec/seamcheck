"""Error-path messages of the command line not covered in test_cli_exitcodes.

Each case: exit 2, stdout empty, stderr starts with "seamcheck:", no
Traceback. Images are tiny and generated; temp dir sits beside the repo.
"""
import os, shutil, subprocess, sys, tempfile, unittest
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "seamcheck.py")


def cli(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


class ErrMsg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sc-errmsg-", dir=os.path.dirname(ROOT))
        cls.ok = cls.png("ok.png", (8, 8))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def png(cls, name, size, mode="RGB", fmt=None):
        p = os.path.join(cls.tmp, name)
        Image.new(mode, size).save(p, fmt)
        return p

    def check(self, args, needle, quiet_out=True):
        rc, out, err = cli(*args)
        self.assertEqual(rc, 2)
        if quiet_out:
            self.assertEqual(out, "")
        self.assertTrue(err.startswith("seamcheck:"), err)
        self.assertNotIn("Traceback", err)
        self.assertIn(needle, err)

    # KNOWN QUIRK (reported, not fixed): --annotate failure exits 2 but the
    # per-axis report is already on stdout, unlike --preview/--fix.
    def test_too_small(self):
        for size in ((2, 2), (2, 8), (8, 2), (1, 1)):
            self.check([self.png("s.png", size)], "at least 3x3")

    def test_minimum_3x3_accepted(self):
        self.assertIn(cli(self.png("m.png", (3, 3)))[0], (0, 1))

    def test_unreadable_file(self):
        p = self.png("locked.png", (8, 8))
        os.chmod(p, 0)
        try:
            if os.access(p, os.R_OK):
                self.skipTest("running as a user that ignores file modes")
            self.check([p], "cannot read")
        finally:
            os.chmod(p, 0o600)

    def test_unwritable_targets(self):
        gone = os.path.join(self.tmp, "no-dir")
        for flag in ("--preview", "--fix", "--annotate"):
            self.check([self.ok, flag, os.path.join(gone, "o.png")],
                       "cannot write", flag != "--annotate")

    def test_target_is_directory(self):
        for flag in ("--preview", "--fix", "--annotate"):
            self.check([self.ok, flag, self.tmp], "cannot write",
                       flag != "--annotate")

    def test_unsupported_deep_mode(self):
        self.check([self.png("deep.tif", (8, 8), "I", "TIFF")],
                   "not supported")

    def test_unsupported_format_text(self):
        p = os.path.join(self.tmp, "x.txt")
        with open(p, "w") as f:
            f.write("GIF89 nope")
        self.check([p], "cannot read")

    def test_fifo_refused(self):
        p = os.path.join(self.tmp, "fifo")
        os.mkfifo(p)
        self.check([p], "not a regular file")


if __name__ == "__main__":
    unittest.main()
