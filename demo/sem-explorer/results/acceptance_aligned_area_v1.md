# Acceptance criteria for the aligned area fraction, version 1: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_aligned_area.py --set fresh` was run. Development evidence: `aligned_area_dev_v1.md`.
Measure: `semexp/alignmap.py` (settings as chosen beforehand: gradient scale 12 nm, window sigma 150 nm, coherence of at least 0.4, tolerance ±20°, trim 30°).

## What is measured, and why
One order parameter per image (`analyze_fracture`) cannot describe a sample whose alignment varies from place to place: on the real images S is 0.81 in one field of sample 4 and 0.22 in another.
The **aligned area fraction** is the share of the area in which the platelets are parallel to the **dominant direction found in the image**: a pixel is aligned when its local structure tensor
(window sigma 150 nm, so about 4 to 5 platelet thicknesses) is oriented (coherence ≥ 0.4) and its axis lies within ±20° of the dominant axis (a trimmed circular mean of the oriented pixels). It is
**not** relative to the pressing direction (not known from the image). Status as for the other measurements: not determined when the platelets are thinner than 3 pixels (at 27 nm/px a platelet of 75 nm is
2.8 px), low confidence when a second direction takes almost as much area as the first (ratio ≥ 0.8: which one is dominant is then ambiguous), otherwise determined; **a value is a result only when determined**.

## What is tested, and what is not
Synthetic fracture images (`fracture_synth.py`) at the real platelet size (families R1: median length 300 nm and thickness 75 nm, and R3: 440 / 110 nm) with an **exact truth**:
- **Blob images:** a part of the area lies in misaligned domains (ellipses of about 3 µm, drawn on a fixed physical domain, so the same microstructure is the same at any pixel size): **'random'** (every platelet in
  them has a random direction: unconsolidated or porous regions) or **'rotated'** (the platelet directions turned by 60°: a flowing, extruded region). The truth is the area share of the **largest
  direction-consistent population** of the frame, from the label map and the generator's flags: for random domains the aligned population, for rotated domains the larger of the aligned and the rotated one;
  the true dominant axis is that population's.
- **Split composites:** the left part of the frame from one aligned image, the right part from another aligned image turned by 60°, at a known ratio: the exact test of the two-direction flag.
**Not tested: real fracture surfaces.** Their misalignment is gradual (curved lamellae) rather than sharp-edged, their contrast varies and the tolerance of ±20° is a choice: the fraction depends on it
(the fractions for ±10° and ±30° are given too). The synthetic domains have sharp edges, which is the easy case for a window of 350 nm.

## Data
- **Fresh set (this file):** 16 microstructures (seeds 2000 to 2015; family R1 or R3; 'random' domains at nominal 0, 0.25, 0.5, 0.75 and 1.0 or 'rotated' domains at 0.3, 0.5 and 0.7; scatter of the platelet directions 8°, 12° or 16°; orientation varied)
  each imaged under **three conditions** (5.55 nm/px with noise 0.02; 13.87 nm/px with 0.02; 13.87 nm/px with 0.05), 768 × 512 px: 48 images; four of them (seeds 2000, 2002, 2006, 2010) also at **27.03 nm/px**;
  and **16 split composites** (seeds 2100 to 2115): ratios of the left part 0.5 (8 images), 0.35 (4) and 0.25 (4), at 5.55 and 13.87 nm/px.
- Truth as above. A value counts as a result only for status `determined`; the other images are reported (A6).

## Criteria (on the images that are not at 27 nm/px; accuracy, bias, correlation and axis on the `determined` ones)
- **A1 accuracy:** |measured − truth| ≤ 0.10 in at least 90 % of the images.
- **A2 bias:** |mean of (measured − truth)| ≤ 0.04.
- **A3 tracking:** Pearson correlation of measured and true fractions ≥ 0.97.
- **A4 axis:** the dominant axis within 5° of the true dominant axis in at least 95 % of the images whose true fraction is at least 0.3.
- **A5 controls:** every image without misaligned domains (aligned only) measures at least 0.90.
- **A6 the two-direction flag:** among the split composites with a true ratio of the smaller to the larger population of at least 0.85 (the 0.5 splits), at least 70 % are flagged "low confidence" (at least 3 such
  images are needed); among those with a ratio of at most 0.60, at least 90 % are **not** flagged; among the blob images with random domains or none, at least 90 % are not flagged.
- **A7 resolution:** every image at 27.03 nm/px is "not determined".

Informational (no pass/fail): the error by mode, family, pixel size, noise and scatter; the oriented fraction; the fractions for ±10° and ±30°; the images flagged low confidence.

## Expectations declared beforehand (from the development runs)
- All seven criteria should pass. The largest errors are expected in rotated blobs and at the higher noise (the development maximum was 0.084, close to the limit of A1), where a window of 350 nm straddles domain edges.
- The images flagged low confidence will be mostly the 0.5 splits; for them the value is hidden by the display policy.

If a criterion fails it is reported as failed; the settings are not tuned on the fresh images, and a later version would be judged by a new criteria file.
