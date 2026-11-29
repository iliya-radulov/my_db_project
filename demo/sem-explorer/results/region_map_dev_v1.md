# Region map, version 1: development (before the criteria were fixed)

Written on 29 Nov 2026, before `acceptance_region_map_v1.md`. The development images are **not** part of the fresh set: microstructures with seeds 1900 to 1907 (`tools/validate_region_map.py --set dev`),
five acquisition conditions each (40 images), plus one noise-only image (contrast 0.05) and one image at 27 nm/px. Truth, strata and classes are those of the validator's docstring.

## What was tried (all on these development images)
1. **First trial (absolute test only):** a pixel is textured when its local platelet-scale energy is at least 3 times the noise-only energy expected from a noise model fitted to the pixel differences at lag 1 and lag 2.
   The synthetic smooth blocks were not found (no-texture share 0.00 to 0.03 against a truth of 0.17 to 0.29). Cause: the noise level estimated from the image is too high (2.7 to 4.4 times the true noise energy
   in the platelet band, because the texture of the platelets itself contributes to the differences) and its error depends on the noise correlation, so no single factor works for all noise correlations.
2. **Spectrum-based noise estimate** (power at the highest spatial frequencies): rejected, it gave about the same noise level (21 grey levels) whatever the true noise was (5 to 15): the sharp edges of the platelets dominate that part of the spectrum.
3. **Ratio of platelet-band energy to pixel-scale energy** (no noise estimate): rejected, noise that is correlated over more than one pixel is more textured by this measure than the platelets.
4. **Adopted: a relative threshold plus a noise floor.** A pixel is textured when its energy is at least 0.35 times the energy of the textured part of the image (the 85th percentile of the local energy) **and** at least the
   (over-estimated) noise energy. Sweep on the 40 development images (before the signal-to-noise guard; share of images with an error of at most 0.10 / bias, per class):

| noise floor factor | relative threshold | aligned | other direction | isotropic | no texture |
|---|---|---|---|---|---|
| 0.5 | 0.15 | 0.97 / +0.014 | 1.00 / +0.019 | 0.90 / +0.029 | 0.62 / -0.062 |
| 0.5 | 0.25 | 1.00 / +0.009 | 1.00 / +0.015 | 0.95 / +0.019 | 0.82 / -0.043 |
| 0.5 | 0.35 | 1.00 / +0.002 | 1.00 / +0.010 | 0.95 / +0.007 | 0.97 / -0.019 |
| 0.5 | 0.5 | 0.97 / -0.022 | 1.00 / +0.004 | 0.85 / -0.014 | 0.82 / +0.032 |
| 1.0 | 0.15 | 0.97 / +0.011 | 1.00 / +0.018 | 0.85 / +0.021 | 0.68 / -0.050 |
| 1.0 | 0.25 | 1.00 / +0.007 | 1.00 / +0.014 | 0.90 / +0.013 | 0.80 / -0.034 |
| **1.0** | **0.35** | **1.00 / +0.000** | **1.00 / +0.010** | **0.90 / +0.003** | **0.93 / -0.013** |
| 1.0 | 0.5 | 0.97 / -0.023 | 1.00 / +0.004 | 0.82 / -0.015 | 0.80 / +0.034 |

   Chosen: noise floor factor 1.0 (the natural value: below the noise there is no texture) and relative threshold 0.35 (the fraction at which a window half on the texture and half on a smooth block would switch).
5. **Signal-to-noise guard, added after the sweep:** in the sweep (before the guard) the images with the largest errors were the ones with the lowest platelet-scale signal-to-noise (band-pass standard deviation over that of the
   noise-only expectation): 1.2 to 1.4 (errors of 0.13 to 0.43 in the no-texture share), and the noise-only image (contrast 0.05, signal-to-noise 1.25) was called "100 % isotropic" because a trace of the lamellae remained above the floor. The lowest
   signal-to-noise among the images that were measured well was 1.62. The guard refuses images below **1.5**. It was chosen on these development images, after the first sweep; it is part of the fixed settings of the fresh run.

## Result on the development images with the fixed settings (floor 1.0, relative 0.35, reference percentile 85, signal-to-noise at least 1.5)
36 of the 40 images are measured (4 refused by the guard, at signal-to-noise 1.18 to 1.40); in these, the share of images within 0.10 of the truth is 1.00 (aligned), 1.00 (other direction), 0.94 (isotropic), 0.97 (no texture); biases +0.001, +0.010, +0.008, −0.019;
the axis within 2.1° in all; the aligned-only controls measure at least 0.9996; the noise-only image and the 27 nm/px image are refused. Per image: `region_map_dev_v1.json`. **These numbers are not evidence:
the settings were chosen on these images.**

## Known weaknesses seen in development (to be judged in the fresh run, not repaired beforehand)
- Blocks of a few hundred nanometres are blurred by the window (150 nm): the no-texture share of a small image (4 × 3 µm at 5.55 nm/px) is the least accurate (errors up to 0.11).
- The noise estimate is biased high and depends on the noise correlation; the relative threshold carries the decision. A region with a texture weaker than 0.35 times that of the textured part of the same image counts as "no texture", whatever its cause (e.g. charging, a different phase).
- Isotropic and no-texture are the weakest classes at the highest noise correlation (1.2 px).
