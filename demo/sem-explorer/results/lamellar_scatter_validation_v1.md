# Orientation scatter inside the lamellar areas: fresh validation (one run; criteria in `acceptance_lamellar_scatter_v1.md`, committed before the run)

Run on 29 Nov 2026 with the settings fixed beforehand. 76 images: 24 microstructures (seeds 5000 to 5023; true platelet scatter 5 to 26°, non-lamellar domains 0 to 0.6) under three conditions, plus 4 granular controls. **Four of the five criteria pass; S1 (rank correlation) fails: 0.871 against 0.90.** The settings were not changed after the run.

## Verdict
| criterion | result | passed |
|---|---|---|
| S1 Spearman correlation with the true platelet scatter ≥ 0.90 | **0.871** (72 images) | **NO** |
| S2 order of pairs whose true scatter differs by at least 8° (≥ 90 %) | 97.2 % of 432 pairs | yes |
| S3 independence from the non-lamellar share: median shift within ±1.0°, largest within ±2.5° | median +0.22°, largest 1.69° (18 cells) | yes |
| S4 stability across pixel size, ratio within 0.70 to 1.40 in ≥ 80 % of the pairs | 92 % of 24 pairs (median ratio 1.07) | yes |
| S5 no value for the granular controls | 4 of 4 | yes |

Median measured scatter by true platelet scatter: 5°: 3.7 / 8°: 4.2 / 12°: 4.7 / 16°: 6.2 / 20°: 7.7 / 26°: 8.5.

## Why S1 failed (read after the run, no setting changed)
- **The quantity is a compressed, window-scale scatter, so images of the same true scatter overlap in value** and the rank correlation over all 72 images, which ranks images within a level too, is lowered by that overlap. The level medians are perfectly monotone (rank correlation of the six medians: 1.00).
- **It is concentrated in the small fields of condition A** (5.55 nm/px, 4.3 × 2.8 µm: few platelets, few independent windows): rank correlation 0.79 there against 0.92 at 13.87 nm/px (both clean and noise 0.02). By non-lamellar fraction: 0.89 (none), 0.91 (0.3), 0.95 (0.6).
- **Order by size of the difference:** pairs whose true scatter differs by at least 4°: 90.5 % in the right order; at least 8°: 97.2 %; at least 12°: 98.8 %; at least 16°: 100 %. The measure separates low (5 to 8°) from high (16 to 26°) scatter reliably, and the middle levels less so.
- The one S4 pair outside 0.70 to 1.40 is 1.42 (seed 5018).

## What this means
- **Supported:** the quantity is not changed by the non-lamellar share (the point of building it), is stable across pixel size, gives no value without lamellae, and orders fields whose true scatter differs by 8° or more.
- **Not supported:** reading small differences. A difference of less than about 2 to 3° in the measured value (a true difference of 8 to 12°) should not be interpreted; small fields at 50 kx are noisier than the 20 kx fields.
- **Not tested:** real fracture surfaces (curved lamellae count as scatter; ribbon layers of different quality), and any physical meaning.

Per image:

