# Acceptance criteria for the region map, version 1: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_region_map.py --set fresh` was run. Development evidence and what was tried: `region_map_dev_v1.md`.
Measure: `classify_regions` in `semexp/alignmap.py`. Settings as fixed beforehand (also the defaults of the code): gradient scale 12 nm, window sigma 150 nm, coherence at least 0.4, tolerance ±20°, trim 30°,
texture floor factor 1.0, relative texture threshold 0.35 of the 85th percentile of the local energy, platelet-scale signal-to-noise at least 1.5, at least 3 px per 75 nm platelet, no-texture share above 0.8 not measurable.

## What is measured
Every pixel of the valid area (the frame without a border of 3 window sigmas) gets one of four labels, and the image gets the four shares (they add up to 1):
- **aligned**: textured, locally oriented (coherence ≥ 0.4) and within ±20° of the dominant axis found in the image;
- **other direction**: textured, oriented, along another direction (rotated or curved lamellae);
- **isotropic**: textured at the platelet scale but without a common direction (coarse equiaxed grains, platelets seen face-on, platelets in random directions: the measure cannot tell these apart);
- **no texture**: the local platelet-scale energy is below the floor or below 0.35 of that of the textured part of the image (smooth blocks, flat or noise-dominated regions).
Status as for the other measurements: **not determined** when the platelets are thinner than 3 pixels or when the platelet-scale signal-to-noise of the image is below 1.5 or when more than 0.8 of the area has no texture;
**low confidence** when a second direction takes at least 0.8 of the area of the first; otherwise **determined**. A value is a result only when determined.

## What is tested, and what is not
Synthetic fracture images (`fracture_synth.py`) at the real platelet size (families R1: median length 300 nm and thickness 75 nm, and R3: 440 / 110 nm) with an **exact truth** from the fine label map: on a fixed physical domain
(so the same microstructure at any pixel size) non-lamellar domains of one of three kinds (**equiaxed**: isotropic cells of 250 to 500 nm; **random**: platelets in random directions; **rotated**: the directions turned by 60°) and **smooth blocks**
without texture (ellipses of about 1.5 µm). The truth of each class is its share of the valid area; when the rotated population is the larger one the names aligned / other direction are swapped (the measure is relative to the dominant direction of the image).
**Not tested: real images.** Real noise (line-wise, anisotropic), contrast that varies across the image, curved lamellae and smooth regions that are not exactly flat are not in the synthetic images; the synthetic domains have sharp edges.
The generator's equiaxed cells and its smooth blocks are what the real fracture images of the temperature and pressure study look like to the eye, not a measured property of them.

## Data (the fresh set; none of these seeds was used before)
- 18 microstructures (seeds 3000 to 3017): two aligned-only controls (3000, 3001), seven with equiaxed domains (cells 250 to 500 nm, nominal domain fraction 0.3 to 0.7, with and without smooth blocks), three with random-direction domains,
  three with rotated domains, two with smooth blocks only (nominal 0.2 and 0.4), three combined (blocks 0.3 to 0.4). Scatter of the platelet directions 8°, 12° or 16°, orientation varied.
- Each imaged under **five acquisition conditions**, 768 × 512 px: A 5.55 nm/px noise 0.02 correlation 0.6 px; B 13.87 nm/px 0.02 / 0.6; C 13.87 nm/px 0.04 / 0.6; D 13.87 nm/px 0.03 / 0 (white noise); E 13.87 nm/px 0.03 / 1.2 px (strongly correlated noise): 90 images;
  two of them (3003, 3011) also at **27.03 nm/px** (not resolved); two (3000, 3003) at **contrast 0.05** (13.87 nm/px: the texture is far below the noise).
- A value counts as a result only for status `determined` or `low_confidence` for the shares (images refused by the guard are reported and counted in R0).

## Criteria (on the images that are not at 27 nm/px and not at contrast 0.05, unless stated)
- **R0 measurable:** at least 70 % of the images are not refused (the guard must not refuse the conditions of the real fracture images; their signal-to-noise was 2.2 to 9.5 in the old definition).
- **R1 accuracy, per class:** |measured − truth| ≤ 0.10 in at least 85 % of the measured images, **for each of the four classes**.
- **R2 bias, per class:** |mean of (measured − truth)| ≤ 0.05 for each class.
- **R3 controls:** the aligned-only images without blocks measure an aligned share of at least 0.90.
- **R4 axis:** the dominant axis within 5° of the true one in at least 95 % of the measured images whose true aligned share is at least 0.3.
- **R5 texture below the noise:** the images at contrast 0.05 are refused or measure a no-texture share of at least 0.5 (none may be reported as mostly textured).
- **R6 resolution:** every image at 27.03 nm/px is "not determined".
- **R7 noise correlation:** R1 holds at a level of at least 80 % for each class **separately for the three noise correlations** (0, 0.6, 1.2 px).
- **R8 tracking:** Pearson correlation of measured and true shares at least 0.90 for each class with at least 8 images having a true share above 0.1.

Informational (no pass/fail): the error by kind of domain, family, pixel size, noise and noise correlation, with and without smooth blocks; the images refused or flagged low confidence.

## Expectations declared beforehand (from the development runs, which are not evidence)
- R0 about 0.9 (the guard refused 4 of 40 development images, all at 13.87 nm/px, signal-to-noise 1.18 to 1.40); R3, R4, R5, R6 should pass.
- The weakest classes are **isotropic and no texture**: expected within-0.10 shares near 0.9 and the largest errors for the coarsest equiaxed cells (500 nm, comparable to the window), for small blocks and for the 5.55 nm/px frame (4 × 3 µm, only a few domains).
  R1 for these two classes and R7 at the noise correlation of 1.2 px are the criteria most likely to fail.
- A failure will be reported as a failure; the settings are not tuned on the fresh images, and a later version would be judged by a new criteria file.
