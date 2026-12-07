import io, os, struct, subprocess, sys, tempfile, unittest, contextlib, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import seamcheck
from PIL import Image, ImageChops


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
            _wr(p, "junk")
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
            self.assertEqual(_size(q), (7, 5))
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
    def test_16bit_rgb_is_converted_and_judged(self):
        # Pins current behaviour: 16-bit RGB PNG is read, downconverted to
        # 8 bits and judged (not refused like 16-bit grayscale).
        with tempfile.TemporaryDirectory() as d:
            flat = os.path.join(d, "flat16.png")
            seam = os.path.join(d, "seam16.png")
            # Hand-write real 16-bit RGB PNGs (colour type 2, depth 16).
            def png16(path, left, right):
                rows = b""
                for y in range(16):
                    rows += b"\x00"
                    for x in range(16):
                        v = right if x >= 8 else left
                        rows += struct.pack(">HHH", v, v, v)
                def chunk(t, data):
                    c = struct.pack(">I", len(data)) + t + data
                    return c + struct.pack(">I", zlib.crc32(t + data))
                with open(path, "wb") as f:
                    f.write(b"\x89PNG\r\n\x1a\n"
                            + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 16, 2, 0, 0, 0))
                            + chunk(b"IDAT", zlib.compress(rows))
                            + chunk(b"IEND", b""))
            png16(flat, 1000, 1000)
            png16(seam, 0, 65535)
            with Image.open(flat) as im:
                self.assertEqual(im.mode, "RGB")
            self.assertEqual(run(flat)[0], 0)
            self.assertEqual(run(seam)[0], 1)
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
            self.assertEqual(_size(q), (128, 128))
            self.assertEqual(run(q)[0], 0)
    def test_fix_odd_size_and_cropped_texture(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.png"); q = os.path.join(d, "f.png")
            Image.open(self.fx("good.png")).crop((0, 0, 97, 83)).save(p)
            self.assertEqual(run(p, "--fix", q)[0], 1)
            self.assertEqual(_size(q), (97, 83))
            self.assertEqual(run(q)[0], 0)
    def test_fix_unwritable(self):
        self.assertEqual(run(self.fx("good.png"), "--fix", "/nonexistent-dir/f.png")[0], 2)
    def test_same_file_refused_and_input_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png"); link = os.path.join(d, "l.png")
            Image.open(self.fx("bad.png")).save(p)
            os.symlink(p, link)
            before = _rd(p, "rb")
            for args in (("--fix", p), ("--preview", p), ("--fix", link),
                         ("--fix", os.path.join(d, "x.png"), "--preview", os.path.join(d, "x.png"))):
                with self.assertRaises(SystemExit) as c:
                    run(p, *args)
                self.assertEqual(c.exception.code, 2)
            self.assertEqual(_rd(p, "rb"), before)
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

class Annotate(unittest.TestCase):
    N = 32
    def base(self):
        import math
        n = self.N
        im = Image.new("RGB", (n, n))
        im.putdata([(int(128 + 100 * math.sin(2 * math.pi * (i % n) / n)),
                     int(128 + 100 * math.sin(2 * math.pi * (i // n) / n)), 90)
                    for i in range(n * n)])
        return im
    def exact_base(self):
        im, n = self.base(), self.N
        im.paste(im.crop((0, 0, 1, n)), (n - 1, 0))
        im.paste(im.crop((0, 0, n, 1)), (0, n - 1))
        return im
    def go(self, im, *flags):
        d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
        self.addCleanup(__import__("shutil").rmtree, d, True)
        p, o = os.path.join(d, "i.png"), os.path.join(d, "o.png")
        im.save(p)
        before = run(p, *flags)
        rc, out = run(p, "--annotate", o, *flags)
        self.assertEqual((rc, out), before)
        return rc, Image.open(o).convert("RGB") if os.path.exists(o) else None
    def red_cols(self, a):
        n = self.N
        return [x for x in range(2 * n) if a.getpixel((x, 3)) == seamcheck.RED]
    def red_rows(self, a):
        n = self.N
        return [y for y in range(2 * n) if a.getpixel((3, y)) == seamcheck.RED]
    def test_clean_file_has_no_seam_marker_and_tiles_2x2(self):
        im = self.base()
        rc, a = self.go(im)
        n = self.N
        self.assertEqual(rc, 0)
        self.assertEqual(a.size, (2 * n + seamcheck.STRIP,) * 2)
        self.assertEqual(self.red_cols(a), [])
        self.assertEqual(self.red_rows(a), [])
        for tx, ty in ((0, 0), (n, 0), (0, n), (n, n)):
            self.assertEqual(a.crop((tx, ty, tx + n, ty + n)).tobytes(), im.tobytes())
    def test_injected_x_seam_marked_at_join(self):
        im = self.base()
        n = self.N
        im.paste(im.crop((n // 2, 0, n // 2 + 1, n)), (n - 1, 0))
        for y in range(n):
            im.putpixel((n - 1, y), (0, 0, 0))
        rc, a = self.go(im)
        self.assertEqual(rc, 1)
        self.assertEqual(self.red_cols(a), [n - 1, n])
        self.assertEqual(self.red_rows(a), [])
        # strip below: the longest bar sits at the seam column
        lens = [sum(a.getpixel((c, 2 * n + d)) != (255, 255, 255)
                    for d in range(seamcheck.STRIP)) for c in range(n)]
        self.assertEqual(lens.index(max(lens)), n - 1)
    def test_injected_y_seam_marked(self):
        im = self.base()
        n = self.N
        for x in range(n):
            im.putpixel((x, n - 1), (0, 0, 0))
        rc, a = self.go(im)
        self.assertEqual(rc, 1)
        self.assertEqual(self.red_rows(a), [n - 1, n])
        self.assertEqual(self.red_cols(a), [])
    def test_one_pixel_shift(self):
        n = self.N
        im = self.base()
        # wrapped shift of a tileable image still tiles: no marker
        rc, a = self.go(ImageChops.offset(im, 1, 0))
        self.assertEqual(rc, 0)
        self.assertEqual(self.red_cols(a), [])
        # unwrapped shift: columns move left by one, the last stays: seam
        sh = im.copy()
        sh.paste(im.crop((1, 0, n, n)), (0, 0))
        sh.paste(im.crop((n - 1, 0, n, n)).transpose(Image.FLIP_LEFT_RIGHT).point(lambda v: 255 - v), (n - 1, 0))
        rc, a = self.go(sh)
        self.assertEqual(rc, 1)
        self.assertEqual(self.red_cols(a), [n - 1, n])
    def test_exact_marks_differing_pairs(self):
        im = self.exact_base()
        n = self.N
        im.putpixel((n - 1, 5), (im.getpixel((0, 5))[0] + 1, 0, 0))
        rc, a = self.go(im, "--exact")
        self.assertEqual(rc, 1)
        # the injected pair differs; the y axis also differs only where row ends differ
        for y in (5, 5 + n):
            self.assertEqual(a.getpixel((n - 1, y)), seamcheck.BLUE)
            self.assertEqual(a.getpixel((n, y)), seamcheck.BLUE)
        self.assertEqual(a.getpixel((n - 1, 6)), seamcheck.RED)
    def test_exact_identical_edges_no_markers(self):
        im = self.exact_base()
        rc, a = self.go(im, "--exact")
        self.assertEqual(rc, 0)
        blue = [p for p in seamcheck._pixels(a) if p == seamcheck.BLUE]
        self.assertEqual(blue, [])
    def test_lenient_marks_same_as_verdict(self):
        n = self.N
        im = Image.new("RGB", (n, n))
        im.putdata([(255,) * 3 if (i % n) % 4 < 2 else (0,) * 3 for i in range(n * n)])
        rc, a = self.go(im, "--lenient")
        self.assertEqual(rc, 0)
        self.assertEqual(self.red_cols(a), [])
        rc, a = self.go(im)
        self.assertEqual(rc, 1)
        self.assertEqual(self.red_cols(a), [n - 1, n])
    def test_annotate_same_file_is_usage_error(self):
        with self.assertRaises(SystemExit) as c:
            run(self.fx("good.png"), "--annotate", self.fx("good.png"))
        self.assertEqual(c.exception.code, 2)
    def fx(self, n):
        return os.path.join(ROOT, "fixtures", n)
    def test_unwritable_output_is_exit_2(self):
        self.assertEqual(run(self.fx("good.png"), "--annotate", os.path.join(ROOT, "no_such_dir", "o.png"))[0], 2)

    def test_exact_annotate_no_deprecation_warning(self):
        import warnings
        out = os.path.join(tempfile.mkdtemp(), "o.png")
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            self.assertEqual(run(self.fx("bad.png"), "--exact", "--annotate", out)[0], 1)
    def test_annotate_out_of_memory_is_exit_2(self):
        orig = seamcheck.annotated
        def boom(*a, **k):
            raise MemoryError()
        seamcheck.annotated = boom
        try:
            out = os.path.join(tempfile.mkdtemp(), "o.png")
            self.assertEqual(run(self.fx("good.png"), "--annotate", out)[0], 2)
        finally:
            seamcheck.annotated = orig

class Memory(unittest.TestCase):
    def test_diff_histogram_bands_equal_whole(self):
        im = Image.frombytes("RGB", (37, 53), os.urandom(37 * 53 * 3))
        whole = ImageChops.difference(im.crop((0, 0, 36, 53)),
                                      im.crop((1, 0, 37, 53))).histogram()
        old = seamcheck.BAND_PIXELS
        try:
            for band in (1, 36, 100, 10 ** 6):
                seamcheck.BAND_PIXELS = band
                self.assertEqual(seamcheck.diff_histogram(
                    im, (0, 0, 36, 53), (1, 0, 37, 53)), whole)
        finally:
            seamcheck.BAND_PIXELS = old

    def test_rgb_file_loaded_without_copy_stays_usable(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            Image.frombytes("RGB", (8, 8), os.urandom(192)).save(p)
            im = seamcheck.load(p)
            self.assertEqual(im.mode, "RGB")
            self.assertEqual(im.getpixel((0, 0)), Image.open(p).getpixel((0, 0)))

    def _fx(self, n):
        return os.path.join(ROOT, "fixtures", n)

    def _cli(self, *args, timeout=10):
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "seamcheck.py")]
                               + list(args), capture_output=True, text=True,
                               timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            self.fail("hung on %s" % list(args))
        return r

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_fifo_input_is_refused_not_hung(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "p.png")
            os.mkfifo(f)
            r = self._cli(f)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(r.stdout, "")
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)
            self.assertIn("not a regular file", r.stderr)

    @unittest.skipUnless(os.path.exists(os.devnull), "needs a device")
    def test_device_input_is_refused(self):
        r = self._cli(os.devnull)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)
        self.assertIn("not a regular file", r.stderr)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs FIFOs")
    def test_fifo_in_set_is_refused_not_hung(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "p.png")
            os.mkfifo(f)
            r = self._cli("--set", self._fx("good.png"), f)
            self.assertEqual(r.returncode, 2)
            self.assertIn("not a regular file", r.stderr)

    @unittest.skipUnless(hasattr(os, "symlink"), "needs symlinks")
    def test_symlink_to_regular_file_still_works(self):
        with tempfile.TemporaryDirectory() as d:
            for name, want in (("good.png", 0), ("bad.png", 1)):
                l = os.path.join(d, "l_" + name)
                try:
                    os.symlink(self._fx(name), l)
                except OSError:
                    self.skipTest("cannot symlink")
                self.assertEqual(self._cli(l).returncode, want)
                self.assertEqual(self._cli(l).stdout, self._cli(self._fx(name)).stdout)

if __name__ == "__main__":
    unittest.main()
