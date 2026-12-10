# What seamcheck is for, and what it is not

Seamcheck is a quick first look at a texture that is meant to repeat, before you tile it across a surface. Treat it as a cheap filter, not a gate. The worst news first.

A pass does not mean the tile looks good. It means only that nothing jumps unusually at the join. It misses a one-pixel shift: the default and lenient modes passed all 10 shifted test tiles. It misses faint lines: on a noisy tile, a line up to 8 grey levels strong passed at every strength tried, in 160 synthetic runs. On 12 generated seams, the default check missed 5, nearly half.

## How it decides

It measures how much the picture changes across the wrap-around join (the seam mean) and how much it changes between ordinary neighbouring lines inside the image (the interior mean), both on a 0 to 255 scale. The limit is the interior mean times 2.0, and never less than 2 grey levels. A seam mean above the limit prints DOES NOT TILE.

Three modes change the rule. Exact demands identical edges. Lenient compares the seam only with the non-zero steps inside the image, which stops regular stripes being flagged but can miss small seams. Preview saves the image shifted by half its size, so a seam shows in the middle where you can look at it (the separate annotate option marks the join lines).

## What it is

One Python file that needs Pillow. It can run over a folder or as a commit check. It exits 0 for a pass, 1 for a seam and 2 when it cannot run. An 8000 by 8000 noise image took about 1.4 seconds and 280 MB, on one machine and one image, so take the speed as a rough hint.

## What it catches

A loud cut: on the bundled bad tile the seam mean is 84.67 against an interior mean of 0.67. A pipeline step that shifted an edge: in a worked example, the first failing file named the culprit. A hard JPEG save: at quality 5, seam means of 46 to 64 were flagged against limits near 21, on one tile. In exact mode, all 70 one-pixel-shifted copies of the test tiles failed, but that mode also fails good tiles whose edge columns are merely close.

## What else it misses

Damaged generated textured tiles, slid by 8 or 16 pixels, were flagged only 10 of 24 and 14 of 24 times. A 2-level seam always passes, because of the floor. A 3-level line was flagged on a near-smooth synthetic tile, but on ten mirror-tiled downscaled tiles (whose own seamlessness is unverified) even 4 levels flagged only one. A seam in the middle of the image is invisible to it, so use preview, or tile the image 2 by 2 and look. Scaled-down copies can pass: 21 of 24 scaled-down copies of a defective generated tile printed TILES, so check the full-size file. Seams made at display time, when the graphics card blends neighbouring pixels or bleeds across a packed sheet of textures, are not in the file, so no file check can find them. On 40 real-photo crops made to have a seam, 25 were flagged. We do not know why the rest slipped through.

## What it flags wrongly

A tile that does tile can be flagged when a sharp pattern edge lands on the join: 2 of 16 generated brick tiles and 5 of 16 stripe or checker tiles. Lenient removes some such flags but can hide real seams; it flagged none of 10 one-pixel shifts. A plank photo with a gap line across the join was flagged yet looked fine tiled, by one reviewer's judgment on one image. Very smooth images, and JPEG copies of them, can print DOES NOT TILE for a step of only a few levels.

## What a pass leaves open

A cross-faded repair (a blend with a shifted copy) passed while still showing steps and ghosting in the middle. One earlier run on 36 textures sold as seamless, judged by two reviewers, gave 35 passes, one missed seam and one false flag; the images were not kept and it was not repeated, so we do not count it as established. Maps that describe surface bumps and shine are less tested: one small test flagged 7 of 18 and could not be re-run. We know nothing yet about how people outside use it.

## Using it sensibly

Treat a flag as a reason to look, and a pass as no unusual jump at the edge. Tile the image 2 by 2 and let your eyes settle disagreements, on the full-size file.
