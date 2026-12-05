#!/usr/bin/env python3
"""seamcheck: does an image tile without a visible seam?

Repeat the image on a grid. The pixel columns at the left and right edges
become neighbours, and so do the top and bottom rows. This tool compares how
much those wrap-around neighbours differ with how much ordinary neighbours
inside the image differ.

Exit code: 0 tiles, 1 does not tile, 2 cannot run (bad file, bad option).
"""
import argparse
import os
import sys

from PIL import Image, ImageChops, ImageStat

LOW_FLOOR = 2.0  # mean differences below this (0..255) always count as fine


def load(path):
    try:
        with Image.open(path) as im:
            if im.mode in ("I", "I;16", "I;16L", "I;16B", "I;16N", "F"):
                print("seamcheck: %s has more than 8 bits per channel, "
                      "which is not supported" % path, file=sys.stderr)
                return None
            im = im.convert("RGB")
            im.load()
            return im
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        print("seamcheck: cannot read %s: %s" % (path, e), file=sys.stderr)
        return None


def diffs(a, b):
    """Mean and max absolute channel difference between two same-size images."""
    d = ImageChops.difference(a, b)
    st = ImageStat.Stat(d)
    mean = sum(st.mean) / 3.0
    mx = max(hi for _, hi in st.extrema)
    return mean, mx


def axis_report(im, axis):
    """Compare the wrap-around seam with interior neighbours on one axis."""
    w, h = im.size
    if axis == "x":
        first, last = im.crop((0, 0, 1, h)), im.crop((w - 1, 0, w, h))
        left, right = im.crop((0, 0, w - 1, h)), im.crop((1, 0, w, h))
    else:
        first, last = im.crop((0, 0, w, 1)), im.crop((0, h - 1, w, h))
        left, right = im.crop((0, 0, w, h - 1)), im.crop((0, 1, w, h))
    seam_mean, seam_max = diffs(last, first)
    interior, _ = diffs(left, right)
    return seam_mean, seam_max, interior


def step_mean(im, axis):
    """Mean of the nonzero absolute channel differences between interior
    neighbours (0 if there are none). Used by --lenient."""
    w, h = im.size
    if axis == "x":
        left, right = im.crop((0, 0, w - 1, h)), im.crop((1, 0, w, h))
    else:
        left, right = im.crop((0, 0, w, h - 1)), im.crop((0, 1, w, h))
    hist = ImageChops.difference(left, right).histogram()
    total = count = 0
    for i, n in enumerate(hist):
        if i % 256:
            total += (i % 256) * n
            count += n
    return total / count if count else 0.0


def half_offset(im):
    """The image shifted by half its size with wrap-around: seams move to the middle."""
    w, h = im.size
    out = Image.new("RGB", (w, h))
    hw, hh = w // 2, h // 2
    rw, rh = w - hw, h - hh
    out.paste(im.crop((hw, hh, w, h)), (0, 0))
    out.paste(im.crop((0, hh, hw, h)), (rw, 0))
    out.paste(im.crop((hw, 0, w, hh)), (0, rh))
    out.paste(im.crop((0, 0, hw, hh)), (rw, rh))
    return out


def make_tileable(im):
    """Cross-fade the image with its half-shifted copy.

    The weight of the original is 0 at every edge and 1 in the middle, so the
    edges come from the shifted copy, whose own edges were neighbours inside
    the original. The result tiles, at the cost of blurring ("ghosting")
    detail away from the middle.
    """
    w, h = im.size

    def ramp(n):
        r = Image.new("L", (n, 1))
        r.putdata([round(255 * (1 - abs(2.0 * i / (n - 1) - 1))) for i in range(n)])
        return r

    mx = ramp(w).resize((w, h), Image.NEAREST)
    col = Image.new("L", (1, h))
    col.putdata([round(255 * (1 - abs(2.0 * i / (h - 1) - 1))) for i in range(h)])
    my = col.resize((w, h), Image.NEAREST)
    mask = ImageChops.multiply(mx, my)
    return Image.composite(im, half_offset(im), mask)


def same_file(a, b):
    """True if two paths are the same file (follows links; works if missing)."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.abspath(a) == os.path.abspath(b)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("--ratio", type=float, default=2.0,
                   help="seam may differ at most this many times more than "
                        "interior neighbours (default 2.0)")
    p.add_argument("--exact", action="store_true",
                   help="instead require the first and last column (and row) "
                        "to be identical, as loomwork cloths are")
    p.add_argument("--lenient", action="store_true",
                   help="compare the seam with the mean of the interior "
                        "differences that are not zero, instead of the mean of "
                        "all of them. Stops regular stripes being flagged but "
                        "can miss small seams. Cannot be combined with --exact")
    p.add_argument("--fix", metavar="FILE",
                   help="also write a tileable version of the image to FILE "
                        "(PNG): the image cross-faded with its half-shifted "
                        "copy, which blurs detail near the edges")
    p.add_argument("--preview", metavar="FILE",
                   help="write the image shifted by half its size, so seams "
                        "show in the middle (PNG)")
    a = p.parse_args(argv)
    if not 0 < a.ratio < float("inf"):
        p.error("--ratio must be a number above 0")
    if a.lenient and a.exact:
        p.error("--lenient cannot be combined with --exact")
    paths = [("image", a.image)]
    for flag, v in (("--fix", a.fix), ("--preview", a.preview)):
        if v is not None:
            paths.append((flag, v))
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            if same_file(paths[i][1], paths[j][1]):
                p.error("%s and %s name the same file" % (paths[i][0], paths[j][0]))
    im = load(a.image)
    if im is None:
        return 2
    w, h = im.size
    if w < 3 or h < 3:
        print("seamcheck: image must be at least 3x3", file=sys.stderr)
        return 2
    if a.preview is not None:
        try:
            half_offset(im).save(a.preview, format="PNG")
        except OSError as e:
            print("seamcheck: cannot write %s: %s" % (a.preview, e), file=sys.stderr)
            return 2
    if a.fix is not None:
        try:
            make_tileable(im).save(a.fix, format="PNG")
        except OSError as e:
            print("seamcheck: cannot write %s: %s" % (a.fix, e), file=sys.stderr)
            return 2
    ok = True
    for axis, name in (("x", "left/right"), ("y", "top/bottom")):
        seam, mx, interior = axis_report(im, axis)
        if a.exact:
            good = mx == 0
            note = "edges identical" if good else "edges differ"
        else:
            ref = step_mean(im, axis) if a.lenient else interior
            limit = max(a.ratio * ref, LOW_FLOOR)
            good = seam <= limit
            note = "limit %.2f" % limit
            if a.lenient:
                note += " (lenient, nonzero interior mean %.2f)" % ref
        print("%s: seam mean %.2f max %d, interior mean %.2f, %s -> %s"
              % (name, seam, mx, interior, note, "ok" if good else "SEAM"))
        ok = ok and good
    print("TILES" if ok else "DOES NOT TILE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
