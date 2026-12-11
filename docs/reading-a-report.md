# Reading seamcheck's output: a one-page guide for texture artists

Based on the README and docs/in-the-wild.md. Every figure below is tagged README or STUDY (docs/in-the-wild.md, a study of 36 textures).

This is a reading aid for the default settings. It is not a claim that the checker finds all seams: on 12 synthetic seams the default caught 7 and missed 5 (see [docs/ground-truth.md](ground-truth.md)).

## What the lines mean

    left/right: seam mean 84.67 max 254, interior mean 0.67, limit 2.00 -> SEAM

- seam mean / max: average and largest difference (0 to 255) between the last and first column (or row), the two edges that touch when the image repeats (README, "Use").
- interior mean: the average difference between ordinary neighbouring columns (rows) inside the image, i.e. how much the texture changes from one pixel to the next (README).
- limit = max(ratio x interior mean, 2.0); the seam passes if it is at or below the limit. The default ratio is 2.0 (README, "Options"). The 2.0 is a floor: on smooth images ratio x interior is tiny, so the limit shows as "limit 2.00" (in the README example 2.0 x 0.67 = 1.34, so the floor applies). STUDY rows at the floor: three-03 (both directions), three-04 top/bottom, wrad-16 left/right.
- Two lines are printed, left/right and top/bottom. Either failing means DOES NOT TILE. Exit code 0 tiles, 1 does not, 2 could not run (README).

With `--alpha` on an image that has transparency, two more lines appear, `alpha left/right` and `alpha top/bottom`, in the same format; the numbers are differences of the alpha channel (0 to 255) instead of colour, and the same limit rule applies. A seam there means the opaque shape or soft edge does not continue across the join, so a gap or hard edge will probably show when tiled. Fixing it means editing the alpha; `--fix` does not. Without `--alpha` transparency is ignored. This is new and not part of the small study above: no real-texture numbers exist for it.

`--explain` prints this reading under each line, for the numbers of that run (see the README). The folder tool and the Action drop those lines, so `--explain` there does nothing visible.

## Ship or fix

- Seam mean well under the limit and the `--preview` shows no line through the middle: ship.
- Seam mean over the limit: look at `--preview` before trusting it. A fail can be a false alarm (below).
- Passes but `--preview` shows a line, band or ghosting: fix it. The check can miss seams on busy, fine-grained textures (STUDY, "Results").
- Borderline numbers: always look (README, "What it does not tell you").

## --preview and --fix

- `--preview FILE` writes the image shifted by half its size with wrap-around; a seam shows as a visible line through the middle (README). The study's reviewers looked at images shifted this way (STUDY).
- `--fix FILE` writes a cross-faded, "tileable-ish" copy (PNG, RGB, transparency dropped) (README). It is a quick repair, not a good one: a wide band near the edges is a blend of two places and shows as ghosting and lost detail. In one measurement, 24 of 144 random crops still failed the check after `--fix` (five seeded reruns gave 17 to 25 (the images and script for this measurement are not in this repository); the figures and protocol are in the last section of this page, "Study numbers for lenient and fix"), so run seamcheck on the output and look at it.

## Known false alarm: fine regular stripes

A perfectly periodic stripe texture can be reported as a seam. We made 12 truly tileable high-frequency textures for this check (noise, checker, twill, grain, stripes, sines; each exactly periodic in its own size). At the default setting 1 of the 12 was flagged, at `--ratio 1.0` 7 were, at `--ratio 4.0` none (the images and script for this measurement are not in this repository). The one flagged at default is a vertical stripe texture of period 4 (seam 255 against an interior mean of about 125). Stripes of period 4, 6 and 8 were flagged at every image size tried; period 3 was not.

Our reading, a guess consistent with these numbers: in a two-level stripe pattern the wrap pair is a full step like any other step, while the interior mean also counts the equal pairs, so the ratio is roughly 1 divided by the share of neighbour pairs that are steps. Few steps (wide bars) give a high ratio; period 4 sits just above the default limit of 2.

What to do: look at the `--preview`; a true tile shows no line. If it shows none, try `--ratio 4` (enough for the period-4 case; wider bars give a higher ratio, so a plain period-8 stripe image still failed at 4 in our check and needs a larger value).

Option: `--lenient` compares the seam with the mean of the interior differences that are not zero, which removes this kind of false alarm without a hand-picked ratio. In our study it cleared 9 of 9 tileable stripe images, the one flagged texture among 12 high-frequency ones and the wrad-02 flag (a false alarm by our reading), but on one set of 24 images (12 with seams) it missed 2 of the 8 seams the default caught (both one-pixel shifts) (the images and script for this measurement are not in this repository). So a pass under `--lenient` is weaker evidence; check `--preview` for small shifts. With `--alpha`, `--lenient` can also pass an alpha seam when the interior has an equally large step (its limit uses the mean of the non-zero interior steps, not the largest step). Small synthetic sample, one study.

Limits: one seed, vertical stripes only, 12 small synthetic images. Not a rate.

## Fine repeating patterns can trigger a false SEAM in default mode

On three 128 x 128 grey synthetic images (simulated) that tile exactly (a fine grid of period 4, hairline stripes of period 8, and a checker of 8 px cells, all wrapping around), the default check said DOES NOT TILE on every one. `--exact` also flagged them (it flags any image whose first and last column differ, and these are periodic, not edge-duplicated). `--lenient` flagged none, but it can miss weak edge seams (see the section above and ground-truth.md). Three images, one size: a count, not a rate, and it adds to the "1 of 12" figure above rather than replacing it.

