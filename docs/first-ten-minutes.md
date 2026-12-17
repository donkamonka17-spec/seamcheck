# seamcheck: the first ten minutes

Run everything from the root of the repository. It needs Python 3 and Pillow. Every command below was run, and the output is pasted unedited.

seamcheck answers one question: if you repeat this image on a grid, is the join visible? It compares how much the wrap-around neighbours (the left column next to the right column, the top row next to the bottom row) differ with how much ordinary neighbours inside the image differ. If the join differs by more than 2.0 times the interior (the default ratio), it reports a seam.

## 1. Make two test images

The script [docs/first_ten_minutes.py](first_ten_minutes.py) writes two 64x64 PNGs. `smooth.png` is a sine pattern that completes whole periods, so its edges meet. `ramp.png` is a gradient, so its right edge is very different from its left.

    python3 docs/first_ten_minutes.py demo

## 2. Default check

    $ python3 seamcheck.py demo/smooth.png
    left/right: seam mean 3.33 max 10, interior mean 2.06, limit 4.13 -> ok
    top/bottom: seam mean 3.33 max 10, interior mean 2.06, limit 4.13 -> ok
    TILES
    [exit 0]

    $ python3 seamcheck.py demo/ramp.png
    left/right: seam mean 84.00 max 252, interior mean 1.33, limit 2.67 -> SEAM
    top/bottom: seam mean 42.00 max 126, interior mean 0.67, limit 2.00 -> SEAM
    DOES NOT TILE
    [exit 1]

The limit is the interior mean times the ratio. The exit code is 0 when the image tiles and 1 when it does not. (Exit code 2 means the tool could not run, for example on a bad file.) The `[exit N]` lines above were added by the shell loop that ran the commands.

## 3. JSON output

    $ python3 seamcheck.py --format json demo/ramp.png
    [
      {
        "edges": [
          {
            "interior_mean": 1.3333333333333333,
            "limit": 2.6666666666666665,
            "name": "left/right",
            "ok": false,
            "reference": 1.3333333333333333,
            "seam_max": 252,
            "seam_mean": 84.0
          },
          {
            "interior_mean": 0.6666666666666666,
            "limit": 2.0,
            "name": "top/bottom",
            "ok": false,
            "reference": 0.6666666666666666,
            "seam_max": 126,
            "seam_mean": 42.0
          }
        ],
        "flags": {
          "alpha": false,
          "exact": false,
          "lenient": false,
          "ratio": 2.0
        },
        "path": "demo/ramp.png",
        "verdict": "DOES NOT TILE"
      }
    ]
    [exit 1]

The output is one array with one object per file. Read `verdict` for the overall result and `ok` for each edge.

## 4. Fix it

    $ python3 seamcheck.py --fix demo/ramp-fixed.png demo/ramp.png
    seamcheck: note: demo/ramp-fixed.png: centre step left/right 42.73 vs limit 3.33, top/bottom 21.33 vs limit 2.64 after --fix
    left/right: seam mean 84.00 max 252, interior mean 1.33, limit 2.67 -> SEAM
    top/bottom: seam mean 42.00 max 126, interior mean 0.67, limit 2.00 -> SEAM
    DOES NOT TILE
    [exit 1]

Two things to notice. The report still describes the original image, so the verdict is still DOES NOT TILE. The `--fix` file is written alongside. The note says that the fixed image has a large step in its centre (about 42 against a limit of about 3), which is expected for a gradient: the cross-fade moves the discontinuity from the edge to the middle rather than removing it. Check the fixed file yourself:

    $ python3 seamcheck.py demo/ramp-fixed.png
    left/right: seam mean 1.33 max 4, interior mean 1.66, limit 3.33 -> ok
    top/bottom: seam mean 0.67 max 2, interior mean 1.32, limit 2.64 -> ok
    TILES
    [exit 0]

The edges now match, so the file tiles, but the note is a fair warning: `--fix` cross-fades the image with a half-shifted copy, which blurs detail near the edges and can leave a visible line through the middle of an image like this one. Open the result before you use it.

## Where next

`python3 seamcheck.py --help` lists the remaining options, including `--exact`, `--lenient`, `--annotate` and `--set`.
