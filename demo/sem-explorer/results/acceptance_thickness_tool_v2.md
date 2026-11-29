# Acceptance criteria for the interactive thickness tool (simulated operators), version 2: fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_thickness_tool.py` was run on the fresh images.
`acceptance_thickness_tool_v1.md` is kept unchanged; it is replaced by this file for the reasons below.

## Why version 1 was replaced (found on the development images, seeds 450 to 455; record in `thickness_tool_dev_v1.md`)
The v1 run on the six development images failed T1, T2, T3 and T5 (4 of 6 images within tolerance for T1 and T2, 3 of 6 for T3, 4 of 6 for T5). The images were used
to find out why. Nothing from the fresh set (seeds 500 to 511) has been rendered or analysed so far, under either file.
1. **A real bias of the method, now corrected in the tool.** A line of finite length only holds the chords that fit inside it, so short chords are over-represented
   (the probability that a randomly placed line of length L holds a chord of length l in full is proportional to L − l). With the *true* edges and no operator error, averaged
   over 20 line placements, the plain median came out 4 to 9 % low and the share ≤ 300 nm up to 0.08 high on four of the six images. The tool (version 0.2.0) now reports
   **edge-corrected** numbers (weight 1 / (L − l) per chord, weight limited for chords longer than 80 % of the line); the plain numbers are stored beside them. This is a
   standard correction, not a parameter tuned on the images; on a simulated renewal process (unit test) it removes the bias.
2. **The v1 tolerances were not achievable by any tool.** One session of 16 lines gives 40 to 130 chords; the spread of the median across line placements alone is 4 to 12 % of the median
   with the plain estimator and 5 to 17 % with the edge-corrected one (standard deviation over 20 placements, same images; the correction removes bias and costs some variance). A criterion of ±10 % on a single session per image in 90 % of the images mostly measures where the random lines happened to fall.
   That was my error in writing v1 (no sampling-error estimate). v2 therefore tests **bias** (mean over 30 independent line placements per image) and **interval coverage**
   (how often the stated 90 % interval holds the truth), which is what the tool promises. The spread of a single session is reported (informational): that is the
   interval the tool shows.
3. **The truth of v1 was itself censored.** It used chords along columns of the central half of the rotated frame; for coarse platelets on a fine pixel grid that column is
   only 1.4 µm long. v2 takes the truth from many long lines and applies the same edge correction.
4. **T5 contradicted the tool.** v1 asked for at least 60 chords from 16 lines, but the tool calls a session "sufficient" from 30 chords on (`MIN_CHORDS`). A criterion has to
   test what the tool promises, so T5 now tests that promise (30 chords, 8 lines). This is easier to pass; the precision itself is tested by T3 and reported as the interval width.

## What is tested, and what is not
The tool does not measure the thickness automatically: the operator confirms the edges. What can be tested without a human is **the part that is the tool's**: the placement
of the sampling lines, the profile and the proposals, the bookkeeping of the confirmed edges, the chord statistics with the edge correction, the bootstrap interval over
lines, and the warning when the operator just accepts every proposal. A **simulated operator** with a defined behaviour stands in for the human:
- **ideal**: finds every true edge (a proposal within 2.5 pixels is confirmed at the proposal's position, a true edge without proposal is added at its true position) and rejects every false proposal;
- **realistic**: as ideal, but misses 10 % of the true edges, confirms 5 % of the false proposals, and places every added edge with a Gaussian error of 1 pixel (confirmed proposals keep the proposal's position);
- **naive**: accepts every proposal unchanged ("accept all").
The session label (`accepted_all` or `edited`) is **derived** from what the operator did (confirmed list identical to the proposals or not), as the page does; it is not set by the simulator.
**Not tested: the judgement of a real operator on a real fracture surface.** Whether people recognise the same platelet edges, and how the result depends on the person, can only be
tested with real operators on real images (later). The synthetic images are cleaner than real fracture surfaces. What is tested here is the arithmetic, the sampling and the interval, given the operator's edges.

## Data
- The synthetic fracture images of `semexp/fracture_synth.py`; the true edges along a line are the changes of the platelet label of the fine label map; edges closer than **3 pixels** cannot be told apart and are merged, in the truth and for every simulated operator.
- **Development** (everything the simulator and the tool's defaults are debugged on): microstructure seeds 450 to 455.
- **Fresh set (this file):** microstructure seeds 500 to 511: cell sizes 450, 700, 900 and 1100 nm (aspect 5, scatter 8°, directions 20°, −35°, 60° and 5°) at pixel sizes 5.55, 13.87 and 27 nm/px, noise 0.02: 12 images, frame 768 × 512 px.
- **Sessions:** per image **30 independent line placements** (seeds 1 to 30), each 16 sampling lines of 1500 nm (stratified random grid) perpendicular to the **measured** platelet axis (structure tensor); default settings (profile width 7 px, smoothing 12 nm, edge strength 2); one session per operator per placement.
- **Truth:** 800 random lines of up to 6000 nm (stratified grid, seed 999, perpendicular to the measured axis), lines shorter than 1200 nm after fitting them into the frame dropped (at least 200 must remain), true edges from the fine label map, the same edge-corrected statistics as the tool. Its median and the share ≤ 300 nm are the targets.

## Criteria
Per image, over its 30 sessions: bias of the median = mean(median / truth median) − 1; bias of the share = mean(share ≤ 300 nm − truth share).
- **T1 ideal operator, bias:** |bias of the median| ≤ 0.06 and |bias of the share| ≤ 0.05 in at least 80 % of the images (10 of 12).
- **T2 realistic operator, bias:** |bias of the median| ≤ 0.12 and |bias of the share| ≤ 0.08 in at least 80 % of the images (10 of 12).
- **T3 interval coverage (ideal operator, pooled over all 360 sessions):** the truth median lies inside the tool's 90 % interval of the median in at least 80 % of the sessions, and the truth share ≤ 300 nm inside the 90 % interval of the share in at least 80 % of the sessions. (A bootstrap over 16 lines is known to be slightly narrow; 80 % allows for that. The measured coverage is reported either way.)
- **T4 warning:** every naive session (360 of 360) raises the "accepted unchanged" warning; at most 5 % of the ideal sessions and at most 5 % of the realistic sessions raise it (a lucky session in which the proposals happen to be right is a correct warning, but it must be rare).
- **T5 sample size:** the 16-line session of the ideal operator is "sufficient" (at least 8 lines and 30 chords) in at least 90 % of all sessions.

Informational (no pass/fail): per cell size, the median number of chords per session and the median relative half-width of the 90 % interval of the median (what to expect from 16 lines); the typical single-session error |median / truth − 1| and |share error| for every operator; the plain (unweighted) bias, to show what the correction removes; the number of proposals per true edge; what the naive operator gives.

If a criterion fails it is reported as failed; the tool's defaults and the simulator are not tuned on the fresh images, and a later version would be judged by a new criteria file.
