#!/usr/bin/env python3
"""seamcheck: does an image tile without a visible seam?

Repeat the image on a grid. The pixel columns at the left and right edges
become neighbours, and so do the top and bottom rows. This tool compares how
much those wrap-around neighbours differ with how much ordinary neighbours
inside the image differ.

Exit code: 0 tiles, 1 does not tile, 2 cannot run (bad file, bad option).
"""
import argparse
import json
import os
import stat
import sys

from PIL import Image, ImageChops, ImageStat

LOW_FLOOR = 2.0  # mean differences below this (0..255) always count as fine


def esc(s):
    """Make text taken from a file name or file content safe to print on one line.

    Printable ASCII (space to tilde, backslash included) is kept as is. Every other
    character becomes a backslash escape: \\xNN for code points below 256 (and for the
    bytes Python smuggles into a name as lone surrogates), \\uNNNN above that, \\UNNNNNNNN
    beyond the BMP. Newline, CR, ESC and BEL can no longer start a fake output line or
    drive a terminal. A literal backslash is not doubled, so the mapping is not reversible."""
    out = []
    for ch in str(s):
        o = ord(ch)
        if 0x20 <= o <= 0x7E:
            out.append(ch)
        elif o < 0x100:
            out.append("\\x%02x" % o)
        elif 0xDC80 <= o <= 0xDCFF:
            out.append("\\x%02x" % (o - 0xDC00))
        elif o < 0x10000:
            out.append("\\u%04x" % o)
        else:
            out.append("\\U%08x" % o)
    return "".join(out)


