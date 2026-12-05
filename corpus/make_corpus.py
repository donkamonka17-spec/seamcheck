#!/usr/bin/env python3
"""Generate the ground-truth corpus: 24 small synthetic textures plus labels.

Usage: make_corpus.py OUTDIR   (writes PNGs and manifest.json into OUTDIR)

Textures were chosen BEFORE any seamcheck run (see docs/ground-truth.md) and
are fully deterministic: same Python and Pillow arithmetic, same files.
Truth by construction:
  tileable: periodic with period exactly equal to the image size.
  seamed:   a periodic texture whose size does NOT match its period
            (offset, one-pixel), or a brightness step added across the wrap.
"""
import json
import math
import os
import random
import sys

from PIL import Image


def periodic_field(kind, P, Q, seed):
    """Return f(x, y) -> (r, g, b) floats 0..255, periodic with period P in x
    and Q in y (any integer x, y, so cropping to other sizes is possible)."""
    rng = random.Random(seed)
    if kind == "sines":
        terms = [(rng.randint(1, 4), rng.randint(1, 4), rng.uniform(0, 6.28),
                  rng.uniform(15, 40), rng.randrange(3)) for _ in range(5)]

        def f(x, y):
            c = [128.0, 128.0, 128.0]
            for fx, fy, ph, amp, ch in terms:
                v = amp * math.sin(2 * math.pi * (fx * x / P + fy * y / Q) + ph)
                c[ch] += v
                c[(ch + 1) % 3] += v * 0.5
            return tuple(c)
        return f
    if kind == "valuenoise":
        g = max(2, P // 8)  # lattice cells per period in x
        gy = max(2, Q // 8)
        lat = [[tuple(rng.randint(40, 215) for _ in range(3)) for _ in range(g)]
               for _ in range(gy)]

        def f(x, y):
            u, v = (x % P) * g / P, (y % Q) * gy / Q
            i, j = int(u), int(v)
            fu, fv = u - i, v - j
            fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
            out = []
            for ch in range(3):
                a = lat[j][i][ch]; b = lat[j][(i + 1) % g][ch]
                c = lat[(j + 1) % gy][i][ch]; d = lat[(j + 1) % gy][(i + 1) % g][ch]
                out.append((a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv)
            return tuple(out)
        return f
    if kind == "blobs":
        blobs = [(rng.uniform(0, P), rng.uniform(0, Q), rng.uniform(P / 10, P / 5),
                  tuple(rng.randint(-90, 90) for _ in range(3))) for _ in range(9)]

        def f(x, y):
            c = [120.0, 130.0, 110.0]
            for bx, by, s, col in blobs:
                dx = (x - bx + P / 2) % P - P / 2
                dy = (y - by + Q / 2) % Q - Q / 2
                w = math.exp(-(dx * dx + dy * dy) / (2 * s * s))
                for k in range(3):
                    c[k] += col[k] * w
            return tuple(c)
        return f
    if kind == "noise":  # independent random pixels: tileable, no structure
        cache = {}

        def f(x, y):
            k = (x % P, y % Q)
            if k not in cache:
                cache[k] = tuple(rng.randint(0, 255) for _ in range(3))
            return cache[k]
        return f
    if kind == "stripes":
        n = rng.randint(3, 6)

        def f(x, y):
            v = 200 if math.sin(2 * math.pi * (n * x / P + y / Q)) > 0 else 50
            return (v, 255 - v, 120)
        return f
    raise ValueError(kind)


def render(f, w, h, step=None):
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            v = f(x, y)
            if step and x >= w // 2:
                v = tuple(c + step for c in v)
            px[x, y] = tuple(max(0, min(255, int(round(c)))) for c in v)
    return im


# (name, truth, kind, period_x, period_y, size_w, size_h, seed, defect, delta)
SPEC = []
for i, (kind, n) in enumerate([("sines", 64), ("sines", 100), ("sines", 48),
                               ("valuenoise", 64), ("valuenoise", 96),
                               ("valuenoise", 40), ("blobs", 64), ("blobs", 80),
                               ("blobs", 56), ("noise", 32), ("stripes", 64),
                               ("stripes", 90)]):
    ny = n if i % 3 else n - 8  # a few non-square
    SPEC.append(("tile_%02d_%s_%dx%d" % (i + 1, kind, n, ny), True, kind, n, ny,
                 n, ny, 1000 + i, None, 0))
OFFSET = [("sines", 64, 5), ("valuenoise", 64, 7), ("blobs", 72, 9), ("stripes", 64, 3)]
BRIGHT = [("sines", 64, 30), ("valuenoise", 80, 40), ("blobs", 64, 20), ("noise", 48, 25)]
ONEPX = [("sines", 64), ("valuenoise", 64), ("blobs", 64), ("stripes", 64)]
for i, (kind, n, d) in enumerate(OFFSET):   # width = period + d
    SPEC.append(("seam_offset_%02d_%s" % (i + 1, kind), False, kind, n, n,
                 n + d, n, 2000 + i, "offset", d))
for i, (kind, n, d) in enumerate(BRIGHT):   # right half brighter by d
    SPEC.append(("seam_bright_%02d_%s" % (i + 1, kind), False, kind, n, n,
                 n, n, 3000 + i, "brightness_step", d))
for i, (kind, n) in enumerate(ONEPX):       # width = period - 1
    SPEC.append(("seam_onepx_%02d_%s" % (i + 1, kind), False, kind, n, n,
                 n - 1, n, 4000 + i, "one_pixel_shift", 1))


def main(out):
    os.makedirs(out, exist_ok=True)
    manifest = []
    for name, tile, kind, px_, py_, w, h, seed, defect, d in SPEC:
        f = periodic_field(kind, px_, py_, seed)
        im = render(f, w, h, step=d if defect == "brightness_step" else None)
        im.save(os.path.join(out, name + ".png"))
        manifest.append({"file": name + ".png", "tileable": tile, "kind": kind,
                         "size": [w, h], "seed": seed, "defect": defect,
                         "amount": d})
    with open(os.path.join(out, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    print("wrote %d textures" % len(manifest))


if __name__ == "__main__":
    main(sys.argv[1])
