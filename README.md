# seamcheck

A small command-line check for one question: does this image tile without a visible seam?

Repeat the image on a grid. Its left and right edges become neighbours, and so do its top and bottom edges. `seamcheck` compares how much those wrap-around neighbours differ with how much ordinary neighbouring pixels inside the image differ. One file, `seamcheck.py`, needs Python 3 and Pillow (`python3 -m pip install Pillow`).

## Use

    python3 seamcheck.py tile.png

It prints one line per direction and a verdict, for example:

    left/right: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM
    top/bottom: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM
    DOES NOT TILE

Numbers are mean and maximum absolute channel differences (0 to 255) between the last and first column (or row), and the mean difference between ordinary neighbouring columns (rows).

Exit code: `0` tiles, `1` does not tile, `2` cannot run (unreadable or oversized file, more than 8 bits per channel, image smaller than 3x3, unwritable preview, bad option such as `--ratio 0`).

Options:

- `--ratio R` the seam may differ at most R times more than interior neighbours (default 2.0). The seam passes if its mean difference is at or below max(R x interior mean, 2.0), so on very smooth images a seam of up to 2 (of 255) passes whatever R is.
- `--exact` instead require the first and last column, and the first and last row, to be identical. This is the convention of images made by [loomwork](https://github.com/donkamonka17-spec/loomwork); other tiles can pass the default test and fail this one.
- `--lenient` compare the seam with the mean of the interior differences that are not zero, instead of the mean of all of them. Use it when a regular stripe or fine repeating pattern is flagged although it tiles (see `docs/reading-a-report.md`). It only ever removes failures; it never adds one. Trade-off, from one small study on synthetic images and 36 real tiles: `--lenient` no longer flagged 9 of 9 tileable stripe images, the one flagged texture among 12 high-frequency ones, or the one flagged tile among the 36 real ones (wrad-02, a false alarm by our reading), but on one set of 24 images (12 with seams) it missed 2 of the 8 seams the default caught, both a one-pixel shift of the image. Small sample, one study, not a rate. Not allowed together with `--exact` (exit 2); works with `--ratio`, `--fix`, `--preview` and, via `args`, in the folder tool and the GitHub Action. Without the flag nothing changes.
- `--fix FILE` also write a tileable-ish version of the image to FILE (PNG, RGB, same size; transparency is dropped). The image is cross-faded with its own half-shifted copy: the original counts fully at the very middle and not at all at the edges. The result's edges come from two neighbouring columns (rows) inside the original, so its seam is as smooth as one step of the image itself. That is usually enough to pass the default check, but not always: in one unseeded measurement, 24 of 144 random crops (12 gallery images, 12 crops each, sides 3 to 256 px) still failed the check after `--fix`; five seeded reruns of the same protocol gave 17 to 25 of 144, so run `seamcheck` on the output. A wide band near the edges is a blend of two places, which shows as ghosting and lost detail. It is a quick repair, not a good one. The verdict printed and the exit code describe the input image. FILE must not be the input file or the `--preview` file (exit 2).
- `--preview FILE` write the image shifted by half its size, wrapping round, as a PNG. A seam shows up as a visible line through the middle.
- `--annotate OUT.png` write the image tiled 2x2 as a PNG, with a red line over the two pixel lines either side of each join whose axis the check reports as a seam, and below and to the right a strip per axis whose bar lengths show the step between each line and the next (relative to the largest step on that axis; the seam's own bar is red). With `--exact` the positions where the two wrap-around edge pixels differ are marked in blue. It shows where, not whether: the verdict printed and the exit code are unchanged, and without the flag nothing changes. OUT.png must not be the input file, `--fix` or `--preview` file (exit 2). The folder tool and the GitHub Action take it differently, see below.

## In CI (GitHub Actions)

The repository is also a composite action that checks every PNG in a folder and fails the job if any has a seam:

    - uses: actions/checkout@v4
    - uses: donkamonka17-spec/seamcheck@v0.3.0
      with:
        path: textures          # folder, searched recursively (default ".")
        exclude: |              # optional globs relative to path, one per line
          ui/*
        args: --ratio 1.5       # optional extra seamcheck options (not --fix or --preview)

It prints one line per file (`OK`, `SEAM` or `ERROR`) with the numbers, adds an error annotation naming each file with a seam, writes a table to the job summary, and checks all files before failing. The step fails if any file has a seam, and also if no PNG is found or a file cannot be read (an unreadable file is never counted as a pass). Optionally, `python3 tools/check_folder.py --annotate-dir DIR FOLDER` (action input `annotate-dir`, default empty) writes one annotated PNG per failing texture into DIR, as `--annotate` does for one file. DIR is created if absent, names come from the file's path plus a short hash so equal basenames in different folders do not collide, nothing existing is overwritten, and without it nothing changes. The `annotate-dir` input runs in this repository's CI on a Linux and a Windows runner (one failing file each); other Windows paths are untested. Without GitHub, `python3 tools/check_folder.py FOLDER` does the same and exits 0, 1 (a seam) or 2 (nothing has a seam but something could not be checked). The action installs the latest Pillow with pip. This repository's own CI runs the action on its fixtures: it must pass on a folder of good tiles and fail with a seam in it. Nobody outside has used it yet.

## Use with pre-commit

    repos:
      - repo: https://github.com/donkamonka17-spec/seamcheck
        rev: v0.3.0   # a tag or commit that contains .pre-commit-hooks.yaml
        hooks:
          - id: seamcheck   # optional: args: [--ratio, "1.5"] or [--exact]

The hook checks each staged PNG and fails the commit if any has a seam (exit 1) or cannot be read (exit 2). Use v0.2.0 or any later tag or commit of this repository.

How-to: [Check whether a texture tiles seamlessly](docs/check-texture-tiles.md).

## What it does not tell you

In a small check of 36 textures that their publishers call seamless, the default test passed 35, missed a seam that both reviewers saw clearly in a busy texture, and failed one texture that looked fine: see [docs/in-the-wild.md](docs/in-the-wild.md). Treat a pass as a quick filter and look at `--preview`. A one-page [guide to reading the output](docs/reading-a-report.md) (based on that small study, two reviewers) shows how.

This is a pixel comparison of two edges. It cannot see a repeating pattern that looks odd, or a seam that is as smooth as the image's own texture. The ratio rule is a judgement, not a measurement of how it looks to a person; try `--preview` on anything borderline. Images are read as RGB; transparency is ignored. An 8000 by 8000 noise image took about 2 seconds and about 1 GB of memory at peak in one measurement on one machine (an earlier pixel-loop version took about 66 seconds and 0.5 GB). Printed numbers can differ from that earlier version in the last digit.

## Tests

    python3 -m unittest discover -s tests

The fixtures in `fixtures/` (`good.png` tiles, `bad.png` does not) are made by `tools/make_fixtures.py`. CI runs the tests on Python 3.12 only, with Pillow 10.4.0, 11.3.0 and the latest release, and checks the exit codes from the command line.

## Licence

MIT, see `LICENSE`.
