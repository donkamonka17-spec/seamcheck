# seamcheck on 36 published "seamless" textures

A small measurement, not a benchmark. The question: do textures that their publishers call seamless or tileable pass seamcheck, and does seamcheck agree with a reviewer looking at them?

## Method

- 36 PNG files from 3 public GitHub repositories whose files carry an open licence (Unlicense or CC0 by the licence file in each repository) and whose description or README calls the textures seamless or tileable. Each row below gives the repository, the path and the commit it was fetched at. The images are not copied into this repository; fetch them from the source.
- `python3 seamcheck.py FILE` with default options (ratio 2.0), version at the time of writing (v0.1.2).
- Independently of those numbers, two reviewers each looked at the images shifted by half their size with wrap-around (`--preview` style), nine to a sheet at about 300 px per image, and marked whether a seam shows in the middle: none, faint or clear. They had not seen seamcheck's output. One file (wrad-02) was also looked at as a 2x2 repetition.
- Only 3 repositories were found that met the licence and wording bar; the sample is small and hand-picked, not random. Several repositories were left out because their licence was missing, non-open or recently changed, or because they were mirrors of others' files without the original licence. The `three-*` files come from a repository that redistributes another site's CC0 textures; its own licence file says CC0. The four `three-*` files are height maps (grey), not colour textures; the `spex-*` repository states no source for its textures.

## Results

- seamcheck: 35 of 36 pass, 1 fails (wrad-02, top/bottom).
- Reviewers agreed on "no seam" for 30 files (29 that seamcheck passes, and wrad-02, which seamcheck fails). In the 2x2 repetition of wrad-02 the join is not visible: the brick courses and mortar lines run through the middle. So that failure looks like a false alarm, probably a strong horizontal feature at the edge compared with a smooth interior.
- Both reviewers marked `wrad-12` as a clear seam, and seamcheck passes it: its seam difference (12.6 and 15.3) is below the ordinary neighbour differences of that busy texture, so the ratio test probably cannot see it. Looking at the half-shifted view of `wrad-12` afterwards, the flaw is not a step between neighbouring pixels but a horizontal band in the middle where the pattern looks soft and speckled, which could be read as ghosting from a blend (the original has speckled zones at both its top and bottom edges, so part of it may be real picture content); this is one reading of one picture, not confirmed. A quick attempt to detect it as a dip in local detail near the edges (edge-band gradient energy against the median) did not separate it from files that looked fine (`wrad-06` dips more on both axes and `wrad-14` on one), so no better test is offered here. One reviewer marked `wrad-07` clear and the other faint; seamcheck passes it. Four more files (spex-08, spex-09, wrad-03, wrad-09) were marked faint by both; three of these (spex-09, wrad-03, wrad-09) may be features of the picture, not seams.
- Counting a file as "has a seam" if both reviewers marked it clear: seamcheck missed 1 of 1, and its one failure was not a seam to the reviewers. With 36 files this says only that the default test can miss a seam in a high-contrast, fine-grained texture and can flag a strong edge feature; it does not measure rates.

What this means for use: the default check is a quick first filter and caught the gross seams in its own tests (a ramp, a cut crop); this study did not include any. It does not replace looking at `--preview`, especially for busy textures.

## Table