class _Parser(argparse.ArgumentParser):
    """ArgumentParser whose usage errors print the message through esc(), so an odd
    command-line argument cannot put raw control characters on stderr."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, "%s: error: %s\n" % (self.prog, esc(message)))


def not_regular(path):
    """True if path exists and is neither a regular file nor a directory
    (FIFO, device, socket; a link is followed). Such a file is never opened,
    since opening a FIFO or reading an endless device does not return."""
    try:
        m = os.stat(path).st_mode
    except (OSError, ValueError):
        return False
    return not stat.S_ISREG(m) and not stat.S_ISDIR(m)


def png_16bit(path):
    """True if the file is a PNG stored with 16 bits per channel (read from
    the IHDR chunk; Pillow reports 16-bit RGB, RGBA and LA as 8-bit modes)."""
    try:
        with open(path, "rb") as f:
            head = f.read(26)
    except OSError:
        return False
    return head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR" \
        and head[24] == 16


def load(path, err=None):
    """Load as RGB, or print the reason to stderr and return None. If err is a
    dict, the class name of the failure (nothing else) is stored in err["error"]."""
    if err is None:
        err = {}
    if not_regular(path):
        err["error"] = "NotRegularFile"
        print("seamcheck: %s: error: not a regular file (FIFO, device or "
              "similar); refused" % esc(path), file=sys.stderr)
        return None
    try:
        import warnings
        with warnings.catch_warnings():
            # Palette PNG with a transparency table: Pillow warns on load.
            warnings.filterwarnings(
                "ignore", message="Palette images with Transparency",
                category=UserWarning)
            return _load(path, err)
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        err["error"] = type(e).__name__
        hint = ""
        if isinstance(e, Image.UnidentifiedImageError):
            hint = " (the file may be empty or not an image)"
        print("seamcheck: cannot read %s: %s%s" % (esc(path), esc(e), hint), file=sys.stderr)
        return None


def _load(path, err):
    im = Image.open(path)
    try:
        if im.mode in ("I", "I;16", "I;16L", "I;16B", "I;16N", "F"):
            print("seamcheck: %s has more than 8 bits per channel, "
                  "which is not supported; convert it to 8 bits per channel "
                  "first, for example by exporting it from an image editor"
                  % esc(path), file=sys.stderr)
            err["error"] = "UnsupportedMode"
            im.close()
            return None
        if im.mode == "RGB":
            im.load()  # already RGB: keep the decoded pixels, no copy
            return im
        conv = im.convert("RGB")
        conv.load()
        im.close()
        return conv
    except BaseException:
        im.close()
        raise


def load_alpha(path):
    """The alpha channel of the image as an "L" image, or None if the file has
    none (RGBA, LA, PA, palette or RGB with transparency all count)."""
    try:
        with Image.open(path) as im:
            has = (im.mode in ("RGBA", "LA", "PA", "RGBa", "La")
                   or "transparency" in im.info)
            if not has:
                return None
            import warnings
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore", message="Palette images with Transparency",
                    category=UserWarning)
                a = im.convert("RGBA").getchannel("A")
            a.load()
            return a
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        print("seamcheck: cannot read %s: %s" % (esc(path), esc(e)), file=sys.stderr)
        return None


BAND_PIXELS = 1 << 20  # pixels per band when comparing, keeps copies small


def diff_histogram(im, box_a, box_b):
    """Histogram of the absolute channel differences between two same-size
    boxes (left, top, right, bottom) of im, computed in bands of rows so no
    whole-image copy is made. Same numbers as one ImageChops.difference."""
    aw, ah = box_a[2] - box_a[0], box_a[3] - box_a[1]
    step = max(1, BAND_PIXELS // max(aw, 1))
    total = None
    for y in range(0, ah, step):
        y2 = min(ah, y + step)
        a = im.crop((box_a[0], box_a[1] + y, box_a[2], box_a[1] + y2))
        b = im.crop((box_b[0], box_b[1] + y, box_b[2], box_b[1] + y2))
        hist = ImageChops.difference(a, b).histogram()
        total = hist if total is None else [p + q for p, q in zip(total, hist)]
    return total


def diffs(hist):
    """Mean and max absolute channel difference from a diff histogram."""
    st = ImageStat.Stat(hist)
    mean = sum(st.mean) / float(len(st.mean))  # 3 channels, or 1 for alpha
    mx = max(hi for _, hi in st.extrema)
    return mean, mx


def _boxes(im, axis):
    """(first, last, interior_left, interior_right) boxes for one axis."""
    w, h = im.size
    if axis == "x":
        return ((0, 0, 1, h), (w - 1, 0, w, h),
                (0, 0, w - 1, h), (1, 0, w, h))
    return ((0, 0, w, 1), (0, h - 1, w, h),
            (0, 0, w, h - 1), (0, 1, w, h))


def axis_report(im, axis):
    """Compare the wrap-around seam with interior neighbours on one axis."""
    first, last, left, right = _boxes(im, axis)
    seam_mean, seam_max = diffs(diff_histogram(im, last, first))
    interior, _ = diffs(diff_histogram(im, left, right))
    return seam_mean, seam_max, interior


def step_mean(im, axis):
    """Mean of the nonzero absolute channel differences between interior
    neighbours (0 if there are none). Used by --lenient."""
    _, _, left, right = _boxes(im, axis)
    hist = diff_histogram(im, left, right)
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


def centre_step(im, axis):
    """Largest mean absolute channel difference between neighbouring lines
    touching the middle line of one axis (one step for an even size, two
    for an odd size, where the middle is a line of its own)."""
    n = im.size[0] if axis == "x" else im.size[1]
    out = 0.0
    for i in sorted({n // 2 - 1, n // 2} if n % 2 else {n // 2 - 1}):
        if axis == "x":
            a, b = (i, 0, i + 1, im.size[1]), (i + 1, 0, i + 2, im.size[1])
        else:
            a, b = (0, i, im.size[0], i + 1), (0, i + 1, im.size[0], i + 2)
        out = max(out, diffs(diff_histogram(im, a, b))[0])
    return out


def centre_note(fixed, ratio, lenient):
    """One line if the --fix output has a step along a middle line above the
    same noise limit the edge check uses (ratio x interior mean, floor
    LOW_FLOOR, or the lenient reference), else None."""
    parts = []
    for axis, name in (("x", "left/right"), ("y", "top/bottom")):
        ref = (step_mean(fixed, axis) if lenient
               else axis_report(fixed, axis)[2])
        limit = max(ratio * ref, LOW_FLOOR)
        step = centre_step(fixed, axis)
        if step > limit:
            parts.append("%s %.2f vs limit %.2f" % (name, step, limit))
    if not parts:
        return None
    return "centre step " + ", ".join(parts) + " after --fix"


STRIP = 24  # thickness in pixels of the step-strength strips
RED, GREEN, BLUE = (255, 0, 0), (0, 200, 0), (0, 90, 255)


def step_profile(im, axis):
    """Mean absolute channel difference between each line and the next one,
    wrapping round, so the last entry is the seam. Length is w (x) or h (y)."""
    w, h = im.size
    n = w if axis == "x" else h
    out = []
    for i in range(n):
        j = (i + 1) % n
        if axis == "x":
            a, b = im.crop((i, 0, i + 1, h)), im.crop((j, 0, j + 1, h))
        else:
            a, b = im.crop((0, i, w, i + 1)), im.crop((0, j, w, j + 1))
        out.append(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3.0)
    return out


def _pixels(im):
    """Pixel tuples; avoids Image.getdata, deprecated in newer Pillow."""
    w, h = im.size
    px = im.load()
    return [px[x, y] for y in range(h) for x in range(w)]


def differing_positions(im, axis):
    """Positions along the seam where the wrap-edge pixel pair differs."""
    w, h = im.size
    if axis == "x":
        a, b = im.crop((w - 1, 0, w, h)), im.crop((0, 0, 1, h))
    else:
        a, b = im.crop((0, h - 1, w, h)), im.crop((0, 0, w, 1))
    return [i for i, (p, q) in enumerate(zip(_pixels(a), _pixels(b))) if p != q]


def annotated(im, seam_axes, exact):
    """The image tiled 2x2 with the seams of the axes in seam_axes marked
    (red lines over the two pixel lines either side of the join), with --exact
    the differing edge pairs marked in blue along those lines, and a strip
    per axis (below for x steps, right for y steps) whose bar length is the
    step to the next line relative to the largest step on that axis."""
    w, h = im.size
    out = Image.new("RGB", (2 * w + STRIP, 2 * h + STRIP), (255, 255, 255))
    for tx in (0, w):
        for ty in (0, h):
            out.paste(im, (tx, ty))
    px = out.load()
    if "x" in seam_axes:
        for y in range(2 * h):
            for x in (w - 1, w):
                px[x, y] = RED
    if "y" in seam_axes:
        for x in range(2 * w):
            for y in (h - 1, h):
                px[x, y] = RED
    if exact:
        for i in differing_positions(im, "x"):
            for y in (i, i + h):
                for x in (w - 1, w):
                    px[x, y] = BLUE
        for i in differing_positions(im, "y"):
            for x in (i, i + w):
                for y in (h - 1, h):
                    px[x, y] = BLUE
    for axis, n in (("x", w), ("y", h)):
        prof = step_profile(im, axis)
        top = max(prof) or 1.0
        for c in range(2 * n):
            k = c % n
            length = round((STRIP - 2) * prof[k] / top)
            colour = RED if k == n - 1 else GREEN
            for d in range(length):
                if axis == "x":
                    px[c, 2 * h + d] = colour
                else:
                    px[2 * w + d, c] = colour
    return out


def same_file(a, b):
    """True if two paths are the same file (follows links; works if missing)."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.abspath(a) == os.path.abspath(b)


