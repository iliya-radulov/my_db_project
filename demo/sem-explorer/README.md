# SEM Explorer (demo): grain size and alignment from SEM images, validated on synthetic images with known truth

**Status: step 1 of the plan (29 Nov 2026).** Synthetic images with an exact ground truth, the grain statistics that will be measured, and a baseline run of the **existing** grain analyzer. Nothing here changes the main pipeline; **no real images** are in this repository.

Goal of the whole work: reliable **grain size** (target for the hot-deformed magnets: below 300 nm), how many grains stay in the target range, and whether the grains are **aligned** (platelets with parallel planes), from BSE images taken at **any magnification**. The first version of the analysis must be scale-aware: its parameters in physical units, and an honest "not determined" when the grains cannot be resolved. The existing analyzer works at one magnification only; this step measures that.

## Contents

| | |
|---|---|
| `semexp/synthetic.py` | generator: BSE-like micrograph of a polycrystal with a bright boundary phase, databar footer with scale bar, and the exact truth |
| `semexp/stats.py` | grain statistics (size, share in range, shape, alignment): **the same definitions for the truth and for a measurement** |
| `semexp/baseline.py` | runs the existing analyzer on a synthetic image |
| `legacy/` | the existing analyzer, copied unchanged (provenance and SHA-256 in `legacy/README.md`) |
| `tools/make_case.py` | write one synthetic image (TIFF) and its truth (JSON) |
| `tools/run_baseline.py`, `tools/diagnose_markers.py` | the baseline run and the diagnostic behind its explanation |
| `tests/` | 20 tests (`python -m pytest tests`) |
| `results/` | baseline table and figure, diagnostic output, two example images with their truth |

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

## Next steps (agreed 29 Nov, not done here)

Scale-aware analysis: parameters in physical units from the pixel size, a resolvability check ("not determined" below a number of pixels per grain or grains per frame), the watershed size and a linear-intercept size side by side with a confidence flag, shape and orientation per grain, and the statistics above; measured on the same synthetic grid against the truth, with pass/fail limits set before the run; then real images as a check (stored privately first). BSE on fracture surfaces, Kerr/domain contrast and the coupling to the advisor are later and optional.
