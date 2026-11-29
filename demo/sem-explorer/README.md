# SEM Explorer (demo): grain size and alignment from SEM images, validated on synthetic images with known truth

**Status (29 Nov 2026).** Step 1: synthetic images with an exact ground truth, the grain statistics, and a baseline of the **existing** grain analyzer. Step 2, round 1 (merged): a scale-aware analysis measured on a held-out grid against criteria fixed before the run; two of five criteria failed. Step 2, round 2: the analysis improved on development data and measured on a **fresh** grid against new criteria fixed before the run; **six of eight criteria passed, two failed** (see the end). Fracture surfaces: alignment measured, thickness not measurable automatically; for the thickness an **interactive tool** (operator-confirmed edges) was built and validated with simulated operators (all five criteria passed on a fresh set; a real operator has not been tested). A second step added the **length mode** (lines along the platelets) and repeated the validation at the real platelet size: **three of the twelve criteria failed** (below), and the line intercept turned out **not to be the platelet length** (0.56 to 0.71 of it in the model), so its shares are not the share of platelets. A third mode, **grain by grain** (each platelet marked tip to tip at random points), measures the platelets themselves and was validated with simulated operators on a fresh set: **all six criteria passed** (see the end of the tool section; a real operator has not been tested). Nothing here changes the main pipeline; **no real images** are in this repository.

Goal of the whole work: reliable **grain size** (target for the hot-deformed magnets: below 300 nm), how many grains stay in the target range, and whether the grains are **aligned** (platelets with parallel planes), from BSE images taken at **any magnification**. The first version of the analysis must be scale-aware: its parameters in physical units, and an honest "not determined" when the grains cannot be resolved. The existing analyzer works at one magnification only; this step measures that.

## Contents

| | |
|---|---|
| `semexp/synthetic.py` | generator: BSE-like micrograph of a polycrystal with a bright boundary phase, databar footer with scale bar, and the exact truth |
| `semexp/stats.py` | grain statistics (size, share in range, shape, alignment): **the same definitions for the truth and for a measurement** |
| `semexp/analysis.py` | **the scale-aware analysis** (round 2; `analysis_r1.py` is the frozen round-1 version that reproduces `results/grid_v1.*`) |
| `semexp/regions.py` | per-grain measures from a label map (second moments), shared by truth and measurement |
| `semexp/fracture.py`, `semexp/fracture_synth.py` | **fracture surfaces**: alignment of platelets by the structure tensor, and the synthetic topographic images with truth it is validated on |
| `semexp/metadata.py` | pixel size and acquisition data **from the image file itself** (Zeiss, Tescan, FEI-style; see below) |
| `semexp/alignmap.py`, `tools/align_map_overlay.py`, `tools/validate_region_map.py` | the **aligned area fraction** (the share of the area in which the platelets are parallel to the dominant direction of the image) and the **region map** (aligned / other direction / isotropic / no texture), a tool that draws them over an image, and the validation of the region map |
| `semexp/grains.py`, `semexp/grains_ui/` | the **grain-by-grain mode**: random points, the operator marks each platelet tip to tip and side to side; shares by area and by number; the page |
| `semexp/thickness.py`, `semexp/thickness_server.py`, `semexp/thickness_ui/` | **interactive thickness tool**: sampling lines, edge proposals, operator-confirmed edges, edge-corrected statistics, record; local server and page |
| `tools/thickness_tool.py`, `tools/validate_thickness_tool.py`, `tools/validate_modes_real_size.py`, `tools/validate_grain_mode.py`, `tools/validate_aligned_area.py` | start the tool on an image (`--mode along` or `across`); the simulated-operator validations (coarse platelets; real platelet size, both modes) |
| `semexp/baseline.py` | runs the existing analyzer on a synthetic image |
| `legacy/` | the existing analyzer, copied unchanged (provenance and SHA-256 in `legacy/README.md`) |
| `tools/make_case.py` | write one synthetic image (TIFF) and its truth (JSON) |
| `tools/run_baseline.py`, `tools/diagnose_markers.py` | the baseline run and the diagnostic behind its explanation |
| `tools/run_grid.py` | the held-out grid and the criteria of step 2 |
| `tests/` | 75 tests (`python -m pytest tests`, about 110 s; the browser test needs node with playwright and is skipped without it) |
| `results/` | baseline and grid results (`grid_v1.*` round 1, `grid_v2.*` round 2), `acceptance_v1.md`, `acceptance_v2.md` and `acceptance_fracture_v1.md`, `acceptance_thickness_tool_v1.md`, `_v2.md`, `acceptance_modes_real_size_v1.md`, `acceptance_grain_mode_v1.md` and `acceptance_aligned_area_v1.md` (the criteria, each written before its grid was run), `dev_sweeps.txt`, two example images with their truth |

```bash
cd demo/sem-explorer
pip install -r requirements.txt
python -m pytest tests                       # about 30 s
python tools/make_case.py --out case --grain 300 --pixel 11 --aspect 3 --orientation 20 --scatter 10
python tools/run_baseline.py --out results/baseline_v1     # about 6 min
```

## The synthetic images

![round grains](results/example_round.png) ![aligned platelets](results/example_aligned.png)

Left: equiaxed grains. Right: platelets, aspect ratio 3, long axes at 20° with 10° scatter. Both 300 nm mean grain, 11 nm/pixel, 4 nm bright boundary phase (crops of 512×384 px; the full images are 1024×704 plus a 64-row databar).

* **Microstructure** (a function of the physical position in nm, so one microstructure can be imaged at any pixel size): a multiplicatively weighted anisotropic Voronoi tessellation. Controls: mean grain size (the equivalent circular diameter of the mean grain, kept for any aspect ratio), aspect ratio, mean direction and per-grain scatter of the long axes, size spread, regularity (jitter of a hexagonal lattice, or Poisson seeds), boundary-phase thickness. Each grain is one connected region (pieces of a split cell are merged into the neighbour).
* **BSE contrast**: grain interior at one grey level plus a small per-grain offset (orientation contrast), bright boundary phase; the beam as a Gaussian blur; block averaging to the pixel size; slow shading; correlated noise; 8 bit; a databar footer with text and a scale bar, which the existing footer detection finds (tested).
* **Truth**: the connected regions of a label map sampled 4 times finer than the pixels; second moments give each grain's area, major and minor axis and orientation. Grains cut by the frame are left out of the "complete grains" statistics. The truth does not change with the sampling by more than 3 % (tested), and the same microstructure imaged at two pixel sizes gives the same truth within 4 % (median diameter) and 6 % (count) (tested).

**What it does not cover (stated, not hidden):** a 2-D section with convex-ish cells (real grains and platelets are not Voronoi cells); one boundary-phase model; no charging, drift, scan distortion or detector saturation; no fracture surface (BSE on a fracture surface, where the contrast changes with the distance, is a later step); no magnetic-domain contrast. The images are therefore easier than real ones in some ways and not in others. They show the mechanics and how the error depends on scale and quality, **not** the performance on real images; real images come as a separate check. The overall contrast of the synthetic images (standard deviation 12 to 15 grey levels) is not lower than that of the real images described in the legacy code (about 5).

## The statistics (working definitions, for review)

Sizes in nm; `ecd` = equivalent circular diameter. For a set of grains (`semexp/stats.py`): number, median/mean/D10/D90 and coefficient of variation of `ecd`, the area-weighted median, the **share of grains at or below the target size** (by number and by area; default 300 nm) and inside a window [low, high] if one is given, the median aspect ratio, and the **alignment**: with weights w = 1 − minor/major (a round grain has no direction), S = |Σ w·exp(2iθ)| / Σ w (0 = no preferred axis, 1 = all long axes parallel), the mean axis direction and the angular spread (circular standard deviation of the doubled angle, halved). Orientation θ: major-axis direction from +x counter-clockwise with y up; an axis, not a direction. Everything is "not determined" (with the reason) below 30 grains, and alignment also when the grains are nearly round.

Truth of the two examples (complete grains):

| | n | median ecd (nm) | D10–D90 (nm) | share ≤ 300 nm (number / area) | aspect | alignment S | axis (°) | spread (°) |
|---|---|---|---|---|---|---|---|---|
| round | 1139 | 297 | 241–354 | 0.53 / 0.41 | 1.28 | 0.03 | – | – |
| aligned platelets (spec: 3, 20°, 10°) | 1134 | 295 | 238–355 | 0.54 / 0.42 | 2.95 | 0.96 | 19.8 | 8.3 |

