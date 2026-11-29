# Region map, version 1: fresh validation (one run; criteria in `acceptance_region_map_v1.md`, committed before the run)

Run on 29 Nov 2026 with the settings fixed beforehand (floor 1.0, relative threshold 0.35, reference percentile 85, signal-to-noise at least 1.5). 94 images: 18 microstructures (seeds 3000 to 3017) under five conditions
(90), two at 27.03 nm/px, two at contrast 0.05. **Three of the nine criteria fail (R1, R7, R8); six pass. The settings were not changed after the run.**

## Verdict
| criterion | result | passed |
|---|---|---|
| R0 not refused (at least 70 %) | 91 % measured (8 of 90 refused by the signal-to-noise guard, 6 flagged low confidence) | yes |
| R1 error ≤ 0.10 in at least 85 % of the images, for every class | aligned **0.96**, other direction **1.00**, isotropic **0.82**, no texture **0.82** | **NO** (isotropic and no texture) |
| R2 bias ≤ 0.05 per class | -0.004, +0.022, +0.013, -0.030 | yes |
| R3 controls (aligned only) at least 0.90 | lowest 0.978 (10 images) | yes |
| R4 axis within 5° (images with a true aligned share ≥ 0.3) | 0.975 of 79; the two misses are 59° (below) | yes |
| R5 texture below the noise is not called textured | 2 of 2 refused | yes |
| R6 27 nm/px refused | 2 of 2 | yes |
| R7 R1 at 80 % in each noise correlation (0 / 0.6 / 1.2 px) | isotropic 0.76 / 0.85 / 0.78; no texture 0.82 / 0.81 / 0.83; aligned and other direction ≥ 0.94 | **NO** (isotropic at 0 and 1.2 px) |
| R8 Pearson correlation ≥ 0.90 | aligned 0.987, other direction 0.970, isotropic **0.870**, no texture 0.912 | **NO** (isotropic) |

The images of one microstructure are five views of the same truth, so the 82 measured images are 18 independent cases at most; the failures are concentrated in few of them.

## Where the errors are (informational; read after the run, no setting was changed)
Share of images within 0.10 of the truth, aligned / other direction / isotropic / no texture, per microstructure that has any miss:
- **3004** (R3, equiaxed cells of **500 nm**, domain fraction 0.7; 5 images): 0.80 / 1.00 / **0.00 / 0.00**. The grains are as large as the platelets are long, and their interiors are smooth: with a 150 nm window only their boundaries carry platelet-scale energy,
  so a large part of the coarse equiaxed area is called "no texture" (0.15 to 0.21 measured, 0 true) or "other direction" (0.04 to 0.10), and the isotropic share is 0.19 to 0.28 against 0.46 to 0.73 true.
  **A coarse equiaxed grain and a smooth block are not separated by this measure** when the grain is much larger than the window.
- **3015** (R3, equiaxed 250 nm, blocks 0.4; 5 images) and **3016** (R1, random domains, blocks 0.4; 5 images) and 3014 (blocks 0.4, one miss): the no-texture share is under-estimated (0.22 to 0.30 against 0.33 to 0.49 true; 0.64 against 0.83 at 5.55 nm/px),
  the isotropic share over-estimated by 0.05 to 0.14. With the largest block fraction, 15 images: within 0.10 for 1.00 / 1.00 / 0.73 / **0.33** (aligned / other / isotropic / no texture); with block fractions below 0.4, 67 images: 0.96 / 1.00 / 0.84 / 0.93.
  The border of a block (the window of 150 nm straddles it) is counted as textured, and more of the area is border when the blocks are many and small.
- **3011 and 3012** (rotated domains): the interface between the aligned and the rotated population is measured as "isotropic" (0.11 to 0.17 measured, 0 true), because a window on the interface contains two directions and its coherence is low.
  3012 (0.53 aligned / 0.47 rotated true) is flagged "low confidence" in two images (and in both the dominant axis found is the rotated one: axis error 59°), refused in two (signal-to-noise 1.0 and 1.3) and determined at 5.55 nm/px: which of two almost equal populations is "dominant" is ambiguous, as the flag says.
- Post hoc, **without** the three microstructures 3004, 3015 and 3016 (67 images), the shares within 0.10 would be 0.97 / 1.00 / 0.91 / 0.99. This is **not** a pass: the criterion was for all images, and the exclusion is chosen after the fact.
- Refused images (8): all at 13.87 nm/px with signal-to-noise 0.76 to 1.40 (one to three of the five conditions of 3002, 3006, 3009 and 3012). They are refused rather than mis-measured.

