# seamcheck

Checks whether an image tiles without a visible seam: it compares the wrap-around edges with ordinary neighbouring pixels. One file, `seamcheck.py`; needs Python 3 and Pillow. The clone below also brings the `fixtures/` folder used in the examples; run the commands from inside the cloned folder. You need `git` and a terminal. The last command below is expected to report a seam and exit with code 1 (that is the demonstration, not an error).

    git clone https://github.com/donkamonka17-spec/seamcheck.git
    cd seamcheck
    python3 -m pip install Pillow
    python3 seamcheck.py fixtures/bad.png --annotate annotated.png

If `pip` refuses with an "externally-managed-environment" error (common on system-managed Pythons), install Pillow inside a virtual environment instead: `python3 -m venv .venv`, then `.venv/bin/python -m pip install Pillow`, then run every command in this file with `.venv/bin/python` in place of `python3` (on Windows: `.venv\Scripts\python`). If `python3 -m pip` says `No module named pip`, try `python3 -m ensurepip --user`; if that says `No module named ensurepip` too, this Python was shipped without pip (seen on one Linux machine, where `python3 -m venv .venv` also failed, and `python3 -m venv --without-pip` made an environment with no pip in it). Install pip or Pillow with your system's package manager, or use another Python. The `ensurepip` route was not tested, because the one Python tried does not include it. Tested: CI runs Python 3.12 and local runs use Python 3.14; `pyproject.toml` says `>=3.8`, but no version below 3.12 has been tested here.

`--annotate`, `--fix` and `--preview` write their output file to the path you give, relative to the folder you run the command in (`annotated.png` above), so it appears next to where you are, not in `fixtures/`. For a tile of your own, any PNG will do; `fixtures/good.png` (tiles) and `fixtures/bad.png` (does not) are in the clone. "Folder tool" below means `tools/check_folder.py`, which checks every PNG in a folder (see In CI).

![left, labelled before: fixtures/bad.png placed 2x2, where the colours jump abruptly along the middle cross; right, labelled after: the output of seamcheck.py --annotate on it, with a red line over each join](docs/before-after.png)

The picture above is `fixtures/bad.png` placed 2x2 (left) and that `annotated.png` (right); rebuild it with `python3 tools/make_readme_picture.py`. The command above prints two result lines ending in `SEAM` (one per direction), then `DOES NOT TILE`, and exits 1, because `fixtures/bad.png` is a deliberately bad tile (the same output is shown under Use). Exit code 0 tiles, 1 does not tile, 2 seamcheck itself cannot run on the input. If Python says `can't open file ... seamcheck.py` (also exit 2), you are in the wrong folder: `cd` into the clone.