## Baseline: the existing analyzer on the same microstructure at different magnifications

One microstructure (300 nm grains, 4 nm boundary phase) imaged at five pixel sizes and three image qualities (good: boundary contrast 1.0, noise 0.03; typical: 0.5, 0.05; poor: 0.25, 0.05). The analyzer is `analyze_sem_grains` with its default settings (the defaults the interactive tool starts with, where the operator can change them per image), the pixel size given as the metadata would give it; unlike the interactive tool's default it includes the grains cut by the frame. "Best of sweep" is the best of 8 settings of `dist_thresh` × `dilate_iter` **chosen with the truth**, so it is headroom, not something a user could reach; other settings (Canny percentiles, `min_area_px`) were not varied. Full table: `results/baseline_v1.md`, data: `results/baseline_v1.json`.

![measured / true median diameter](results/baseline_v1.png)

| pixels across a grain | pixel size | default: measured / true median diameter (good, typical, poor) | best of sweep (good, typical, poor) |
|---|---|---|---|
| 60 | 5 nm | 0.27, 0.17, 0.17 | 0.96, 0.20, 0.19 |
| 27 | 11 nm | 0.38, 0.36, 0.36 | 0.91, 0.43, 0.43 |
| 14 | 22 nm | 0.77, not determined (8 grains), 0.73 | 0.87, 0.91, 0.90 |
| 6.8 | 44 nm | not determined (25 grains), 1.39, 1.42 | 1.32, 1.39, 1.42 |
| 3.4 | 88 nm | 2.93, 2.79, 2.91 | 2.93, 2.79, 2.91 |

What it shows:

1. **The result depends on the scale, not only on the grains.** The same grains are measured at 0.17–0.38 of their size at 27–60 px per grain, at about 0.75 at 14 px per grain, and at 1.4–2.9 times their size at 7 px or fewer. The right answer appears only near 12 px per grain (about 25 nm/pixel for 300 nm grains), where the fixed pixel-based settings happen to fit. This is the one-magnification behaviour that stopped the earlier work, now as numbers.
2. **The number of grains found is a small part of the true number** (for example 209 of 1139 at 11 nm/pixel, 25 to 111 of 19 000 to 78 000 at 44 and 88 nm/pixel), and no warning says so.
3. **Why, at high magnification** (`results/diagnose_markers.txt`, clean image, 11 nm/pixel): with the default `dist_thresh` = 0.5 the watershed regions are only the **cores** of the grains (median 21 px² against 562 px² for the true grain); the pixel-based minimum area (`min_area_px` = 50) then deletes 79 % of them and the median of the largest cores that remain gives a diameter of 106 nm. With `dist_thresh` = 0.15 the regions are nearly whole grains (median 489 px², diameter 275 nm against 294 nm). On the good images a lower threshold recovers the size (0.87–0.96) at 14–60 px per grain; on the typical and poor images no setting of the sweep gets beyond 0.43 at 27–60 px per grain.
4. **At 7 px per grain or fewer, no setting recovers the size:** the grains cannot be resolved and the analyzer measures merged blobs. A scale-aware version has to say "not resolvable" there instead of giving a number.

Limits of this baseline: one microstructure, one seed, equiaxed grains; synthetic images only. It shows that the default call is not scale-aware and by how much; it does not say how the analyzer performs on real images.

## Step 2, round 1: the scale-aware analysis as merged in PR #58 (frozen as `semexp/analysis_r1.py`)

This section and the grid-v1 result describe **round 1**; `semexp/analysis.py` has since been replaced by round 2 (below). The API is the same.

```python
from semexp.analysis import analyze, analyze_file, Settings
m = analyze(micrograph_u8, pixel_nm=11.0, settings=Settings(expected_grain_nm=300, target_nm=300))
m.status      # "determined" | "low_confidence" | "not_determined"
m.reasons     # why, in words (for example: "grains of 300 nm are only 3.4 px across at 88 nm/px; ... a pixel size of at most 30 nm")
m.stats       # grain_stats: n, median/D10/D90, share <= target, aspect, alignment S, axis direction ... (numbers withheld when not determined)
```