HINT_SHARE = 0.5  # share of differing edge pairs that must lie under alpha 0


def hidden_colour_share(im, alpha_im, axis):
    """Among the wrap-around edge pixel pairs whose stored RGB differs, the
    share where both pixels are fully transparent (alpha 0). None if no pair
    differs. Looks at the two edge lines only."""
    first, last, _, _ = _boxes(im, axis)
    c1, c2 = im.crop(first).tobytes(), im.crop(last).tobytes()
    a1, a2 = alpha_im.crop(first).tobytes(), alpha_im.crop(last).tobytes()
    total = hidden = 0
    for i in range(len(a1)):
        if c1[3 * i:3 * i + 3] != c2[3 * i:3 * i + 3]:
            total += 1
            if a1[i] == 0 and a2[i] == 0:
                hidden += 1
    return hidden / total if total else None


HINT = ("Note: this image has transparency, and most of the edge pixels that "
        "differ are fully transparent (alpha 0). Colour stored under fully "
        "transparent pixels is being compared, and it is usually invisible. "
        "Next: clear the RGB where alpha is 0 (recipe in "
        "docs/reading-a-report.md), then run again. This is a guess from the "
        "edge pixels, not a measurement of how it looks.")


def explain_lines(name, good, seam, mx, interior, exact, lenient, alpha=False):
    """Plain-language lines for one axis result (no '->', so tools that pick
    result lines by that marker never see them)."""
    if alpha and not good:
        return ["The transparency (alpha) at the two edges that touch when "
                "the image repeats differs more than it does inside the "
                "image (seam mean %.2f, interior mean %.2f), so a visible "
                "edge or gap will probably show when tiled." % (seam, interior),
                "Next: make the alpha of the first and last column (row) "
                "match. --fix does not repair alpha."]
    if exact:
        if good:
            return ["The first and last %s edges are identical, as --exact requires."
                    % name]
        return ["The edges that touch when the image repeats differ (largest "
                "difference %d of 255); --exact needs them identical." % mx,
                "Next: make the first and last column (row) equal, or drop "
                "--exact if near-matching edges are enough."]
    first = ("Seam mean %.2f is the average difference across the join; "
             "interior mean %.2f is the average step between ordinary "
             "neighbours. The seam passes if it is within the limit."
             % (seam, interior))
    if good:
        return [first, "This join is within the limit (ratio x interior "
                "mean). Rule of thumb only: a one-pixel seam can pass. Next: "
                "look at --preview once; a visible line there means the "
                "check missed it."]
    return [first, "The join is a bigger jump than the texture makes "
            "elsewhere, so a line will probably show when tiled.",
            "Next: look at --preview, then try --fix FILE for a quick repair"
            + ("." if lenient else "; if the texture is fine regular stripes "
               "and --preview shows no line, try --lenient.")]


