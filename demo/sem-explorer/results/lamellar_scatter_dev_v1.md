# Orientation scatter inside the lamellar areas: development (before the criteria were fixed)

Written on 29 Nov 2026, before `acceptance_lamellar_scatter_v1.md`. Development images: 12 microstructures of the version 1 development seeds (1900 to 1990; scatter of the platelet directions 5, 8, 12, 16, 20, 26°, non-lamellar domains 0 to 0.6) under three conditions (36 images) and one granular control (2 images). Per image: `lamellar_scatter_dev_v1.json`.

## Why
A user's remark about the real images (private; the powder is made from melt-spun ribbons, and the free side of each ribbon, cooled more slowly, stays coarse and does not deform into platelets) means that the **aligned share of a field mixes two things**: how much of the field is lamellar layer (a property of the powder) and how well the lamellae are aligned inside it (what the pressing did). The question of a pressure effect is then better asked **inside the lamellar layers**: how scattered is the lamellar direction there. The generator has the scatter of the platelet directions as an exact truth.

## What was tried (on the development images)
1. **Root-mean-square deviation of the local orientation from the dominant axis** over the oriented pixels within 45° of it: rank correlation with the true scatter 0.84, and **+1.5° (up to 3.8°) higher when non-lamellar domains are present**, because the pixels at the boundaries of the domains, where the window straddles two textures, add large deviations.
2. **Robust scatter** (1.4826 × the coherence-weighted median of the absolute deviation), same pixels: rank correlation **0.94 to 0.97**, shift with non-lamellar domains **+0.3° (up to 1.3°)**. Adopted. Variants that erode the lamellar mask or keep only high-coherence pixels gave the same or worse results (0.91 and 0.36).
3. **A control that had no lamellar area** (a microstructure of equiaxed grains, aspect ratio 1) still gave 5 to 9 % oriented pixels by chance and therefore a value (17 to 26°, large, but a value); the minimum share of lamellar pixels for a value to be given was set to **0.15** (it was a literal 0.05 before). The first control of the development run (equiaxed domains at a nominal fraction of 1.0) was a mistake of the design: such domains cover only about 60 % of the frame, so it was not a control; it was replaced.

## What the quantity is
A **window-scale** scatter: the structure tensor window (sigma 150 nm) averages a few platelets, so the measured angle is a fraction of the platelet scatter: median measured **3.1, 3.5, 4.5, 5.5, 6.4, 7.3°** for true platelet scatters of 5, 8, 12, 16, 20, 26°. It is therefore judged by rank, order and independence, **not as an absolute angle**; differences of less than about 1.5° are not resolved (the spread among images of one scatter is about ±0.5° at the low end).

## Result on the development images with the final settings (not evidence)
Rank correlation 0.97; the order of all 108 pairs with a true difference of 8° or more is right; the shift with non-lamellar domains is −0.04° (largest 1.4°); the values at 5.55 and 13.87 nm/px have a median ratio 1.13, all pairs within 0.7 to 1.4; no value for the granular control.

## Known weaknesses
- The quantity compresses the scatter and resolves three levels at best (about 3 to 4°, 4.5 to 5.5°, 6.5 to 7.5°).
- A fully lamellar field of very wide scatter (26°) is lower than that scatter by a factor of about 3; real lamellae also **curve** (a systematic bend within a field counts as scatter).
- The dominant axis is that of the whole field; two populations of lamellae with different axes (a flow around a ribbon edge) count as scatter around the dominant one.
