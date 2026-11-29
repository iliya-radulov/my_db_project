# Acceptance criteria for the grain-by-grain mode (simulated operators), version 1: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_grain_mode.py --set fresh` was run. Development results: `grain_mode_dev_v1.md` (6 images, seeds 850 to 855).
This mode follows `acceptance_modes_real_size_v1.md`, whose main finding was that a chord along the platelets is **not** the platelet length (0.56 to 0.71 of it), so its shares are
not the shares of platelets. Here the operator marks **each platelet itself** at random points, and the estimators are checked against the platelets of the label map.

## What is tested, and what is not
The tool measures nothing by itself: the operator marks the platelet under each random point (the two tips, then the two sides) or skips it with a reason. What can be tested without a
human is the sampling and the statistics: the stratified random points, the lengths and thicknesses from the marks, the share by **area** (the fraction of the measured points: a
point lies in a platelet with a probability proportional to its area), the share by **number** (each platelet weighted by 1 / (π/4 · length · thickness)), the medians, the bootstrap
intervals over points and the warnings. Simulated operators (below) stand in for the person. **Not tested: whether the tips and sides of platelets are visible on real fracture surfaces
(platelets overlap and hide each other there), whether a real operator skips selectively (which biases the sample), and how people differ.** The synthetic images show every platelet boundary.

## What the development runs changed
Two things, both written down before this file: the resolution warning looks at the measured median thickness (by area) and fires below **6 pixels**, because platelets under about 3 pixels
cannot be marked and are skipped, so the measured median is higher than the true one (4.2 px measured for a true 3.2 px); and an image is **eligible** from a true median thickness of
**5 pixels** (as for the chord modes). The tolerances of G1 to G3 below were written before the first development run and were not changed by it.

## Data
- The synthetic fracture images at the real platelet size of `acceptance_modes_real_size_v1.md` (families R2, R1, R3 and R1abn: median platelet length / thickness about 226 / 56, 302 / 75, 438 / 109 nm;
  R1abn with 10 % of the area in abnormal grains of 2.5 µm), 768 × 512 px, noise 0.02, scatter of the platelet directions 12°. **Fresh set (this file):** seeds 900 to 911: R2 at 20°, R1 at −35°,
  R3 at 60°, R1abn at 5°, each at 5.55, 13.87 and 27 nm/px: 12 images (new seeds, not those of the chord validation).
- **Truth:** the **complete** platelets of the label map (those that do not touch the frame). Length = the extent of the platelet along its own principal axis (second-moment axis), thickness =
  its extent across that axis, area = pixel count. Targets: share ≤ 300 nm by number and by area, median length by number and by area (area-weighted).
- **Sessions:** per image **40 independent placements of 100 points** (stratified random grid, seeds 1 to 40) and two simulated operators:
  **ideal**: marks the true tips and sides (with the rounding of a pixel grid); skips a platelet that is cut by the frame, or that is not resolved (thickness below 3 px or length below 6 px);
  **realistic**: as ideal, plus a 1 px error at every mark, an overlooked boundary at one end (the neighbouring platelet is added to the extent) in 10 % of the measurements and a truncation at a false
  edge in 5 %, for the length and the thickness alike. (There are no proposals in this mode, so there is no "accept all" operator.)
- **Eligible images:** a true median thickness of at least 5 pixels and a median length of at least 8 pixels (the others are listed and not counted in G1 to G3 and G5; G4 and G6 use all images).

## Criteria (bias = mean over the 40 sessions of an image; a share whose truth lies outside 0.05 to 0.95 is not counted)
- **G1 ideal operator, bias:** |bias of the share by area| ≤ 0.03, |bias of the share by number| ≤ 0.05, |median length by area / truth − 1| ≤ 0.05 and |median length by number / truth − 1| ≤ 0.08 in at least 80 % of the eligible images.
- **G2 realistic operator, bias:** ≤ 0.06, ≤ 0.08, ≤ 0.10 and ≤ 0.12 for the same four quantities in at least 80 % of the eligible images.
- **G3 interval coverage (ideal operator, pooled over the sessions of the eligible images):** the truth lies inside the tool's 90 % interval in at least 80 % of the sessions, separately for the share by area, the share by number,
  the median length by area and the median length by number.
- **G4 skip warning (ideal operator, all images):** where more than 25 % of the points of a session were skipped the warning is raised in at least 90 % of the sessions; where fewer than 15 % were, in at most 10 %.
- **G5 sample size:** at least 60 of the 100 points are measured ("sufficient sample") in at least 90 % of the sessions of the eligible images.
- **G6 resolution warning (ideal operator, all images):** where the true median thickness is below 5 pixels the warning is raised in at least 90 % of the sessions; where it is 8 pixels or more, in at most 10 %.

Informational (no pass/fail): platelets measured per session and the skip share by family; the half-width of the 90 % interval of the share by area at 100 points; the single-session error; the effective sample size
of the 1/area weights and how often its warning fires; the bias of the realistic operator; **what happens on the images that are not eligible** (the shares are biased low there: the thin platelets are skipped).

## Expectations declared beforehand (from the development runs)
- G1, G2, G4, G5, G6 should pass. G3 for the share by number is the closest to its limit (86 % on the four eligible development images).
- Eligible images should be those at 5.55 nm/px and at 13.87 nm/px except R2 at 13.87 (4.5 px): 7 of 12. At 27 nm/px (2 to 5 px per thickness) the shares come out too low by 0.1 or more, and the skip warning or the resolution warning tells.
- The interval of the share by area at 100 points is wide (about ±0.07 to ±0.08 near a share of 0.3 to 0.6): the number of points needed is a practical limit, not a tool defect.

If a criterion fails it is reported as failed; the tool's defaults and the simulator are not tuned on the fresh images, and a later version would be judged by a new criteria file.
