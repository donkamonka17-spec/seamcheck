"""Generate two small synthetic PNGs for the seamcheck walkthrough.

Usage: python3 docs/first_ten_minutes.py OUTDIR
smooth.png: a sine pattern whose period divides the width, so it wraps.
ramp.png: a left-to-right gradient, so the left and right edges differ.
"""
import math
import os
import sys

from PIL import Image

out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)
N = 64

smooth = Image.new("RGB", (N, N))
ramp = Image.new("RGB", (N, N))
for y in range(N):
    for x in range(N):
        r = int(127 + 100 * math.sin(2 * math.pi * x / N))
        g = int(127 + 100 * math.sin(2 * math.pi * y / N))
        smooth.putpixel((x, y), (r, g, 128))
        ramp.putpixel((x, y), (x * 4, y * 2, 128))
smooth.save(os.path.join(out, "smooth.png"))
ramp.save(os.path.join(out, "ramp.png"))
