# Acceptance criteria for the fracture-surface alignment measurement: fixed BEFORE the grid was run

Written on 29 Nov 2026 and committed before `tools/run_fracture_grid.py` was run once.

## What is measured and what is not
- **Measured: the alignment of platelets seen edge-on** (`semexp/fracture.py`, `analyze_fracture`): gradient structure tensor, order parameter S, mean axis direction, with a status (determined / low confidence / not determined) and a display policy (alignment shown as a result only when determined; the direction only when S ≥ 0.3).
- **Not offered: the apparent platelet thickness.** The edge-chord estimate was tried on synthetic images with known truth and is not reliable (`results/fracture_thickness_experiment.txt`: the median chord comes out 0.6 to 2.5 times the true one depending on the thickness, for every setting tried; a spectral estimate is dominated by the bright rims). It is not part of this grid and not reported by the analysis.
- The alignment of the structure tensor is a property of the **texture**; on the development images it runs about 0.1 below the order parameter of the individual platelets (a definition difference, consistent in sign). The criteria allow for it.

## Data
- **Development** (everything the parameters and the status rules were chosen on): 14 synthetic images, microstructure seeds 200 to 213 (aligned platelets at 5.55, 13.87, 27 and 55 nm/px, noise 0.01 to 0.05, scatter 8 to 35°, two round-grain controls). Parameters are the ones of the physical scales (gradient scale 12 nm, window 60 nm), set before; thresholds set on these images: `min_alignment` 0.3, quarter agreement 10° and S ≥ 0.3, `min_px_per_platelet` 3.
- **The real images** (28 files held privately) were looked at for the pixel sizes and the noise level only; no parameter was tuned on them.
- **Fresh grid** (this file): microstructure seeds 300 to 304, acquisition seeds 400 to 404, five families: A1 aligned platelets (cell size 700 nm, aspect 5, 25°, scatter 8°); A2 weaker alignment (700 nm, aspect 3, −40°, scatter 25°); A3 poor alignment (700 nm, aspect 3, 70°, scatter 45°); A4 thick platelets (1100 nm, aspect 5, −10°, scatter 10°); N1 round grains, a negative control. Pixel sizes 5.55, 13.87, 27, 55, 110 nm; noise (fraction of full scale) 0.01, 0.03, 0.05 (the real noise floors measured on the real images lie between 0.004 and 0.03). 5 × 5 × 3 = 75 images, frame 768 × 512 px. The synthetic images are 2-D topographic models of aligned platelets, **cleaner than real fracture surfaces**.
- Truth: the order parameter and the mean direction of the individual platelets (second moments of the label map), as in `stats.py`.

## Criteria (a "case" is one image; "determined" is the status the tool reports)
- **G1 direction.** Among the determined cases with a true S ≥ 0.5 whose direction is displayed, the axis error is at most 5° in at least 95 %.
- **G2 order parameter.** In at least 95 % of the determined cases |S measured − S true| ≤ 0.20.
- **G3 no false alignment.** Among the determined cases with a true S < 0.2 (the round-grain control), the measured S is below 0.3 in at least 95 %.
- **G4 ranking.** Spearman correlation between measured and true S over the determined cases ≥ 0.9.
- **G5 honesty.** Every case whose true median chord across the platelets is below 2.5 pixels is "not_determined". No exceptions.
- **G6 independence of the pixel size.** For every family and noise level with at least two determined pixel sizes, the spread of the measured S ≤ 0.15 and (for the aligned families) the axis directions within 3°.
- **G7 display.** In every case that is not "determined" the alignment and the direction are hidden. No exceptions.
- **G8 coverage.** Of the cases with noise ≤ 0.03 and a true median chord of at least 4 pixels, at least 80 % are "determined".
Informational: the number of low-confidence cases and why, the time per image.
If a criterion fails it is reported as failed and the analysis is not tuned on this grid.

## Limits
Synthetic images only; no check against real fracture surfaces (no references yet); the real images show curved lamellae and mixed textures that the synthetic ones do not have, so more low-confidence results than here are likely. A pass is a statement about this generator.

## Addendum (29 Nov 2026, written after the first run attempt crashed and before any verdict existed)
The first run of `tools/run_fracture_grid.py` crashed in family A4 (thick platelets) at the finest pixel sizes before it wrote any result: the frame (about 3 to 4 µm) is smaller than the platelets (about 3.4 µm long), so there is **no complete platelet** and the truth of the alignment is undefined. Before the crash the per-case lines of the families A1, A2 and A3 and part of A4's had been printed and seen. The runner now **excludes such images** (fewer than 5 complete platelets in the frame: truth undefined), lists them in the result, and evaluates the criteria on the rest. The criteria, their limits and the other data are unchanged.
