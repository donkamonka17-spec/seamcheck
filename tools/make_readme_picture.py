#!/usr/bin/env python3
"""Rebuild docs/before-after.png: fixtures/bad.png (left) beside the
output of `seamcheck.py --annotate` on it (right). Run from the repo root."""
import os
import subprocess
import sys
import tempfile

from PIL import Image

root = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "..")
src = os.path.join(root, "fixtures", "bad.png")
with tempfile.TemporaryDirectory() as d:
    ann = os.path.join(d, "annotated.png")
    subprocess.run([sys.executable, os.path.join(root, "seamcheck.py"), src, "--annotate", ann],
                   stdout=subprocess.DEVNULL)  # exit 1 (seam) is expected
    a = Image.open(src).convert("RGB")
    b = Image.open(ann).convert("RGB")
    pic = Image.new("RGB", (a.width + 8 + b.width, max(a.height, b.height)), (255, 255, 255))
    pic.paste(a, (0, 0))
    pic.paste(b, (a.width + 8, 0))
    pic.save(os.path.join(root, "docs", "before-after.png"))