| microstructure | true platelet scatter (deg) | non-lamellar fraction (nominal) | pixel size (nm/px), noise | status | measured scatter (deg) | lamellar fraction |
|---|---|---|---|---|---|---|
| seed 5000, R1, none | 5 | 0.0 | 5.55, 0.02 | determined | 2.7 | 1.00 |
| seed 5000, R1, none | 5 | 0.0 | 13.87, 0.02 | determined | 3.2 | 1.00 |
| seed 5000, R1, none | 5 | 0.0 | 13.87, 0.004 | determined | 3.1 | 1.00 |
| seed 5001, R3, none | 5 | 0.0 | 5.55, 0.02 | determined | 3.7 | 0.99 |
| seed 5001, R3, none | 5 | 0.0 | 13.87, 0.02 | determined | 4.1 | 0.99 |
| seed 5001, R3, none | 5 | 0.0 | 13.87, 0.004 | determined | 4.1 | 0.99 |
| seed 5002, R1, equiaxed | 5 | 0.3 | 5.55, 0.02 | determined | 3.7 | 0.35 |
| seed 5002, R1, equiaxed | 5 | 0.3 | 13.87, 0.02 | determined | 3.2 | 0.65 |
| seed 5002, R1, equiaxed | 5 | 0.3 | 13.87, 0.004 | determined | 3.2 | 0.65 |
| seed 5003, R3, equiaxed | 5 | 0.6 | 5.55, 0.02 | determined | 3.9 | 0.36 |
| seed 5003, R3, equiaxed | 5 | 0.6 | 13.87, 0.02 | determined | 4.0 | 0.65 |
| seed 5003, R3, equiaxed | 5 | 0.6 | 13.87, 0.004 | determined | 4.0 | 0.66 |
| seed 5004, R1, none | 8 | 0.0 | 5.55, 0.02 | determined | 2.9 | 1.00 |
| seed 5004, R1, none | 8 | 0.0 | 13.87, 0.02 | determined | 3.4 | 1.00 |
| seed 5004, R1, none | 8 | 0.0 | 13.87, 0.004 | determined | 3.4 | 1.00 |
| seed 5005, R3, none | 8 | 0.0 | 5.55, 0.02 | determined | 3.7 | 1.00 |
| seed 5005, R3, none | 8 | 0.0 | 13.87, 0.02 | determined | 4.7 | 0.99 |
| seed 5005, R3, none | 8 | 0.0 | 13.87, 0.004 | determined | 4.7 | 0.99 |
| seed 5006, R1, equiaxed | 8 | 0.3 | 5.55, 0.02 | determined | 4.5 | 0.73 |
| seed 5006, R1, equiaxed | 8 | 0.3 | 13.87, 0.02 | determined | 3.8 | 0.79 |
| seed 5006, R1, equiaxed | 8 | 0.3 | 13.87, 0.004 | determined | 3.8 | 0.80 |
| seed 5007, R3, equiaxed | 8 | 0.6 | 5.55, 0.02 | determined | 5.2 | 0.93 |
| seed 5007, R3, equiaxed | 8 | 0.6 | 13.87, 0.02 | determined | 5.0 | 0.47 |
| seed 5007, R3, equiaxed | 8 | 0.6 | 13.87, 0.004 | determined | 5.0 | 0.47 |
| seed 5008, R1, none | 12 | 0.0 | 5.55, 0.02 | determined | 3.7 | 1.00 |
| seed 5008, R1, none | 12 | 0.0 | 13.87, 0.02 | determined | 4.3 | 1.00 |
| seed 5008, R1, none | 12 | 0.0 | 13.87, 0.004 | determined | 4.2 | 1.00 |
| seed 5009, R3, none | 12 | 0.0 | 5.55, 0.02 | determined | 5.1 | 1.00 |
| seed 5009, R3, none | 12 | 0.0 | 13.87, 0.02 | determined | 5.5 | 0.99 |
| seed 5009, R3, none | 12 | 0.0 | 13.87, 0.004 | determined | 5.5 | 0.99 |
| seed 5010, R1, equiaxed | 12 | 0.3 | 5.55, 0.02 | determined | 3.9 | 1.00 |
| seed 5010, R1, equiaxed | 12 | 0.3 | 13.87, 0.02 | determined | 4.3 | 0.59 |
| seed 5010, R1, equiaxed | 12 | 0.3 | 13.87, 0.004 | determined | 4.3 | 0.59 |
| seed 5011, R3, equiaxed | 12 | 0.6 | 5.55, 0.02 | determined | 6.5 | 0.98 |
| seed 5011, R3, equiaxed | 12 | 0.6 | 13.87, 0.02 | determined | 5.8 | 0.53 |
| seed 5011, R3, equiaxed | 12 | 0.6 | 13.87, 0.004 | determined | 5.8 | 0.53 |
| seed 5012, R1, none | 16 | 0.0 | 5.55, 0.02 | determined | 4.8 | 1.00 |
| seed 5012, R1, none | 16 | 0.0 | 13.87, 0.02 | determined | 5.1 | 0.99 |
| seed 5012, R1, none | 16 | 0.0 | 13.87, 0.004 | determined | 5.1 | 1.00 |
| seed 5013, R3, none | 16 | 0.0 | 5.55, 0.02 | low_confidence | 9.1 | 0.94 |
| seed 5013, R3, none | 16 | 0.0 | 13.87, 0.02 | determined | 6.8 | 0.98 |
| seed 5013, R3, none | 16 | 0.0 | 13.87, 0.004 | determined | 6.8 | 0.98 |
| seed 5014, R1, equiaxed | 16 | 0.3 | 5.55, 0.02 | determined | 4.2 | 0.78 |
| seed 5014, R1, equiaxed | 16 | 0.3 | 13.87, 0.02 | determined | 5.8 | 0.81 |
| seed 5014, R1, equiaxed | 16 | 0.3 | 13.87, 0.004 | determined | 5.9 | 0.82 |
| seed 5015, R3, equiaxed | 16 | 0.6 | 5.55, 0.02 | determined | 6.4 | 0.31 |
| seed 5015, R3, equiaxed | 16 | 0.6 | 13.87, 0.02 | determined | 6.9 | 0.63 |
| seed 5015, R3, equiaxed | 16 | 0.6 | 13.87, 0.004 | determined | 6.8 | 0.64 |
| seed 5016, R1, none | 20 | 0.0 | 5.55, 0.02 | determined | 7.3 | 0.95 |
| seed 5016, R1, none | 20 | 0.0 | 13.87, 0.02 | determined | 6.6 | 0.93 |
| seed 5016, R1, none | 20 | 0.0 | 13.87, 0.004 | determined | 6.7 | 0.94 |
| seed 5017, R3, none | 20 | 0.0 | 5.55, 0.02 | determined | 8.1 | 0.94 |
| seed 5017, R3, none | 20 | 0.0 | 13.87, 0.02 | determined | 8.6 | 0.94 |
| seed 5017, R3, none | 20 | 0.0 | 13.87, 0.004 | determined | 8.6 | 0.95 |
| seed 5018, R1, equiaxed | 20 | 0.3 | 5.55, 0.02 | determined | 4.5 | 0.97 |
| seed 5018, R1, equiaxed | 20 | 0.3 | 13.87, 0.02 | determined | 6.4 | 0.90 |
| seed 5018, R1, equiaxed | 20 | 0.3 | 13.87, 0.004 | determined | 6.5 | 0.90 |
| seed 5019, R3, equiaxed | 20 | 0.6 | 5.55, 0.02 | determined | 8.3 | 0.16 |
| seed 5019, R3, equiaxed | 20 | 0.6 | 13.87, 0.02 | determined | 9.2 | 0.52 |
| seed 5019, R3, equiaxed | 20 | 0.6 | 13.87, 0.004 | determined | 9.2 | 0.53 |
| seed 5020, R1, none | 26 | 0.0 | 5.55, 0.02 | determined | 5.9 | 0.91 |
| seed 5020, R1, none | 26 | 0.0 | 13.87, 0.02 | determined | 7.7 | 0.86 |
| seed 5020, R1, none | 26 | 0.0 | 13.87, 0.004 | determined | 7.8 | 0.87 |
| seed 5021, R3, none | 26 | 0.0 | 5.55, 0.02 | determined | 9.1 | 0.85 |
| seed 5021, R3, none | 26 | 0.0 | 13.87, 0.02 | low_confidence | 9.7 | 0.83 |
| seed 5021, R3, none | 26 | 0.0 | 13.87, 0.004 | low_confidence | 9.7 | 0.84 |
| seed 5022, R1, equiaxed | 26 | 0.3 | 5.55, 0.02 | determined | 7.9 | 0.27 |
| seed 5022, R1, equiaxed | 26 | 0.3 | 13.87, 0.02 | low_confidence | 8.0 | 0.65 |
| seed 5022, R1, equiaxed | 26 | 0.3 | 13.87, 0.004 | low_confidence | 8.0 | 0.67 |
| seed 5023, R3, equiaxed | 26 | 0.6 | 5.55, 0.02 | determined | 9.2 | 0.62 |
| seed 5023, R3, equiaxed | 26 | 0.6 | 13.87, 0.02 | determined | 9.1 | 0.63 |
| seed 5023, R3, equiaxed | 26 | 0.6 | 13.87, 0.004 | determined | 9.2 | 0.65 |
| seed 5100, R1, granular | 0 | 1.0 | 5.55, 0.02 | determined | – | – |
| seed 5101, R3, granular | 0 | 1.0 | 5.55, 0.02 | determined | – | – |
| seed 5100, R1, granular | 0 | 1.0 | 13.87, 0.02 | determined | – | – |
| seed 5101, R3, granular | 0 | 1.0 | 13.87, 0.02 | determined | – | – |