def set_line(f, rc, axes):
    return "%s: %s (%s)" % (f, "does not tile" if rc else "tiles",
                            ", ".join(axes))


def set_main(argv):
    """--set: run the ordinary check on each file and summarise. Nothing new
    is measured; every map gets exactly the single-image rule."""
    import contextlib
    import io
    p = _Parser(
        prog="seamcheck --set", allow_abbrev=False,
        description="Check several maps (e.g. base colour, roughness, height) "
                    "one by one with the ordinary check and print one summary "
                    "line per map and the first map that breaks the tile.")
    p.add_argument("--set", dest="files", nargs="+", metavar="MAP", required=True,
                   help="the image files to check, in the order to report them")
    p.add_argument("--ratio", type=float, default=2.0)
    p.add_argument("--exact", action="store_true")
    p.add_argument("--lenient", action="store_true")
    p.add_argument("--quiet", action="store_true",
                   help="print only SET TILES or SET DOES NOT TILE")
    a = p.parse_args(argv)
    if not 0 < a.ratio < float("inf"):
        p.error("--ratio must be a number above 0")
    flags = ["--ratio", repr(a.ratio)]
    flags += ["--exact"] if a.exact else []
    flags += ["--lenient"] if a.lenient else []
    results = []
    sizes = {}
    for f in a.files:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = main([f] + flags)
            except SystemExit as e:
                rc = e.code
        if rc == 2:
            if not a.quiet:
                for g, grc, gaxes in results:
                    print(esc(set_line(g, grc, gaxes)))
                sys.stdout.flush()
            sys.stderr.write(err.getvalue())
            return 2
        axes = [l.split(": ")[0] + " " + l.rsplit("-> ", 1)[1]
                for l in out.getvalue().splitlines() if "->" in l]
        results.append((f, rc, axes))
        with Image.open(f) as im:
            sizes[f] = im.size
    first_bad = next((f for f, rc, _ in results if rc), None)
    if not a.quiet:
        for f, rc, axes in results:
            print(esc(set_line(f, rc, axes)))
        if len(set(sizes.values())) > 1:
            print("note: maps differ in size (%s); they will not line up "
                  "when tiled together" % ", ".join(
                      "%s %dx%d" % (esc(f), *sizes[f]) for f in a.files))
        else:
            w, h = sizes[a.files[0]]
            if len(a.files) == 1:
                print("the map is %dx%d" % (w, h))
            else:
                print("all %d maps are %dx%d" % (len(a.files), w, h))
        if first_bad:
            print("first map that breaks the tile: %s" % esc(first_bad))
    print("SET DOES NOT TILE" if first_bad else "SET TILES")
    return 1 if first_bad else 0


