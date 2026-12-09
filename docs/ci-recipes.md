# CI recipes

Two ways to fail a build when a texture does not tile. Both were run on the
fixtures in this repository (`fixtures/good.png` tiles, `fixtures/bad.png`
does not, and a non-image text file created for the run, not committed). The
GitHub Actions workflow itself was not run on GitHub; only its YAML was
parsed and its input names compared with `action.yml`.

## GitHub Actions

```yaml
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
          exclude: |
            ui/*
          args: --ratio 1.5
```

Inputs, as defined in `action.yml`: `path` (folder searched recursively,
default `.`), `exclude` (globs relative to `path`, one per line), `args`
(extra seamcheck options as one string) and `annotate-dir` (writes an
annotated PNG per failing file; present in v0.3.0). See the README
section "In CI" for what makes the step fail.

## A plain step

`seamcheck.py` takes one image per call, so loop over the files and keep the
highest exit code. This loop works with v0.3.0; on main you can add
`--quiet` to print only the verdict line:

```sh
pip install Pillow
worst=0
for f in textures/*.png; do
  python3 seamcheck.py "$f"
  rc=$?
  [ "$rc" -gt "$worst" ] && worst=$rc
done
exit $worst
```

`--quiet` and `--set` are on main only, not in v0.3.0 (see the README note
for `@v0.3.0` users). On main or a release newer than v0.3.0, `python3
seamcheck.py --set A.png B.png` checks several maps of one texture in one call. To check a whole folder with one command, use
`python3 tools/check_folder.py FOLDER`.

## Exit codes

| Code | Meaning | Seen with |
| --- | --- | --- |
| 0 | tiles | `fixtures/good.png` prints `TILES` |
| 1 | does not tile | `fixtures/bad.png` prints `DOES NOT TILE` |
| 2 | could not run | a file that is not an image: `seamcheck: cannot read ...` |

Passing two files to one call is a usage error and also exits 2. In the loop
above, a run with both a seam and an unreadable file ends with 2, not 1.
