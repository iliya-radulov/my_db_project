# Acceptance criteria for the interactive thickness tool (simulated operators): fixed BEFORE the fresh run

Written on 29 Nov 2026 and committed before `tools/validate_thickness_tool.py` was run on the fresh images.

## What is tested, and what is not
The tool does not measure the thickness automatically: the operator confirms the edges. What can be tested without a human is **the part that is the tool's**: the placement of the sampling lines, the profile and the proposals, the bookkeeping of the confirmed edges, the chord statistics, the bootstrap interval over lines, and the warning when the operator just accepts every proposal. A **simulated operator** with a defined behaviour stands in for the human:
- **ideal**: finds every true edge (a proposal within 2.5 pixels is confirmed at its position, a missed true edge is added at its true position) and rejects every false proposal;
- **realistic**: as ideal, but misses 10 % of the true edges, confirms 5 % of the false proposals, and places every edge with a Gaussian error of 1 pixel;
- **naive**: accepts every proposal unchanged ("accept all").
**Not tested: the judgement of a real operator on a real fracture surface.** Whether people recognise the same platelet edges, and how the result depends on the person, can only be tested with real operators on real images (later). The synthetic images are cleaner than real fracture surfaces.

## Data
- The synthetic fracture images of `semexp/fracture_synth.py`; the true edges along a line are the changes of the platelet label of the fine label map; edges closer than **3 pixels** cannot be told apart and are merged, in the truth and for every simulated operator.
- **Development** (everything the simulator and the tool's defaults were chosen on): microstructure seeds 450 to 455.
- **Fresh set (this file):** microstructure seeds 500 to 511: cell sizes 450, 700, 900 and 1100 nm (aspect 5, scatter 8°, directions 20°, −35°, 60° and 5°) at pixel sizes 5.55, 13.87 and 27 nm/px, noise 0.02: 12 images, frame 768 × 512 px, 16 sampling lines of 1500 nm (stratified random grid, seed 1) perpendicular to the **measured** platelet axis (structure tensor), default settings (profile width 7 px, smoothing 12 nm, edge strength 2).
- **Truth:** the chords across the platelets of the whole frame along the normal to the measured axis (every 4th column of the rotated label map), edges closer than 3 pixels merged. Its median and the share ≤ 300 nm are the targets.

## Criteria (per image, then the share of images that satisfy them)
- **T1 ideal operator:** |median ratio − 1| ≤ 0.10 and |share ≤ 300 nm − truth| ≤ 0.08 in at least 90 % of the images.
- **T2 realistic operator:** |median ratio − 1| ≤ 0.15 and |share error| ≤ 0.10 in at least 80 % of the images.
- **T3 interval:** with the ideal operator the truth median lies inside the 90 % bootstrap interval of the tool in at least 80 % of the images.
- **T4 warning:** every naive session raises the "accepted unchanged" warning, and no ideal or realistic session does. No exceptions.
- **T5 sample size:** with the ideal operator at least 60 confirmed chords in at least 90 % of the images, and the status is "sufficient".
Informational (no pass/fail): the median ratios and share errors of the naive operator (what an unreviewed session gives), the number of proposals per true edge.

If a criterion fails it is reported as failed; the tool's defaults are not tuned on the fresh images.
