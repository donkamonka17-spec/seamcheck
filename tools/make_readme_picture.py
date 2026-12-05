#!/usr/bin/env python3
"""Rebuild docs/before-after.png: fixtures/bad.png placed 2x2, unannotated
(left, 'before'), beside the output of `seamcheck.py --annotate` on it
(right, 'after'). Run from the repo root."""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

root = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "..")
src = os.path.join(root, "fixtures", "bad.png")
with tempfile.TemporaryDirectory() as d:
    ann = os.path.join(d, "annotated.png")
    subprocess.run([sys.executable, os.path.join(root, "seamcheck.py"), src, "--annotate", ann],
                   stdout=subprocess.DEVNULL)  # exit 1 (seam) is expected
    a = Image.open(src).convert("RGB")
    b = Image.open(ann).convert("RGB")
    left = Image.new("RGB", (a.width * 2, a.height * 2))
    for x in (0, a.width):
        for y in (0, a.height):
            left.paste(a, (x, y))
    top = 18
    pic = Image.new("RGB", (left.width + 8 + b.width, top + max(left.height, b.height)), (255, 255, 255))
    pic.paste(left, (0, top))
    pic.paste(b, (left.width + 8, top))
    draw = ImageDraw.Draw(pic)
    draw.text((2, 3), "before: the tile placed 2x2", fill=(0, 0, 0))
    draw.text((left.width + 10, 3), "after: --annotate (red = seam)", fill=(0, 0, 0))
    pic.save(os.path.join(root, "docs", "before-after.png"), optimize=False)
