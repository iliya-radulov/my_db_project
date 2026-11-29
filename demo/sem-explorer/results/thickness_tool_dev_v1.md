# Development run of the simulated-operator validation, criteria v1 (6 development images, seeds 450-455)

Run on 29 Nov 2026 with `tools/validate_thickness_tool.py --set dev`, before any fresh image was used. One line placement per image (seed 1), 16 lines.
Verdict against the v1 criteria: T1 fail (4 of 6 images within tolerance), T2 fail (4 of 6), T3 fail (3 of 6), T4 pass, T5 fail (4 of 6).
These are development images: they were used to find out why. Findings are in `acceptance_thickness_tool_v2.md`; the tool and the criteria were then corrected
(v2) before the fresh set was run.

| cell (nm) | nm/px | truth median (nm) | truth share ≤ 300 | ideal: ratio / share err / chords | realistic: ratio / share err | naive: ratio / share err (warned) |
|---|---|---|---|---|---|---|
| 450 | 13.87 | 153 | 0.96 | 0.93 / +0.01 / 129 | 1.04 / -0.01 | 1.09 / -0.10 (yes) |
| 700 | 13.87 | 240 | 0.69 | 0.90 / +0.09 / 83 | 0.92 / +0.03 | 0.82 / +0.16 (yes) |
| 900 | 5.55 | 229 | 0.66 | 1.02 / +0.06 / 46 | 1.15 / -0.02 | 0.74 / +0.18 (yes) |
| 1100 | 27 | 378 | 0.31 | 1.00 / +0.10 / 44 | 1.00 / +0.10 | 0.80 / +0.19 (yes) |
| 700 | 27 | 243 | 0.70 | 1.06 / -0.02 / 76 | 1.04 / -0.10 | 1.17 / -0.16 (yes) |
| 450 | 5.55 | 157 | 0.99 | 0.91 / +0.00 / 99 | 0.94 / -0.10 | 1.09 / -0.10 (yes) |
