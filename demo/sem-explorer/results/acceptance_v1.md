# Acceptance criteria for the scale-aware analysis: fixed BEFORE the held-out grid was run

Written on 29 Nov 2026 and committed before `tools/run_grid.py` was run once. The analysis (`semexp/analysis.py`) was developed on ten development images (microstructure seeds 100 to 109; pixel sizes 5, 11, 22 nm; qualities clean, good, typical, poor; one platelet case per quality family) with three free parameters (`h_frac` 0.25, `line_frac` 0.2, `smooth_frac` 0.1) chosen on those images only, and the status thresholds (`min_boundary_snr` 2, `min_boundary_support` 0.6, `min_px_per_grain` 10, `min_grains` 30) set by judgement. The held-out grid uses other seeds.

## The grid (`tools/run_grid.py`)
Four microstructures, each with microstructure seed 1 and acquisition seed 2, frame 768 × 512 px, supersampling 3:
- M1 equiaxed grains, 300 nm, size spread 0.15, regular seeds (jitter 0.2);
- M2 aligned platelets, 300 nm, aspect ratio 3, long axes at 20° with 10° scatter;
- M3 equiaxed, 300 nm, irregular (Poisson seeds, size spread 0.3);
- M4 equiaxed, **200 nm** (the analysis is still told to expect 300 nm: a wrong prior).
Five pixel sizes: 5, 11, 22, 44, 88 nm. Four image qualities (boundary-phase contrast, pixel noise as a fraction of full scale): clean (1.0, 0.01), good (1.0, 0.03), typical (0.5, 0.05), poor (0.25, 0.05). 4 × 5 × 4 = 80 images. Boundary phase 4 nm. Default `Settings` (expected and target grain size 300 nm).
Truth = the complete grains (not cut by the frame) of the same image, from the generator. The existing analyzer (`legacy/`, default settings) is run on the same images for comparison.

## The criteria
Applied to the new analysis; "determined" is the status the tool itself reports.
- **C1 Accuracy where it claims to know.** At least 95 % of the "determined" cases meet all of: |median diameter ratio − 1| ≤ 0.10; |count ratio − 1| ≤ 0.15; |share of grains ≤ 300 nm (by number) − truth| ≤ 0.07; alignment: if the true S ≥ 0.5, |S − S_true| ≤ 0.15 and the axis direction within 7°; if the true S < 0.3, the measured S < 0.3 (no false alignment); between 0.3 and 0.5, |S − S_true| ≤ 0.15. Every violation is listed.
- **C2 Honesty where it cannot know.** (a) Every case whose true median diameter is below 8 pixels has status "not_determined" (no exceptions). (b) No "determined" case has |median ratio − 1| > 0.25 (no exceptions).
- **C3 Independence of the magnification.** For every microstructure and quality with at least two "determined" pixel sizes, the largest median diameter divided by the smallest is at most 1.10.
- **C4 Coverage (a goal).** For the clean and good qualities, at least 80 % of the cases whose true median diameter is at least 14 pixels are "determined".
- **C5 Error of the determined results.** The median of |median ratio − 1| over the "determined" cases is at most 0.05.
Informational, no pass/fail: the numbers of the "low_confidence" cases and how far off they are, the comparison with the existing analyzer on the same images, the intercept statistic (axis direction against the truth for the platelets), the time per image.

## Not covered
Real images; fracture surfaces; one boundary-phase model and one boundary thickness; the synthetic noise is white-ish with short correlation, not the noise of a real detector; the noise levels of the "typical" and "poor" qualities may be harsher than real images (the legacy code describes real images with a standard deviation of about 5 grey levels in total), and the clean/good levels are guesses until real images are used to calibrate them. A pass on this grid is a statement about this generator, not about the instrument.
