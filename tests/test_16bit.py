import contextlib, io, os, struct, sys, tempfile, unittest, warnings, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import seamcheck
from PIL import Image

CH = {2: 3, 4: 2, 6: 4}  # colour type -> samples


def png16(path, ctype, left, right, w=16):
    n = CH[ctype]
    rows = b""
    for y in range(16):
        rows += b"\x00"
        for x in range(w):
            v = right if x >= w // 2 else left
            rows += struct.pack(">" + "H" * n, *([v] * n))
    def chunk(t, data):
        return (struct.pack(">I", len(data)) + t + data
                + struct.pack(">I", zlib.crc32(t + data)))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", w, 16, 16, ctype, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = seamcheck.main(list(args))
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue(), err.getvalue()


class Deep(unittest.TestCase):
    def test_exact_does_not_claim_identical_for_16bit(self):
        # 0x1000 vs 0x10FF: same after 8-bit conversion, different as stored.
        for ctype in (2, 4, 6):
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, "a.png")
                png16(p, ctype, 0x1000, 0x10FF)
                rc, out, err = run(p, "--exact")
                self.assertEqual(rc, 0)
                self.assertIn("edges identical after 8-bit conversion", out)
                self.assertIn("16 bits per channel", err)

    def test_16bit_notes_consistent_and_quiet(self):
        for ctype in (2, 4, 6):
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, "a.png")
                png16(p, ctype, 1000, 1000)
                rc, out, err = run(p)
                self.assertEqual(rc, 0)
                self.assertIn("converted to 8 bits", err)
                rc, out, err = run(p, "--quiet")
                self.assertEqual((rc, out, err), (0, "TILES\n", ""))

    def test_16bit_rgba_seam_judged(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            png16(p, 6, 0, 65535)
            self.assertEqual(run(p)[0], 1)

    def test_8bit_has_no_note(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            Image.new("RGB", (8, 8), (1, 2, 3)).save(p)
            rc, out, err = run(p, "--exact")
            self.assertEqual((rc, err), (0, ""))
            self.assertNotIn("conversion", out)


class Palette(unittest.TestCase):
    def test_no_pillow_warning(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.png")
            im = Image.new("P", (8, 8), 0)
            im.putpalette([v for i in range(256) for v in (i, i, i)])
            im.save(p, transparency=bytes([255] * 128 + [0] * 128))
            for extra in ((), ("--quiet",), ("--alpha",)):
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    rc, out, err = run(p, *extra)
                self.assertEqual(rc, 0)
                self.assertNotIn("Warning", err)
            self.assertEqual(run(p, "--quiet")[1:], ("TILES\n", ""))


if __name__ == "__main__":
    unittest.main()
