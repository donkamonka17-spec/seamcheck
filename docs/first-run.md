# First five minutes: one seamed tile, one clean tile

This page makes two small tiles, checks both, and explains each line of output. The commands and output below were pasted from real runs (Python 3.14.4, Pillow 12.1.1) from the cloned folder. Setup is in the README. Nothing here was tried on other Python versions.

## Step 1: make the two tiles

Save this as `make_tiles.py` in the folder that contains `seamcheck.py` (the top folder of the cloned repository) and, from that folder, run `python3 make_tiles.py`. It writes `seamed.png` and `clean.png`, both 64x64.

    import math
    from PIL import Image

    N = 64
    seamed = Image.new("RGB", (N, N))
    clean = Image.new("RGB", (N, N))
    for y in range(N):
        for x in range(N):
            # seamed: a ramp that runs 0..252 across the width and height
            seamed.putpixel((x, y), (x * 4, y * 4, 128))
            # clean: sine waves with exactly one period across the tile
            r = int(127.5 + 100 * math.sin(2 * math.pi * x / N))
            g = int(127.5 + 100 * math.sin(2 * math.pi * y / N))
            clean.putpixel((x, y), (r, g, 128))
    seamed.save("seamed.png")
    clean.save("clean.png")

The ramp climbs from dark to bright and then jumps back at the wrap-around edge, so it has a hard seam. The sine waves finish a whole period, so the right edge flows into the left edge.

## Step 2: check the seamed tile

    $ python3 seamcheck.py seamed.png
    left/right: seam mean 84.00 max 252, interior mean 1.33, limit 2.67 -> SEAM
    top/bottom: seam mean 84.00 max 252, interior mean 1.33, limit 2.67 -> SEAM
    DOES NOT TILE
    $ echo $?
    1

## Step 3: check the clean tile

    $ python3 seamcheck.py clean.png
    left/right: seam mean 3.33 max 10, interior mean 2.06, limit 4.13 -> ok
    top/bottom: seam mean 3.33 max 10, interior mean 2.06, limit 4.13 -> ok
    TILES
    $ echo $?
    0

## How to read it

- One line per direction. `left/right` compares the last column with the first; `top/bottom` compares the last row with the first.
- `seam mean` is the average difference (0 to 255) across that join, averaged over the colour channels as well as the pixels (the seamed tile's red channel differs by 252 at the join, which gives 84.00 once averaged with the two channels that do not change). `max` is the largest single difference on it.
- `interior mean` is the average difference between ordinary neighbouring columns (or rows) inside the image, averaged over the colour channels in the same way. It says how much the texture changes anyway.
- `limit` is the most the seam mean may be: 2 times the interior mean, but never below 2.00. The line ends `-> ok` when the seam mean is at or below the limit, and `-> SEAM` when it is above.
- The last line is the verdict. Exit code 0 means tiles, 1 means does not tile, 2 means seamcheck could not run.

In the seamed tile the join differs by 84.00 on average, against a limit of 2.67, so both directions fail. In the clean tile the join differs by 3.33 against a limit of 4.13, so both pass. Note that the clean tile's seam mean (3.33) is larger than its interior mean (2.06): passing means "not much worse than the texture itself", not "identical".

If you see `SEAM`, run the same command again with `--annotate annotated.png`. It also writes the image tiled 2x2 with the seam lines drawn in red, plus a strip along the edge showing how big each step is; the printed result does not change.

## One more check: `--exact`

`--exact` asks for the first and last column (and row) to be identical, instead of comparing against the interior. The sine tile is smooth but its edges are not identical, so it fails that stricter test:

    $ python3 seamcheck.py clean.png --exact
    left/right: seam mean 3.33 max 10, interior mean 2.06, edges differ -> SEAM
    top/bottom: seam mean 3.33 max 10, interior mean 2.06, edges differ -> SEAM
    DOES NOT TILE
    $ echo $?
    1

Use the default check unless your tiles come from a tool that repeats the edge pixels (see the README for `--exact`).

## Next

To see where a seam is, add `--annotate annotated.png`. To try a quick repair, see [fix-a-bad-seam.md](fix-a-bad-seam.md). To read a report on a harder texture, see [reading-a-report.md](reading-a-report.md).
