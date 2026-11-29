# Acceptance criteria for the two modes of the chord tool at real platelet size (simulated operators), version 1: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_modes_real_size.py --set fresh` was run. `acceptance_thickness_tool_v2.md` (the thickness mode on coarse
synthetic platelets, merged in #62) is not changed; this file adds the **along mode** (lines parallel to the platelets) and repeats the thickness mode at the **real
platelet size**. Development results: `modes_real_size_dev_v1.md` (6 images, seeds 750 to 755).

## What is tested, and what is not
The tool does not measure anything by itself: the operator confirms the edges. What can be tested without a human is the arithmetic and the sampling: line placement,
profile and proposals, the bookkeeping, the edge-corrected statistics (median, share by number, share by length), the bootstrap interval over lines, the warnings.
Simulated operators stand in (as in `acceptance_thickness_tool_v2.md`): **ideal** (finds every true edge), **realistic** (overlooks 10 % of the true edges, confirms 5 % of
the false proposals, 1 px error on added edges), **naive** (accepts every proposal). The session label (`accepted_all` or `edited`) is derived from what the operator did.
**Not tested: whether the platelet ends and edges are visible on real fracture surfaces, and the judgement of a real operator.** The synthetic images show every platelet
boundary as an edge and are cleaner than real surfaces.

## What the development run showed (and what changed because of it)
1. **A chord along the platelets is not the length of the platelet.** At the real size (median platelet length about 300 nm, thickness about 75 nm) the median chord along the
   mean axis is 0.57 to 0.69 times the median length of the platelets (0.60 for the main family R1), and the shares at or below 300 nm differ a lot from the grain-based ones (family R1: chords 0.85 by number
   and 0.72 by length, platelets 0.49 by number and 0.31 by area). A line parallel to the mean axis meets a platelet at some offset from its own axis and at an angle (scatter 12°),
   not tip to tip. The along mode therefore estimates the **line-intercept length**, a standard quantity but **not** the share of platelets. The truth of this validation is the
   chord distribution (what the tool estimates); the comparison with the grain-based shares is reported (informational) and the page says it. A grain-by-grain mode is a separate step.
2. **Shares of nearly 0 or 1 have no meaningful interval.** Across the platelets (thickness 50 to 120 nm) every chord is far below 300 nm, the truth share is about 1 and the
   bootstrap interval is a point. A share whose truth lies outside 0.05 to 0.95 is **not counted** in the share criteria (bias and coverage); the median is always counted.
3. **The length-weighted share is more sensitive to overlooked edges** (a merged long chord counts with its length): realistic-operator bias −0.07 to −0.12 against −0.04 to −0.10 for the
   share by number. It is reported, and not a pass/fail criterion for the realistic operator (the ideal operator is held to it in M1).
4. **Pixel-limited truth only.** Along the platelets a line often grazes a boundary and produces chords of a few fine pixels that no operator can tell apart; the truth is the chord
   distribution with edges closer than 3 pixels merged (for the simulated operators too). The unmerged truth is stored but not used.

## Data
- Synthetic fracture images of `semexp/fracture_synth.py`, 768 × 512 px, noise 0.02, supersample 3, platelet direction scatter 12°, size spread 0.25, jitter 0.25. Four families
  (mean cell size and aspect ratio of the generator; median platelet length and thickness measured from the truth table on the development images):
  **R2** (115 nm, 4.4: about 226 / 56 nm), **R1** (153 nm, 4.4: about 302 / 75 nm), **R3** (222 nm, 4.4: about 438 / 109 nm), **R1abn** (R1 plus abnormal grains: 10 % of the area,
  elliptical, mean length 2.5 µm, same aspect ratio, laid over the tessellation).
- **Fresh set (this file):** microstructure seeds 800 to 811: R2 at 20°, R1 at −35°, R3 at 60°, R1abn at 5°, each at 5.55, 13.87 and 27 nm/px: 12 images. Seeds 750 to 755 are the development images.
- **Sessions:** per image and mode **30 independent line placements** (seeds 1 to 30), 16 lines each, stratified random grid, along the **measured** platelet axis (structure tensor), default
  settings by mode: along 2400 nm lines with a profile width of 25 nm (5, 2 and 1 px at 5.55, 13.87 and 27 nm/px); across 1500 nm lines with 7 px; smoothing 12 nm, edge strength 2×noise.
- **Truth:** per mode 800 random lines of up to 6000 nm (stratified grid, seed 999, the same direction as the sessions), lines shorter than 1200 nm after fitting them into the frame dropped (at
  least 200 must remain), true edges from the fine label map, edges closer than 3 pixels merged, the same edge-corrected statistics as the tool. Median, share ≤ 300 nm by number and by length are the targets.
- **Eligible images per mode:** those whose true median chord is **at least 5 pixels**. The others are listed and not counted (M1 to M5); they are used for M6.

## Criteria (per mode; bias = mean over the 30 sessions of an image; shares only where the truth share lies between 0.05 and 0.95)
- **M1 ideal operator, bias:** |bias of the median| ≤ 0.06, |bias of the share by number| ≤ 0.05 and |bias of the share by length| ≤ 0.05 in at least 80 % of the eligible images.
- **M2 realistic operator, bias:** |bias of the median| ≤ 0.12 and |bias of the share by number| ≤ 0.08 in at least 80 % of the eligible images (the share by length is informational).
- **M3 interval coverage (ideal operator, pooled over the sessions of the eligible images):** the truth lies inside the tool's 90 % interval in at least 80 % of the sessions, separately for the median,
  the share by number and the share by length (the last two over the sessions with a non-degenerate truth share).
- **M4 warning:** every naive session raises the "accepted unchanged" warning; at most 5 % of the ideal and at most 5 % of the realistic sessions do.
- **M5 sample size:** the 16-line session of the ideal operator is "sufficient" (at least 8 lines and 30 chords) in at least 90 % of the sessions.
- **M6 resolution warning (ideal operator, all images):** where the true median chord is below 6 pixels the warning "the median chord is only … pixels" is raised in at least 90 % of the sessions;
  where it is 12 pixels or more it is raised in at most 10 %.

Informational (no pass/fail): chords per session and the half-width of the 90 % interval by family; the single-session error of every operator; the plain (unweighted) bias; the sensitivity of the
realistic operator's share by length; **the line-based proxies against the grain-based shares** (median chord over median platelet length; chord share by number minus platelet share by number;
chord share by length minus platelet share by area); what the naive operator gives; the measured axis error.

## Expectations declared beforehand (from the development run, so that a result cannot be read as a surprise)
- Along: M1, M4, M5, M6 should pass; M3 is close to the limit (coverage on the development images 87 %, 81 %, 79 %) and may fail for the share by length; M2 may fail.
- Across: thickness of 50 to 120 nm is 5 pixels at 13.87 nm/px and 8 to 11 pixels at 5.55 nm/px. M2 is expected to **fail** at 13.87 nm/px (the realistic operator's median came out 16 % high on
  the development images: a 1 px error on 5 pixel chords), and M3 for the median is close to or under the limit. The 27 nm/px images (4 to 5 pixels) are mostly not eligible.
- None of the limits above were chosen to make these results pass; they are the limits of `acceptance_thickness_tool_v2.md`, applied to the new quantities.

If a criterion fails it is reported as failed; the tool's defaults and the simulator are not tuned on the fresh images, and a later version would be judged by a new criteria file.
