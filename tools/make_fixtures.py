#!/usr/bin/env python3
"""Rebuild fixtures/good.png and fixtures/bad.png (128x128)."""
import math
import os
import sys

from PIL import Image

n = 128
good = Image.new("RGB", (n, n))
bad = Image.new("RGB", (n, n))
for y in range(n):
    for x in range(n):
        v = int(127 + 100 * math.sin(2 * math.pi * x / n) * math.cos(2 * math.pi * y / n))
        good.putpixel((x, y), (v, 255 - v, 128))
        bad.putpixel((x, y), (x * 2, y * 2, 128))
out = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "..", "fixtures")
good.save(os.path.join(out, "good.png"))
bad.save(os.path.join(out, "bad.png"))