**Every length is in nm** and converted with the pixel size (the user's expected and target grain size, the minimum grain, the beam resolution = the width of a boundary line); the only fixed pixel number is the floor of the line scale (a boundary cannot be narrower than about one pixel). The grain scale of the segmentation is the one **measured** in a first pass, not a prior. Steps (scikit-image, SciPy, OpenCV): flatten the slow shading; oriented line-filter bank (second derivative of a Gaussian across the boundary, a Gaussian along it, 12 orientations; an isotropic Sato filter with the first, less smoothed version of the pipeline over-segmented the noisy development images 1.5 to 9 times, and so did the oriented bank until the smoothing of the landscape and the line scale were enlarged in the sweep; the Sato filter was not re-run with the final parameters, so the contribution of the oriented bank is not isolated); robust z-score; seeds = h-minima of the smoothed ridge landscape; seeded watershed on it (boundaries run along the ridge crests); per grain area, axes and orientation from second moments (the same code as the truth). **Status:** `not_determined` before measuring when the expected grain is fewer than 10 pixels across (the message gives the largest usable pixel size), and after measuring when fewer than 30 grains are found or the measured grains are fewer than 10 pixels across; `low_confidence` (numbers given, flagged) when the drawn boundaries have too little evidence in the image (median ridge z-score along them below 2, or fewer than 60 % of their pixels with z ≥ 2). The mean intercept length and its anisotropy (ASTM E112 / E1382 idea, test lines at 12 angles) are reported as a second statistic of the same segmentation; **they are not an independent measurement and not part of the status** (the plan said they would be; two statistics of one segmentation do not check each other). On the clean and good platelet images of the grid its axis is within 2.5° to 6.5° of the truth (a few degrees below the axis from the second moments).

Three free parameters (`h_frac` 0.25, `line_frac` 0.2, `smooth_frac` 0.1) were tuned on ten **development** images (microstructure seeds 100 to 109; `results/dev_sweeps.txt`); the status thresholds were set by judgement. Time: about 0.5 s per 768 × 512 image.

### Result on the held-out grid, against criteria fixed beforehand

`results/acceptance_v1.md` (committed before the grid was run) defines 80 images: 4 microstructures (equiaxed 300 nm; aligned platelets; irregular broad size distribution; 200 nm grains with the analysis still expecting 300 nm) × 5 pixel sizes (5 to 88 nm) × 4 image qualities (clean, good, typical, poor), other seeds than the development images. Full table: `results/grid_v1.md`; data and the evaluation: `results/grid_v1.json`.

![held-out grid](results/grid_v1.png)

| criterion | result |
|---|---|
| C1 accuracy of the "determined" cases (≥ 95 % meet all limits: median within 10 %, count within 15 %, share ≤ 300 nm within 0.07, alignment) | **FAIL: 11 of 14 (79 %)** |
| C2a every case with the true grain below 8 px is refused | pass (32 of 32; the existing analyzer gave a number in 14 of them) |
| C2b no "determined" case off by more than 25 % | pass |
| C3 same microstructure at several pixel sizes: spread of the "determined" medians ≤ 1.10 | pass (1.01 to 1.07) |
| C4 coverage: ≥ 80 % of the clean/good cases with the true grain ≥ 14 px are "determined" | **FAIL: 12 of 16 (75 %)** |
| C5 median error of the "determined" cases ≤ 0.05 | pass (0.005) |

Where the grains are at least 14 pixels across (32 images): the 12 "determined" cases have a median error of 0.5 % in the median diameter (largest 8 %); the 20 "low confidence" cases have a median error of 10 % (half within 10 %, 80 % within 25 %, largest 47 %); the existing analyzer gave a number in 20 of the 32 with a median error of 76 % and none within 25 %. Below 8 pixels across the new analysis refuses every case. On the typical and poor qualities nothing is "determined", the sizes are still mostly within 25 %, but **the alignment value is wrong** (platelets with a true S of 0.96 read 0.05 to 0.29): these images carry too little boundary signal for it.

**What failed, and why (checked on the data, not yet fixed):**
- *C1.* The three violations: M2 clean 5 nm (count 0.81, share 0.44 against 0.53), M3 clean 22 nm (share 0.55 against 0.62), M3 good 11 nm (count 0.85, share 0.56 against 0.63). In all 14 "determined" cases the **median diameter is within 9 %**; what is missed is the **smallest grains of a broad size distribution**: in M3 (clean, 11 nm) the truth has 43 grains below 100 nm and 58 between 100 and 150 nm, the analysis finds 0 and 17; from 150 nm up the counts agree (72 against 85, 216 against 200, 150 against 153, 79 against 72). Grains smaller than about half the mean size are merged by the smoothing of the ridge landscape (`smooth_frac` is a fraction of the mean grain). The share of grains ≤ 300 nm is therefore underestimated by up to 0.07 on a broad distribution; for narrow distributions (M1, M2, M4) the loss is negligible.
- *C4.* The four missing cases are the "good" images at 5 nm/pixel (all four microstructures), flagged "low confidence" although their medians are within 13 %. The evidence check is too strict at fine pixel sizes: the landscape is smoothed over 6 px there, which moves the drawn boundary 1 to 2 px off the ridge crest; on M1 good at 5 nm the evidence on the drawn line is 41 %, but 90 % if the best value within ±2 px counts (at 11 nm: 75 % and 99 %). The flag raises false alarms; it does not hide errors (no "determined" case failed C2b).

The criteria were **not** relaxed and the analysis was **not** re-tuned on this grid. A second round (below) would be judged on a fresh grid with new seeds.

## Step 2, round 2: improved analysis, fresh grid, new criteria

**The rules of the round.** The 80 images of grid v1 had been seen, so they became a *development* set and any tuning on them forbids calling the next result held-out. Round 2 was therefore judged on **grid v2**, a fresh grid (microstructure seed 7, acquisition seed 8, plus two microstructure families never used in development) against `results/acceptance_v2.md`, committed before grid v2 was run. `acceptance_v1.md`, `grid_v1.*` and the frozen `analysis_r1.py` (which still reproduces the recorded rows exactly: checked, 20 of 20 for one family) are not edited.

**What changed** (all decided on development data: ten images of round 1 and the 48 grid-v1 images with 5, 11 and 22 nm pixels). *Fine pass:* an over-segmentation on the lightly smoothed landscape puts the boundaries on the ridge crests; fine regions of one coarse region are merged unless their shared boundary is significant (mean ridge z-score × √(length / correlation length of the filter) ≥ 7), so a coarse region is split only where the image supports a boundary. This repairs the two causes of the round-1 failures: the displaced boundaries and the lost small grains. *New status check:* at most 3 % of the strong line evidence (z ≥ 4) may lie away from every drawn boundary (missed boundaries or noise). *Display policy:* the alignment is a result **only when the status is "determined"**, and is hidden in every other case; size statistics are "indicative" (to be marked) when low confidence (`display_policy`, `displayed_stats`). Two other designs were tried and dropped on development data (hierarchical merging of an over-segmentation from scratch; it over-merged at 22 nm/px and let wrong results through as "determined").

![grid v2](results/grid_v2.png)

**Result on grid v2 (120 images: 6 microstructures × 5 pixel sizes × 4 image qualities):**

| criterion | result |
|---|---|
| C1 accuracy of the "determined" cases (≥ 95 % meet all limits) | pass, **narrowly: 22 of 23 (95.7 %)** (the violation: M3 good 11 nm, share 0.56 against 0.65) |
| C2 true grain below 8 px always refused; no "determined" case off by more than 25 % | pass (48 of 48 refused; the existing analyzer gave a number in 28 of them) |
| C3 spread of the "determined" medians across pixel sizes ≤ 1.10 | **FAIL: M3 clean 1.113** (the other six groups 1.004–1.015) |
| C4 coverage of the clean/good cases with ≥ 14 px per grain ≥ 80 % | **FAIL: 18 of 24 (75 %)** |
| C5 median error of the "determined" cases ≤ 0.05 | pass (0.003) |
| C6a alignment hidden and size not a "result" whenever the status is not "determined" | pass |
| C6b alignment shown as a result is within the limits (≥ 95 %) | pass (23 of 23: for the 7 platelet cases S within 0.03 of the truth and the axis within 1.1°; for the 16 equiaxed cases the measured S is below 0.16) |

Where the grains are at least 14 pixels across (48 images): the 19 "determined" cases have a median error of 0.4 % in the median diameter (largest 9 %); the 29 "low confidence" cases have a median error of 10 % (90 % within 25 %, largest 50 %); the existing analyzer gave a number in 35 of the 48, with a median error of 69 % and none within 25 %. Round 1 had a C1 result of 79 % and the same C4 coverage of 75 %. Time: about 1 s per 768 × 512 image (round 1: 0.5 s).

**What the display policy did.** Of the 13 low-confidence cases with aligned platelets (true S 0.81 or 0.96), **11 would have shown a wrong alignment** (off by more than 0.15) had it been displayed; all 13 are hidden. The 23 displayed alignments (7 platelet, 16 equiaxed cases) are accurate.

**Why C3 and C4 failed (checked on the data, not fixed):**
- *C3.* The M3 family (broad size distribution) at 5, 11 and 22 nm/pixel gives medians of 248, 262 and 276 nm. About 4 % of the 11 % is the **true** median differing between the three frames (247, 256, 257 nm): the criterion as written compares the measured medians of different frames, so it mixes sampling with measurement error. The rest comes from the 22 nm/px image (11.7 px per grain), where the smallest grains are lost (2310 counted of 2607). A better criterion would compare each measurement with its own truth; it was not changed after the run.
- *C4.* The six missing cases are five "good" images at 5 nm/pixel and the clean image of the thick-boundary family (M6) at 5 nm/pixel. Their medians are within 12 %; the new unexplained-evidence check (and, for M2, the evidence share) flags them. For the thick boundary (12 nm = 2.4 px) the check is a **false alarm**: the ridge detector sees both flanks of the wide boundary 1 to 2 px away from the drawn centre line (10 % "unexplained"), although the boundary evidence is strong (median z 31). The check assumes a boundary as narrow as the beam resolution.

**Honest limits of round 2.** C1 passed with one violation to spare. The analysis was tuned on the development images (on which it met C1 19 of 19 and C4 0.80); grid v2 is the first time it met other images, and C3 and C4 failed. Grid v2 is now itself a development set: a round 3 would need another fresh grid. The noise levels are still guesses; real images are needed to calibrate them and to say whether any of this holds for the instrument. The thick-boundary family showed that the analysis assumes a thin boundary phase.

## Fracture surfaces (SE-like images, topographic contrast): alignment measured, thickness not

Most real quality-control images of aligned platelets are fracture surfaces seen in secondary electrons: platelets edge-on, stacked, with bright edges and shadows, **no boundary phase**. The grain analysis above was built for polished BSE images and does not apply. Two quantities were attempted.

**Apparent thickness (chord across the platelets): not reliable, not reported.** On synthetic fracture images with known truth an edge-chord detector gives a median chord between 0.6 and 2.5 times the true one, depending on the thickness, for every setting of its smoothing scales and prominence (`results/fracture_thickness_experiment.txt`, reproducible with `tools/fracture_thickness_check.py`); thin platelets are over-estimated, noise splits thick ones. A spectral estimate (centroid across the platelets) is dominated by the width of the bright rims (66 to 75 nm whatever the true thickness). `fracture.detect_chords` is kept only to reproduce this finding. The autocorrelation across real platelets also has no peak: there is no regular period, the thickness is a broad distribution.

**Alignment (`semexp/fracture.py`, `analyze_fracture`): measured without segmentation.** Gradient structure tensor (the method of the OrientationJ plugin): order parameter S (same definition as above), mean axis direction, angular spread; status (not determined when the platelets are fewer than 3 px thick; low confidence when the four quarters of the image disagree); the display policy of the grain analysis (alignment a result only when determined; direction only when S ≥ 0.3). The synthetic images (`fracture_synth.py`: aligned platelets as elongated cells with a height map; edge, tilt and shading terms; beam blur, noise) are 2-D models that are **cleaner than real fracture surfaces**.

![alignment on the fresh grid](results/fracture_grid_v1.png)

Criteria `results/acceptance_fracture_v1.md` were committed before the fresh grid (75 images: 5 families × 5 pixel sizes × 3 noise levels; microstructure seeds 300 to 304; 3 images excluded because the frame holds no complete platelet, see the addendum there). **Five of eight criteria passed; G2, G4 and G6 failed.**

| criterion | result |
|---|---|
| G1 axis direction within 5° (determined cases with S ≥ 0.5) | pass: 30 of 30 |
| G2 \|S measured − S true\| ≤ 0.20 in ≥ 95 % | **FAIL: 43 of 51 (84 %)** |
| G3 no false alignment on round grains (measured S < 0.3) | pass: 12 of 12 |
| G4 Spearman correlation of measured and true S ≥ 0.9 | **FAIL: 0.883** |
| G5 true chord below 2.5 px always refused | pass |
| G6 independence of the pixel size (S spread ≤ 0.15, axes within 3°) | **FAIL**: only the round-grain family |
| G7 alignment hidden unless determined | pass |
| G8 coverage (clean/good, ≥ 4 px): ≥ 80 % determined | pass: 89 % |

The direction is accurate (all within 5°; the aligned families within 1.5° across pixel sizes). What fails is the **number S**: the structure-tensor S is a property of the texture, not of the platelets: it runs 0.10 below the platelets' order parameter on the aligned families, 0.17 below on the weakly aligned one (A2: 0.53–0.56 against 0.75–0.76, which accounts for four of the eight G2 exceptions; the others: A4 at noise 0.05 and the round-grain family at 55 nm/px), and it runs **above** it on round grains as the grains approach the pixel size (S 0.05 at 5.55 nm/px, 0.10, 0.14, 0.26 to 0.30 at 55 nm/px, true 0.01 to 0.07): the same texture gives a different S at a different pixel size, which is what G6 and G4 caught. Six images are low confidence (quarters disagree), all at 5.55 nm/px where the frame holds few platelets. The numbers of S can therefore be compared **within one pixel size and one kind of image**, and the direction used as it is; S is not yet an absolute order parameter. About 0.13 s per image.

The criteria were not relaxed and the analysis was not re-tuned on this grid, which is now a development set. The measurement was applied to real images held privately; those results are not reproduced here, and there is no reference for them yet.

## Platelet length and thickness on fracture surfaces: an interactive tool (operator-confirmed edges)

Because the thickness cannot be measured automatically (see above), the decision "this is a platelet edge" is left to the operator and everything else is computed. **Nothing is measured automatically**: the tool proposes lines and candidate edges; the operator confirms, removes or adds edges; the apparent distance between neighbouring confirmed edges is the result (a projection on a surface of unknown tilt). Three modes: **`--mode across`** (perpendicular to the platelets: the apparent **thickness**, validated first, below), **`--mode along`** (parallel to them: the **intercept length**, the default; see "The two modes at the real platelet size") and **`--mode grains`** (each platelet marked tip to tip: the **platelet length and thickness** and the shares of platelets; see "The grain-by-grain mode").

![the tool on a synthetic image](results/thickness_tool_screenshot.png)

*Thickness mode on a synthetic image, scripted session (the first version of the page). The script accepts every proposal unchanged, which is exactly what the page warns about (bottom right).*

```bash
cd demo/sem-explorer
python tools/thickness_tool.py IMAGE.tif [--mode along|across] [--pixel-nm 13.87] [--operator NAME]     # opens http://127.0.0.1:8765/
```

- **Pixel size** from the file (see below) or `--pixel-nm`; the page shows where it came from and records it. A databar at the bottom is cut off automatically (`--crop-rows` to override). The suggested platelet axis is the structure-tensor direction of `fracture.py`.
- **Sampling lines** (16 by default; 2400 nm along, 1500 nm across) lie on a stratified random grid, **parallel** (`along`) or **perpendicular** (`across`) to the measured platelet axis; the operator does not choose the regions (no selection bias); the seed is stored. Own lines can be drawn and are flagged as operator-placed.
- **Per line**: the intensity profile with proposed edges in grey (averaged over a width of 7 px across; along the platelets the width is about 25 nm, 5, 2 and 1 px at 5.55, 13.87 and 27 nm/px, so that the staggered ends are not washed out); click a grey edge to confirm it, a green one to remove it, anywhere else to add one; keys A (accept all proposals), C (clear), Enter (done and next), P, N, Del.
- **Result**: number of lines and chords, median, mean, D10 to D90, and the **share at or below the target (300 nm) by number of chords and by length** (the part of the line that lies in chords at or below the target), each with a 90 % interval from a bootstrap over **lines** (the chords of one line are not independent), a histogram, CSV export. The status "sufficient sample" means at least 8 lines and 30 chords exist; it says nothing about whether the edges are right. A **resolution warning** appears when the median chord is below 6 pixels (edges closer than about 3 pixels cannot be told apart, the numbers are biased upward).
- **Edge correction.** A line of finite length only holds the chords that fit inside it, so short chords are over-represented (a chord of length l is inside a randomly placed line of length L with probability proportional to L − l). Each chord is therefore weighted by 1 / (L − l) (limited for chords longer than 80 % of the line); the plain numbers are shown and stored beside the corrected ones. Found by the validation below: without it the plain median came out 3 to 7 % low and the share ≤ 300 nm up to 0.05 high on average over the fresh images.
- **Warning**: if most finished lines were accepted unchanged (A then Enter), the page says that the numbers are then essentially the automatic proposals, which are not reliable on fracture surfaces.
- **Record**: `IMAGE.length.json` or `IMAGE.thickness.json` (by mode) next to the image, saved automatically: image SHA-256, pixel size and its source, the mode, the lines, the proposals, the confirmed edges, the operator, the settings, the tool version. A second session on the same file and mode offers to resume (only if the hash matches). Records of real images are never to be committed here (`.gitignore`).
- **Safety**: the server binds to 127.0.0.1 only, accepts no more than 5 MB per request, serves one image, and nothing leaves the machine.

### Thickness mode on coarse synthetic platelets: validation with simulated operators (what is and what is not tested)

A human is not available for a validation, so a **simulated operator** stands in: *ideal* (finds every true edge), *realistic* (overlooks 10 % of the true edges, confirms 5 % of the false proposals, places added edges with 1 px error) and *naive* (accepts every proposal). The truth comes from the fine label map of the synthetic fracture images. What is tested is the part that is the tool's: the line placement, the profile, the bookkeeping, the edge-corrected statistics, the interval and the warning. **Not tested: the judgement of a real operator on a real fracture surface**, which is cleaner here than in reality, and how much it differs between people.

The first criteria (`results/acceptance_thickness_tool_v1.md`) were written before any run. The development run (6 images, `results/thickness_tool_dev_v1.md`) **failed T1, T2, T3 and T5**; investigating on those images showed a real bias of line sampling (the edge correction above) and tolerances that sampling noise alone makes unachievable for one session per image (my error: no estimate of the sampling spread had been made). `results/acceptance_thickness_tool_v2.md` (bias over 30 line placements per image, interval coverage, warning, sample size; the reasons and the changes are written there, including that T5 was lowered to the tool's own promise of 30 chords) was committed **before** the fresh set (12 images: cell sizes 450, 700, 900, 1100 nm × pixel sizes 5.55, 13.87, 27 nm/px, seeds 500 to 511) was run, once. Result (`results/thickness_tool_validation_v2.{md,json}`; `python tools/validate_thickness_tool.py --set fresh --out ...`, about 2.5 min):

| criterion | result |
|---|---|
| T1 ideal operator: \|bias of median\| ≤ 0.06 and \|bias of share\| ≤ 0.05 in ≥ 80 % of the images | pass: 12 of 12 (pooled bias +0.001 and +0.004) |
| T2 realistic operator: ≤ 0.12 and ≤ 0.08 in ≥ 80 % of the images | pass, **at the limit: 10 of 12**; the exceptions are the two thin-platelet images at 27 nm/px, share bias −0.091 and −0.0805 (limit 0.08) |
| T3 truth inside the 90 % interval (ideal, 360 sessions): ≥ 80 % | pass: median 85 %, share 89 % (per image 73 to 97 %) |
| T4 warning: naive sessions all, ideal and realistic at most 5 % | pass: 100 % of the naive sessions, 0 % of the others |
| T5 session of 16 lines "sufficient" in ≥ 90 % of the sessions | pass: 98.6 % (5 of 360 sessions below 30 chords) |

What the numbers say about use:
- **What 16 lines give.** Median chords per session and half-width of the 90 % interval of the median: 113 chords, ±9 % for 450 nm cells (median chord about 150 nm); 73, ±10 % for 700 nm; 55, ±12 % for 900 nm; 42, ±15 % for 1100 nm (median chord about 380 nm). More lines narrow it; the interval is what to read, not the status label. The interval is slightly narrow (85 % and 89 % coverage for a nominal 90 %).
- **An operator who overlooks edges biases the result.** The realistic operator (10 % of the edges overlooked) overestimates the median by 4 % on average and **underestimates the share of platelets at or below 300 nm** by 0.03 on average, up to 0.09 on thin platelets: missed edges merge two thin chords into one thicker one. For a target of "most platelets below 300 nm" this is the direction that matters.
- **Accepting the proposals is not an option.** The naive operator's median is off by 25 % (median over sessions), per image (mean over 30 sessions) between −56 % and +45 %; hence the warning.
- Settings (width 7 px, smoothing 12 nm, edge strength 2×noise, 16 lines of 1500 nm) were not tuned on the fresh images. A different design would be judged by a new criteria file.

### The two modes at the real platelet size (length 200 to 500 nm, thickness 50 to 120 nm)

The 300 nm of the target is the platelet **length**; the thickness is 50 to 100 nm (the project owner; the literature gives 200 to 500 nm and 20 to 50 nm, Hioki 2023). The synthetic fracture images above are 3 to 6 times coarser, so both modes were validated again on new images of the real size: the generator got an optional **abnormal-grain** population (a minority of elliptical grains of a few µm, defined in physical coordinates so they do not depend on the pixel size; off by default), and four families (R2 about 226 / 56 nm, R1 about 302 / 75 nm, R3 about 438 / 109 nm median platelet length / thickness; R1abn = R1 with 10 % of the area in abnormal grains of 2.5 µm) at 5.55, 13.87 and 27 nm/px. Criteria `results/acceptance_modes_real_size_v1.md` were committed **before** the fresh run (12 images, seeds 800 to 811, 30 line placements and three simulated operators per image and mode); the development run (`modes_real_size_dev_v1.md`) is where its rules came from, and the criteria state the expected failures beforehand.

![the length mode on a synthetic image](results/length_mode_screenshot.png)

*Length mode on a synthetic image of the real platelet size with abnormal grains (the large ellipses), scripted session that accepts every proposal (hence the warning).*

**An intercept is not the platelet length.** A line along the mean platelet axis meets a platelet at some offset from its own axis and, with the scatter of the platelet directions (12°), at an angle, not tip to tip. In the model the median intercept is **0.56 to 0.71 times the median platelet length**, and the share of intercepts at or below 300 nm is much higher than the share of platelets (13.87 nm/px; the grain-based shares are from the label map, complete grains):

| family | median intercept / median platelet length | share ≤ 300 nm: intercepts by number / by length | platelets by number / by area |
|---|---|---|---|
| R2 | 0.61 | 0.97 / 0.93 | 0.82 / 0.69 |
| R1 | 0.59 | 0.86 / 0.74 | 0.49 / 0.31 |
| R3 | 0.56 | 0.62 / 0.40 | 0.13 / 0.05 |
| R1abn | 0.62 | 0.84 / 0.66 | 0.50 / 0.30 |

The two shares of the page are therefore **line-based proxies, not the share of platelets by number and by area**, and the ratio depends on the shape of the platelets and the scatter of their directions (unknown on real surfaces). A measurement of each platelet from tip to tip along its own axis, at random points (area share = the fraction of the points, number share with weights 1 / area) gives the shares of platelets: that is the grain-by-grain mode below.

Result of the fresh run (`results/modes_real_size_validation_v1.{md,json}`; `python tools/validate_modes_real_size.py --set fresh --out ...`, about 2 minutes on 3 cores). An image counts for a mode only if its true median chord is at least 5 pixels (across: 7 of 12 images; the five excluded have 4.0 to 4.7 px):

| criterion | along (12 images) | across (7 eligible images) |
|---|---|---|
| M1 ideal operator, bias of median and shares | pass: 11 of 12 (exception: the abnormal-grain image at 13.87 nm/px, share by length +0.058 against 0.05) | pass: 7 of 7 |
| M2 realistic operator (10 % of the edges overlooked), bias of median ≤ 0.12 and of the share by number ≤ 0.08 | **FAIL: 9 of 12**; the three exceptions are the images at 27 nm/px (6 to 7.6 px per chord; median +0.10 to +0.15, share −0.09); 9 of 9 pass at 5.55 and 13.87 nm/px | **FAIL: 4 of 7**; the three exceptions are the images at 13.87 nm/px (5 to 7 px; median +0.12 to +0.17); 4 of 4 pass at 5.55 nm/px |
| M3 truth inside the 90 % interval (ideal operator) | pass: 85 % (median), 84 % (share by number), 81 % (share by length); the abnormal-grain images reach only 43 % and 60 % for the share by length | pass: 82 % (median); the share is not meaningful across (about 1) |
| M4 warning for accept-all sessions | pass: 100 %, 0 % in the other sessions | pass |
| M5 "sufficient sample" with 16 lines | pass: 100 % | pass: 100 % |
| M6 resolution warning below 6 px (and not above 12 px) | **FAIL**: one image (R2 at 27 nm/px) has a true median of 5.997 px, exactly the tool's own threshold, and its sessions came out at 6.0 to 6.6 px: 4 of 30 sessions warned (a flaw in the boundary chosen for the criterion; the result stands) | pass: 100 % and 0 % |

What it says about use:
- **Along (intercept length):** usable at 5.55 and 13.87 nm/px; at 27 nm/px (6 to 8 px per chord) a realistic operator overestimates the median by 10 to 15 %. 16 lines give 114 to 238 chords and a 90 % interval of about ±6 to ±11 % on the median.
- **Across (thickness of 50 to 110 nm):** only at **5.55 nm/px** (8 to 15 px per chord; a realistic operator +7 to +9 %). At 13.87 nm/px (5 to 7 px) a realistic operator overestimates by 12 to 17 %; from 27 nm/px (4 to 5 px) even the ideal operator is 6 to 14 % high and the intervals miss the truth (coverage 3 to 57 %): the page warns (M6: 100 %).
- **Overlooked edges bias the shares low** (merged chords): a realistic operator underestimates the share by number by 0.04 to 0.09 and the share by length by 0.06 to 0.16 along the platelets.
- **Abnormal grains**: a grain of 2.5 µm does not fit into a line of 2400 nm, so the share by length is biased up at 13.87 and 27 nm/px (after the edge correction +0.04 to +0.06; the plain number +0.09 at 13.87 nm/px; the 5.55 nm/px frame is too small to hold many such grains) and its interval is too narrow; the share by number is unaffected. Longer lines would help (not validated).
- **Not tested:** whether the ends of the platelets and their edges are visible on real fracture surfaces, a real operator, and how the intercept-to-length ratio behaves on real microstructures. The synthetic images show every platelet boundary as an edge.

### The grain-by-grain mode (`--mode grains`): each platelet marked tip to tip

The 300 nm of the target is the length of the **platelets**, and an intercept along the mean axis is only 0.56 to 0.71 of it (above). To get the share of platelets, the platelets themselves are measured, by point sampling:

![the grain-by-grain page on a synthetic image](results/grain_mode_screenshot.png)

*Synthetic image with abnormal grains (the large ellipses); the marks of the first 80 of the 100 points were placed by a script from the label map (true tips and sides: an ideal operator), so that the statistics shown are those of a perfect session.*

```bash
python tools/thickness_tool.py IMAGE.tif --mode grains [--pixel-nm 13.87] [--operator NAME]     # record: IMAGE.grains.json
```

- **Points**: 100 random points (stratified grid, the seed is stored; you do not choose which platelets are measured). A uniform random point lies in a platelet with a probability proportional to its **area**.
- **Per point**: the page zooms to a window of 1500 nm around the cross (stretching the contrast of the window, optional). Click the two **tips** of the platelet under the cross (its length, along its own axis, not along the mean axis), then its two **sides** (its thickness, projected on the normal to the length); Enter = done and next, Backspace = undo a click. A platelet that is cut by the frame or whose ends you cannot see is **skipped** with a reason (keys 1 cut by the frame, 2 ends not visible, 3 other; S with the selected reason). Nothing is proposed or measured automatically.
- **Result**: the share at or below the target **by area** (the fraction of the measured points), the share **by number** (each platelet weighted by 1 / (π/4 · length · thickness), needs the thickness marks), the median length by area and by number, the median thickness and aspect ratio, each with a 90 % interval from a bootstrap over points, a histogram of the measured lengths. "Sufficient sample" from 60 measured platelets (it says nothing about whether the marks are right). The estimates describe the **complete** platelets of the frame (the cut ones are skipped).
- **Warnings**: more than 25 % of the points skipped (the measured platelets are then not a random sample); the share by number resting on few points (effective sample size of the weights below 30); a **resolution warning** when the measured median thickness is below 6 pixels or the median length below 8 pixels (platelets under about 3 pixels cannot be marked and are skipped, so the measured ones are biased towards thick and long platelets and the shares towards too low).
- **Record** (`IMAGE.grains.json`, git-ignored): image hash, pixel size and its source, every point with its marks or its skip reason, the operator, the settings.

**Validation with simulated operators** (`results/acceptance_grain_mode_v1.md`, committed before the fresh run; `grain_mode_dev_v1.md` is the development evidence; fresh set: seeds 900 to 911, the four families of the real-size validation at 5.55, 13.87 and 27 nm/px, 40 placements of 100 points, `results/grain_mode_validation_v1.{md,json}`, `python tools/validate_grain_mode.py --set fresh --out ...`, under 1 minute). The truth is the complete platelets of the label map (length = extent along the platelet's own axis, thickness = extent across it). The *ideal* operator marks the true tips and sides (and skips cut or unresolved platelets); the *realistic* one adds a 1 px error at every mark, an overlooked boundary (the neighbour added) in 10 % of the measurements and a truncation in 5 %. Seven of the twelve images are eligible (a true median thickness of at least 5 pixels); the five others (R2 at 13.87 nm/px with 4.7 px, and every image at 27 nm/px with 2.5 to 4.6 px) are listed and not counted.

| criterion | result (7 eligible images) |
|---|---|
| G1 ideal operator: bias of the share by area ≤ 0.03, by number ≤ 0.05, of the median length ≤ 5 % (by area) and 8 % (by number) | **pass: 7 of 7** (largest bias: share by area 0.012, by number 0.032, medians within 5 %) |
| G2 realistic operator: ≤ 0.06, 0.08, 10 %, 12 % | **pass: 7 of 7** (share by area −0.049 to +0.021, by number −0.006 to +0.050) |
| G3 truth inside the 90 % interval (ideal operator) | **pass**: 90 % (share by area), 87 % (by number), 91 % (median by area), 84 % (median by number) |
| G4 skip warning above 25 % skipped (and not below 15 %) | **pass**: 100 % of 75 sessions, 0 % of 298 |
| G5 at least 60 of 100 points measured | **pass**: 100 % of the sessions |
| G6 resolution warning below 5 px true median thickness (and not from 8 px) | **pass**: 100 % of 200 sessions, 0 % of 200 |

What it says about use:
- **Where the resolution is enough, the estimator is accurate**: with a perfect operator the shares are within 0.03 and the medians within 5 % of the truth on the eligible images. This is the first mode whose result is the share of **platelets** (by area and by number), not of intercepts.
- **The interval is wide at 100 points**: the 90 % interval of the share by area is about ±0.07 to ±0.08 for shares of 0.3 to 0.7 and ±0.03 to ±0.04 near 0.05 (it shrinks with the square root of the number of points: about 350 points for ±0.04).
- **Resolution is the limit**: on the images that are not eligible the shares come out too low even for a perfect operator (by 0.12 to 0.29 for the share by area on the three 27 nm/px images with platelets of 2.5 to 3.2 px, which are skipped: only 40 to 76 of 100 points can be measured); the skip and resolution warnings fire there (G4, G6). Platelets of 75 to 85 nm need 13.87 nm/px or finer (about 6 px per thickness), 5.55 nm/px for comfort (14 px); thinner ones (about 60 nm) are below the limit at 13.87 nm/px.
- A realistic operator's errors move the share by number by up to +0.05 (overlooked boundaries make platelets look longer) and the share by area by up to −0.05.
- **Not tested and not claimed**: that the tips and sides can be seen on real fracture surfaces (the platelets overlap and hide each other there), that a real operator skips without bias (platelets cut by the frame, abnormal grains among them, are skipped, which favours small platelets), how long a point takes, and how people differ. The number share rests on the thickness marks and on the ellipse approximation of the area.

## Aligned area fraction: how much of an image is aligned

One order parameter per image (see the fracture section) cannot describe a sample whose alignment changes from place to place: on real fields of one hot-deformed sample it was 0.81 in one image and 0.22 in another. `semexp/alignmap.py` measures the **share of the area in which the platelets are parallel to the dominant direction of the image**, with the same structure tensor (same gradient scale and conventions) evaluated locally.

![the aligned area fraction on a synthetic image](results/aligned_area_overlay.png)

*Synthetic image with random-direction domains (untinted); green = aligned. Measured 0.58, true 0.55, dominant axis 18.8° (true 20°).*

```bash
python tools/align_map_overlay.py IMAGE.tif [--pixel-nm 5.55] [--out OUT.png]     # prints the result and draws the overlay
```

- **Method**: local structure tensor (gradient scale 12 nm, Gaussian window of sigma 150 nm, so about 4 to 5 platelet thicknesses at every pixel size); a pixel is *oriented* if its coherence is at least 0.4 and *aligned* if its axis is also within ±20° of the **dominant axis** (a trimmed circular mean of the oriented pixels, so a rotated or random region does not drag it away). The fractions for ±10° and ±30° and the oriented fraction are given too.
- **Status**: *not determined* when the platelets are thinner than 3 pixels (at 27 nm/px a platelet of 75 nm is 2.8 px); *low confidence* when a second direction takes at least 0.8 of the area of the first (which one is dominant is ambiguous; the value is then hidden); otherwise *determined*. An image with less than 5 % oriented area has no common direction and measures 0. As for the other measurements, a value is a result only when determined.
- **Relative to the dominant direction of each image, not to the pressing direction.** It is also the **well-aligned** area: regions where the platelets are only weakly parallel (coherence below 0.4) do not count.
- **Signal-to-noise guard** (added after the fresh run, from the first use on real images, see below): the platelet-scale texture (the standard deviation of a band-pass from the gradient scale to 45 nm) over the white-noise sigma (from neighbouring-pixel differences) must be at least **0.9**, the floor of the lowest ratio of the validation images (0.97 to 3.96); below it the status is *not determined*. The threshold comes from the validation images, not from the real ones; on all 68 validation images the measured values are unchanged by the guard (re-run, identical).
- The generator (`synthetic.py`) got optional **misaligned domains** (ellipses of about 3 µm: *random* platelet directions, or the mean direction *rotated* by 60°; defined in physical coordinates like the abnormal grains, off by default) and an exact truth: the area share of the largest direction-consistent population.

**Validation** (`results/acceptance_aligned_area_v1.md`, committed before the fresh run; `aligned_area_dev_v1.md` is the development evidence, where the settings chosen beforehand turned out best of nine and the Pearson correlation replaced a rank correlation; fresh set: 16 microstructures × 3 conditions (5.55 and 13.87 nm/px, noise 0.02 and 0.05) + 4 at 27 nm/px + 16 split composites, `results/aligned_area_validation_v1.{md,json}`, `python tools/validate_aligned_area.py --set fresh --out ...`, about 4 minutes): **six of seven criteria passed, A3 failed**.

| criterion (64 images; accuracy, bias, tracking and axis on the 54 determined ones) | result |
|---|---|
| A1 \|measured − true\| ≤ 0.10 in at least 90 % | pass: **92.6 %** (mean absolute error 0.034, maximum 0.185) |
| A2 \|bias\| ≤ 0.04 | pass: −0.021 |
| A3 Pearson correlation of measured and true fraction ≥ 0.97 | **FAIL: 0.962** |
| A4 dominant axis within 5° (true fraction ≥ 0.3) | pass: 54 of 54, at most 4.8° |
| A5 images without misaligned domains ≥ 0.90 | pass: lowest 0.998 |
| A6 two-direction flag: near-equal splits flagged (≥ 70 %), dominated splits and other images not (≥ 90 %) | pass: 8 of 8 flagged, 8 of 8 and 100 % not flagged |
| A7 every image at 27 nm/px "not determined" | pass: 4 of 4 |

The four images with an error above 0.10 (−0.11 to −0.18) have platelet scatter of 16° in the aligned part, and the **bias grows with the scatter**: +0.007 at 8°, −0.014 at 12°, **−0.073 at 16°** (rotated domains −0.055; noise 0.05 −0.047): where the platelets inside an aligned region are widely scattered, part of that region has a coherence below 0.4 and is not counted. It tracks the truth (mean absolute error 0.034, 93 % within 0.10) but **underestimates**, by up to 0.18 for widely scattered platelets, and the correlation falls just short of the limit. The limits were not relaxed and the settings were not tuned on these images; a version that does not depend on the scatter (for example a threshold relative to the coherence of the best-aligned region) would be judged on a new set with new criteria. Until then: **compare samples with the aligned fraction only when the platelet scatter is similar**, and read it as "well-aligned area".

**What the first use on real images taught** (no image or number from them is in this repository): a low aligned fraction is **not always misalignment**. (1) Images whose platelet-scale texture is about as weak as their noise (ratio about 1, a platelet-scale contrast of a few grey levels against a similar noise) give windows whose coherence is dominated by noise, and read 0 % ("not measurable", not "not aligned"): the guard above refuses the weakest of them. (2) A **non-lamellar morphology** (equiaxed polygonal grains, for example a section seen along the c-axis, or an undeformed region) correctly has no common direction, but says nothing about misaligned platelets. (3) **Smooth or untextured regions** inside an otherwise lamellar field count as not aligned although they carry no information; the synthetic images have none, so this is untested, and the aligned area fraction does not separate "unaligned" from "no texture" (the **region map** below does, with the limits given there). Check the overlay (`tools/align_map_overlay.py`) before reading a low value.

Not tested: real fracture surfaces (misalignment there is gradual, the contrast varies, charging, shadowing), and the choice of the tolerance of ±20° (the ±10° and ±30° fractions are reported to show the dependence). On the synthetic domains with sharp edges a window of 350 nm is the easy case.

## Region map: aligned, other direction, isotropic, no texture

The aligned area fraction mixes three different reasons for "not aligned": platelets along another direction, a texture without a direction (coarse polygonal grains, platelets seen face-on) and regions with no texture at all (smooth blocks, noise). `classify_regions` in `semexp/alignmap.py` labels every pixel with one of **four classes** and returns the four shares, which add up to 1. Criteria were fixed before the fresh run (`results/acceptance_region_map_v1.md`); development evidence and what was tried: `results/region_map_dev_v1.md`; result: `results/region_map_validation_v1.md` (+ `.json`).

![the region map on a synthetic image](results/region_map_overlay.png)

*Synthetic image (left) with equiaxed domains and smooth blocks, and its region map (right): green aligned, magenta other direction, amber isotropic, blue-grey no texture. Measured 0.68 / 0.02 / 0.20 / 0.10, true 0.65 / 0.00 / 0.27 / 0.08; dominant axis 19.5° (true 20°). The ring around a smooth block is counted as textured: the window of 150 nm cannot place an edge more finely.*

```bash
python tools/align_map_overlay.py IMAGE.tif --regions [--pixel-nm 5.55] [--out OUT.png]     # prints the four shares and draws the map
python tools/validate_region_map.py --set fresh --out results/region_map_validation_v1     # the validation (about 4 minutes)
```

- **Method**: the aligned-area orientation field (gradient scale 12 nm, window sigma 150 nm, coherence ≥ 0.4, ±20° around the dominant axis) plus a **texture test**: a pixel is *textured* when the local energy of a band-pass from 12 to 45 nm (windowed like the structure tensor) is at least 0.35 times that of the textured part of the image (its 85th percentile) **and** at least the noise-only energy expected from the pixel differences. Textured and oriented: *aligned* or *other direction*; textured without orientation: *isotropic*; not textured: *no texture*.
- **Status**: *not determined* when the platelets are thinner than 3 px, when the platelet-scale **signal-to-noise is below 1.5** (the texture cannot be told from the noise; chosen on the development images) or when more than 0.8 of the area has no texture; *low confidence* when a second direction takes at least 0.8 of the area of the first. A value is a result only when determined.
- The generator got **equiaxed domains** (isotropic cells of a chosen size) and **smooth blocks** (flat ellipses of about 1.5 µm), on a fixed physical domain like the other domains, with their own random streams (existing images are unchanged), and an exact four-class truth over the valid area (`truth["population_shares"]`).

**Validation** (fresh set: 18 microstructures × 5 acquisition conditions, 5.55 and 13.87 nm/px, noise 0.02 to 0.04, noise correlation 0 to 1.2 px; 90 images, plus 27 nm/px and noise-only images). **Three of nine criteria failed; the settings were not changed after the run.**

| criterion | result |
|---|---|
| R0 at least 70 % of the images not refused | pass: 91 % (the signal-to-noise guard refused 8, all at 13.87 nm/px) |
| R1 error ≤ 0.10 in at least 85 % of the images, each class | **FAIL**: aligned 0.96, other direction 1.00, **isotropic 0.82, no texture 0.82** |
| R2 bias ≤ 0.05 per class | pass: −0.004, +0.022, +0.013, −0.030 |
| R3 aligned-only controls ≥ 0.90 | pass: lowest 0.978 |
| R4 axis within 5° | pass: 0.975 (two misses of 59° in images flagged low confidence, two nearly equal populations) |
| R5 texture below the noise not called textured; R6 27 nm/px refused | pass: 2 of 2; 2 of 2 |
| R7 R1 at 80 % for each noise correlation (0 / 0.6 / 1.2 px) | **FAIL**: isotropic 0.76 / 0.85 / 0.78 |
| R8 Pearson correlation ≥ 0.90 | **FAIL**: isotropic 0.870 (aligned 0.987, other direction 0.970, no texture 0.912) |

**Where it fails** (microstructures: the five images of one microstructure share a truth): (1) **coarse equiaxed grains** (500 nm, as large as the platelets are long): their interiors are smooth, so with a window of 150 nm much of the area is called *no texture*; a coarse equiaxed grain and a smooth block are **not told apart** when the grain is much larger than the window. (2) With **many smooth blocks** (0.4 of the area) the no-texture share is under-estimated (within 0.10 for only 0.33 of 15 images; 0.93 of 67 with fewer blocks), because the border of each block counts as textured. (3) The **interface between two directions** reads as isotropic (0.11 to 0.17 measured, 0 true). Without the three worst microstructures (chosen after the fact, so **not** a pass) the shares would be within 0.10 in 0.97 / 1.00 / 0.91 / 0.99. The noise estimate from the image is biased high (2 to 4 times) and depends on the noise correlation; the relative threshold carries the decision.

**What can be used**: the shares of **aligned** and **other direction** are reliable on the synthetic images. **Isotropic and no texture are not validated as a pair**: until a version that separates coarse grains from smooth areas passes new criteria, report them together as "not lamellar and aligned / not textured", and look at the overlay. Not tested: real images (real noise is line-wise and anisotropic, contrast varies across an image, smooth regions are never exactly flat), the physical reading of "isotropic" (coarse equiaxed grains or platelets seen face-on), and block or grain sizes other than those of the generator. A region whose texture is weaker than 0.35 times that of the textured part of the same image counts as "no texture" whatever the cause (charging, a different phase).

### Region map, version 2: a noise estimate that does not fail on clean images, and the non-lamellar share

The first use of the region map on real fracture images (private) found that its noise estimate **hit its bound on 10 of 22 images**: images with a texture of 14 to 18 grey levels and a noise of about 1 (below the lowest noise of the version 1 validation, 5 grey levels) have differences at lag 1 and lag 2 that are dominated by the texture, so the fit returned a noise of 50 to 150 grey levels, a meaningless signal-to-noise, and two clear images were refused. Version 2 (`results/acceptance_region_map_v2.md`, committed before the fresh run; `results/region_map_dev_v2.md`: what was tried; `results/region_map_validation_v2.md`: result):

- **The lag fit is read in the smoothest blocks** (16 × 16 px, the 15 % with the lowest variance of the lag-1 differences), where the texture contributes least, and **falls back to a second-difference mask** (which suppresses smooth texture; a white-noise estimate) when the ratio of the lag-2 to the lag-1 variance is 3.0 or more, which corresponds to a noise correlation of about 1.1 px, the top of the validated range (noise correlated over more than that cannot be told from texture). The result carries the noise it used (`noise`: standard deviation, correlation, method).
- **`non_lamellar`** (isotropic + no texture) is an output of its own (`RegionMapMeasurement.non_lamellar`, in the overlay and the CLI), because the two are not validated separately.
- Everything else (texture test, thresholds, classes, status rules, the guard of 1.5) is unchanged.
- **Known weakness found on real images, not changed here:** the two-direction flag (*low confidence*) can fire when the oriented pixels outside the ±20° band are scattered on both sides of the dominant axis (curved lamellae): the "second direction" is then within about 10° of the first, so the two bands overlap and it is not a second population (`sem_report.py` annotates such cases). A version that requires the second direction to be at least 40° from the first would be judged by new criteria.

| criterion (fresh set: 18 microstructures, 9 conditions including clean ones of 1 to 2.6 grey levels of noise, low-contrast and 27 nm/px images; 218 images) | result |
|---|---|
| V1 at most 5 % false refusals (true signal-to-noise ≥ 2) | **FAIL: 5.8 %** (10 of 173, all two fine-platelet microstructures at 13.87 nm/px: textured everywhere, so the noise fit is inflated by the texture to 23 to 26 grey levels whatever the true noise) |
| V2 at least 90 % of the noise-dominated images refused | pass: 24 of 24 |
| V3 error ≤ 0.10: aligned ≥ 90 %, other direction ≥ 95 %, non-lamellar ≥ 85 % | pass: **1.00, 0.96, 0.90** |
| V4 axis; V5 controls; V6 27 nm/px | pass: 149 of 149 within 5° (at most 2.2°); lowest control 0.992; 2 of 2 refused |
| V7 aligned and non-lamellar ≥ 80 % for each noise correlation | pass: non-lamellar 0.88 / 0.89 / 0.94 |

The isotropic and no-texture shares separately were not judged again (0.86 and 0.78 within 0.10, as before they are confused where grains are large or blocks are many); **their sum, the non-lamellar share, is validated (0.90)**. The misses of the non-lamellar share are in the microstructures with many smooth blocks and coarse cells, as in version 1. **Not tested:** real images (the clean-image failure is repaired on synthetic images of the same noise level, not verified on real ones in this validation), noise correlated over more than 1.2 px, and fine platelets textured everywhere at 13.87 nm/px, which the guard can still refuse (its reason, "texture too weak against the noise", is then wrong): read a refusal with the image.

### Orientation scatter inside the lamellar areas

The aligned share of a field mixes how much of the field is lamellar layer with how well the lamellae are aligned inside it. `lamellar_scatter_deg` (with `lamellar_fraction`) measures the second: the **robust scatter of the local orientation around the dominant axis** (1.4826 × the coherence-weighted median of the absolute deviation) over the oriented pixels within 45° of it, given when these cover at least 0.15 of the valid area (a granular image has no value). It is a **window-scale** scatter (the 150 nm window averages a few platelets), a fraction of the platelet scatter (3.7, 4.2, 4.7, 6.2, 7.7, 8.5° for true platelet scatters of 5, 8, 12, 16, 20, 26°), judged by rank and order, not as an absolute angle. Criteria `results/acceptance_lamellar_scatter_v1.md` (before the fresh run), development note `lamellar_scatter_dev_v1.md` (the rms version was worse and shifted by non-lamellar domains; a control had to be replaced), result `lamellar_scatter_validation_v1.md`.

**Fresh validation (24 microstructures × 3 conditions + 4 granular controls = 76 images): four of five criteria pass, S1 fails:** rank correlation 0.871 against 0.90 (0.79 for the small 5.55 nm/px fields, 0.92 at 13.87 nm/px; the six level medians are perfectly monotone); order of the pairs with a true difference of at least 8°: 97 % (432 pairs); shift with non-lamellar domains +0.22° (largest 1.69°); ratio across pixel sizes within 0.7 to 1.4 in 92 %; no value for the 4 granular controls. **Use:** it separates low from high scatter and is independent of the non-lamellar share; **do not read differences smaller than about 2 to 3° in the measured value**, least of all in small fields. Not tested: real fracture surfaces (curved lamellae count as scatter).

## From images to a decision in one command: `tools/sem_report.py`

The measures above work on one image. `sem_report.py` takes a **folder of images and a table of samples** and writes a **report with the decisions**: the step that turns "feed in the data" into "the program evaluates and decides" (rule-based, with every rule written in the report).

```bash
python tools/sem_report.py --images FOLDER --samples samples.csv --out REPORT_DIR [--title TEXT] [--no-montage]
```
`samples.csv` has one row per file name or pattern (`*`, `?`; the first matching row wins):
```
file,sample,group,group_order,compare,note,pixel_nm
230705-2_*,2,50 MPa,50,yes,,
230705-4_*,4,failed run,,no,temperature control issue,
S43_*,S43,,,yes,polished section,5.55
```
`sample` = which sample the image is from; `group` and `group_order` = the condition of the sample and its order (for example a pressure; empty = not a series); `compare` = `no` keeps a sample (a failed run, an edge field) out of the trend decision but still reports it; `pixel_nm` only when the file does not carry its pixel size.

**Per image**: the region map with the default settings (status, the four shares, the non-lamellar share, the dominant axis, the noise and the signal-to-noise used). **Per sample**: the median over the measured fields and the spread between them. **Per group**: the median of the sample medians. **Decisions, by fixed rules** (also printed in the report):
- an image is a **result only when determined**; low confidence hides the alignment values, not determined gives none, and the report says why (resolution, noise, two directions; a two-direction flag whose second axis is within 40° of the first is annotated as probably curved lamellae, a known weakness);
- a sample with **fewer than 3 measured fields** is flagged (fields of one sample can differ by 0.3 in the aligned share);
- a **trend over the ordered groups** is reported only with at least 4 groups, strictly monotone medians of the aligned share, and a range of the medians larger than the largest spread between fields of one sample; otherwise "no trend detectable" (with the rank correlation and the exact p-value, and a note that no significance can be claimed: the smallest possible p with k groups is 2/k!).
Outputs: `report.md` (decisions, warnings, samples, groups, images, montage of the region maps), `results.json`, `results.csv`, `region_maps.png`.

**How it was checked**: unit tests (the trend rule on constructed cases, a left-out sample, an end-to-end report from synthetic images and a table, error messages for a bad table) and, on a private set of 33 real images with their sample tables, it **reproduced the numbers of an earlier manual analysis exactly** (same statuses, same shares to the last digit, same group medians and decisions). No image or number from those is in this repository.
**Limits**: `.tif` images only; the decisions are only as good as the measure (the synthetic validation does not cover real images, and the isotropic and no-texture shares are validated only as their sum); the rule-based statements are about the images, not about the process; look at the montage before reading a number. Not yet there: a watched folder, a link to the database of the project, other measures (thickness, length) in the same report.

## Pixel size from the file (`semexp/metadata.py`)

The scale-aware analysis needs the pixel size, and it must come from the file, not from a guess. `read_metadata(path)` returns the pixel size with its `source` and `kind` (`read` or `derived`); where nothing can be read it returns `pixel_nm = None` and says so.

| instrument | where the information is | kind |
|---|---|---|
| Zeiss | proprietary tags 34118/34119, decoded by the project's parser (copied unchanged to `legacy/`); if the parser returns no pixel size (seen at 100×), 277 300 nm / magnification (rule that held for every other Zeiss image seen) | read / derived |
| Tescan (VEGA3) | the content of the `-tif.hdr` sidecar is **embedded in the TIFF** (private tag 50431): `PixelSizeX` | read |
| FEI/Philips-style databar ("Acc.V Spot Magn Det WD") | tag 34680: display size × ratio / magnification = field width, divided by the image width; about 2 % from the scale bar in the databar | derived |
| JEOL, Tescan without embedded header | the project's sidecar parsers (`.txt`, `-tif.hdr`) | read |

The project's own parser reads the Tescan information only from a sidecar file, so Tescan images without one came out as "unknown format": the information was in the file all the time.

## Next steps (not done here)

1. **References on real images** (the operator's own direction and degree of alignment for a few fracture images, a typical platelet thickness range): without them no accuracy statement about real data is possible. Real images are held privately; the noise levels of the synthetic images were calibrated against them (real noise floors 0.004 to 0.03 of full scale) and the pixel size is read from the files for the instruments seen (see above).
2. **Platelet length and thickness on fracture surfaces:** the interactive tool exists in three modes and is validated with simulated operators; the **grain-by-grain mode** gives the shares of platelets (the intercept modes do not). Still open: a trial with real operators on real images (are the tips and sides visible? how long does a point take? do different people mark the same platelets? how often is a platelet skipped, and which?), and a typical platelet-size range of the real material as a plausibility reference.
3. Round 3 of the grain analysis (only on a fresh grid, criteria first): scale the unexplained-evidence tolerance with the boundary width, a better small-grain recovery at about 12 px per grain, and a C3 that compares each measurement with its own truth. The alignment number of the fracture measurement: calibrate or redefine only once real references exist.
4. Optional and later: Kerr/domain option, coupling to the advisor, the display in an app (alignment only as a result when determined, size marked as indicative when low confidence: done in the data layer).