## What this means
- The **aligned** and **other direction** shares are reliable on the synthetic images (0.96 and 1.00 within 0.10; bias −0.004 and +0.022; axis right in 97 %).
- The **isotropic** and **no texture** shares are **not yet validated** as a pair: each is within 0.10 in 82 % of the images, and the two classes are confused where the grains are large (coarse equiaxed grains, many blocks). For a real fracture surface with coarse polygonal patches,
  the measure would count the part of those patches far from a boundary as "no texture"; their physical reading (coarse grains, platelets seen face-on, a smooth region) cannot be separated by it.
- Use on real images: the shares of aligned and other direction can be reported; "isotropic" and "no texture" should be reported together as "not lamellar and aligned / not textured" until a version that tells coarse grains from smooth areas is validated by new criteria.

Per image (truth and measurement as aligned / other direction / isotropic / no texture):

| microstructure | pixel size (nm/px), noise, noise correlation (px), contrast | truth: aligned / other direction / isotropic / no texture | measured | status | signal-to-noise | axis error (deg) |
|---|---|---|---|---|---|---|
| seed 3000, R1, none 0.00, blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 9.43 | 0.7 |
| seed 3000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 2.47 | 1.1 |
| seed 3000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 1.69 | 1.1 |
| seed 3000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 3.06 | 1.1 |
| seed 3000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 1.00/0.00/0.00/0.00 | 1.00/0.00/0.00/0.00 | determined | 2.56 | 1.1 |
| seed 3001, R3, none 0.00, blocks 0.00, scatter 8° | 5.55, 0.02, 0.6, 1 | 1.00/0.00/0.00/0.00 | 0.99/0.00/0.00/0.01 | determined | 8.57 | 1.6 |
| seed 3001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.02, 0.6, 1 | 1.00/0.00/0.00/0.00 | 0.98/0.00/0.00/0.02 | determined | 2.15 | 0.8 |
| seed 3001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.04, 0.6, 1 | 1.00/0.00/0.00/0.00 | 0.98/0.00/0.01/0.01 | determined | 1.88 | 0.8 |
| seed 3001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.03, 0, 1 | 1.00/0.00/0.00/0.00 | 0.98/0.00/0.00/0.02 | determined | 3.54 | 0.8 |
| seed 3001, R3, none 0.00, blocks 0.00, scatter 8° | 13.87, 0.03, 1.2, 1 | 1.00/0.00/0.00/0.00 | 0.98/0.00/0.01/0.01 | determined | 2.83 | 0.8 |
| seed 3002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.34/0.00/0.66/0.00 | 0.34/0.02/0.61/0.03 | determined | 8.16 | 1.7 |
| seed 3002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.86/0.00/0.14/0.00 | – | not_determined | 0.96 | – |
| seed 3002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.86/0.00/0.14/0.00 | – | not_determined | 1.19 | – |
| seed 3002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 0.86/0.00/0.14/0.00 | 0.85/0.01/0.14/0.00 | determined | 1.56 | 0.9 |
| seed 3002, R1, equiaxed 0.30 (250 nm), blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.86/0.00/0.14/0.00 | 0.84/0.01/0.15/0.00 | determined | 1.61 | 0.9 |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.87/0.00/0.00/0.13 | 0.89/0.03/0.01/0.07 | determined | 8.71 | 2.3 |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.75/0.00/0.16/0.10 | 0.77/0.01/0.12/0.10 | determined | 3.04 | 0.1 |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.75/0.00/0.16/0.10 | 0.76/0.01/0.14/0.09 | determined | 2.40 | 0.1 |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0, 1 | 0.75/0.00/0.16/0.10 | 0.77/0.01/0.12/0.10 | determined | 3.97 | 0.1 |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.75/0.00/0.16/0.10 | 0.77/0.01/0.13/0.09 | determined | 3.61 | 0.1 |
| seed 3004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 5.55, 0.02, 0.6, 1 | 0.27/0.00/0.73/0.00 | 0.42/0.10/0.28/0.21 | determined | 6.52 | 0.3 |
| seed 3004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.02, 0.6, 1 | 0.54/0.00/0.46/0.00 | 0.57/0.05/0.19/0.19 | determined | 3.92 | 0.1 |
| seed 3004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.04, 0.6, 1 | 0.54/0.00/0.46/0.00 | 0.55/0.04/0.25/0.15 | determined | 2.63 | 0.1 |
| seed 3004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.03, 0, 1 | 0.54/0.00/0.46/0.00 | 0.57/0.05/0.19/0.19 | determined | 4.46 | 0.1 |
| seed 3004, R3, equiaxed 0.70 (500 nm), blocks 0.00, scatter 8° | 13.87, 0.03, 1.2, 1 | 0.54/0.00/0.46/0.00 | 0.56/0.05/0.24/0.15 | determined | 2.38 | 0.1 |
| seed 3005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 5.55, 0.02, 0.6, 1 | 0.85/0.00/0.00/0.15 | 0.85/0.01/0.01/0.12 | determined | 14.54 | 2.2 |
| seed 3005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.02, 0.6, 1 | 0.63/0.00/0.14/0.23 | 0.61/0.07/0.15/0.17 | determined | 2.67 | 0.6 |
| seed 3005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.04, 0.6, 1 | 0.63/0.00/0.14/0.23 | 0.60/0.06/0.18/0.16 | determined | 2.11 | 0.5 |
| seed 3005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 0, 1 | 0.63/0.00/0.14/0.23 | 0.61/0.06/0.15/0.17 | determined | 4.29 | 0.6 |
| seed 3005, R3, equiaxed 0.50 (300 nm), blocks 0.30, scatter 16° | 13.87, 0.03, 1.2, 1 | 0.63/0.00/0.14/0.23 | 0.61/0.06/0.17/0.16 | determined | 1.74 | 0.5 |
| seed 3006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.81/0.00/0.00/0.19 | 0.82/0.04/0.03/0.12 | determined | 5.17 | 0.7 |
| seed 3006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.76/0.00/0.15/0.09 | 0.77/0.03/0.09/0.11 | determined | 1.73 | 0.8 |
| seed 3006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.76/0.00/0.15/0.09 | – | not_determined | 1.30 | – |
| seed 3006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 0, 1 | 0.76/0.00/0.15/0.09 | 0.77/0.03/0.09/0.11 | determined | 2.17 | 0.8 |
| seed 3006, R1, equiaxed 0.30 (400 nm), blocks 0.15, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.76/0.00/0.15/0.09 | 0.77/0.02/0.11/0.10 | determined | 1.99 | 0.8 |
| seed 3007, R1, random 0.30, blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.71/0.00/0.29/0.00 | 0.73/0.00/0.26/0.00 | determined | 5.56 | 2.4 |
| seed 3007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.63/0.00/0.37/0.00 | 0.63/0.01/0.36/0.00 | determined | 1.93 | 1.1 |
| seed 3007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.63/0.00/0.37/0.00 | 0.62/0.01/0.37/0.00 | determined | 1.71 | 1.2 |
| seed 3007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 0.63/0.00/0.37/0.00 | 0.63/0.01/0.36/0.00 | determined | 2.41 | 1.1 |
| seed 3007, R1, random 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.63/0.00/0.37/0.00 | 0.63/0.01/0.36/0.00 | determined | 2.20 | 1.2 |
| seed 3008, R3, random 0.60, blocks 0.20, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.48/0.00/0.52/0.00 | 0.49/0.01/0.49/0.00 | determined | 8.70 | 1.6 |
| seed 3008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.42/0.00/0.43/0.15 | 0.44/0.06/0.40/0.10 | determined | 2.87 | 1.3 |
| seed 3008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.42/0.00/0.43/0.15 | 0.43/0.05/0.42/0.09 | determined | 2.26 | 1.3 |
| seed 3008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 0, 1 | 0.42/0.00/0.43/0.15 | 0.44/0.06/0.40/0.10 | determined | 4.61 | 1.3 |
| seed 3008, R3, random 0.60, blocks 0.20, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.42/0.00/0.43/0.15 | 0.44/0.05/0.42/0.09 | determined | 1.86 | 1.3 |
| seed 3009, R1, random 0.50, blocks 0.00, scatter 8° | 5.55, 0.02, 0.6, 1 | 0.61/0.00/0.39/0.00 | 0.62/0.05/0.33/0.00 | determined | 6.00 | 1.7 |
| seed 3009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.02, 0.6, 1 | 0.67/0.00/0.33/0.00 | – | not_determined | 0.76 | – |
| seed 3009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.04, 0.6, 1 | 0.67/0.00/0.33/0.00 | – | not_determined | 1.06 | – |
| seed 3009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.03, 0, 1 | 0.67/0.00/0.33/0.00 | – | not_determined | 1.40 | – |
| seed 3009, R1, random 0.50, blocks 0.00, scatter 8° | 13.87, 0.03, 1.2, 1 | 0.67/0.00/0.33/0.00 | 0.67/0.00/0.33/0.00 | determined | 1.68 | 1.1 |
| seed 3010, R1, rotated 0.30, blocks 0.00, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.98/0.02/0.00/0.00 | 0.97/0.01/0.02/0.00 | determined | 9.74 | 0.8 |
| seed 3010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.69/0.31/0.00/0.00 | 0.66/0.28/0.06/0.00 | determined | 1.83 | 0.1 |
| seed 3010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.69/0.31/0.00/0.00 | 0.66/0.27/0.08/0.00 | determined | 1.71 | 0.2 |
| seed 3010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 0, 1 | 0.69/0.31/0.00/0.00 | 0.66/0.28/0.06/0.00 | determined | 2.48 | 0.1 |
| seed 3010, R1, rotated 0.30, blocks 0.00, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.69/0.31/0.00/0.00 | 0.66/0.27/0.07/0.00 | determined | 2.60 | 0.2 |
| seed 3011, R3, rotated 0.50, blocks 0.20, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.72/0.03/0.00/0.24 | 0.68/0.09/0.07/0.15 | determined | 8.06 | 1.4 |
| seed 3011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.46/0.38/0.00/0.16 | 0.41/0.37/0.11/0.11 | low_confidence | 3.03 | 2.0 |
| seed 3011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.46/0.38/0.00/0.16 | 0.40/0.36/0.13/0.11 | low_confidence | 2.32 | 1.8 |
| seed 3011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 0, 1 | 0.46/0.38/0.00/0.16 | 0.41/0.37/0.11/0.12 | low_confidence | 3.68 | 2.0 |
| seed 3011, R3, rotated 0.50, blocks 0.20, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.46/0.38/0.00/0.16 | 0.41/0.36/0.12/0.11 | low_confidence | 1.91 | 1.9 |
| seed 3012, R1, rotated 0.70, blocks 0.00, scatter 16° | 5.55, 0.02, 0.6, 1 | 0.68/0.32/0.00/0.00 | 0.64/0.27/0.09/0.00 | determined | 6.21 | 0.3 |
| seed 3012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.02, 0.6, 1 | 0.53/0.47/0.00/0.00 | – | not_determined | 1.02 | – |
| seed 3012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.04, 0.6, 1 | 0.53/0.47/0.00/0.00 | – | not_determined | 1.25 | – |
| seed 3012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.03, 0, 1 | 0.53/0.47/0.00/0.00 | 0.42/0.43/0.15/0.00 | low_confidence | 1.66 | 59.4 |
| seed 3012, R1, rotated 0.70, blocks 0.00, scatter 16° | 13.87, 0.03, 1.2, 1 | 0.53/0.47/0.00/0.00 | 0.41/0.41/0.17/0.00 | low_confidence | 1.70 | 59.5 |
| seed 3013, R3, none 0.00, blocks 0.20, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.80/0.00/0.00/0.20 | 0.80/0.02/0.03/0.15 | determined | 7.63 | 0.9 |
| seed 3013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.81/0.00/0.00/0.19 | 0.80/0.02/0.04/0.15 | determined | 4.33 | 0.4 |
| seed 3013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.81/0.00/0.00/0.19 | 0.80/0.02/0.05/0.14 | determined | 2.88 | 0.3 |
| seed 3013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.03, 0, 1 | 0.81/0.00/0.00/0.19 | 0.80/0.02/0.04/0.15 | determined | 4.92 | 0.4 |
| seed 3013, R3, none 0.00, blocks 0.20, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.81/0.00/0.00/0.19 | 0.80/0.02/0.04/0.14 | determined | 3.37 | 0.3 |
| seed 3014, R1, none 0.00, blocks 0.40, scatter 8° | 5.55, 0.02, 0.6, 1 | 0.17/0.00/0.00/0.83 | 0.23/0.05/0.08/0.64 | determined | 5.66 | 2.6 |
| seed 3014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.02, 0.6, 1 | 0.73/0.00/0.00/0.27 | 0.75/0.03/0.03/0.19 | determined | 2.17 | 0.8 |
| seed 3014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.04, 0.6, 1 | 0.73/0.00/0.00/0.27 | 0.75/0.03/0.04/0.18 | determined | 1.81 | 0.9 |
| seed 3014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 0, 1 | 0.73/0.00/0.00/0.27 | 0.75/0.03/0.03/0.19 | determined | 2.62 | 0.8 |
| seed 3014, R1, none 0.00, blocks 0.40, scatter 8° | 13.87, 0.03, 1.2, 1 | 0.73/0.00/0.00/0.27 | 0.75/0.03/0.04/0.18 | determined | 2.28 | 0.9 |
| seed 3015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 5.55, 0.02, 0.6, 1 | 0.26/0.00/0.41/0.33 | 0.28/0.04/0.46/0.22 | determined | 6.68 | 6.4 |
| seed 3015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.02, 0.6, 1 | 0.42/0.00/0.20/0.38 | 0.42/0.08/0.25/0.25 | determined | 2.41 | 1.3 |
| seed 3015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.04, 0.6, 1 | 0.42/0.00/0.20/0.38 | 0.41/0.07/0.29/0.23 | determined | 2.43 | 1.2 |
| seed 3015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.03, 0, 1 | 0.42/0.00/0.20/0.38 | 0.42/0.08/0.25/0.25 | determined | 3.86 | 1.3 |
| seed 3015, R3, equiaxed 0.30 (250 nm), blocks 0.40, scatter 12° | 13.87, 0.03, 1.2, 1 | 0.42/0.00/0.20/0.38 | 0.41/0.07/0.28/0.23 | determined | 2.91 | 1.2 |
| seed 3016, R1, random 0.30, blocks 0.40, scatter 16° | 5.55, 0.02, 0.6, 1 | 0.52/0.00/0.00/0.48 | 0.51/0.03/0.07/0.39 | determined | 12.35 | 0.9 |
| seed 3016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.02, 0.6, 1 | 0.48/0.00/0.03/0.49 | 0.47/0.09/0.14/0.30 | determined | 2.68 | 0.8 |
| seed 3016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.04, 0.6, 1 | 0.48/0.00/0.03/0.49 | 0.46/0.09/0.17/0.29 | determined | 2.06 | 0.8 |
| seed 3016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.03, 0, 1 | 0.48/0.00/0.03/0.49 | 0.47/0.09/0.14/0.30 | determined | 3.25 | 0.8 |
| seed 3016, R1, random 0.30, blocks 0.40, scatter 16° | 13.87, 0.03, 1.2, 1 | 0.48/0.00/0.03/0.49 | 0.46/0.09/0.16/0.29 | determined | 1.70 | 0.8 |
| seed 3017, R3, rotated 0.30, blocks 0.30, scatter 8° | 5.55, 0.02, 0.6, 1 | 0.90/0.00/0.00/0.10 | 0.92/0.01/0.01/0.06 | determined | 7.96 | 0.8 |
| seed 3017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.02, 0.6, 1 | 0.67/0.13/0.00/0.19 | 0.65/0.15/0.06/0.13 | determined | 2.87 | 0.2 |
| seed 3017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.04, 0.6, 1 | 0.67/0.13/0.00/0.19 | 0.65/0.14/0.08/0.13 | determined | 2.27 | 0.2 |
| seed 3017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.03, 0, 1 | 0.67/0.13/0.00/0.19 | 0.65/0.15/0.06/0.14 | determined | 3.76 | 0.2 |
| seed 3017, R3, rotated 0.30, blocks 0.30, scatter 8° | 13.87, 0.03, 1.2, 1 | 0.67/0.13/0.00/0.19 | 0.65/0.15/0.07/0.12 | determined | 3.42 | 0.2 |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 27.03, 0.02, 0.6, 1 | 0.70/0.00/0.19/0.11 | – | not_determined | – | – |
| seed 3011, R3, rotated 0.50, blocks 0.20, scatter 12° | 27.03, 0.02, 0.6, 1 | 0.42/0.41/0.00/0.17 | – | not_determined | – | – |
| seed 3000, R1, none 0.00, blocks 0.00, scatter 12° | 13.87, 0.02, 0.6, 0.05 | 1.00/0.00/0.00/0.00 | – | not_determined | 1.25 | – |
| seed 3003, R1, equiaxed 0.50 (350 nm), blocks 0.15, scatter 12° | 13.87, 0.02, 0.6, 0.05 | 0.75/0.00/0.16/0.10 | – | not_determined | 1.24 | – |
