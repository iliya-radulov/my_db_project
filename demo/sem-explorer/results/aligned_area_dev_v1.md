# Development runs of the aligned-area validation (seeds 1900 to 1905 and the split composites 1950 to 1955)

Run on 29 Nov 2026, before the criteria `acceptance_aligned_area_v1.md` were written. Development images: they were used to find out what the criteria must say.
Before the formal runs, 12 further development images (not kept) compared nine settings of the measure (window sigma 100, 150, 250 nm × coherence 0.3, 0.4, 0.5):
the defaults chosen beforehand (150 nm, 0.4, tolerance 20°) were the best (mean absolute error 0.029, maximum 0.067) and were not changed.
**First formal run:** A1, A2, A4, A5, A7 pass; **A3 failed** (rank correlation 0.934: several controls have a truth of 0.99 to 1.00 and measured 1.00, so their ranks swap
arbitrarily; the criterion is now a Pearson correlation) and **A6 was not testable** (random blobs hardly ever give two populations of equal area; the flag is now tested with
split composites of exactly known ratio). **Second run** (below): all seven criteria pass; the one large axis error (58.7°) is the 50/50 split, where the dominant axis is
a coin toss and the image is correctly flagged "low confidence"; the accuracy, bias, correlation and axis criteria are therefore evaluated on `determined` images only
(the display policy: a value is a result only when determined).

| microstructure | pixel size (nm/px), noise | truth (dominant population) | aligned population | measured | status | axis error (deg) |
|---|---|---|---|---|---|---|
| seed 1900, R1, random 0.00, scatter 12° | 5.55, 0.02 | 1.00 | 1.00 | 1.00 | determined | 0.9 |
| seed 1900, R1, random 0.00, scatter 12° | 13.87, 0.02 | 1.00 | 1.00 | 1.00 | determined | 0.5 |
| seed 1900, R1, random 0.00, scatter 12° | 13.87, 0.05 | 1.00 | 1.00 | 1.00 | determined | 0.5 |
| seed 1901, R1, random 0.50, scatter 12° | 5.55, 0.02 | 1.00 | 1.00 | 1.00 | determined | 0.5 |
| seed 1901, R1, random 0.50, scatter 12° | 13.87, 0.02 | 0.81 | 0.81 | 0.80 | determined | 1.3 |
| seed 1901, R1, random 0.50, scatter 12° | 13.87, 0.05 | 0.81 | 0.81 | 0.79 | determined | 1.2 |
| seed 1902, R1, rotated 0.50, scatter 12° | 5.55, 0.02 | 0.82 | 0.82 | 0.85 | determined | 0.4 |
| seed 1902, R1, rotated 0.50, scatter 12° | 13.87, 0.02 | 0.71 | 0.71 | 0.70 | determined | 0.6 |
| seed 1902, R1, rotated 0.50, scatter 12° | 13.87, 0.05 | 0.71 | 0.71 | 0.69 | determined | 0.7 |
| seed 1903, R3, random 0.75, scatter 16° | 5.55, 0.02 | 0.08 | 0.08 | 0.10 | determined | 4.1 |
| seed 1903, R3, random 0.75, scatter 16° | 13.87, 0.02 | 0.31 | 0.31 | 0.30 | determined | 1.7 |
| seed 1903, R3, random 0.75, scatter 16° | 13.87, 0.05 | 0.31 | 0.31 | 0.27 | determined | 1.7 |
| seed 1904, R3, rotated 0.30, scatter 12° | 5.55, 0.02 | 0.63 | 0.37 | 0.69 | determined | 1.2 |
| seed 1904, R3, rotated 0.30, scatter 12° | 13.87, 0.02 | 0.65 | 0.65 | 0.58 | determined | 1.2 |
| seed 1904, R3, rotated 0.30, scatter 12° | 13.87, 0.05 | 0.65 | 0.65 | 0.57 | determined | 1.2 |
| seed 1905, R3, random 0.25, scatter 8° | 5.55, 0.02 | 0.99 | 0.99 | 1.00 | determined | 0.2 |
| seed 1905, R3, random 0.25, scatter 8° | 13.87, 0.02 | 0.84 | 0.84 | 0.85 | determined | 0.3 |
| seed 1905, R3, random 0.25, scatter 8° | 13.87, 0.05 | 0.84 | 0.84 | 0.84 | determined | 0.3 |
| seed 1901, R1, random 0.50, scatter 12° | 27.03, 0.02 | 0.67 | 0.67 | – | not_determined | – |
| seed 1950, R1, split 0.50 (share of the rotated part), scatter 12° | 5.55, 0.02 | 0.50 | 0.50 | 0.48 | low_confidence | 58.7 |
| seed 1950, R1, split 0.50 (share of the rotated part), scatter 12° | 13.87, 0.02 | 0.50 | 0.50 | 0.49 | low_confidence | 1.0 |
| seed 1952, R3, split 0.50 (share of the rotated part), scatter 12° | 5.55, 0.02 | 0.50 | 0.50 | 0.48 | low_confidence | 2.5 |
| seed 1952, R3, split 0.50 (share of the rotated part), scatter 12° | 13.87, 0.02 | 0.50 | 0.50 | 0.49 | low_confidence | 1.2 |
| seed 1954, R1, split 0.65 (share of the rotated part), scatter 12° | 5.55, 0.02 | 0.65 | 0.35 | 0.66 | determined | 0.2 |
| seed 1954, R1, split 0.65 (share of the rotated part), scatter 12° | 13.87, 0.02 | 0.65 | 0.35 | 0.64 | determined | 0.3 |
