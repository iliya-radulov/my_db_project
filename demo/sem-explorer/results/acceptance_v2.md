# Acceptance criteria v2 for the scale-aware analysis (round 2): fixed BEFORE the fresh grid was run

Written on 29 Nov 2026 and committed before `tools/run_grid.py --grid v2 --analysis r2` was run once. `acceptance_v1.md`, `grid_v1.*` (the record of round 1) and `semexp/analysis_r1.py` (the frozen round-1 analysis that reproduces it) are not edited.

## Status of the data
- **grid_v1 (80 images) has been seen and is a development set from here on.** In round 2 its 48 images with pixel sizes 5, 11 and 22 nm (the larger pixel sizes are refused by the pre-check whatever the image) were used, together with the ten development images of round 1 (microstructure seeds 100 to 109), to diagnose the failures of round 1 and to tune round 2. The result of round 2 can therefore **not** be called held-out on those images.
- **grid_v2 is fresh:** microstructure seed 7, acquisition seed 8 (grid_v1: 1 and 2; development images: 100 to 109), and two microstructure families that were never used in development (M5, M6).

## What changed in the analysis (`semexp/analysis.py`), all decided on development data
- Coarse pass as in round 1 (seeded watershed on the ridge landscape smoothed over 0.1 grain diameters; the grain scale is measured in a first pass).
- **New fine pass:** an over-segmentation on the lightly smoothed landscape (about 1 px) puts the boundaries on the ridge crests; fine regions of the same coarse region are merged, weakest boundary first, unless the shared boundary is significant (mean ridge z-score × √(length / correlation length of the line filter) ≥ `t_split` = 7). It repairs the displacement of the boundaries (the cause of the false alarms at 5 nm/px in round 1) and splits a coarse region where the image supports a boundary (the cause of the lost small grains of broad size distributions).
- `line_frac` 0.2 → 0.16, `t_split` 7, `h_fine` 0.1; status thresholds: median ridge z along the boundaries ≥ 2, share of boundary pixels with z ≥ 2 at least 60 %, **new check:** at most 3 % of the strong line evidence (z ≥ 4) lies away from every drawn boundary (missed boundaries or noise).
- **New display policy** (`display_policy`, `displayed_stats`): size statistics are a "result" only when the status is "determined" ("indicative", to be marked, when low confidence, hidden when not determined); the **alignment is a result only when the status is "determined"** and hidden in every other case (on noisy images round 1 produced alignment numbers of 0.05 to 0.29 for platelets with a true 0.96).
- Two approaches were tried and dropped on development data: hierarchical merging of an over-segmentation from scratch (mean evidence with pseudo-pixels, and the significance score), which over-merged at 22 nm/px and let wrong results through as "determined".
- Result on the development data (58 images, pixel sizes 5, 11, 22 nm): 19 "determined" cases, all 19 meet the accuracy limits of C1, coverage (C4) 0.80, median error 0.3 %. Tuned on these images, so it says nothing about generalisation.

## The grid (`tools/run_grid.py --grid v2`)
Six microstructures (microstructure seed 7, acquisition seed 8, frame 768 × 512 px, supersampling 3, boundary phase 4 nm unless stated): M1 equiaxed 300 nm (size spread 0.15, jitter 0.2); M2 aligned platelets (300 nm, aspect 3, 20°, 10° scatter); M3 irregular (Poisson seeds, size spread 0.3); M4 equiaxed 200 nm with the analysis still expecting 300 nm; **M5 weakly aligned platelets** (300 nm, aspect 2, −35°, 25° scatter); **M6 equiaxed 300 nm with a thick boundary phase** (12 nm). Pixel sizes 5, 11, 22, 44, 88 nm. Qualities (boundary-phase contrast, noise as a fraction of full scale): clean (1.0, 0.01), good (1.0, 0.03), typical (0.5, 0.05), poor (0.25, 0.05). 6 × 5 × 4 = 120 images. Default `Settings`. Truth = the complete grains of the same image. The existing analyzer is run on the same images for comparison.

## The criteria
The limits of C1 to C5 are **unchanged from `acceptance_v1.md`** (not relaxed); C6 is new. "Determined" is the status the tool reports.
- **C1** At least 95 % of the "determined" cases meet all of: |median diameter ratio − 1| ≤ 0.10; |count ratio − 1| ≤ 0.15; |share of grains ≤ 300 nm (number) − truth| ≤ 0.07; alignment: true S ≥ 0.5: |S − S_true| ≤ 0.15 and axis within 7°; true S < 0.3: measured S < 0.3; otherwise |S − S_true| ≤ 0.15.
- **C2** (a) every case whose true median diameter is below 8 pixels is "not_determined"; (b) no "determined" case has |median ratio − 1| > 0.25. No exceptions.
- **C3** For every microstructure and quality with at least two "determined" pixel sizes, largest / smallest median diameter ≤ 1.10.
- **C4** At least 80 % of the clean and good cases whose true median diameter is at least 14 pixels are "determined".
- **C5** Median of |median ratio − 1| over the "determined" cases ≤ 0.05.
- **C6a (display)** In every case whose status is not "determined" the alignment is hidden and the size statistics are not displayed as a result. No exceptions.
- **C6b (display)** Of the cases in which the alignment is displayed as a result, at least 95 % have it within the alignment limits of C1.
Informational: the "low_confidence" cases and how far off they are, the comparison with the existing analyzer and with round 1 on the common cases, the intercept statistic, the time per image.

If a criterion fails it is reported as failed; the analysis is **not** tuned on grid_v2, which becomes a development set at that moment (a round 3 would need another fresh grid).

## Not covered
Real images; fracture surfaces; one boundary-phase model with two thicknesses; the synthetic noise is white-ish with short correlation, not that of a real detector; the noise levels of the "typical" and "poor" qualities may be harsher than real images and the clean/good levels are guesses until real images calibrate them. A pass is a statement about this generator, not about the instrument.
