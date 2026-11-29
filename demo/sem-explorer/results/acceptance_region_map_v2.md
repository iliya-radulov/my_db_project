# Acceptance criteria for the region map, version 2: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_region_map_v2.py --set fresh` was run. Development evidence and what was tried: `region_map_dev_v2.md`.
Measure: `classify_regions` in `semexp/alignmap.py` as of this commit. Settings as in version 1 (`acceptance_region_map_v1.md`), except **the noise estimate** (the lag fit is read in the smoothest 15 % of 16 × 16 px blocks; second-difference fallback when
the lag ratio is 3.0 or more) and the new output `non_lamellar` (= isotropic + no texture). The signal-to-noise guard (at least 1.5), the texture test (relative threshold 0.35, floor 1.0), the status rules and the four classes are unchanged.

## What is tested, and what is not
This version changes how the noise (and with it the signal-to-noise guard and the texture floor) is estimated, to repair a failure found on real images: the estimate hit its bound on very clean images. It is tested on synthetic fracture images with an exact truth, as in version 1
(families R1, R3; equiaxed, random and rotated domains and smooth blocks; same generator), under **nine acquisition conditions** and, for the guard, **low-contrast** images, with the **oracle signal-to-noise** computed from the true noise of each image.
The isotropic and no-texture shares are **not** re-judged separately (they are in `acceptance_region_map_v1.md` and failed there); their sum, the non-lamellar share, is judged here.
**Not tested: real images** (real noise is line-wise and may be anisotropic; contrast varies across an image), and noise correlated over more than 1.2 px.

## Data (fresh; none of these seeds was used before)
- 18 microstructures, seeds 4000 to 4017: the design of the fresh set of version 1 (two aligned-only controls, seven with equiaxed domains, three random, three rotated, two with blocks only, three combined) with new seeds, scatter as before, orientations changed.
- Conditions (768 × 512 px): **A to E as in version 1** (5.55 nm/px noise 0.02 corr 0.6; 13.87 nm/px 0.02 / 0.6; 0.04 / 0.6; 0.03 / 0; 0.03 / 1.2) and **F to I, clean**: F 5.55 nm/px noise 0.004 / 0.6; G 13.87 nm/px 0.004 / 0.6; H 13.87 nm/px 0.01 / 0; I 5.55 nm/px 0.01 / 1.2: 162 images.
- **Low-contrast images** for six of the microstructures (4000, 4003, 4005, 4008, 4011, 4014): contrast 0.05, 0.1 and 0.2 at (5.55 nm/px, noise 0.03, corr 0.6), (13.87 nm/px, 0.03, 0.6) and (13.87 nm/px, 0.02, 0): 54 images.
- Two microstructures (4003, 4011) also at **27.03 nm/px**: 2 images. In all 218 images.
- The oracle signal-to-noise of an image is its band-pass standard deviation over that of the true noise (true standard deviation and correlation) in the same band.

## Criteria
- **V1 no false refusals:** among the images with an oracle signal-to-noise of at least 2 (not at 27 nm/px), at most **5 %** are refused ("not determined").
- **V2 noise-dominated images are refused:** among the images with an oracle signal-to-noise of at most 1.3 and a noise correlation of at most 0.6 px (at least 8 such images are needed), at least **90 %** are refused. (Noise correlated over 1.2 px is outside this claim, see the known weaknesses.)
- **V3 accuracy** (images at contrast 1.0, not at 27 nm/px, status determined or low confidence), error ≤ 0.10: the share **aligned** in at least 90 % of the images, **other direction** in at least 95 %, **non-lamellar** (isotropic + no texture) in at least **85 %**.
- **V4 axis:** the dominant axis within 5° of the true one in at least 95 % of the images whose true aligned share is at least 0.3.
- **V5 controls:** the aligned-only images without blocks measure an aligned share of at least 0.90.
- **V6 resolution:** every image at 27.03 nm/px is "not determined".
- **V7 noise correlation:** V3 for aligned and non-lamellar at a level of at least 80 % separately for the noise correlations 0, 0.6 and 1.2 px.

Informational (no pass/fail): the isotropic and no-texture shares separately (they failed in version 1); the method of the noise estimate by condition; the images refused or flagged low confidence; errors by kind of domain, family, pixel size, noise.

## Expectations declared beforehand (from the development runs, which are not evidence)
- V1 to V7 should pass. The dev run refused none of the 72 images at normal contrast and all of the 12 noise-dominated ones, and had 0.96 for the non-lamellar share (0.95 on the fresh images of version 1, read after that run).
- The criteria most likely to fail: **V2** (images with an oracle signal-to-noise between 1.1 and 1.3 may pass the guard at 1.5 through a noise estimate that is a little too low) and **V3 non-lamellar** at 85 % if the coarse equiaxed cells of 500 nm (the worst case of version 1) are present with a large block fraction.
- The isotropic and no-texture shares separately are expected to fail again for the same reasons as in version 1 (they are not judged).
- If a criterion fails it is reported as failed; the settings are not tuned on the fresh images, and a later version would be judged by a new criteria file.
