"""Exit codes of option combinations not pinned in test_cli_exitcodes.

Output-writing flags must not change the verdict code (0 tiles, 1 does not
tile) and a write must really happen; clashing output names are usage
errors (exit 2, nothing written, empty stdout); --exact, --lenient and
--alpha decide the code. Temp dir sits beside the repo.
"""
import os, shutil, subprocess, sys, tempfile, unittest
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "seamcheck.py")
GOOD = os.path.join(ROOT, "fixtures", "good.png")
BAD = os.path.join(ROOT, "fixtures", "bad.png")


def cli(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    return p.returncode, p.stdout, p.stderr


class ExitCodes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sc-exitc-", dir=os.path.dirname(ROOT))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def out(self, name):
        return os.path.join(self.tmp, name)

    def test_output_flags_keep_verdict_code_and_write(self):
        for flag in ("--preview", "--fix", "--annotate"):
            for src, code in ((GOOD, 0), (BAD, 1)):
                o = self.out("o%s%d.png" % (flag[2:], code))
                rc, stdout, err = cli(src, flag, o)
                self.assertEqual(rc, code, (flag, src, err))
                if flag == "--fix" and code == 1:
                    # the centre-step note is expected here
                    self.assertTrue(err.startswith("seamcheck: note:"), err)
                else:
                    self.assertEqual(err, "")
                self.assertTrue(stdout.endswith(
                    "TILES\n" if code == 0 else "DOES NOT TILE\n"))
                with Image.open(o) as im:
                    im.load()

    def test_clashing_output_names_exit_2_and_write_nothing(self):
        pairs = (("--fix", "--preview"), ("--fix", "--annotate"),
                 ("--preview", "--annotate"))
        for a, b in pairs:
            o = self.out("clash.png")
            rc, out, err = cli(GOOD, a, o, b, o)
            self.assertEqual(rc, 2, (a, b))
            self.assertEqual(out, "")
            self.assertIn("same file", err)
            self.assertFalse(os.path.exists(o))

    def test_preview_onto_input_exits_2_and_leaves_input(self):
        src = self.out("keep.png")
        shutil.copy(BAD, src)
        with open(src, "rb") as f:
            before = f.read()
        rc, out, err = cli(src, "--preview", src)
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        with open(src, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_exact_on_seamed_file_exits_1(self):
        rc, out, _ = cli(BAD, "--exact", "--quiet")
        self.assertEqual((rc, out), (1, "DOES NOT TILE\n"))

    def test_exact_flat_image_exits_0_and_one_pixel_edge_diff_exits_1(self):
        flat = self.out("flat.png")
        Image.new("RGB", (8, 8), (9, 9, 9)).save(flat)
        self.assertEqual(cli(flat, "--exact", "--quiet")[:2], (0, "TILES\n"))
        im = Image.new("RGB", (8, 8), (9, 9, 9))
        im.putpixel((7, 3), (10, 9, 9))
        p = self.out("edge.png")
        im.save(p)
        self.assertEqual(cli(p, "--exact", "--quiet")[:2], (1, "DOES NOT TILE\n"))

    def test_lenient_and_ratio_keep_the_code_contract(self):
        for extra in (["--lenient"], ["--ratio", "1000"]):
            rc, out, err = cli(GOOD, "--quiet", *extra)
            self.assertEqual((rc, out, err), (0, "TILES\n", ""), extra)
        rc, out, _ = cli(BAD, "--quiet", "--lenient")
        self.assertIn(rc, (0, 1))
        self.assertEqual(out, "TILES\n" if rc == 0 else "DOES NOT TILE\n")

    def test_alpha_seam_alone_exits_1(self):
        im = Image.new("RGBA", (8, 8), (50, 60, 70, 255))
        for y in range(8):
            im.putpixel((7, y), (50, 60, 70, 0))
        p = self.out("a.png")
        im.save(p)
        self.assertEqual(cli(p, "--quiet")[:2], (0, "TILES\n"))
        rc, out, _ = cli(p, "--alpha", "--quiet")
        self.assertEqual((rc, out), (1, "DOES NOT TILE\n"))

    def test_alpha_on_rgb_keeps_code_and_notes_on_stderr(self):
        rc, out, err = cli(GOOD, "--alpha", "--quiet")
        self.assertEqual((rc, out), (0, "TILES\n"))
        self.assertIn("no alpha", err)

    def test_error_after_output_flag_is_exit_2_not_verdict(self):
        rc, out, err = cli(self.out("missing.png"), "--fix", self.out("f.png"))
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertFalse(os.path.exists(self.out("f.png")))


if __name__ == "__main__":
    unittest.main()