| id | repo and path (commit) | seamcheck | numbers (seam mean vs limit) | reviewer A | reviewer B |
|---|---|---|---|---|---|
| spex-01 | Spex130/OpenSeamlessTextureRepo `CreatureAssets_LiveNormal/BabyCowFur_Albedo.png` (bba133a) | tiles | seam mean 9.78 max 47, limit 18.93 / seam mean 5.32 max 30, limit 11.02 | none | none |
| spex-02 | Spex130/OpenSeamlessTextureRepo `CreatureAssets_LiveNormal/ScruffyHair001_Albedo.png` (bba133a) | tiles | seam mean 6.17 max 41, limit 15.07 / seam mean 3.98 max 32, limit 7.61 | none | none |
| spex-03 | Spex130/OpenSeamlessTextureRepo `Fabric_LiveNormal/FBA_Carpet001_Albedo.png` (bba133a) | tiles | seam mean 5.05 max 32, limit 8.94 / seam mean 6.26 max 40, limit 14.25 | none | none |
| spex-04 | Spex130/OpenSeamlessTextureRepo `Fabric_LiveNormal/Napkin_Albedo.png` (bba133a) | tiles | seam mean 2.09 max 16, limit 5.25 / seam mean 2.76 max 21, limit 5.61 | none | none |
| spex-05 | Spex130/OpenSeamlessTextureRepo `Fabric_LiveNormal/Tweed_Brown_Albedo.png` (bba133a) | tiles | seam mean 5.30 max 34, limit 13.27 / seam mean 4.50 max 27, limit 9.67 | none | none |
| spex-06 | Spex130/OpenSeamlessTextureRepo `Food_LiveNormal/Beans_Albedo.png` (bba133a) | tiles | seam mean 4.20 max 85, limit 8.81 / seam mean 3.93 max 85, limit 8.22 | none | none |
| spex-07 | Spex130/OpenSeamlessTextureRepo `LumberWood_LiveNormal/WoodDoor_Stairwell_Albedo.png` (bba133a) | tiles | seam mean 2.11 max 12, limit 6.84 / seam mean 1.99 max 29, limit 5.02 | none | none |
| spex-08 | Spex130/OpenSeamlessTextureRepo `Metals_LiveNormal/MetalEngraving1_Albedo.png` (bba133a) | tiles | seam mean 4.28 max 32, limit 7.69 / seam mean 3.91 max 35, limit 7.04 | faint | faint |
| spex-09 | Spex130/OpenSeamlessTextureRepo `Metals_LiveNormal/metalbeltloops_Albedo.png` (bba133a) | tiles | seam mean 1.23 max 14, limit 7.21 / seam mean 1.68 max 22, limit 6.52 | faint | faint |
| spex-10 | Spex130/OpenSeamlessTextureRepo `Misc_LiveNormal/LightCells_Albedo.png` (bba133a) | tiles | seam mean 4.45 max 24, limit 9.69 / seam mean 4.58 max 27, limit 7.76 | none | none |
| spex-11 | Spex130/OpenSeamlessTextureRepo `Nature_LiveNormal/Clovers_Albedo.png` (bba133a) | tiles | seam mean 5.52 max 69, limit 8.66 / seam mean 4.30 max 36, limit 8.57 | none | none |
| spex-12 | Spex130/OpenSeamlessTextureRepo `Nature_LiveNormal/Gen_Bark_Albedo.png` (bba133a) | tiles | seam mean 15.80 max 89, limit 27.71 / seam mean 10.49 max 52, limit 18.04 | none | none |
| spex-13 | Spex130/OpenSeamlessTextureRepo `Nature_LiveNormal/PineCone_Albedo.png` (bba133a) | tiles | seam mean 3.82 max 32, limit 8.34 / seam mean 4.72 max 29, limit 9.28 | none | none |
| spex-14 | Spex130/OpenSeamlessTextureRepo `Nature_LiveNormal/WoodShell_Albedo.png` (bba133a) | tiles | seam mean 7.31 max 51, limit 11.19 / seam mean 5.12 max 46, limit 9.71 | none | none |
| spex-15 | Spex130/OpenSeamlessTextureRepo `Stone_Concrete_LiveNormal/CobbleRough001_Albedo.png` (bba133a) | tiles | seam mean 2.73 max 26, limit 7.70 / seam mean 2.86 max 24, limit 6.74 | none | none |
| spex-16 | Spex130/OpenSeamlessTextureRepo `Stone_Concrete_LiveNormal/Gen_Mossrock_Albedo.png` (bba133a) | tiles | seam mean 14.53 max 61, limit 18.67 / seam mean 13.86 max 59, limit 19.77 | none | none |
| wrad-01 | wwwriks/wrad-textures `seamless/ash.png` (8b8ae35) | tiles | seam mean 15.89 max 163, limit 20.67 / seam mean 11.17 max 177, limit 18.76 | none | none |
| wrad-02 | wwwriks/wrad-textures `seamless/bricks1.png` (8b8ae35) | SEAM | seam mean 3.43 max 58, limit 8.62 / seam mean 15.13 max 120, limit 13.45 SEAM | none | none |
| wrad-03 | wwwriks/wrad-textures `seamless/concrete1.png` (8b8ae35) | tiles | seam mean 1.80 max 17, limit 10.85 / seam mean 1.80 max 10, limit 10.12 | faint | faint |
| wrad-04 | wwwriks/wrad-textures `seamless/dirt1.png` (8b8ae35) | tiles | seam mean 52.73 max 238, limit 90.93 / seam mean 49.65 max 232, limit 92.84 | none | none |
| wrad-05 | wwwriks/wrad-textures `seamless/grass1.png` (8b8ae35) | tiles | seam mean 36.68 max 167, limit 68.53 / seam mean 37.84 max 177, limit 72.83 | none | none |
| wrad-06 | wwwriks/wrad-textures `seamless/metal1.png` (8b8ae35) | tiles | seam mean 1.39 max 8, limit 7.55 / seam mean 1.56 max 12, limit 7.29 | none | none |
| wrad-07 | wwwriks/wrad-textures `seamless/planks1.png` (8b8ae35) | tiles | seam mean 2.86 max 35, limit 13.85 / seam mean 3.34 max 39, limit 6.67 | faint | clear |
| wrad-08 | wwwriks/wrad-textures `seamless/rocks1.png` (8b8ae35) | tiles | seam mean 9.32 max 143, limit 18.47 / seam mean 8.60 max 76, limit 21.19 | none | none |
| wrad-09 | wwwriks/wrad-textures `seamless/rust1.png` (8b8ae35) | tiles | seam mean 6.54 max 47, limit 14.66 / seam mean 7.08 max 76, limit 13.55 | faint | faint |
| wrad-10 | wwwriks/wrad-textures `seamless/sand1.png` (8b8ae35) | tiles | seam mean 5.12 max 31, limit 24.84 / seam mean 5.05 max 26, limit 24.04 | none | none |
| wrad-11 | wwwriks/wrad-textures `seamless/stone1.png` (8b8ae35) | tiles | seam mean 23.15 max 109, limit 45.87 / seam mean 23.81 max 105, limit 51.67 | none | none |
| wrad-12 | wwwriks/wrad-textures `seamless/rug1.png` (8b8ae35) | tiles | seam mean 12.59 max 106, limit 31.22 / seam mean 15.30 max 141, limit 32.47 | clear | clear |
| wrad-13 | wwwriks/wrad-textures `seamless/street2.png` (8b8ae35) | tiles | seam mean 28.23 max 197, limit 50.83 / seam mean 22.45 max 139, limit 47.70 | none | none |
| wrad-14 | wwwriks/wrad-textures `seamless/insulation.png` (8b8ae35) | tiles | seam mean 3.54 max 91, limit 6.24 / seam mean 3.39 max 66, limit 6.48 | none | none |
| wrad-15 | wwwriks/wrad-textures `seamless/fruit1.png` (8b8ae35) | tiles | seam mean 3.88 max 120, limit 7.14 / seam mean 2.80 max 60, limit 7.11 | none | none |
| wrad-16 | wwwriks/wrad-textures `seamless/sky1.png` (8b8ae35) | tiles | seam mean 1.02 max 7, limit 2.00 / seam mean 1.35 max 7, limit 2.03 | none | none |
| three-01 | sylvainpolletvillard/threejs-3d-materials `lib/assets/textures/Ground_Dirt_007/Ground_Dirt_007_height.png` (f4fe516) | tiles | seam mean 1.98 max 12, limit 3.75 / seam mean 1.84 max 10, limit 3.79 | none | none |
| three-02 | sylvainpolletvillard/threejs-3d-materials `lib/assets/textures/Pebbles_025/Pebbles_025_Height.png` (f4fe516) | tiles | seam mean 2.04 max 10, limit 4.63 / seam mean 2.53 max 10, limit 4.74 | none | none |
| three-03 | sylvainpolletvillard/threejs-3d-materials `lib/assets/textures/Sci-Fi_Wall_014/Sci-Fi_Wall_014_height.png` (f4fe516) | tiles | seam mean 0.14 max 3, limit 2.00 / seam mean 0.38 max 4, limit 2.00 | none | none |
| three-04 | sylvainpolletvillard/threejs-3d-materials `lib/assets/textures/Wood_027/Wood_027_height.png` (f4fe516) | tiles | seam mean 1.61 max 14, limit 3.68 / seam mean 0.56 max 4, limit 2.00 | none | none |

Reviewer columns: none / faint / clear seam in the half-shifted view. "Numbers" are seamcheck's left/right then top/bottom lines (mean seam difference, max, limit).

## Reproduce

For one row: fetch the file at the given commit (for example with `gh api repos/OWNER/REPO/contents/PATH?ref=COMMIT`), then run `python3 seamcheck.py FILE` and `python3 seamcheck.py FILE --preview shifted.png`. The half-shifted view is what the reviewers looked at. The reviewers' marks are judgements; they are listed per file above, not hidden in totals.
