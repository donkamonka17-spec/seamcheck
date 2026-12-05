import io, os, subprocess, sys, tempfile, unittest, contextlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck
from PIL import Image

def run(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = seamcheck.main(list(args))
    return rc, out.getvalue()

class T(unittest.TestCase):
    def fx(self, n):
        return os.path.join(ROOT, "fixtures", n)
    def test_good(self):
        self.assertEqual(run(self.fx("good.png"))[0], 0)
    def test_bad(self):
        self.assertEqual(run(self.fx("bad.png"))[0], 1)
    def test_missing(self):
        self.assertEqual(run(self.fx("nope.png"))[0], 2)
    def test_not_an_image(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.png")
            open(p, "w").write("junk")
            self.assertEqual(run(p)[0], 2)
    def test_tiny(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.png")
            Image.new("RGB", (2, 2)).save(p)
            self.assertEqual(run(p)[0], 2)
    def test_flat_passes(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "f.png")
            Image.new("RGB", (16, 16), (10, 20, 30)).save(p)
            self.assertEqual(run(p)[0], 0)
            self.assertEqual(run("--exact", p)[0], 0)
    def test_exact_distinguishes(self):
        # good fixture tiles by the ratio rule but its edges are not identical
        self.assertEqual(run("--exact", self.fx("good.png"))[0], 1)
    def test_preview_moves_seam_to_middle(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.png")
            # good tile: still tiles after a wrap-around shift
            self.assertEqual(run(self.fx("good.png"), "--preview", p)[0], 0)
            self.assertEqual(run(p)[0], 0)
            # bad tile: the jump is now in the middle of the preview
            self.assertEqual(run(self.fx("bad.png"), "--preview", p)[0], 1)
            im = Image.open(p).convert("RGB")
            w = im.size[0]
            jump = abs(im.getpixel((w // 2 - 1, 0))[0] - im.getpixel((w // 2, 0))[0])
            self.assertGreater(jump, 100)
    def test_preview_unwritable(self):
        self.assertEqual(run(self.fx("good.png"), "--preview", "/nonexistent-dir/p.png")[0], 2)
    def test_crop_breaks_tiling(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.png")
            Image.open(self.fx("good.png")).crop((0, 0, 100, 100)).save(p)
            self.assertEqual(run(p)[0], 1)
    def test_odd_size_preview_dimensions(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "o.png"); q = os.path.join(d, "q.png")
            Image.new("RGB", (7, 5), (1, 2, 3)).save(p)
            self.assertEqual(run(p, "--preview", q)[0], 0)
            self.assertEqual(Image.open(q).size, (7, 5))
    def test_bad_ratio_exits_2(self):
        for r in ("0", "-1", "nan", "inf"):
            with self.assertRaises(SystemExit) as c:
                run(self.fx("good.png"), "--ratio", r)
            self.assertEqual(c.exception.code, 2)
    def test_16bit_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.png")
            Image.new("I;16", (8, 8)).save(p)
            self.assertEqual(run(p)[0], 2)
    def test_decompression_bomb_exits_2(self):
        old = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = 100
        try:
            self.assertEqual(run(self.fx("good.png"))[0], 2)
        finally:
            Image.MAX_IMAGE_PIXELS = old
    def test_hand_computed_numbers(self):
        # 3 columns, 1 colour: values 0, 30, 90. Seam = |90-0| = 90;
        # interior neighbours: |0-30| = 30 and |30-90| = 60, mean 45.
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "h.png")
            im = Image.new("RGB", (3, 3))
            for y in range(3):
                for x, v in enumerate((0, 30, 90)):
                    im.putpixel((x, y), (v, v, v))
            im.save(p)
            rc, out = run(p)
            self.assertEqual(rc, 0)  # seam 90 is exactly the limit 2.0 * 45
            self.assertIn("left/right: seam mean 90.00 max 90, interior mean 45.00", out)
            self.assertIn("top/bottom: seam mean 0.00 max 0, interior mean 0.00", out)
    def test_fix_makes_bad_tiles_and_keeps_size(self):
        with tempfile.TemporaryDirectory() as d:
            q = os.path.join(d, "f.png")
            self.assertEqual(run(self.fx("bad.png"), "--fix", q)[0], 1)  # verdict is on the input
            self.assertEqual(Image.open(q).size, (128, 128))
            self.assertEqual(run(q)[0], 0)
    def test_fix_odd_size_and_cropped_texture(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.png"); q = os.path.join(d, "f.png")
            Image.open(self.fx("good.png")).crop((0, 0, 97, 83)).save(p)
            self.assertEqual(run(p, "--fix", q)[0], 1)
            self.assertEqual(Image.open(q).size, (97, 83))
            self.assertEqual(run(q)[0], 0)
    def test_fix_unwritable(self):
        self.assertEqual(run(self.fx("good.png"), "--fix", "/nonexistent-dir/f.png")[0], 2)
    def test_same_file_refused_and_input_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png"); link = os.path.join(d, "l.png")
            Image.open(self.fx("bad.png")).save(p)
            os.symlink(p, link)
            before = open(p, "rb").read()
            for args in (("--fix", p), ("--preview", p), ("--fix", link),
                         ("--fix", os.path.join(d, "x.png"), "--preview", os.path.join(d, "x.png"))):
                with self.assertRaises(SystemExit) as c:
                    run(p, *args)
                self.assertEqual(c.exception.code, 2)
            self.assertEqual(open(p, "rb").read(), before)
    def test_empty_fix_name_is_an_error(self):
        self.assertEqual(run(self.fx("good.png"), "--fix", "")[0], 2)
    def test_cli_exit_code(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "seamcheck.py"), self.fx("bad.png")], capture_output=True)
        self.assertEqual(r.returncode, 1)

class Lenient(unittest.TestCase):
    def fx(self, n):
        return os.path.join(ROOT, "fixtures", n)
    def stripes(self, d, period=4, size=64):
        p = os.path.join(d, "s.png")
        im = Image.new("RGB", (size, size))
        im.putdata([(255,) * 3 if (i % size) % period < period // 2 else (0,) * 3
                    for i in range(size * size)])
        im.save(p)
        return p
    def test_stripes_fail_default_pass_lenient(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.stripes(d)
            self.assertEqual(run(p)[0], 1)
            self.assertEqual(run("--lenient", p)[0], 0)
    def test_wider_stripes_too(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.stripes(d, 8, 64)
            self.assertEqual(run(p)[0], 1)
            self.assertEqual(run("--lenient", p)[0], 0)
    def test_seam_fixture_still_fails(self):
        rc, out = run("--lenient", self.fx("bad.png"))
        self.assertEqual(rc, 1)
        self.assertIn("lenient", out)
    def test_good_fixture_still_passes(self):
        self.assertEqual(run("--lenient", self.fx("good.png"))[0], 0)
    def test_flat_passes(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "f.png")
            Image.new("RGB", (16, 16), (10, 20, 30)).save(p)
            self.assertEqual(run("--lenient", p)[0], 0)
    def test_lenient_with_exact_is_usage_error(self):
        with self.assertRaises(SystemExit) as c:
            run("--lenient", "--exact", self.fx("good.png"))
        self.assertEqual(c.exception.code, 2)
    def test_ratio_combines(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.stripes(d, 8, 64)
            self.assertEqual(run("--lenient", "--ratio", "0.5", p)[0], 1)
            self.assertEqual(run("--lenient", "--ratio", "4", p)[0], 0)
        with self.assertRaises(SystemExit) as c:
            run("--lenient", "--ratio", "0", self.fx("good.png"))
        self.assertEqual(c.exception.code, 2)
    def test_fix_and_preview_combine(self):
        with tempfile.TemporaryDirectory() as d:
            f, v = os.path.join(d, "f.png"), os.path.join(d, "v.png")
            self.assertEqual(run("--lenient", "--fix", f, "--preview", v, self.fx("bad.png"))[0], 1)
            self.assertTrue(os.path.getsize(f) > 0 and os.path.getsize(v) > 0)
    def test_default_output_unchanged_by_flag_absence(self):
        rc, out = run(self.fx("bad.png"))
        self.assertNotIn("lenient", out)
    def test_one_step_seam_is_not_hidden(self):
        # smooth ramp with a hard jump at the wrap: still a seam when lenient
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.png")
            im = Image.new("RGB", (64, 64))
            im.putdata([((i % 64) * 2,) * 3 for i in range(64 * 64)])
            im.save(p)
            self.assertEqual(run("--lenient", p)[0], 1)

if __name__ == "__main__":
    unittest.main()
