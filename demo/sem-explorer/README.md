# SEM Explorer (demo): grain size and alignment from SEM images, validated on synthetic images with known truth

**Status: steps 1 and 2 of the plan (29 Nov 2026).** Step 1 (merged): synthetic images with an exact ground truth, the grain statistics, and a baseline of the **existing** grain analyzer. Step 2: a scale-aware analysis, measured on a held-out synthetic grid against criteria that were fixed before the run; **two of the five criteria failed** (see below). Nothing here changes the main pipeline; **no real images** are in this repository.

Goal of the whole work: reliable **grain size** (target for the hot-deformed magnets: below 300 nm), how many grains stay in the target range, and whether the grains are **aligned** (platelets with parallel planes), from BSE images taken at **any magnification**. The first version of the analysis must be scale-aware: its parameters in physical units, and an honest "not determined" when the grains cannot be resolved. The existing analyzer works at one magnification only; this step measures that.

## Contents

| | |
|---|---|
| `semexp/synthetic.py` | generator: BSE-like micrograph of a polycrystal with a bright boundary phase, databar footer with scale bar, and the exact truth |
| `semexp/stats.py` | grain statistics (size, share in range, shape, alignment): **the same definitions for the truth and for a measurement** |
| `semexp/analysis.py` | **the scale-aware analysis** (step 2) |
| `semexp/regions.py` | per-grain measures from a label map (second moments), shared by truth and measurement |
| `semexp/baseline.py` | runs the existing analyzer on a synthetic image |
| `legacy/` | the existing analyzer, copied unchanged (provenance and SHA-256 in `legacy/README.md`) |
| `tools/make_case.py` | write one synthetic image (TIFF) and its truth (JSON) |
| `tools/run_baseline.py`, `tools/diagnose_markers.py` | the baseline run and the diagnostic behind its explanation |
| `tools/run_grid.py` | the held-out grid and the criteria of step 2 |
| `tests/` | 26 tests (`python -m pytest tests`) |
| `results/` | baseline and grid results, `acceptance_v1.md` (the criteria, written before the grid run), `dev_sweeps.txt`, two example images with their truth |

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

## Step 2: the scale-aware analysis (`semexp/analysis.py`)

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

## Next steps (not done here)

1. **Round 2 of the analysis**, against the same criteria on a fresh grid: place the boundaries on the ridge crests with a second marker-controlled watershed on the lightly smoothed response (fixes the displacement and the evidence flag at fine pixel sizes), and a smaller smoothing scale for the seeds in the second stage so that grains below half the mean size are kept; check the alignment value on noisy images.
2. Calibrate the image qualities on **real images** (noise, boundary contrast), and measure real images as a check; the three instrument metadata formats (pixel size from the file).
3. Optional and later: BSE on fracture surfaces, Kerr/domain option, coupling to the advisor.
