# Check whether a texture tiles seamlessly (Python, Pillow)

`seamcheck` repeats an image on a grid and compares the wrap-around edges (left with right, top with bottom) against ordinary neighbouring pixels inside the image.

## Install

You need Python 3 and Pillow. Then copy `seamcheck.py` from this repository (enough for one file). For a whole folder, use a full copy of the repository, since `tools/check_folder.py` imports `seamcheck.py` from the folder above it.

    python3 -m pip install Pillow

## Check one file

    python3 seamcheck.py tile.png

Seamless example (`fixtures/good.png`):

    left/right: seam mean 2.04 max 5, interior mean 1.32, limit 2.64 -> ok
    top/bottom: seam mean 0.07 max 1, interior mean 1.34, limit 2.67 -> ok
    TILES

Seamed example (`fixtures/bad.png`):

    left/right: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM
    top/bottom: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM
    DOES NOT TILE

## Exit codes

- `0` tiles
- `1` does not tile
- `2` could not run (unreadable file, image under 3x3, bad option)

## A whole folder

    python3 tools/check_folder.py textures

It searches the folder recursively and prints one line per PNG (plus, for each seam, a `::error` line meant for GitHub), then a summary such as `2 checked, 1 with a seam, 0 could not be checked`. It exits `0` (all tile), `1` (a seam) or `2` (nothing has a seam but something could not be checked, or no PNG is found).

## Before each commit

A pre-commit hook is available: see "Use with pre-commit" in the [README](../README.md).

## What the numbers mean

See [reading-a-report.md](reading-a-report.md). Use `--preview FILE` to look at the image shifted by half its size; a seam shows as a line through the middle.

## Limit

This is a quick filter, not proof. On 12 synthetic seams the default setting caught 7 and missed 5 (see [ground-truth.md](ground-truth.md)).