def main(argv=None):
    if "--set" in (sys.argv[1:] if argv is None else argv):
        if any(x == "--format" or x.startswith("--format=")
               for x in (sys.argv[1:] if argv is None else argv)):
            print("seamcheck: error: --format cannot be combined with --set",
                  file=sys.stderr)
            return 2
        return set_main(sys.argv[1:] if argv is None else list(argv))
    p = _Parser(description=__doc__, allow_abbrev=False,
                usage="seamcheck.py [options] image | --set MAP [MAP ...]",
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("image")
    p.add_argument("--format", choices=("text", "json"), default="text",
                   help="output format (default text). json prints one JSON "
                        "document (an array with one object per file: path, "
                        "verdict, edges with seam/interior numbers and limit, "
                        "flags, or an 'error' class name) instead of the "
                        "text lines. Combines with --exact, --ratio, "
                        "--lenient, --alpha, --fix, --preview, --annotate; "
                        "refused with exit 2 with --quiet, --explain, --set")
    p.add_argument("--set", dest="set_maps", nargs="+", metavar="MAP",
                   help="check several maps of one texture (base colour, "
                        "roughness, ...) with the ordinary check, one line "
                        "per map; use as: --set A.png B.png (takes --ratio, "
                        "--exact, --lenient, --quiet only)")
    p.add_argument("--ratio", type=float, default=2.0,
                   help="seam may differ at most this many times more than "
                        "interior neighbours (default 2.0)")
    p.add_argument("--exact", action="store_true",
                   help="instead require the first and last column (and row) "
                        "to be identical, as default loomwork cloths are")
    p.add_argument("--lenient", action="store_true",
                   help="compare the seam with the mean of the interior "
                        "differences that are not zero, instead of the mean of "
                        "all of them. Stops regular stripes being flagged but "
                        "can miss small seams. Cannot be combined with --exact")
    p.add_argument("--fix", metavar="FILE",
                   help="also write a tileable version of the image to FILE "
                        "(PNG): the image cross-faded with its half-shifted "
                        "copy, which blurs detail near the edges")
    p.add_argument("--annotate", metavar="OUT.png",
                   help="write the image tiled 2x2 to OUT.png with the seam "
                        "lines marked in red (with --exact also the differing "
                        "edge pairs in blue) and a step-strength strip per "
                        "axis; the result printed is unchanged")
    p.add_argument("--preview", metavar="FILE",
                   help="write the image shifted by half its size, so seams "
                        "show in the middle (PNG)")
    p.add_argument("--quiet", action="store_true",
                   help="print only the verdict line (TILES or DOES NOT TILE) "
                        "on stdout; errors still go to stderr, exit codes "
                        "are unchanged")
    p.add_argument("--explain", action="store_true",
                   help="after each result line, add plain-language lines on "
                        "what the numbers mean and a suggested next step. "
                        "The result lines and exit codes are unchanged. "
                        "Cannot be combined with --quiet")
    p.add_argument("--alpha", action="store_true",
                   help="opt in: for an image with an alpha channel, also "
                        "compare the alpha across the wrap-around edges with "
                        "the same rule (and --exact / --lenient / --ratio) and "
                        "print 'alpha left/right' and 'alpha top/bottom' "
                        "lines; a seam there makes the verdict DOES NOT TILE. "
                        "An image without alpha is checked as before and a "
                        "note goes to stderr. Colour is still compared as RGB "
                        "(transparent pixels keep their stored colour)")
    a = p.parse_args(argv)
    if not 0 < a.ratio < float("inf"):
        p.error("--ratio must be a number above 0")
    if a.explain and a.quiet:
        p.error("--explain cannot be combined with --quiet")
    if a.lenient and a.exact:
        p.error("--lenient cannot be combined with --exact")
    js = a.format == "json"
    if js and a.quiet:
        p.error("--format json cannot be combined with --quiet")
    if js and a.explain:
        p.error("--format json cannot be combined with --explain")
    paths = [("image", a.image)]
    for flag, v in (("--fix", a.fix), ("--preview", a.preview),
                    ("--annotate", a.annotate)):
        if v is not None:
            paths.append((flag, v))
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            if same_file(paths[i][1], paths[j][1]):
                p.error("%s and %s name the same file" % (paths[i][0], paths[j][0]))
    rec = {"path": a.image,
           "flags": {"exact": a.exact, "ratio": a.ratio,
                     "lenient": a.lenient, "alpha": a.alpha}}
    rc = _run(a, rec)
    if js:
        if rc == 2 and "error" not in rec:
            rec["error"] = "OSError"  # an output file could not be written
        try:
            doc = json.dumps([rec], indent=2, sort_keys=True, allow_nan=False)
        except ValueError:  # NaN or Infinity can never reach the output
            rec = {"path": a.image, "flags": rec["flags"], "error": "ValueError"}
            rc = 2
            doc = json.dumps([rec], indent=2, sort_keys=True, allow_nan=False)
        print(doc)
    return rc


def _run(a, rec):
    js = a.format == "json"
    text = not a.quiet and not js
    im = load(a.image, rec)
    if im is None:
        return 2
    w, h = im.size
    if w < 3 or h < 3:
        rec["error"] = "ImageTooSmall"
        print("seamcheck: %s is %dx%d; it must be at least 3x3 to compare "
              "edges with neighbours" % (esc(a.image), w, h), file=sys.stderr)
        return 2
    deep = png_16bit(a.image)
    if deep and not a.quiet:
        print("seamcheck: note: %s has 16 bits per channel; it was converted "
              "to 8 bits before comparing, so differences below 8-bit "
              "resolution are not seen" % esc(a.image), file=sys.stderr)
    if a.preview is not None:
        try:
            half_offset(im).save(a.preview, format="PNG")
        except OSError as e:
            rec["error"] = type(e).__name__
            print("seamcheck: cannot write %s: %s" % (esc(a.preview), esc(e)), file=sys.stderr)
            return 2
    if a.fix is not None:
        try:
            fixed = make_tileable(im)
            fixed.save(a.fix, format="PNG")
        except OSError as e:
            rec["error"] = type(e).__name__
            print("seamcheck: cannot write %s: %s" % (esc(a.fix), esc(e)), file=sys.stderr)
            return 2
        note = centre_note(fixed, a.ratio, a.lenient)
        if note and not a.quiet:
            print("seamcheck: note: %s: %s" % (esc(a.fix), note), file=sys.stderr)
    alpha_im = None
    if a.alpha or a.explain:
        alpha_im = load_alpha(a.image)
        if alpha_im is None and a.alpha:
            print("seamcheck: --alpha: %s has no alpha channel, so alpha was "
                  "not checked" % esc(a.image), file=sys.stderr)
    ok = True
    bad_axes = set()
    edges = []
    buf = []  # stdout lines, printed only if no edge overflows
    jobs = [(im, axis, name, False) for axis, name in
            (("x", "left/right"), ("y", "top/bottom"))]
    if alpha_im is not None and a.alpha:
        jobs += [(alpha_im, axis, "alpha " + name, True) for axis, name in
                 (("x", "left/right"), ("y", "top/bottom"))]
    for img, axis, name, is_alpha in jobs:
        seam, mx, interior = axis_report(img, axis)
        if a.exact:
            edges.append({"limit": None, "reference": None})
            good = mx == 0
            note = "edges identical" if good else "edges differ"
            if deep:
                note += " after 8-bit conversion"
        else:
            ref = step_mean(img, axis) if a.lenient else interior
            limit = max(a.ratio * ref, LOW_FLOOR)
            if limit == float("inf"):
                rec["error"] = "RatioOverflow"
                print("seamcheck: error: --ratio too large for this image",
                      file=sys.stderr)
                return 2
            good = seam <= limit
            edges.append({"limit": limit, "reference": ref})
            note = "limit %.2f" % limit
            if a.lenient:
                note += " (lenient, nonzero interior mean %.2f)" % ref
        edges[-1].update(name=name, seam_mean=seam, seam_max=mx,
                         interior_mean=interior, ok=good)
        if text:
            buf.append("%s: seam mean %.2f max %d, interior mean %.2f, %s -> %s"
                       % (name, seam, mx, interior, note, "ok" if good else "SEAM"))
        if a.explain:
            for line in explain_lines(name, good, seam, mx, interior,
                                      a.exact, a.lenient, is_alpha):
                buf.append("  " + line)
            if (not good and not is_alpha and alpha_im is not None
                    and alpha_im.size == img.size):
                share = hidden_colour_share(img, alpha_im, axis)
                if share is not None and share >= HINT_SHARE:
                    buf.append("  " + HINT)
        ok = ok and good
        if not good:
            bad_axes.add(axis)
    for line in buf:
        print(line)
    if a.annotate is not None:
        try:
            annotated(im, bad_axes, a.exact).save(a.annotate, format="PNG")
        except (OSError, MemoryError) as e:
            rec["error"] = type(e).__name__
            print("seamcheck: cannot write %s: %s" % (esc(a.annotate), esc(e or 'out of memory')), file=sys.stderr)
            return 2
    rec["edges"] = edges
    rec["verdict"] = "TILES" if ok else "DOES NOT TILE"
    if not js:
        print(rec["verdict"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
