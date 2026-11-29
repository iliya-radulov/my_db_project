# Region map, version 2: fresh validation (one run; criteria in `acceptance_region_map_v2.md`, committed before the run)

Run on 29 Nov 2026 with the settings fixed beforehand. 218 images: 18 microstructures (seeds 4000 to 4017) under nine conditions (162), 54 low-contrast images, 2 at 27 nm/px. **Six of the seven criteria pass; V1 (no false refusals) fails narrowly: 5.8 % against 5 %.** The settings were not changed after the run.

## Verdict
| criterion | result | passed |
|---|---|---|
| V1 at most 5 % false refusals (oracle signal-to-noise ≥ 2) | **10 of 173 refused = 5.8 %** (all from two microstructures, see below) | **NO** |
| V2 at least 90 % of the noise-dominated images (oracle ≤ 1.3, correlation ≤ 0.6 px) refused | 24 of 24 (estimated signal-to-noise 1.16 to 1.43) | yes |
| V3 accuracy within 0.10: aligned ≥ 90 %, other direction ≥ 95 %, non-lamellar ≥ 85 % | aligned **1.000** (bias -0.004), other direction **0.961** (+0.027), non-lamellar **0.901** (-0.024) | yes (other direction and non-lamellar close to the limit) |
| V4 axis within 5° | 1.000 of 149, at most 2.2° | yes |
| V5 aligned-only controls ≥ 0.90 | lowest 0.992 (13 images) | yes |
| V6 27 nm/px refused | 2 of 2 | yes |
| V7 aligned and non-lamellar ≥ 80 % for each noise correlation (0 / 0.6 / 1.2 px) | aligned 1.00 / 1.00 / 1.00; non-lamellar 0.88 / 0.89 / 0.94 | yes |
Informational: isotropic alone 0.86 and no texture alone 0.78 within 0.10 (they failed in version 1 and are not judged here). Images flagged low confidence: 6, all one microstructure (4012: rotated domains of 0.7, two nearly equal directions).

## What the clean conditions show (the failure that version 2 repairs)
On the four clean conditions F to I (noise of 1 to 2.6 grey levels; 72 images) 68 are measured; version 1 refused such images or reported a signal-to-noise of 2 to 7 where the true one is 20 to 140 (see `region_map_dev_v2.md`). In these 68: aligned within 0.10 in 1.00, other direction 0.94, non-lamellar 0.85.
The second-difference fallback was used for 5 of 18 images of condition F, 2 of 18 of G, 14 of 18 of I (noise correlation 1.2 px), 10 of 18 of E (13.87 nm/px, 0.03 / 1.2), and for none at noise 0.01 or higher with a correlation of 0.6 px or less.

## Where it fails
- **V1: the 10 false refusals are two microstructures** (4000, the aligned-only control, and 4010, rotated domains of 0.3; both family R1, platelets of 75 nm = 5.4 px at 13.87 nm/px) **at 13.87 nm/px, in all five conditions each**, with an estimated signal-to-noise of 1.41 to 1.49 whatever the noise (true 3.7 to 37). The images are textured everywhere, so even the smoothest blocks have a lag-1 difference dominated by the platelets: the fitted noise is
  23 to 26 grey levels at every true noise from 1 to 10, and the signal-to-noise estimate sits just under the guard of 1.5. The same microstructures are measured at 5.55 nm/px. This is the weakness named in the development note ("a fully textured image still inflates the lag estimate"). The guard stays conservative where the platelets are fine and everywhere textured.
- **V3, non-lamellar:** misses concentrate in the microstructures with many smooth blocks and coarse equiaxed cells, as in version 1 (4015: blocks of 0.4, within 0.10 in 0.44 of its images, worst 0.16; 4005: blocks of 0.3 with cells of 300 nm, 0.22, worst 0.13; 4004: cells of 500 nm, 0.78, worst 0.10).
  The other-direction share has a worst error of 0.18 (4015), the interface between two directions again.
- **Between a true signal-to-noise of 1.3 and 2.0** (19 images, not a criterion) 15 are determined and 4 refused: the guard at 1.5 is not sharp there.
- Not tested: real images; noise correlated over more than 1.2 px (it cannot be told from texture and is under-estimated).

## What this means
- The failure found on real images (a noise estimate at its bound on very clean images, with a meaningless signal-to-noise) is repaired on synthetic images with the same noise level: no clean image of the clean conditions is refused except for two fine-platelet microstructures at 13.87 nm/px, and noise-dominated images (24 of 24) are still refused.
- **The non-lamellar share (isotropic + no texture) is validated** at 0.90 within 0.10 (limit 0.85), unlike the two shares separately; the recommendation of version 1 (report them together) now has a validated number behind it.
- The guard can still refuse a clean, fine, fully textured image at 13.87 nm/px; the reported reason then says that the texture is too weak against the noise, which is wrong for such an image. A refusal must be read with the image.

Per image (truth and measurement as aligned / other direction / isotropic / no texture):

