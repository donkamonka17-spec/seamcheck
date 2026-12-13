import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import seamcheck
from PIL import Image


def odd_image(w=5, h=7):
    im = Image.new("RGB", (w, h))
    for y in range(h):
        for x in range(w):
            im.putpixel((x, y), (x * 10 + 1, y * 10 + 2, y * w + x))
    return im


def pixels(im):
    return [im.getpixel((x, y)) for y in range(im.height) for x in range(im.width)]


class HalfOffset(unittest.TestCase):
    def test_corner_mapping_is_wraparound_roll(self):
        im = odd_image()
        w, h = im.size
        out = seamcheck.half_offset(im)
        # the pixel at (w//2, h//2) lands at the origin
        self.assertEqual(out.getpixel((0, 0)), im.getpixel((w // 2, h // 2)))
        for y in range(h):
            for x in range(w):
                self.assertEqual(out.getpixel((x, y)),
                                 im.getpixel(((x + w // 2) % w, (y + h // 2) % h)))

    def test_twice_keeps_size_and_pixel_multiset(self):
        im = odd_image()
        out = seamcheck.half_offset(seamcheck.half_offset(im))
        self.assertEqual(out.size, im.size)
        self.assertEqual(sorted(pixels(out)), sorted(pixels(im)))
        self.assertEqual(len(set(pixels(im))), 35)


if __name__ == "__main__":
    unittest.main()
