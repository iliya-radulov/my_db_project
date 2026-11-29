# Development run of the two-mode validation at real platelet size (6 development images, seeds 750 to 755)

Run on 29 Nov 2026 with `tools/validate_modes_real_size.py --set dev` (before the criteria `acceptance_modes_real_size_v1.md` were written; one line placement
set of 30, 16 lines, three simulated operators per mode). These are development images: they were used to calibrate the families and to find out what the
criteria must say. Findings are in the criteria file. The verdict printed by the run (with the first version of the aggregation) was: along M1 pass, M2 fail
(1 of 6 images), M3 fail (coverage 87 % / 81 % / 79 %), M4, M5, M6 pass; across (4 eligible images) M1 pass, M2 fail (2 of 4), M3 fail (median 77 %), M4, M5, M6 pass.

### Mode: along (length)

| family | nm/px | grains: median length / thickness (nm) | truth median (nm), pixels | truth share ≤ 300 nm: number / length | ideal: bias median / share number / share length | ideal: truth in interval (median / number / length) | ideal: chords, half-width | realistic: bias median / number / length | naive: bias median, warned |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 13.87 | 302 / 75 | 180, 13.0 px | 0.85 / 0.72 | +0.022 / +0.005 / +0.013 | 0.93 / 0.90 / 0.93 | 178, ±9 % | +0.090 / -0.057 / -0.100 | +0.340, 1.00 |
| R2 | 5.55 | 226 / 56 | 131, 23.6 px | 0.98 / 0.94 | +0.007 / +0.004 / +0.011 | 0.90 / 0.80 / 0.73 | 243, ±7 % | +0.095 / -0.037 / -0.088 | +0.528, 1.00 |
| R3 | 27 | 438 / 109 | 269, 10.0 px | 0.59 / 0.40 | +0.020 / -0.013 / -0.003 | 0.73 / 0.73 / 0.73 | 113, ±8 % | +0.109 / -0.080 / -0.083 | +0.157, 1.00 |
| R1abn | 13.87 | 301 / 74 | 180, 13.0 px | 0.85 / 0.66 | +0.025 / +0.003 / +0.033 | 0.73 / 0.73 / 0.67 | 157, ±9 % | +0.101 / -0.053 / -0.066 | +0.285, 1.00 |
| R1 | 5.55 | 304 / 74 | 174, 31.3 px | 0.87 / 0.75 | +0.008 / -0.007 / -0.010 | 0.93 / 0.87 / 0.90 | 174, ±9 % | +0.086 / -0.064 / -0.121 | +0.217, 1.00 |
| R1abn | 27 | 300 / 75 | 206, 7.6 px | 0.82 / 0.64 | +0.016 / -0.008 / +0.017 | 1.00 / 0.83 / 0.77 | 138, ±8 % | +0.101 / -0.095 / -0.111 | +0.357, 1.00 |

### Mode: across (thickness)

| family | nm/px | grains: median length / thickness (nm) | truth median (nm), pixels | truth share ≤ 300 nm: number / length | ideal: bias median / share number / share length | ideal: truth in interval (median / number / length) | ideal: chords, half-width | realistic: bias median / number / length | naive: bias median, warned |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 13.87 | 302 / 75 | 74, 5.3 px | 1.00 / 0.99 | +0.021 / +0.002 / +0.011 | 0.73 / 0.00 / 0.00 | 266, ±4 % | +0.157 / -0.000 / +0.005 | +1.145, 1.00 |
| R2 | 5.55 | 226 / 56 | 46, 8.3 px | 1.00 / 1.00 | +0.004 / +0.000 / +0.000 | 0.83 / 0.00 / 0.00 | 398, ±4 % | +0.090 / +0.000 / +0.000 | +1.738, 1.00 |
| R3 | 27 | 438 / 109 | 126, 4.7 px | 1.00 / 1.00 | +0.063 / -0.003 / -0.006 | 0.47 / 0.40 / 0.40 | 152, ±6 % | +0.221 / -0.052 / -0.111 | +0.822, 1.00 |
| R1abn | 13.87 | 301 / 74 | 74, 5.3 px | 0.98 / 0.89 | +0.030 / +0.002 / +0.016 | 0.73 / 0.90 / 0.83 | 240, ±5 % | +0.163 / -0.003 / +0.007 | +1.063, 1.00 |
| R1 | 5.55 | 304 / 74 | 59, 10.7 px | 1.00 / 1.00 | +0.017 / +0.000 / +0.000 | 0.77 / 1.00 / 1.00 | 304, ±5 % | +0.071 / -0.000 / -0.001 | +1.203, 1.00 |
| R1abn | 27 | 300 / 75 | 117, 4.3 px | 0.98 / 0.89 | +0.101 / -0.012 / -0.024 | 0.20 / 0.87 / 0.87 | 144, ±6 % | +0.262 / -0.044 / -0.074 | +0.792, 1.00 |

### Grain-based shares of the same images (complete grains of the label map; informational)

| family | nm/px | share ≤ 300 nm by number | by area |
|---|---|---|---|
| R1 | 13.87 | 0.49 | 0.31 |
| R2 | 5.55 | 0.85 | 0.74 |
| R3 | 27 | 0.12 | 0.05 |
| R1abn | 13.87 | 0.49 | 0.28 |
| R1 | 5.55 | 0.49 | 0.33 |
| R1abn | 27 | 0.50 | 0.29 |