| microstructure | pixel size (nm/px), noise, correlation (px), contrast | oracle signal-to-noise | truth: aligned / other / isotropic / no texture | measured | status | signal-to-noise (method) | axis error (deg) |
|---|---|---|---|---|---|---|---|
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 14.9 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 4.6 (lag) | 1.2 |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 7.6 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.9 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 8.4 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 1.5 (lag) | 1.4 |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.8 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.004, 0.6, 1 | 74.2 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 3.7 (lag) | 1.2 |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.004, 0.6, 1 | 37.8 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.5 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.01, 0, 1 | 25.1 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.5 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.01, 1.2, 1 | 16.0 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 3.7 (lag) | 1.2 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 5.55, 0.02, 0.6, 1 | 13.7 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 15.0 (lag) | 0.7 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.02, 0.6, 1 | 7.3 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.00/0.01 | determined | 3.1 (lag) | 0.0 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.04, 0.6, 1 | 3.7 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 2.7 (lag) | 0.0 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.03, 0, 1 | 8.0 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.00/0.01 | determined | 4.1 (lag) | 0.0 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.03, 1.2, 1 | 3.6 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 2.4 (lag) | 0.0 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 5.55, 0.004, 0.6, 1 | 68.5 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 34.6 (lag) | 0.6 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.004, 0.6, 1 | 36.0 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.00/0.01 | determined | 2.9 (lag) | 0.0 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.01, 0, 1 | 23.9 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.00/0.01 | determined | 3.3 (lag) | 0.0 |
| seed 4001, R3, none 0.00, blocks 0.00, scatter 8° | 5.55, 0.01, 1.2, 1 | 14.7 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 273.0 (second_difference) | 0.7 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 14.6 | 0.98/0.00/0.02/0.00 | 0.98/0.00/0.02/0.00 | determined | 4.1 (lag) | 0.2 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 7.1 | 0.79/0.00/0.21/0.00 | 0.79/0.00/0.20/0.00 | determined | 1.9 (lag) | 0.4 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.6 | 0.79/0.00/0.21/0.00 | 0.78/0.00/0.22/0.00 | determined | 1.8 (lag) | 0.4 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 7.8 | 0.79/0.00/0.21/0.00 | 0.79/0.00/0.20/0.00 | determined | 2.0 (lag) | 0.4 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.5 | 0.79/0.00/0.21/0.00 | 0.78/0.00/0.21/0.00 | determined | 1.9 (lag) | 0.4 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 5.55, 0.004, 0.6, 1 | 73.0 | 0.98/0.00/0.02/0.00 | 0.98/0.00/0.02/0.00 | determined | 4.3 (lag) | 0.2 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.004, 0.6, 1 | 35.0 | 0.79/0.00/0.21/0.00 | 0.79/0.00/0.20/0.00 | determined | 2.0 (lag) | 0.4 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.01, 0, 1 | 23.2 | 0.79/0.00/0.21/0.00 | 0.79/0.00/0.20/0.00 | determined | 2.0 (lag) | 0.4 |
| seed 4002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 5.55, 0.01, 1.2, 1 | 15.7 | 0.98/0.00/0.02/0.00 | 0.98/0.00/0.02/0.00 | determined | 3.9 (lag) | 0.2 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.02, 0.6, 1 | 13.2 | 0.71/0.00/0.00/0.29 | 0.71/0.04/0.06/0.19 | determined | 15.7 (lag) | 0.6 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0.6, 1 | 6.7 | 0.60/0.00/0.27/0.13 | 0.62/0.05/0.19/0.14 | determined | 5.4 (lag) | 1.3 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.4 | 0.60/0.00/0.27/0.13 | 0.61/0.04/0.23/0.12 | determined | 3.4 (lag) | 1.3 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0, 1 | 7.4 | 0.60/0.00/0.27/0.13 | 0.62/0.05/0.19/0.14 | determined | 6.5 (lag) | 1.3 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.3 | 0.60/0.00/0.27/0.13 | 0.61/0.04/0.22/0.12 | determined | 18.1 (second_difference) | 1.3 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.004, 0.6, 1 | 65.7 | 0.71/0.00/0.00/0.29 | 0.71/0.04/0.05/0.19 | determined | 51.3 (lag) | 0.6 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.004, 0.6, 1 | 33.1 | 0.60/0.00/0.27/0.13 | 0.62/0.05/0.18/0.15 | determined | 17.4 (second_difference) | 1.4 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.01, 0, 1 | 22.0 | 0.60/0.00/0.27/0.13 | 0.62/0.05/0.18/0.15 | determined | 11.1 (lag) | 1.4 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.01, 1.2, 1 | 14.1 | 0.71/0.00/0.00/0.29 | 0.71/0.04/0.05/0.19 | determined | 174.8 (second_difference) | 0.6 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 5.55, 0.02, 0.6, 1 | 13.7 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 8.7 (lag) | 0.1 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.02, 0.6, 1 | 6.2 | 0.51/0.00/0.49/0.00 | 0.54/0.07/0.24/0.15 | determined | 4.3 (lag) | 1.1 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.04, 0.6, 1 | 3.2 | 0.51/0.00/0.49/0.00 | 0.53/0.05/0.30/0.12 | determined | 3.1 (lag) | 1.0 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.03, 0, 1 | 6.9 | 0.51/0.00/0.49/0.00 | 0.54/0.07/0.24/0.15 | determined | 5.5 (lag) | 1.1 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.03, 1.2, 1 | 3.1 | 0.51/0.00/0.49/0.00 | 0.54/0.06/0.29/0.11 | determined | 44.3 (second_difference) | 1.0 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 5.55, 0.004, 0.6, 1 | 68.4 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 7.7 (lag) | 0.1 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.004, 0.6, 1 | 30.7 | 0.51/0.00/0.49/0.00 | 0.54/0.07/0.22/0.16 | determined | 4.0 (lag) | 1.2 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.01, 0, 1 | 20.4 | 0.51/0.00/0.49/0.00 | 0.54/0.07/0.22/0.16 | determined | 5.6 (lag) | 1.1 |
| seed 4004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 5.55, 0.01, 1.2, 1 | 14.7 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 181.9 (second_difference) | 0.1 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.02, 0.6, 1 | 11.3 | 0.27/0.00/0.48/0.25 | 0.28/0.11/0.47/0.14 | determined | 13.2 (lag) | 0.5 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.02, 0.6, 1 | 6.0 | 0.40/0.00/0.37/0.23 | 0.41/0.09/0.32/0.17 | determined | 5.7 (lag) | 1.5 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.04, 0.6, 1 | 3.1 | 0.40/0.00/0.37/0.23 | 0.40/0.08/0.37/0.16 | determined | 3.3 (lag) | 1.4 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 0, 1 | 6.6 | 0.40/0.00/0.37/0.23 | 0.41/0.09/0.32/0.17 | determined | 6.4 (lag) | 1.5 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 1.2, 1 | 3.1 | 0.40/0.00/0.37/0.23 | 0.40/0.09/0.35/0.16 | determined | 53.8 (second_difference) | 1.4 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.004, 0.6, 1 | 56.5 | 0.27/0.00/0.48/0.25 | 0.29/0.11/0.46/0.14 | determined | 42.4 (lag) | 0.4 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.004, 0.6, 1 | 29.7 | 0.40/0.00/0.37/0.23 | 0.42/0.10/0.30/0.18 | determined | 8.7 (lag) | 1.4 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.01, 0, 1 | 19.8 | 0.40/0.00/0.37/0.23 | 0.42/0.10/0.30/0.18 | determined | 12.7 (lag) | 1.4 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.01, 1.2, 1 | 12.2 | 0.27/0.00/0.48/0.25 | 0.29/0.11/0.47/0.14 | determined | 225.7 (second_difference) | 0.5 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 5.55, 0.02, 0.6, 1 | 12.7 | 0.43/0.00/0.55/0.03 | 0.45/0.05/0.40/0.11 | determined | 14.8 (lag) | 0.3 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0.6, 1 | 7.2 | 0.74/0.00/0.12/0.14 | 0.77/0.02/0.07/0.15 | determined | 6.2 (lag) | 0.8 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.7 | 0.74/0.00/0.12/0.14 | 0.76/0.01/0.09/0.14 | determined | 3.7 (lag) | 0.8 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0, 1 | 7.9 | 0.74/0.00/0.12/0.14 | 0.77/0.02/0.07/0.15 | determined | 7.3 (lag) | 0.8 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.6 | 0.74/0.00/0.12/0.14 | 0.76/0.02/0.08/0.14 | determined | 25.2 (second_difference) | 0.8 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 5.55, 0.004, 0.6, 1 | 63.1 | 0.43/0.00/0.55/0.03 | 0.45/0.05/0.39/0.11 | determined | 61.6 (lag) | 0.4 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.004, 0.6, 1 | 35.5 | 0.74/0.00/0.12/0.14 | 0.77/0.02/0.06/0.15 | determined | 24.3 (second_difference) | 0.8 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.01, 0, 1 | 23.6 | 0.74/0.00/0.12/0.14 | 0.77/0.02/0.06/0.15 | determined | 12.7 (lag) | 0.8 |
| seed 4006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 5.55, 0.01, 1.2, 1 | 13.6 | 0.43/0.00/0.55/0.03 | 0.45/0.05/0.40/0.11 | determined | 251.8 (second_difference) | 0.3 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 14.8 | 0.78/0.00/0.22/0.00 | 0.76/0.00/0.24/0.00 | determined | 3.8 (lag) | 0.4 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 7.5 | 0.71/0.00/0.29/0.00 | 0.69/0.01/0.30/0.00 | determined | 1.8 (lag) | 0.3 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.8 | 0.71/0.00/0.29/0.00 | 0.69/0.00/0.31/0.00 | determined | 1.7 (lag) | 0.3 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 8.2 | 0.71/0.00/0.29/0.00 | 0.69/0.01/0.30/0.00 | determined | 1.8 (lag) | 0.2 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.7 | 0.71/0.00/0.29/0.00 | 0.69/0.00/0.31/0.00 | determined | 1.7 (lag) | 0.3 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 5.55, 0.004, 0.6, 1 | 73.8 | 0.78/0.00/0.22/0.00 | 0.76/0.00/0.24/0.00 | determined | 3.5 (lag) | 0.3 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.004, 0.6, 1 | 37.1 | 0.71/0.00/0.29/0.00 | 0.70/0.01/0.30/0.00 | determined | 1.7 (lag) | 0.2 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.01, 0, 1 | 24.6 | 0.71/0.00/0.29/0.00 | 0.70/0.01/0.30/0.00 | determined | 1.7 (lag) | 0.2 |
| seed 4007, R1, random 0.30, blocks 0.00, scatter 12° | 5.55, 0.01, 1.2, 1 | 15.9 | 0.78/0.00/0.22/0.00 | 0.76/0.00/0.24/0.00 | determined | 3.5 (lag) | 0.4 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.02, 0.6, 1 | 12.8 | 0.70/0.00/0.23/0.07 | 0.70/0.04/0.23/0.03 | determined | 13.1 (lag) | 1.2 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.02, 0.6, 1 | 6.6 | 0.44/0.00/0.38/0.18 | 0.44/0.08/0.36/0.12 | determined | 5.9 (lag) | 0.7 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.4 | 0.44/0.00/0.38/0.18 | 0.43/0.07/0.40/0.11 | determined | 3.4 (lag) | 0.8 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 0, 1 | 7.3 | 0.44/0.00/0.38/0.18 | 0.44/0.08/0.36/0.12 | determined | 6.7 (lag) | 0.7 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.3 | 0.44/0.00/0.38/0.18 | 0.43/0.07/0.39/0.11 | determined | 33.6 (second_difference) | 0.8 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.004, 0.6, 1 | 63.7 | 0.70/0.00/0.23/0.07 | 0.70/0.04/0.23/0.03 | determined | 25.5 (lag) | 1.1 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.004, 0.6, 1 | 32.9 | 0.44/0.00/0.38/0.18 | 0.44/0.08/0.35/0.12 | determined | 7.6 (lag) | 0.7 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.01, 0, 1 | 21.8 | 0.44/0.00/0.38/0.18 | 0.44/0.08/0.35/0.12 | determined | 12.4 (lag) | 0.7 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.01, 1.2, 1 | 13.7 | 0.70/0.00/0.23/0.07 | 0.70/0.04/0.23/0.03 | determined | 254.1 (second_difference) | 1.2 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 5.55, 0.02, 0.6, 1 | 15.0 | 0.75/0.00/0.25/0.00 | 0.75/0.01/0.24/0.00 | determined | 4.8 (lag) | 0.4 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.02, 0.6, 1 | 7.7 | 0.61/0.00/0.39/0.00 | 0.61/0.00/0.39/0.00 | determined | 1.6 (lag) | 1.1 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.04, 0.6, 1 | 3.9 | 0.61/0.00/0.39/0.00 | 0.60/0.00/0.39/0.00 | determined | 1.5 (lag) | 1.1 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.03, 0, 1 | 8.5 | 0.61/0.00/0.39/0.00 | 0.61/0.00/0.39/0.00 | determined | 1.6 (lag) | 1.1 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.03, 1.2, 1 | 3.8 | 0.61/0.00/0.39/0.00 | 0.61/0.00/0.39/0.00 | determined | 1.6 (lag) | 1.1 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 5.55, 0.004, 0.6, 1 | 75.0 | 0.75/0.00/0.25/0.00 | 0.75/0.01/0.24/0.00 | determined | 119.3 (second_difference) | 0.4 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.004, 0.6, 1 | 38.2 | 0.61/0.00/0.39/0.00 | 0.61/0.00/0.38/0.00 | determined | 1.6 (lag) | 1.1 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.01, 0, 1 | 25.4 | 0.61/0.00/0.39/0.00 | 0.61/0.00/0.38/0.00 | determined | 1.6 (lag) | 1.1 |
| seed 4009, R1, random 0.50, blocks 0.00, scatter 8° | 5.55, 0.01, 1.2, 1 | 16.1 | 0.75/0.00/0.25/0.00 | 0.75/0.01/0.24/0.00 | determined | 149.4 (second_difference) | 0.4 |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 15.1 | 0.70/0.30/0.00/0.00 | 0.67/0.26/0.07/0.00 | determined | 5.2 (lag) | 1.8 |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 7.5 | 0.79/0.21/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.8 | 0.79/0.21/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 8.3 | 0.79/0.21/0.00/0.00 | 0.76/0.20/0.04/0.00 | determined | 1.6 (lag) | 1.0 |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.7 | 0.79/0.21/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 5.55, 0.004, 0.6, 1 | 75.2 | 0.70/0.30/0.00/0.00 | 0.67/0.26/0.07/0.00 | determined | 149.7 (second_difference) | 1.8 |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.004, 0.6, 1 | 37.3 | 0.79/0.21/0.00/0.00 | – | not_determined | 1.5 (lag) | – |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.01, 0, 1 | 24.8 | 0.79/0.21/0.00/0.00 | – | not_determined | 1.5 (lag) | – |
| seed 4010, R1, rotated 0.30, blocks 0.00, scatter 12° | 5.55, 0.01, 1.2, 1 | 16.2 | 0.70/0.30/0.00/0.00 | 0.67/0.26/0.07/0.00 | determined | 199.9 (second_difference) | 1.8 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.02, 0.6, 1 | 13.1 | 0.56/0.33/0.00/0.11 | 0.52/0.31/0.10/0.07 | determined | 14.7 (lag) | 1.5 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.02, 0.6, 1 | 6.6 | 0.56/0.19/0.00/0.25 | 0.54/0.20/0.10/0.17 | determined | 6.4 (lag) | 0.4 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.4 | 0.56/0.19/0.00/0.25 | 0.53/0.19/0.12/0.16 | determined | 3.7 (lag) | 0.5 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 0, 1 | 7.3 | 0.56/0.19/0.00/0.25 | 0.54/0.20/0.10/0.17 | determined | 7.0 (lag) | 0.4 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.3 | 0.56/0.19/0.00/0.25 | 0.54/0.19/0.12/0.16 | determined | 33.3 (second_difference) | 0.5 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.004, 0.6, 1 | 65.2 | 0.56/0.33/0.00/0.11 | 0.52/0.31/0.10/0.07 | determined | 40.2 (lag) | 1.5 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.004, 0.6, 1 | 32.6 | 0.56/0.19/0.00/0.25 | 0.54/0.20/0.09/0.17 | determined | 12.1 (lag) | 0.4 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.01, 0, 1 | 21.6 | 0.56/0.19/0.00/0.25 | 0.54/0.20/0.09/0.17 | determined | 15.6 (lag) | 0.4 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.01, 1.2, 1 | 14.0 | 0.56/0.33/0.00/0.11 | 0.52/0.31/0.10/0.07 | determined | 259.7 (second_difference) | 1.6 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 5.55, 0.02, 0.6, 1 | 15.4 | 0.71/0.29/0.00/0.00 | 0.69/0.27/0.04/0.00 | determined | 6.9 (lag) | 2.2 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.02, 0.6, 1 | 7.8 | 0.53/0.47/0.00/0.00 | 0.48/0.44/0.08/0.00 | low_confidence | 1.5 (lag) | 1.9 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.04, 0.6, 1 | 4.0 | 0.53/0.47/0.00/0.00 | 0.46/0.43/0.11/0.00 | low_confidence | 1.6 (lag) | 1.7 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.03, 0, 1 | 8.7 | 0.53/0.47/0.00/0.00 | 0.48/0.44/0.08/0.00 | low_confidence | 1.8 (lag) | 1.9 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.03, 1.2, 1 | 3.9 | 0.53/0.47/0.00/0.00 | 0.47/0.44/0.10/0.00 | low_confidence | 1.5 (lag) | 1.8 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 5.55, 0.004, 0.6, 1 | 76.8 | 0.71/0.29/0.00/0.00 | 0.69/0.27/0.04/0.00 | determined | 152.7 (second_difference) | 2.2 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.004, 0.6, 1 | 39.0 | 0.53/0.47/0.00/0.00 | 0.48/0.44/0.08/0.00 | low_confidence | 1.6 (lag) | 2.0 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.01, 0, 1 | 25.9 | 0.53/0.47/0.00/0.00 | 0.48/0.44/0.08/0.00 | low_confidence | 1.6 (lag) | 2.0 |
| seed 4012, R1, rotated 0.70, blocks 0.00, scatter 16° | 5.55, 0.01, 1.2, 1 | 16.5 | 0.71/0.29/0.00/0.00 | 0.69/0.27/0.04/0.00 | determined | 203.9 (second_difference) | 2.2 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 5.55, 0.02, 0.6, 1 | 12.0 | 0.62/0.00/0.00/0.38 | 0.64/0.05/0.06/0.25 | determined | 13.7 (lag) | 1.5 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.02, 0.6, 1 | 6.3 | 0.76/0.00/0.00/0.24 | 0.75/0.04/0.05/0.16 | determined | 6.1 (lag) | 0.4 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.3 | 0.76/0.00/0.00/0.24 | 0.74/0.04/0.07/0.15 | determined | 3.4 (lag) | 0.4 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.03, 0, 1 | 7.0 | 0.76/0.00/0.00/0.24 | 0.75/0.04/0.05/0.16 | determined | 6.6 (lag) | 0.4 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.2 | 0.76/0.00/0.00/0.24 | 0.75/0.04/0.06/0.15 | determined | 44.8 (second_difference) | 0.4 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 5.55, 0.004, 0.6, 1 | 59.8 | 0.62/0.00/0.00/0.38 | 0.64/0.05/0.06/0.25 | determined | 43.6 (lag) | 1.5 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.004, 0.6, 1 | 31.2 | 0.76/0.00/0.00/0.24 | 0.75/0.04/0.04/0.17 | determined | 9.1 (lag) | 0.4 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.01, 0, 1 | 20.7 | 0.76/0.00/0.00/0.24 | 0.75/0.04/0.04/0.17 | determined | 13.2 (lag) | 0.4 |
| seed 4013, R3, none 0.00, blocks 0.20, scatter 12° | 5.55, 0.01, 1.2, 1 | 12.9 | 0.62/0.00/0.00/0.38 | 0.64/0.05/0.06/0.25 | determined | 238.5 (second_difference) | 1.5 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.02, 0.6, 1 | 15.0 | 0.95/0.00/0.00/0.05 | 0.97/0.00/0.01/0.03 | determined | 11.7 (lag) | 0.6 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.02, 0.6, 1 | 7.4 | 0.81/0.00/0.00/0.19 | 0.84/0.03/0.02/0.12 | determined | 7.2 (lag) | 0.2 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.04, 0.6, 1 | 3.8 | 0.81/0.00/0.00/0.19 | 0.83/0.03/0.03/0.11 | determined | 4.0 (lag) | 0.2 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 0, 1 | 8.2 | 0.81/0.00/0.00/0.19 | 0.84/0.03/0.02/0.12 | determined | 7.8 (lag) | 0.2 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 1.2, 1 | 3.7 | 0.81/0.00/0.00/0.19 | 0.84/0.03/0.02/0.11 | determined | 23.8 (second_difference) | 0.2 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.004, 0.6, 1 | 75.0 | 0.95/0.00/0.00/0.05 | 0.97/0.00/0.01/0.03 | determined | 149.3 (second_difference) | 0.7 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.004, 0.6, 1 | 36.9 | 0.81/0.00/0.00/0.19 | 0.83/0.03/0.02/0.12 | determined | 13.7 (lag) | 0.2 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.01, 0, 1 | 24.5 | 0.81/0.00/0.00/0.19 | 0.83/0.03/0.02/0.12 | determined | 19.1 (lag) | 0.2 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.01, 1.2, 1 | 16.1 | 0.95/0.00/0.00/0.05 | 0.97/0.00/0.01/0.03 | determined | 199.3 (second_difference) | 0.6 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 5.55, 0.02, 0.6, 1 | 12.0 | 0.57/0.00/0.01/0.43 | 0.54/0.18/0.05/0.22 | determined | 14.2 (lag) | 0.2 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.02, 0.6, 1 | 6.2 | 0.52/0.00/0.16/0.32 | 0.56/0.07/0.17/0.21 | determined | 6.7 (lag) | 0.7 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.04, 0.6, 1 | 3.2 | 0.52/0.00/0.16/0.32 | 0.55/0.06/0.19/0.19 | determined | 3.6 (lag) | 0.7 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.03, 0, 1 | 6.9 | 0.52/0.00/0.16/0.32 | 0.56/0.07/0.17/0.21 | determined | 6.9 (lag) | 0.7 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.03, 1.2, 1 | 3.1 | 0.52/0.00/0.16/0.32 | 0.55/0.07/0.19/0.19 | determined | 55.5 (second_difference) | 0.7 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 5.55, 0.004, 0.6, 1 | 59.9 | 0.57/0.00/0.01/0.43 | 0.54/0.18/0.05/0.22 | determined | 62.4 (lag) | 0.2 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.004, 0.6, 1 | 30.9 | 0.52/0.00/0.16/0.32 | 0.56/0.07/0.16/0.21 | determined | 17.4 (lag) | 0.6 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.01, 0, 1 | 20.5 | 0.52/0.00/0.16/0.32 | 0.56/0.07/0.16/0.21 | determined | 17.9 (lag) | 0.6 |
| seed 4015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 5.55, 0.01, 1.2, 1 | 12.9 | 0.57/0.00/0.01/0.43 | 0.54/0.18/0.05/0.22 | determined | 16.1 (lag) | 0.2 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 5.55, 0.02, 0.6, 1 | 12.5 | 0.57/0.00/0.00/0.43 | 0.55/0.07/0.10/0.28 | determined | 14.2 (lag) | 1.2 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.02, 0.6, 1 | 6.1 | 0.41/0.00/0.13/0.45 | 0.40/0.06/0.24/0.29 | determined | 6.2 (lag) | 0.6 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.04, 0.6, 1 | 3.2 | 0.41/0.00/0.13/0.45 | 0.39/0.06/0.28/0.28 | determined | 3.6 (lag) | 0.6 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.03, 0, 1 | 6.7 | 0.41/0.00/0.13/0.45 | 0.40/0.06/0.24/0.29 | determined | 6.6 (lag) | 0.6 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.03, 1.2, 1 | 3.1 | 0.41/0.00/0.13/0.45 | 0.40/0.06/0.27/0.28 | determined | 54.5 (second_difference) | 0.5 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 5.55, 0.004, 0.6, 1 | 62.1 | 0.57/0.00/0.00/0.43 | 0.55/0.07/0.10/0.28 | determined | 46.5 (lag) | 1.1 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.004, 0.6, 1 | 30.2 | 0.41/0.00/0.13/0.45 | 0.41/0.07/0.23/0.29 | determined | 9.6 (lag) | 0.6 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.01, 0, 1 | 20.1 | 0.41/0.00/0.13/0.45 | 0.41/0.07/0.23/0.29 | determined | 13.0 (lag) | 0.6 |
| seed 4016, R1, random 0.30, blocks 0.40, scatter 16° | 5.55, 0.01, 1.2, 1 | 13.4 | 0.57/0.00/0.00/0.43 | 0.55/0.07/0.10/0.28 | determined | 247.9 (second_difference) | 1.2 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 5.55, 0.02, 0.6, 1 | 14.2 | 0.79/0.21/0.00/0.00 | 0.75/0.19/0.04/0.02 | determined | 12.4 (lag) | 0.5 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.02, 0.6, 1 | 7.1 | 0.65/0.23/0.00/0.12 | 0.62/0.22/0.06/0.09 | determined | 3.4 (lag) | 0.8 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.04, 0.6, 1 | 3.6 | 0.65/0.23/0.00/0.12 | 0.62/0.21/0.08/0.09 | determined | 2.8 (lag) | 0.7 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.03, 0, 1 | 7.8 | 0.65/0.23/0.00/0.12 | 0.62/0.22/0.06/0.09 | determined | 4.6 (lag) | 0.7 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.03, 1.2, 1 | 3.5 | 0.65/0.23/0.00/0.12 | 0.62/0.22/0.07/0.09 | determined | 2.4 (lag) | 0.8 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 5.55, 0.004, 0.6, 1 | 70.7 | 0.79/0.21/0.00/0.00 | 0.75/0.19/0.04/0.02 | determined | 140.6 (second_difference) | 0.5 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.004, 0.6, 1 | 35.0 | 0.65/0.23/0.00/0.12 | 0.63/0.22/0.06/0.09 | determined | 3.4 (lag) | 0.8 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.01, 0, 1 | 23.2 | 0.65/0.23/0.00/0.12 | 0.62/0.22/0.06/0.09 | determined | 3.9 (lag) | 0.8 |
| seed 4017, R3, rotated 0.30, blocks 0.30, scatter 8° | 5.55, 0.01, 1.2, 1 | 15.2 | 0.79/0.21/0.00/0.00 | 0.75/0.19/0.04/0.02 | determined | 281.8 (second_difference) | 0.5 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 27.03, 0.02, 0.6, 1 | 5.4 | 0.55/0.00/0.34/0.12 | – | not_determined | – | – |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 27.03, 0.02, 0.6, 1 | 5.6 | 0.52/0.33/0.00/0.15 | – | not_determined | – | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.03, 0.6, 0.05 | 1.1 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.4 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 0.6, 0.05 | 1.0 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.2 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.02, 0, 0.05 | 1.2 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.2 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.03, 0.6, 0.1 | 1.5 | 1.00/0.00/0.00/0.00 | 0.14/0.00/0.86/0.00 | determined | 1.8 (lag) | 0.1 |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 0.6, 0.1 | 1.1 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.2 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.02, 0, 0.1 | 1.7 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.5 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.03, 0.6, 0.2 | 2.5 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.01/0.00 | determined | 2.7 (lag) | 1.8 |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 0.6, 0.2 | 1.5 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.3 (lag) | – |
| seed 4000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.02, 0, 0.2 | 2.9 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.01/0.00 | determined | 1.8 (lag) | 1.7 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.03, 0.6, 0.05 | 1.1 | 0.71/0.00/0.00/0.29 | – | not_determined | 1.4 (lag) | – |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0.6, 0.05 | 1.0 | 0.60/0.00/0.27/0.13 | – | not_determined | 1.3 (lag) | – |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0, 0.05 | 1.2 | 0.60/0.00/0.27/0.13 | – | not_determined | 1.2 (lag) | – |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.03, 0.6, 0.1 | 1.4 | 0.71/0.00/0.00/0.29 | 0.08/0.00/0.92/0.00 | determined | 1.7 (lag) | 0.3 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0.6, 0.1 | 1.1 | 0.60/0.00/0.27/0.13 | – | not_determined | 1.3 (lag) | – |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0, 0.1 | 1.6 | 0.60/0.00/0.27/0.13 | 0.21/0.00/0.76/0.02 | determined | 1.5 (lag) | 0.8 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.03, 0.6, 0.2 | 2.3 | 0.71/0.00/0.00/0.29 | 0.65/0.02/0.17/0.17 | determined | 2.8 (lag) | 1.9 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0.6, 0.2 | 1.4 | 0.60/0.00/0.27/0.13 | 0.12/0.00/0.88/0.00 | determined | 1.5 (lag) | 0.8 |
| seed 4003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0, 0.2 | 2.6 | 0.60/0.00/0.27/0.13 | 0.58/0.03/0.27/0.12 | determined | 2.5 (lag) | 1.8 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.03, 0.6, 0.05 | 1.1 | 0.27/0.00/0.48/0.25 | – | not_determined | 1.3 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 0.6, 0.05 | 1.0 | 0.40/0.00/0.37/0.23 | – | not_determined | 1.2 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.02, 0, 0.05 | 1.1 | 0.40/0.00/0.37/0.23 | – | not_determined | 1.2 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.03, 0.6, 0.1 | 1.3 | 0.27/0.00/0.48/0.25 | 0.00/0.00/1.00/0.00 | determined | 1.6 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 0.6, 0.1 | 1.1 | 0.40/0.00/0.37/0.23 | – | not_determined | 1.3 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.02, 0, 0.1 | 1.5 | 0.40/0.00/0.37/0.23 | – | not_determined | 1.4 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.03, 0.6, 0.2 | 2.0 | 0.27/0.00/0.48/0.25 | 0.13/0.03/0.75/0.09 | determined | 2.4 (lag) | 2.2 |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 0.6, 0.2 | 1.3 | 0.40/0.00/0.37/0.23 | – | not_determined | 1.5 (lag) | – |
| seed 4005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.02, 0, 0.2 | 2.3 | 0.40/0.00/0.37/0.23 | 0.33/0.06/0.46/0.15 | determined | 2.3 (lag) | 2.1 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.03, 0.6, 0.05 | 1.1 | 0.70/0.00/0.23/0.07 | – | not_determined | 1.4 (lag) | – |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 0.6, 0.05 | 1.0 | 0.44/0.00/0.38/0.18 | – | not_determined | 1.2 (lag) | – |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.02, 0, 0.05 | 1.2 | 0.44/0.00/0.38/0.18 | – | not_determined | 1.2 (lag) | – |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.03, 0.6, 0.1 | 1.4 | 0.70/0.00/0.23/0.07 | 0.00/0.01/0.99/0.00 | determined | 1.7 (lag) | – |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 0.6, 0.1 | 1.1 | 0.44/0.00/0.38/0.18 | – | not_determined | 1.3 (lag) | – |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.02, 0, 0.1 | 1.5 | 0.44/0.00/0.38/0.18 | 0.08/0.00/0.88/0.03 | determined | 1.5 (lag) | 1.9 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.03, 0.6, 0.2 | 2.2 | 0.70/0.00/0.23/0.07 | 0.58/0.01/0.40/0.02 | determined | 2.6 (lag) | 2.8 |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 0.6, 0.2 | 1.4 | 0.44/0.00/0.38/0.18 | 0.00/0.04/0.96/0.00 | determined | 1.5 (lag) | – |
| seed 4008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.02, 0, 0.2 | 2.5 | 0.44/0.00/0.38/0.18 | 0.38/0.05/0.46/0.11 | determined | 2.5 (lag) | 1.8 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.03, 0.6, 0.05 | 1.1 | 0.56/0.33/0.00/0.11 | – | not_determined | 1.4 (lag) | – |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 0.6, 0.05 | 1.0 | 0.56/0.19/0.00/0.25 | – | not_determined | 1.2 (lag) | – |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.02, 0, 0.05 | 1.2 | 0.56/0.19/0.00/0.25 | – | not_determined | 1.2 (lag) | – |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.03, 0.6, 0.1 | 1.4 | 0.56/0.33/0.00/0.11 | 0.00/0.02/0.98/0.00 | determined | 1.8 (lag) | – |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 0.6, 0.1 | 1.1 | 0.56/0.19/0.00/0.25 | – | not_determined | 1.3 (lag) | – |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.02, 0, 0.1 | 1.5 | 0.56/0.19/0.00/0.25 | 0.16/0.02/0.78/0.04 | determined | 1.5 (lag) | 1.6 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.03, 0.6, 0.2 | 2.2 | 0.56/0.33/0.00/0.11 | 0.43/0.17/0.34/0.05 | determined | 2.6 (lag) | 0.1 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 0.6, 0.2 | 1.4 | 0.56/0.19/0.00/0.25 | 0.08/0.01/0.91/0.00 | determined | 1.6 (lag) | 1.5 |
| seed 4011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.02, 0, 0.2 | 2.5 | 0.56/0.19/0.00/0.25 | 0.50/0.15/0.20/0.15 | determined | 2.5 (lag) | 1.1 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.03, 0.6, 0.05 | 1.2 | 0.95/0.00/0.00/0.05 | – | not_determined | 1.4 (lag) | – |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 0.6, 0.05 | 1.0 | 0.81/0.00/0.00/0.19 | – | not_determined | 1.3 (lag) | – |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.02, 0, 0.05 | 1.2 | 0.81/0.00/0.00/0.19 | – | not_determined | 1.2 (lag) | – |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.03, 0.6, 0.1 | 1.5 | 0.95/0.00/0.00/0.05 | 0.36/0.00/0.64/0.00 | determined | 1.8 (lag) | 0.4 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 0.6, 0.1 | 1.1 | 0.81/0.00/0.00/0.19 | – | not_determined | 1.3 (lag) | – |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.02, 0, 0.1 | 1.7 | 0.81/0.00/0.00/0.19 | 0.55/0.01/0.39/0.05 | determined | 1.6 (lag) | 0.6 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.03, 0.6, 0.2 | 2.5 | 0.95/0.00/0.00/0.05 | 0.95/0.00/0.03/0.02 | determined | 2.9 (lag) | 0.7 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 0.6, 0.2 | 1.5 | 0.81/0.00/0.00/0.19 | 0.36/0.00/0.63/0.01 | determined | 1.6 (lag) | 0.6 |
| seed 4014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.02, 0, 0.2 | 2.9 | 0.81/0.00/0.00/0.19 | 0.82/0.03/0.04/0.11 | determined | 2.7 (lag) | 0.3 |