The default check is a quick filter: it missed 5 of 12 synthetic seams in a small test set made for this project (the set is described in [docs/ground-truth.md](docs/ground-truth.md); generator and runner are `corpus/make_corpus.py` and `corpus/run_corpus.py`), see [What it does not tell you](#what-it-does-not-tell-you). The other miss counts further down (10 of 24 and 14 of 24) come from a separate test of 24 woven-cloth tiles damaged on purpose, not from this corpus, so the numbers differ.

## Use

    python3 seamcheck.py tile.png

How it works: repeat the image on a grid. Its left and right edges become neighbours, and so do its top and bottom edges. `seamcheck` compares how much those wrap-around neighbours differ with how much ordinary neighbouring pixels inside the image differ. It prints one line per direction and a verdict, for example:

    left/right: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM
    top/bottom: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM
    DOES NOT TILE

Numbers are mean and maximum absolute channel differences (0 to 255) between the last and first column (or row), and the mean difference between ordinary neighbouring columns (rows).

Exit code: `0` tiles, `1` does not tile, `2` cannot run (unreadable or oversized file, a 16-bit grayscale PNG, image smaller than 3x3, unwritable preview, bad option such as `--ratio 0`). A 16-bit grayscale PNG is refused (exit 2), while a 16-bit RGB PNG is read and converted to 8 bits before it is judged (checked on one small hand-made file of each kind: exit 2 and exit 1). A 16-bit RGBA or gray+alpha PNG is treated like 16-bit RGB. For any 16-bit PNG that is converted, a note goes to standard error (not with `--quiet`), and with `--exact` the result line says `edges identical after 8-bit conversion` (or `edges differ after 8-bit conversion`), because edges that differ only below 8-bit resolution are not seen. A palette PNG with a transparency table is read without Pillow's warning.

Options:

- `--ratio R` the seam may differ at most R times more than interior neighbours (default 2.0). The seam passes if its mean difference is at or below max(R x interior mean, 2.0), so on very smooth images a seam of up to 2 (of 255) passes whatever R is.
- `--ratio` note: a ratio so large that limit times reference overflows to infinity is refused with exit 2 and the message `--ratio too large for this image` in every mode (text, `--quiet`, `--set`, json); before, it printed `limit inf` and exited 0. This is the only text-mode behaviour change of `--format json`.
- `--exact` instead require the first and last column, and the first and last row, to be identical. This is the convention of images made by [loomwork](https://github.com/donkamonka17-spec/loomwork); other tiles can pass the default test and fail this one. On a 65 x 65 stripe tile whose right half is shifted by 1 pixel, the default check says `TILES` (exit 0) and `--exact` says `DOES NOT TILE` (exit 1); use `--exact` when a 1-pixel offset matters. This was one synthetic tile, not a general rate.
- `--lenient` compare the seam with the mean of the interior differences that are not zero, instead of the mean of all of them. Use it when a regular stripe or fine repeating pattern is flagged although it tiles. It only ever removes failures; it never adds one, but it can miss real seams (a one-pixel shift). With `--alpha`, `--lenient` can also pass an alpha seam when the interior has an equally large step, because its limit uses the mean of the non-zero interior steps, not the largest step: study numbers in [docs/reading-a-report.md](docs/reading-a-report.md#study-numbers-for-lenient-and-fix). With `--lenient` each result line shows the interior figure it used, for example `limit 2.67 (lenient, nonzero interior mean 1.34) -> SEAM`, where without the flag it ends `limit 2.00 -> SEAM`; the verdict after `->` is read the same way. Not allowed together with `--exact` (exit 2); works with `--ratio`, `--fix`, `--preview` and, via `args`, in the folder tool and the GitHub Action. Without the flag nothing changes.
- `--fix FILE` also write an approximately tileable version of the image to FILE (PNG, RGB, same size; transparency is dropped): the image is cross-faded with its own half-shifted copy, so its seam is usually about as smooth as the steps inside the image, though not always (on blurred synthetic noise it was often rougher, and on real textures the join can show as a soft band or faint step in `--preview`). That is usually enough to pass the default check, but not always, so run `python3 seamcheck.py` on the output; a wide band near the edges shows as ghosting and lost detail. After writing FILE, `--fix` prints one `seamcheck: note:` line on standard error (not with `--quiet`; exit code unchanged) when the output has a step along the middle line above the same limit the edge check uses, for example `centre step left/right 42.67 vs limit 2.00, top/bottom 42.67 vs limit 2.00 after --fix` on `fixtures/bad.png` (that tile has its own jump at the middle); `fixtures/good.png` prints none. A quick repair, not a good one; failure counts in [docs/reading-a-report.md](docs/reading-a-report.md#study-numbers-for-lenient-and-fix). The verdict printed and the exit code describe the input image. FILE must not be the input file or the `--preview` file (exit 2).
- `--quiet` print only the verdict line (`TILES` or `DOES NOT TILE`) on standard output and nothing else. Exit codes are unchanged, and errors still go to standard error with exit 2. Works with `--ratio`, `--exact`, `--lenient`, `--fix`, `--preview` and `--annotate`, which write their files as usual and print nothing.
- `--explain` after each result line, add one to three indented plain-language lines (one for an `--exact` pass): what the seam mean and the interior mean are, and a suggested next step (`--preview`, `--fix`, `--lenient`). The result lines, the verdict and the exit codes are unchanged; the extra lines never contain `->`. Cannot be combined with `--quiet` (exit 2). The advice is a rule of thumb, not a measurement. In the folder tool and the GitHub Action `--explain` via `--args` does nothing visible, because they keep only the lines containing `->`.
- `--fix`, `--annotate` and `--preview` write their output file silently (nothing extra is printed), and the exit code describes the input image, not the option: `--fix out.png` on `fixtures/bad.png` writes the file and still exits 1. If the output file already exists, these three replace it without asking (checked: exit code unchanged); the folder tool's `--annotate-dir` never overwrites.
- `--preview FILE` write the image shifted by half its size, wrapping round, as a PNG. A seam shows up as a visible line through the middle.
- `--alpha` opt in: for an image that has an alpha channel (RGBA, LA, palette with transparency), also compare the alpha across the wrap-around edges with the same rule (so `--ratio`, `--exact` and `--lenient` apply) and print two more result lines, `alpha left/right` and `alpha top/bottom`, in the same format with `->`. A seam in either makes the verdict DOES NOT TILE (exit 1). Without the flag the output and exit codes are byte-identical to before, for every input, and an image with alpha is still read as RGB. On an image with no alpha channel the flag changes nothing on standard output; a note goes to standard error. Limits: colour is still compared as RGB, so a transparent pixel is compared by its stored colour, which may be meaningless; `--fix` does not repair alpha (its output is RGB); `--explain` works on the alpha lines, `--quiet` hides them but the verdict and exit code still include them; in the folder tool and the Action pass it via `--args`, and the hook accepts `--alpha`. Checked only on small synthetic images, not on a collection of real textures.
- `--explain` on an image with alpha adds one more hint (only with `--explain`; default output and exit codes are unchanged): when an RGB edge line fails and at least half of the edge pixel pairs whose stored colour differs are fully transparent (alpha 0) on both sides, it says that colour stored under transparent pixels is being compared and suggests clearing it. There is no flag for this; see the Pillow recipe in [docs/reading-a-report.md](docs/reading-a-report.md#sprite-flagged-because-of-hidden-colour). The hint is a guess from the two edge lines only: it can be wrong, it does not fire when the transparent pixels are partly opaque (alpha 1 to 254), and it needs the edge pixels to be exactly alpha 0. It also fires under `--exact`. If the image still fails after clearing, the visible part of the edge is also seamed. Tested on a few synthetic sprites only.
- `--format json` (default `text`, which is the output above, unchanged) print one JSON document instead of the text lines: see "JSON output" below. Works with `--ratio`, `--exact`, `--lenient`, `--alpha`, `--fix`, `--preview` and `--annotate`; refused with exit 2 and a message with `--quiet`, `--explain` and `--set`. Exit codes are the same as in text mode.
- `--annotate OUT.png` write the image tiled 2x2 as a PNG, with a red line over the two pixel lines either side of each join whose axis the check reports as a seam, and below and to the right a strip per axis whose bar lengths show the step between each line and the next (relative to the largest step on that axis; the seam's own bar is red). With `--exact` the positions where the two wrap-around edge pixels differ are marked in blue. It shows where, not whether: the verdict printed and the exit code are unchanged, and without the flag nothing changes. OUT.png must not be the input file, `--fix` or `--preview` file (exit 2). The output is 2 x width + 24 by 2 x height + 24 pixels (the 2x2 tiling plus a 24 pixel strip below and to the right): a 50x30 image gave 124x84, a 200x7 image gave 424x38, and the 128x128 fixture gives 280x280. The folder tool and the GitHub Action take it differently, see below.

- Note for `@v0.3.0` users: `--explain`, `--alpha`, the hint above and `--set` (below) are on main only, not in the v0.3.0 release; the pinned `@v0.3.0` action and hook do not have them yet. `--format json` is on this branch only, not in v0.3.0, so the pinned action does not support it.
- `--set MAP [MAP ...]` check several maps of one texture (base colour, roughness, height, ...) in one call: `python3 seamcheck.py --set A.png B.png C.png`. Each file gets exactly the ordinary single-image check; the output is one line per map (`NAME: tiles|does not tile (left/right ok, top/bottom SEAM)`), a note on whether all maps have the same size (a different size is only reported, it does not change the verdict), the line `first map that breaks the tile: NAME` if any, then `SET TILES` or `SET DOES NOT TILE` (exit 0 / 1; 2 if a file cannot be read). Takes `--ratio`, `--exact`, `--lenient` and `--quiet` only; other options are refused (exit 2). Without `--set`, output and exit codes are unchanged; only the usage/help text differs, because it now lists `--set`. Limits: it is a loop, not a new measurement; every map is compared as colour (RGB), so a normal map is not treated as vectors, which may flag or pass it wrongly; there is no check that the maps belong together. Checked only on small synthetic images, not on real texture sets. File names and error text printed by `seamcheck.py`, `seamcheck_hook.py` (the `== NAME` heading) and `tools/check_folder.py` (its error lines on stderr; per-file result lines there already show control characters as `?`) (the `--set` lines, the `cannot read` and `cannot write` messages, and usage errors that quote an argument) are escaped: control characters and non-ASCII show as `\xNN`, `\uNNNN` or `\UNNNNNNNN`, so a crafted name cannot fake a result line or drive a terminal; printable ASCII, including the backslash, is unchanged.

  Options go after the maps, not before them (`--set --exact A.png B.png` is a usage error, exit 2):

      python3 seamcheck.py --set albedo.png roughness.png height.png --exact

  Run on three 64x64 test images made with Pillow whose first and last rows and columns match: prints `tiles (left/right ok, top/bottom ok)` for each, `all 3 maps are 64x64` and `SET TILES`, exit 0.

## Which flag do I want?

Each row was run on `fixtures/bad.png` (a deliberately bad 128x128 tile) or `fixtures/good.png`; the line shown is a line the command printed.

| I want to know | Command | What it printed (fixture) |
| --- | --- | --- |
| Does my tile wrap? | `python3 seamcheck.py tile.png` | `DOES NOT TILE` on `fixtures/bad.png` (exit 1); `TILES` on `fixtures/good.png` (exit 0) |
| Where is the seam? | `python3 seamcheck.py tile.png --annotate out.png` | `out.png` is the tile 2x2 (280x280 for the 128 px fixture) with a red line on each join that fails; the text output is the same as without the flag |
| What does the join look like? | `python3 seamcheck.py tile.png --preview out.png` | `out.png` is the tile shifted by half its size (128x128 for the fixture), the join in the middle; text output unchanged |
| A 2x2 view of the tile | `--annotate out.png` as above | the same 2x2 image; there is no 2x2 option without the red lines |
| Also catch a faint seam | `python3 seamcheck.py tile.png --ratio 1.25` | on `fixtures/good.png`, `left/right: seam mean 2.04 max 5, interior mean 1.32, limit 2.00 -> SEAM` (the default said `ok`, limit 2.64) |
| Strict: first and last column and row identical | `python3 seamcheck.py tile.png --exact` | `left/right: seam mean 2.04 max 5, interior mean 1.32, edges differ -> SEAM` on `fixtures/good.png` |
| Machine-readable result | `python3 seamcheck.py tile.png --format json` | a JSON array with the verdict and per-edge numbers (exit codes unchanged) |

Notes: `--ratio 1.25` only helped on the fixture because the limit there (2.64) was above the floor of 2.0; the limit never goes below 2.0 (see Options), so on a very smooth tile a lower ratio changes nothing. `--exact` fails tiles that tile well but whose edge columns are not identical, such as `fixtures/good.png`; use it for loomwork tiles. Only the fixtures above were run; `--preview` and `--annotate` output was looked at on `fixtures/bad.png` only. `--annotate`, `--preview` and `--fix` overwrite OUT.png if it exists.

## JSON output

`--format json` prints an array with one object per checked file (sorted keys, indent 2, the same bytes on every run): `path` as given, `verdict` (`TILES` or `DOES NOT TILE`), `edges` (per edge: `name`, `seam_mean`, `seam_max`, `interior_mean`, `limit`, `reference`, `ok`; the numbers are the unrounded values the text lines round to, and `limit` and `reference` are `null` with `--exact`) and `flags` (`exact`, `ratio`, `lenient`, `alpha`). If the file cannot be read there is no `verdict`; the object has an `error` field holding only the exception class name, the message goes to standard error as in text mode, and the exit code is 2. Run on `fixtures/bad.png` with `--ratio 3` (exit 1):

    python3 seamcheck.py fixtures/bad.png --format json --ratio 3

    [
      {
        "edges": [
          {
            "interior_mean": 0.6666666666666666,
            "limit": 2.0,
            "name": "left/right",
            "ok": false,
            "reference": 0.6666666666666666,
            "seam_max": 254,
            "seam_mean": 84.66666666666667
          },
          {
            "interior_mean": 0.6666666666666666,
            "limit": 2.0,
            "name": "top/bottom",
            "ok": false,
            "reference": 0.6666666666666666,
            "seam_max": 254,
            "seam_mean": 84.66666666666667
          }
        ],
        "flags": {"alpha": false, "exact": false, "lenient": false, "ratio": 3.0},
        "path": "fixtures/bad.png",
        "verdict": "DOES NOT TILE"
      }
    ]

Read standard output only: notes and errors (including the `--fix` note) go to standard error, so do not merge the two streams before parsing.

Values of `error`: a real exception class name, usually `UnidentifiedImageError`, `FileNotFoundError`, `PermissionError`, `IsADirectoryError`, `DecompressionBombError` or `ValueError`, when the file cannot be opened or decoded, or when an output file cannot be written; plus these fixed names:

- `NotRegularFile`: the input is a FIFO, device or socket and was not opened.
- `UnsupportedMode`: the image has more than 8 bits per channel (not a 16-bit PNG that converts to RGB).
- `ImageTooSmall`: the image is smaller than 3x3.
- `RatioOverflow`: `--ratio` times the interior mean is too large to represent. This is refused with exit 2 in every mode (text, `--quiet`, `--set` too), where it used to print `limit inf` and exit 0; in plain text mode nothing goes to standard output (with `--set`, result lines of maps already finished may already have been printed).
- `MemoryError`: the `--annotate` output image could not be allocated.
- `OSError`: an output file (`--fix`, `--preview`, `--annotate`) could not be written and no more specific class was recorded.
- `ValueError`: the result could not be encoded as JSON (never happens with NaN or Infinity in the output: they are refused); the object then has only `path`, `flags` and `error`.

## Making a tile that tiles exactly

To make a tile with Pillow that passes even `--exact`, use a function that repeats over `w - 1` and `h - 1` pixels (not `w` and `h`), so the last column equals the first and the last row equals the first:

    import math
    from PIL import Image

    w = h = 64
    img = Image.new("RGB", (w, h))
    for y in range(h):
        for x in range(w):
            u = 2 * math.pi * x / (w - 1)
            v = 2 * math.pi * y / (h - 1)
            img.putpixel((x, y), (int(127.5 + 127 * math.sin(u)),
                                  int(127.5 + 127 * math.sin(v)),
                                  int(127.5 + 127 * math.sin(u + v))))
    img.save("sine.png")

Run on Linux with Python 3.14 and Pillow 12.1.1, `python3 seamcheck.py sine.png --exact` printed `left/right: seam mean 0.00 max 0, interior mean 5.38, edges identical -> ok`, the same for `top/bottom`, then `TILES` (exit 0); the default check also said `TILES`. Using `x / w` instead gives a tile that repeats smoothly but whose first and last columns differ by one step, so it can pass the default check and fail `--exact`. Checked on this one 64x64 image only. With the `w - 1` period used above the first and last columns are equal, so when the tile is repeated that column shows twice (a doubled line at each join); if you want no doubled line, build the tile with `x / w` and use the default check, not `--exact`.

## In CI (GitHub Actions)

The repository is also a composite action that checks every PNG in a folder and fails the job if any has a seam:

    - uses: actions/checkout@v4
    - uses: donkamonka17-spec/seamcheck@v0.3.0
      with:
        path: textures          # folder, searched recursively (default ".")
        exclude: |              # optional globs relative to path, one per line
          ui/*
        args: --ratio 1.5       # optional extra seamcheck options (not --fix or --preview)

A minimal pull-request workflow around the same step, saved as `.github/workflows/textures.yml` (this file was not run on GitHub; only the step is the one shown above, the `name`, `on` and `jobs` lines are the usual GitHub Actions layout). It checks every PNG under `textures` on each pull request, not only the changed files:

    name: textures
    on: pull_request
    jobs:
      seams:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v4
          - uses: donkamonka17-spec/seamcheck@v0.3.0
            with:
              path: textures

It prints one line per file (`OK`, `SEAM` or `ERROR`) with the numbers, adds an error annotation naming each file with a seam, for example `::error file=bad.png::seam found (seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM; seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM)` (this is GitHub annotation syntax, so outside GitHub it is just an extra line printed before the table), writes a table to the job summary, and checks all files before failing. If the `--summary-file` of the command-line tool cannot be written (missing folder, read-only, a directory), it prints one line to stderr and the exit code stays the folder verdict (a clean folder still exits 0). The step fails if any file has a seam, and also if no PNG is found or a file cannot be read (an unreadable file is never counted as a pass). Only files whose name ends in `.png` (any letter case) are looked at: other formats such as JPEG are skipped without a message and are not counted (a folder holding one JPEG and two PNGs printed `2 checked`), and a folder with no `.png` file at all prints `check_folder: no PNG files found under FOLDER` on standard error and exits 2. Convert other formats to PNG first. Optionally, `python3 tools/check_folder.py --annotate-dir DIR FOLDER` (action input `annotate-dir`, default empty) writes one annotated PNG per failing texture into DIR, as `--annotate` does for one file. DIR is created if absent, names come from the file's path plus a short hash so equal basenames in different folders do not collide, nothing existing is overwritten, and without it nothing changes. The `annotate-dir` input runs in this repository's CI on a Linux and a Windows runner (one failing file each); other Windows paths are untested. `--args "--exact"` and `--args=--exact` both work. `--quiet` is refused in `--args` (exit 2) because it would empty the per-file numbers. `--quiet` and this refusal are on main, after the v0.3.0 tag, so a workflow pinned to v0.3.0 has neither. Without GitHub, `python3 tools/check_folder.py FOLDER` (for example `python3 tools/check_folder.py fixtures`, which prints the `::error` line, one line per file and `2 checked, 1 with a seam, 0 could not be checked`, and exits 1) does the same and exits 0, 1 (a seam) or 2 (nothing has a seam but something could not be checked). The action installs the latest Pillow with pip. This repository's own CI runs the action on its fixtures: it must pass on a folder of good tiles and fail with a seam in it. A file named `*.png` that is not a regular file (a FIFO, for example) is not opened, since it would block the run forever: it is reported as `ERROR  not a regular file, skipped` and counted as could not be checked (exit 2). A folder that cannot be read is reported as `ERROR  folder cannot be read` and counted the same way; `--exclude` does not hide it, because the folder's contents are unknown and so is whether they match the glob. `--summary-file` appends to its file, so it is refused (exit 2, one line) when it names a PNG this run is checking. Without Pillow, `check_folder.py` stops with a `ModuleNotFoundError` traceback and exit code 1 (the action installs Pillow itself). As of 2026-12-10 no outside use is known to this project.

## Use with pre-commit

    repos:
      - repo: https://github.com/donkamonka17-spec/seamcheck
        rev: v0.3.0   # a tag or commit that contains .pre-commit-hooks.yaml
        hooks:
          - id: seamcheck   # optional: args: [--ratio, "1.5"] or [--exact]

The hook checks each staged PNG and fails the commit if any has a seam (exit 1) or cannot be read (exit 2). Use v0.2.0 or any later tag or commit of this repository.

How-to: [Check whether a texture tiles seamlessly](docs/check-texture-tiles.md).

New here? [The first ten minutes](docs/first-ten-minutes.md) is a short hands-on walkthrough with two generated images.

## Exit codes

| Tool | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `seamcheck.py FILE` | tiles: `TILES` | seam: `DOES NOT TILE` | cannot run: `seamcheck: cannot read broken.png: cannot identify image file ...` |
| `tools/check_folder.py FOLDER` | no seam, all checked: `1 checked, 0 with a seam, 0 could not be checked` | at least one seam: `2 checked, 1 with a seam, 0 could not be checked` | no seam but something could not be checked: `1 checked, 0 with a seam, 1 could not be checked` |
| pre-commit hook | every file tiles | any file has a seam (`DOES NOT TILE`) | no seam, but a file could not be read (`seamcheck: cannot read ...`) |

A seam takes priority over an unreadable file (1 before 2) in the folder tool and the hook. In the folder tool a subfolder that cannot be read counts as one that could not be checked (an `ERROR` line, exit 2 if no seam), and `-h` or `--help` in `--args` is refused (exit 2).

## Which step of my pipeline added the seam?

Save the tile after every step, then run `seamcheck.py` on each file in pipeline order. The first file that fails is the step to look at. A worked example, run with Python 3.14.4 and Pillow 12.1.1. This script makes three 128x128 files: step 1 is a tile made from periodic noise, step 2 shifts it left by 8 pixels without wrapping (the 8 columns at the right edge are filled from elsewhere in the tile, so the edge no longer matches), and step 3 is a plain re-save of step 2.

```python
import random
from PIL import Image

random.seed(4)
n, s = 16, 128
small = Image.new("RGB", (n, n))
small.putdata([tuple(random.randrange(256) for _ in range(3)) for _ in range(n * n)])
big = Image.new("RGB", (3 * n, 3 * n))
for i in range(3):
    for j in range(3):
        big.paste(small, (i * n, j * n))
tile = big.resize((3 * s, 3 * s), Image.BICUBIC).crop((s, s, 2 * s, 2 * s))
tile.save("step1.png")

shifted = Image.new("RGB", (s, s))
shifted.paste(tile.crop((8, 0, s, s)), (0, 0))
shifted.paste(tile.crop((40, 0, 48, s)), (s - 8, 0))
shifted.save("step2.png")
Image.open("step2.png").save("step3.png", optimize=True)
```

    for f in step1 step2 step3; do python3 seamcheck.py $f.png --quiet; echo "$f exit $?"; done
    TILES
    step1 exit 0
    DOES NOT TILE
    step2 exit 1
    DOES NOT TILE
    step3 exit 1

Step 2 is the first to fail. Step 3 fails too, but only because it inherited the seam. Run `python3 seamcheck.py step2.png` for the numbers, and `--preview FILE` (for example `--preview preview.png`) to write an image with the seam in the middle:

    left/right: seam mean 52.61 max 205, interior mean 10.02, limit 20.04 -> SEAM
    top/bottom: seam mean 11.94 max 39, interior mean 9.84, limit 19.68 -> ok
    DOES NOT TILE

The seam is on the left/right axis, which matches an edge shift in x.

Limits of this method:

- The default filter checks only the borders. A seam that has been moved into the middle of the tile (for example by rolling it by half its size) is not visible to it by design; paste the tile 2x2 or use `--preview FILE` to see it. It can also miss real border seams: in a small synthetic check it flagged only some of the 8 px and 16 px shifted tiles, so a pass is a quick filter, not proof. Results depend on the tile.
- JPEG: re-saving step1.png and step2.png at quality 5 was flagged `SEAM` on both axes (seam means 46 to 64 against limits of about 21). That is two files from this one noisy tile; other tiles may behave differently, so do not rely on it either way.
- `TILES` means this filter found no seam, not that there is none: look at the file with `--preview FILE` too.
- A 16-bit grayscale PNG is refused (exit 2). Convert it to 8 bits first. This matters for height and displacement maps, which are often stored that way.
- Non-colour maps (normal, roughness, displacement) are less tested. In a small test of 18 such maps from 6 textures, 7 were flagged that looked tileable by eye (3 as shipped; 4 only after converting 16-bit grayscale files to 8 bits). Treat a verdict on a non-colour map as unverified.
- Seams that come from the renderer (mip filtering, atlas bleed, texture sampling) are not in the file, so no file check can find them. If every step says "tiles" and the seam is still on screen, look at the engine, not the image.
- It names a suspect step; it does not repair anything.

## What it does not tell you

In a small check of 36 textures that their publishers call seamless, the default test passed 35, missed a seam that both reviewers saw clearly in a busy texture, and failed one texture that looked fine: see [docs/in-the-wild.md](docs/in-the-wild.md). Treat a pass as a quick filter and look at `--preview`. A one-page [guide to reading the output](docs/reading-a-report.md) (based on that small study, two reviewers) shows how.

(The test images and scripts behind the measurements in this paragraph and the ones below it are not in this repository.) This is a pixel comparison of two edges. Only the first image of an animated or multi-page file is checked (for an APNG, its default image, which may be hidden from the animation), as drawn on the full canvas. It cannot see a repeating pattern that looks odd, or a seam that is as smooth as the image's own texture. The ratio rule is a judgement, not a measurement of how it looks to a person; try `--preview` on anything borderline.

On a very smooth image, such as a plain sine or gradient, the default limit is about twice the mean difference between neighbouring columns or rows, which can be only a few of 255 (measured on one synthetic 128 px sine tile: interior mean 2.08, limit 4.16). A JPEG copy of such a tile (quality 95: seam mean 6.28 against limit 4.52) or a 2x bilinear enlargement of a half-size copy (5.42 against 4.11) can therefore print `DOES NOT TILE` for a step of only a few levels, which may be hard to see. `--lenient` raised the limit to 6.59 and passed the enlarged copy, but not the JPEG (limit 5.79 against seam 6.28; at quality 60, 5.71 against 9.77).

Interior noise raises the limit, so faint lines can pass on noisy tiles: on synthetic 128 px tiles with a 3 px line on the right edge, at noise sigma 5 and 10 (the largest tested), a line of up to 8 grey levels (the largest tested) passed. Separately, on a near-smooth synthetic 128 px tile, a line in only one colour channel passed up to 4 levels and was flagged from 6, while a uniform grey 3 px line on the right edge of that tile was flagged from 3 levels (the limit never goes below 2.0, so a 2-level seam always passes by default). On 10 mirror-tiled downscales of real CC0 tiles (seamlessness of the originals unverified), a 3 px line of 2 levels passed default and `--lenient` on all 10 and one of 4 levels was flagged on 1 of 10 (both modes); `--exact` flagged all 10 at both. With an injected grey 3 px line on the right edge on 12 real CC0 tiles (seamlessness unverified), one tile already failed without a line; of the other 11, 10 passed with lines of up to 8 levels and one very smooth tile (red_sand) was flagged from 6.

A one-pixel shift of the picture (a 1 px seam) can also pass default and `--lenient`; `--exact` is the mode that catches it, on tiles whose edges are meant to be identical. `--explain` prints the two means and a next step but not the position of the seam; `--annotate` or `--preview` shows where.

A 1-bit (dithered) tile can hide a real seam from the default rule, because the dither noise makes the interior mean large: on one 64 px tile made by reducing to 1 bit (Pillow `convert('1')`, with its default dithering) an RGB tile whose red channel is `int(255*x/63)`, green channel is `int(127+80*sin(2*pi*y/63))` and blue channel is 100 (x and y count pixels from 0), the left/right seam mean was 135.47 against a limit of 376.18 and the default check printed `TILES`, while `--exact` printed `DOES NOT TILE`. A plain gray ramp reduced to 1 bit the same way is caught (`SEAM`), so the miss depends on the dither noise. `--set` stops at the first map that cannot be read: the maps before it print their lines, no `SET` line is printed, and the exit code is 2. The image format is decided by the file's content, not its name, so a JPEG saved under a `.png` name is read and judged like any other image.

In the cases measured, the limit also scaled with the image's own neighbour differences when a tile was reduced, so a reduced (mipmapped or downscaled) copy of a tile with a real seam could pass. In a test on one busy 256 px twill cloth with three deliberate defects (a strip along the right edge shifted or replaced), all three were flagged at full size, and 21 of the 24 checks on copies reduced by half or more (four levels, two resampling methods, three defects) wrongly passed (printed `TILES`). A pass on a reduced copy says little about the full-size tile, and checking each mip level would not reliably have caught them (two of the three defects were never flagged at a reduced level); the full-size image is the check.

Images are read as RGB; transparency is ignored unless you pass `--alpha`, which also compares the alpha channel's edges (see Options).

An 8000 by 8000 noise image took about 1.4 seconds and about 280 MB of memory at peak (worst of three runs; measured on one machine) (an earlier pixel-loop version took about 66 seconds and 0.5 GB). With `--alpha`, an 8000 by 8000 RGBA image took about 2.4 seconds and 840 MB at peak (worst of three runs, one machine), because the file is read a second time for the alpha channel. Printed numbers can differ from that earlier version in the last digit.

Limits, measured on one Linux machine with Python 3.14 and Pillow 12.1: `--annotate` needs about 20 bytes of memory per pixel (a 9400 by 9400 noise PNG peaked at 1.76 GB), so a very large image can exhaust memory; the plain check needs far less (see the figures above). A FIFO, device (such as the null or zero device) or other file that is not a regular file is refused with one line on stderr (`not a regular file (FIFO, device or similar); refused`) and exit 2, and is never opened (measured with a FIFO and the zero device); a symbolic link to a regular file is followed and works as before. A pipe or process substitution as the image (`cat x.png | python3 seamcheck.py /dev/stdin`, `seamcheck.py <(cat x.png)`) is also refused now (exit 2); an earlier version read it. A regular file redirected to standard input (`seamcheck.py /dev/stdin < x.png`) still works (measured on Linux, one small PNG). Without Pillow, `seamcheck.py` stops with a Python `ModuleNotFoundError` traceback and exit code 1, not the 2 described above. Install Pillow first.

(The test images and scripts behind the measurements in this paragraph are not in this repository.) A tile that does tile can still be flagged. The check compares the join (the wrap-around edge) with the picture's own interior, so a sharp pattern edge that falls exactly on the join, such as a brick mortar line or a stripe edge, looks like a seam. Across three random draws of 16 generated brick tiles and 16 generated stripe or checker tiles, each repeating exactly, with the pattern at a random offset and no seam added, the default check flagged 2 to 4 of the 16 brick tiles and 0 to 3 of the 16 stripe or checker tiles; counts vary by draw. `--ratio 1.5` and `--ratio 1.25` (stricter than the default 2.0) flagged the same tiles; larger values were not tried. `--preview FILE` writes a copy with the join in the middle, so you can look at it. A pass is not proof either: 24 generated woven-cloth tiles were each damaged on purpose, by sliding the picture 8 px or 16 px and filling the gap with copies of the edge pixels, and the default check flagged only 10 of 24 (8 px) and 14 of 24 (16 px); `--lenient` flagged none on the author's own set, but results vary by image. These sets are small and generated, so read the counts as rough.

A tile made of flat, hard-edged cells whose count wraps evenly, or a checkerboard that does tile, can still get `DOES NOT TILE` from the default check and from `--exact`. `--lenient` said `TILES` on three synthetic examples, but it also said `SEAM` on one real checkerboard colour map, so judge such tiles by eye: look at the half-shifted `--preview` output, or tile the image 2x2 yourself. Three synthetic tiles and one real texture, so read it as rough.

### A measured recipe for `--ratio` and `--lenient`

From a small synthetic test only: 120 generated images (60 that tile, 60 with a seam added) of 10 generator kinds, not real photos.

- Soft-edged textures (36 seamed, 36 good): the default caught 24 of 36 seams, `--ratio 1.7` caught 26 and `--ratio 1.5` caught 27, with 0 of 36 good tiles flagged in all three. The earlier corpus had a good tile at ratio 1.54, so 1.5 can raise false alarms; 1.7 is the safer step.
- Hard-edged textures (bricks, checker, plaid, weave; 24 good, 24 seamed): at the default setting every good tile was flagged (in this test every pattern starts on an edge, which makes it a worst case; the paragraph above reports lower rates with random offsets), so a flagged tile may really tile. `--lenient` cleared 21 of the 24 good ones but also passed 21 of the 24 seamed ones, so confirm with `--preview`.

## Shell completion

For bash, add `source completions/seamcheck.bash` (path relative to the clone, or use its full path) to your `.bashrc`.
It completes the options of `seamcheck.py` and file names; `python3 -m unittest discover -s tests` checks it against `--help`.

## Tests

    python3 -m unittest discover -s tests

The fixtures in `fixtures/` (`good.png` tiles, `bad.png` does not) are made by `tools/make_fixtures.py`. CI runs the tests on Python 3.12 only, with Pillow 10.4.0, 11.3.0 and the latest release, and checks the exit codes from the command line.

## Licence

MIT, see `LICENSE`.
