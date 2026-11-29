# Development runs of the grain-by-grain validation (6 development images, seeds 850 to 855)

Run on 29 Nov 2026 with `tools/validate_grain_mode.py --set dev`, before the criteria `acceptance_grain_mode_v1.md` were written. These images were used to find
out what the criteria must say. Two runs: the **first** (thresholds as first written: resolution warning on a measured median thickness below 4 px, an image
eligible from a true median thickness of 4 px) gave G1, G2, G4, G5 pass, **G3 fail** (coverage of the share by number 79.5 %, with the 27 nm/px image of 4.6 px
inside) and **G6 fail** (the warning fired in 2.5 % of the sessions of the image with a true median thickness of 3.2 px: platelets under 3 px are skipped, so the
measured median comes out at 4.2 px); the **second** (below) after two changes: the warning threshold on the measured median thickness is now 6 px (twice the
resolution floor; measured 4.2 px for a true 3.2 px, 5.4 px for a true 4.6 px), and an image is eligible from a true median thickness of 5 px (as for the chord modes).
Verdict of the second run: all six criteria pass on the 4 eligible images (the two images at 27 nm/px are not eligible: 4.6 and 3.2 px per thickness).

| family | nm/px | platelets: median length / thickness (nm), thickness (px) | truth share ≤ 300 nm: by area / by number | points measured of 100 (ideal) | ideal: bias area share / number share | ideal: area / number median ratio | ideal: truth in interval (area share / number share) | ideal: interval half-width (area share) | realistic: bias area share / number share |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 13.87 | 315 / 85, 6.1 px | 0.26 / 0.43 | 98 | -0.011 / -0.001 | x1.01 / x0.99 | 0.85 / 0.90 | ±0.07 | -0.005 / +0.043 |
| R2 | 5.55 | 234 / 62, 11.3 px | 0.64 / 0.79 | 94 | +0.006 / +0.026 | x0.99 / x0.98 | 0.88 / 0.72 | ±0.08 | -0.044 / +0.004 |
| R3 | 27 | 455 / 125, 4.6 px | 0.04 / 0.12 | 96 | -0.015 / -0.049 | x1.01 / x1.02 | 0.62 / 0.55 | ±0.03 | +0.009 / +0.019 |
| R1abn | 13.87 | 315 / 84, 6.0 px | 0.26 / 0.44 | 95 | -0.004 / +0.007 | x1.01 / x0.99 | 0.93 / 0.88 | ±0.07 | +0.002 / +0.053 |
| R1 | 5.55 | 313 / 82, 14.8 px | 0.29 / 0.46 | 90 | -0.005 / +0.028 | x1.01 / x0.97 | 0.95 / 0.93 | ±0.08 | -0.001 / +0.047 |
| R1abn | 27 | 307 / 86, 3.2 px | 0.27 / 0.47 | 76 | -0.125 / -0.216 | x1.11 / x1.16 | 0.10 / 0.00 | ±0.06 | -0.093 / -0.141 |
