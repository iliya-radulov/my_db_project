# Acceptance criteria for the orientation scatter inside the lamellar areas, version 1: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_lamellar_scatter.py --set fresh` was run. Development evidence: `lamellar_scatter_dev_v1.md`.
Measure: `lamellar_scatter_deg` and `lamellar_fraction` of `classify_regions` (`semexp/alignmap.py`): the robust scatter (1.4826 × the coherence-weighted median of the absolute deviation) of the local orientation from the dominant axis over the oriented pixels within 45° of it,
given when these pixels cover at least 0.15 of the valid area and the image is determined (or low confidence). Everything else in the region map is unchanged.

## What is tested, and what is not
Synthetic fracture images with a **known scatter of the platelet directions** (5, 8, 12, 16, 20, 26°) and a part of the area in non-lamellar (equiaxed) domains (nominal 0, 0.3, 0.6). The quantity is a **window-scale** scatter, a fraction of the platelet scatter, so it is judged by **rank, order and independence from the non-lamellar share**, not as an absolute angle.
**Not tested: real fracture surfaces** (curved lamellae, ribbon layers of different quality, charging), the sensitivity to scatter differences below about 4° of platelet scatter, and any physical meaning of the value (that is a question of the images, not of the measure).

## Data (fresh; none of these seeds was used before)
- 24 microstructures, seeds 5000 to 5023 (6 scatter levels × 4 non-lamellar fractions 0, 0, 0.3, 0.6; families R1 and R3 alternating; orientation varied), each under three conditions (A 5.55 nm/px noise 0.02 corr 0.6; B 13.87 nm/px 0.02 / 0.6; C 13.87 nm/px 0.004 / 0.6): 72 images.
- **Granular controls** (equiaxed grains everywhere, aspect ratio 1, no lamellar area): seeds 5100 and 5101, at A and B: 4 images.

## Criteria
- **S1 rank:** Spearman correlation of the measured scatter with the true platelet scatter ≥ **0.90** over the 72 images.
- **S2 order:** within each condition, for pairs of images whose true scatter differs by at least **8°**, the one with the larger true scatter has the larger measured scatter in at least **90 %** of the pairs.
- **S3 independence from the non-lamellar share:** for each true scatter and condition, the median measured scatter of the images with non-lamellar domains minus that of the images without: the **median shift within ±1.0°** and the **largest shift within ±2.5°**.
- **S4 stability across pixel size:** for the same microstructure, the value at 13.87 nm/px over the value at 5.55 nm/px (noise 0.02) lies between **0.70 and 1.40** in at least **80 %** of the pairs.
- **S5 no value without lamellae:** every granular control image gives **no value** (the lamellar area is below 0.15).

Informational (no pass/fail): the median and the quartiles of the measured scatter at each true scatter; the lamellar fraction.

## Expectations declared beforehand (from the development runs, which are not evidence)
- All five should pass (development: 0.97, 108 of 108 pairs, −0.04° (largest 1.4°), 12 of 12, 2 of 2).
- The criteria most likely to fail: **S3** (the largest shift limit of 2.5° if a coarse-domain microstructure raises the value by more than the 1.4° seen) and **S2** at pairs with a true difference of exactly 8° (3.5 against 4.5° measured is a 1° step against a spread of about ±0.5°).
- If a criterion fails it is reported as failed; the settings are not tuned on the fresh images, and a later version would be judged by a new criteria file.
