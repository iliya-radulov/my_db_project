# Region map, version 2: development (before the criteria were fixed)

Written on 29 Nov 2026, before `acceptance_region_map_v2.md`. Development images: the microstructures of seeds 1900 to 1907 (the development set of version 1), each under the five conditions of version 1 and four new **clean** conditions
(noise of 1 to 2.6 grey levels, the level of the real fracture images), plus 27 nm/px and low-contrast images (contrast 0.05, 0.1, 0.2) for the noise-dominated case; 100 images. Per image: `region_map_dev_v2.json`.

## Why a version 2 (what the first use on real images showed)
On 22 real fracture images (private) the noise estimate of version 1 (differences at lag 1 and lag 2 of the whole image, a fit of a Gaussian-correlated noise) **hit its bound on 10 of them** and returned a noise of 51 to 154 grey levels with a correlation
length of 12 px; an independent estimate (a second-difference mask) gave 0.7 to 1.5 grey levels. These images are very clean (texture 14 to 18 grey levels, noise about 1), below the lowest noise of the version 1 validation (0.02 of full scale = 5 grey levels), so the pixel
differences are dominated by the texture. The consequence was a meaningless signal-to-noise and two false refusals by the guard. The same failure reproduces on synthetic images with noise of 0.004 to 0.01: the reported signal-to-noise was 2 to 7 where the true one is 20 to 140.

## What was tried (on the development images)
1. **Second-difference estimate only** (a white-noise estimate that suppresses smooth texture): accurate for white noise, but it under-estimates correlated noise by 2 to 10 times, so noise-dominated images with a correlation of 0.6 px or more are not refused (signal-to-noise 4 to 8 against a true 1.0 to 1.6).
2. **Version 1 estimate with a fallback to the second-difference estimate when its lag ratio saturates**: removes the nonsense on clean images, but the fit is still inflated by the texture without saturating: 5 of 78 images with a true signal-to-noise of at least 2 were refused (false-refusal rate 6.4 %), among them one with a true 22.8 reported as 1.1.
3. **Adopted: the lag fit in the smoothest blocks, with the second-difference fallback.** The differences at lag 1 and lag 2 are read in blocks of 16 × 16 px, from the 15 % of the blocks with the lowest variance (the texture contributes least there); when the lag ratio is 3.0 or more (a noise correlation of
   about 1.1 px or more, the top of the validated range of 1.2 px, which cannot be told from texture) the second-difference estimate is used. The choice of 3.0 comes from that correlation bound, not from the real images (whose clean, textured images happen to have ratios of 3.0 to 3.4).
   The signal-to-noise guard (at least 1.5) and everything else are unchanged. A **non-lamellar share** (isotropic + no texture) was added to the result as an output of its own, because the two are not validated separately (version 1).

## Result on the development images with the final settings (not evidence: the choice was made on these)
100 images; of the 72 at normal contrast and not at 27 nm/px, **none is refused** (version 2 estimate before the smoothest-block step: 5 refused); of the 78 images with a true signal-to-noise of at least 2 none is refused; of the 12 with a true signal-to-noise of at most 1.3 and a noise correlation of at most 0.6 px
all 12 are refused. Within 0.10 of the truth: aligned 1.00, other direction 1.00, non-lamellar 0.96 (isotropic 0.97 and no texture 0.96 separately, which failed on the fresh set of version 1); axis within 2.1°; the aligned-only controls at least 0.9996; the 27 nm/px image refused.

## Known weaknesses (to be judged in the fresh run, not repaired beforehand)
- Noise that is **correlated over about 1.1 px or more** cannot be told from texture: it is under-estimated through the fallback, and a noise-dominated image with such noise is not refused.
- A **fully textured** image (no smooth block) still inflates the lag estimate, as in the synthetic microstructures with coarse equiaxed cells; the guard is then conservative (it can refuse where the true signal-to-noise is low but above 1.5).
- The synthetic edges are softer than those of real images (point spread 12 nm, 3× supersampling), so the texture contributes less to the lag-1 differences than in the real images.
