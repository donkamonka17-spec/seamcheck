# Ground truth: seamcheck on 24 synthetic textures

Real photos have no known answer, so this page uses textures whose truth is
known by construction. Files: `corpus/make_corpus.py` (generator, deterministic),
`corpus/run_corpus.py` (runs the real `seamcheck.py` CLI on each file).
Run: `python3 corpus/run_corpus.py SOME_EMPTY_DIR`. PNGs are not committed.

## How the textures were chosen (fixed before the first run)

- 12 tileable: periodic with period equal to the image size. Kinds: sums of
  sines (3), wrapped value noise (3), wrapped gaussian blobs (3), random
  pixels (1), stripes (2). Sizes 32 to 100 px, some non-square.
- 12 seamed, four of each defect: offset (width = period + 3..9 px),
  brightness step (right half brighter by 20..40 levels), one-pixel shift
  (width = period - 1, so the wrap skips one pixel).
- Seeds are fixed in the script. Nothing was added, removed or tuned after
  seeing results.

## Measured (verdict "TILES" vs "SEAM", per image, either axis)

| setting | tileable ok | false alarm | seam caught | seam missed |
|---|---|---|---|---|
| `--ratio 1.0` | 8 | 4 | 12 | 0 |
| default (`--ratio 2.0`) | 12 | 0 | 7 | 5 |
| `--ratio 4.0` | 12 | 0 | 4 | 8 |
| `--exact` | 0 | 12 | 12 | 0 |

Misses at the default: offset on stripes (1), brightness step on random
noise (1), and three of the four one-pixel shifts (value noise, blobs,
stripes). The one-pixel shift on smooth textures is the weak spot: a
one-pixel phase jump in a smooth image differs little more than neighbours do.
At ratio 1.0, false alarms were two blob textures, one sine texture and the
random-pixel texture (a wrap pair differs by chance about as much as any pair).
`--exact` is meant for images whose first and last column are duplicates
(the loomwork convention); these textures are not built that way, so it
rejects all of them. That row is not a defect of the option.

## Limits

- 24 images, synthetic, 8-bit RGB, small. Counts are not rates.
- The defects are ours; real seams (cropped photos, retouching) may differ.
- A "seam" here is any mismatch across the wrap; some are mild by design.
- One run, one Pillow version, no randomness in the checker itself.