Cause, in plain words: the interior mean averages over every pair of neighbouring pixels, and on a grid or stripe pattern most neighbours are identical (difference 0), which drags the average down. The wrap step of a true tile is a normal full step of the pattern, so it comes out at over twice the interior mean (2.0x for the grid, about 4x for the stripes, about 8x for the checker below), over the limit. The first grid line below shows it (seam 168.75, interior 83.71, limit 167.42).

To reproduce (needs Pillow; run in an empty folder, with seamcheck.py given by its path):

```python
from PIL import Image
N = 128
def save(name, f):
    im = Image.new("L", (N, N))
    im.putdata([f(x, y) for y in range(N) for x in range(N)])
    im.save(name)
save("grid.png",    lambda x, y: 255 if x % 4 == 0 or y % 4 == 0 else 30)
save("stripes.png", lambda x, y: 255 if x % 8 == 0 else 20)
save("checker.png", lambda x, y: 235 if (x // 8 + y // 8) % 2 else 25)
```

Then `python3 seamcheck.py grid.png` (and `stripes.png`, `checker.png`, with and without `--exact` / `--lenient`). Verified on this repo: default exit 1 and `--exact` exit 1 on all three, `--lenient` exit 0 on all three.

What to do: if your texture is a fine, regular, high-contrast pattern, do not trust the default fail by itself. Look at the image with `--preview` (a true tile shows no line) and try `--annotate` to see where the check thinks the seam is. If the image looks right, `--lenient` is the option for such patterns, knowing the tradeoff: a pass is weaker evidence, because it can miss a real, weak edge seam, so look at the picture too.

## Sprite flagged because of hidden colour

A sprite with a transparent background can fail an `left/right` or `top/bottom` colour line although nothing visible is wrong: the pixels with alpha 0 still store some RGB (often leftover noise), and seamcheck compares that stored colour. With `--explain`, if the failing edge pairs that differ are mostly fully transparent on both sides, you get a note saying so. The note also appears under `--exact`. If it still fails after clearing, the visible part of the edge is also seamed. It looks only at the two edge lines and is a guess. In our small synthetic study (20 images, two dirty sprites) both dirty sprites were false alarms with and without `--alpha`; the note has been tested on a few more synthetic sprites, not on real exported art. Fix it by clearing the colour where alpha is 0, then run again:

```python
from PIL import Image
im = Image.open("sprite.png").convert("RGBA")
clear = Image.new("RGBA", im.size, (0, 0, 0, 0))
Image.composite(im, clear, im.getchannel("A").point(lambda a: 255 if a else 0)).save("sprite_clean.png")
```

This keeps every pixel with alpha above 0 and sets the rest to (0, 0, 0, 0). Keep the original; check the result in your engine, since filtering and premultiplication decide how edges look.

## Worked examples

- Bad: seam mean 84.67 (max 254) against interior 0.67, limit 2.00 in both directions: DOES NOT TILE (README example). Fix it.
- Good: spex-04 left/right seam mean 2.09 (max 16) vs limit 5.25; top/bottom 2.76 vs 5.61. Both reviewers saw no seam (STUDY table).
- False alarm: wrad-02 top/bottom seam mean 15.13 vs limit 13.45 failed, yet both reviewers saw no seam and the 2x2 repeat looked fine (STUDY).
- Miss: wrad-12 passed (seam 12.59 vs limit 31.22; 15.30 vs 32.47) but both reviewers marked a clear seam (STUDY).

## Checking a set of maps with --set

`python3 seamcheck.py --set A.png B.png C.png` runs the ordinary check on each file and prints one line per map, then `first map that breaks the tile: NAME` if one does. One map failing is enough for the material to show a seam, so fix the named one first and run again; later maps may fail too. The numbers behind each line are the same as for a single image (add no flags to see them: run the map alone). If all maps have the same size, one line says `all N maps are WxH` (or `the map is WxH` for a single file); this only states the size and is not a check result. If the maps differ in size, a note says so instead; they will not line up when tiled together, and that is not counted as a failure.

Limits: tested only on small synthetic images. A normal map is compared as plain colour, not as vectors, so a normal map can fail or pass here for reasons that do not match how it shades. Whether the maps belong to the same material is not checked.

## What is and is not established

- The study is small: 36 textures from 3 repositories, hand-picked, 2 reviewers. It says nothing about rates (STUDY).
- On a busy, high-contrast, fine-grained texture the check missed the one seam both reviewers marked clear; it also flagged one strong edge feature (STUDY).
- It compares only two edges; it cannot see an odd-looking repeating pattern (README).
- The study contained no gross seams (ramp, cut crop); the default check caught those only in the tool's own tests (STUDY).
- The 2.0 ratio is a judgement, not a measure of what a person sees (README).

## Study numbers for lenient and fix

These are the full numbers behind the short `--lenient` and `--fix` bullets in the README.

- `--lenient`, from one small study on synthetic images and 36 real tiles: it no longer flagged 9 of 9 tileable stripe images, the one flagged texture among 12 high-frequency ones, or the one flagged tile among the 36 real ones (wrad-02, a false alarm by our reading). But on one set of 24 images (12 with seams) it missed 2 of the 8 seams the default caught, both a one-pixel shift of the image. Small sample, one study, not a rate.
- `--fix`: the result's edges come from two neighbouring columns (rows) inside the original, and the original counts fully at the very middle and not at all at the edges. In one unseeded measurement, 24 of 144 random crops (12 gallery images, 12 crops each, sides 3 to 256 px) still failed the check after `--fix`; five seeded reruns of the same protocol gave 17 to 25 of 144.
