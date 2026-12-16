# Fe-Si edge check: desktop vs Mac replicate

Scope: C1 Fe-Si edge only; says nothing about C5 or the other candidates; the Mac output is a replicate.

## (a) TDB hashes

The TDB hashes agree for all 8 files.

## (b) Fe-Si reference points (single file, no merge)

- FeSi-12Ohn.tdb: 30 points, 0 differ (phase set differs or |dG| > 1); largest |dG| over all points 2.88393e-06 J/mol-atom.
- FeSi-14Yua.tdb: 30 points, 3 differ (phase set differs or |dG| > 1); largest |dG| over all points 9.28478e-06 J/mol-atom.
  - T 800 K, x(Si) 0.05: desktop B2_BCC / G -36244.6 (direct); Mac BCC_A2 / G -36244.6 (direct); dG (Mac - desktop) -5.82077e-11
  - T 1200 K, x(Si) 0.05: desktop B2_BCC / G -62921.3 (direct); Mac BCC_A2 / G -62921.3 (direct); dG (Mac - desktop) -6.54836e-11
  - T 1600 K, x(Si) 0.15: desktop B2_BCC / G -103672 (direct); Mac BCC_A2 / G -103672 (direct); dG (Mac - desktop) 0
- FeSi-17Cui.tdb: 30 points, 0 differ (phase set differs or |dG| > 1); largest |dG| over all points 1.80985e-06 J/mol-atom.
- FeSi-23Wit.tdb: 30 points, 1 differ (phase set differs or |dG| > 1); largest |dG| over all points 2.779e-05 J/mol-atom.
  - T 800 K, x(Si) 0.05: desktop B2_BCC / G -36074.4 (direct); Mac BCC_A2 / G -36074.4 (direct); dG (Mac - desktop) -3.63798e-11

## (c) Per combination (counts: match / label_only / energy / unverified)

| Combination | desktop | Mac | points where the class differs |
|---|---|---|---|
| FeSi-12Ohn___FeLa-09Pov___LaSi-10Zho | 30 / 0 / 0 / 0 | 30 / 0 / 0 / 0 | 0 |
| FeSi-12Ohn___FeLa-09Pov___LaSi-20Xu | 30 / 0 / 0 / 0 | 30 / 0 / 0 / 0 | 0 |
| FeSi-12Ohn___FeLa-23Su___LaSi-10Zho | 30 / 0 / 0 / 0 | 30 / 0 / 0 / 0 | 0 |
| FeSi-12Ohn___FeLa-23Su___LaSi-20Xu | 30 / 0 / 0 / 0 | 30 / 0 / 0 / 0 | 0 |
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | 30 / 0 / 0 / 0 | 28 / 2 / 0 / 0 | 2 |
| FeSi-23Wit___FeLa-09Pov___LaSi-10Zho | 30 / 0 / 0 / 0 | 29 / 1 / 0 / 0 | 1 |
| FeSi-23Wit___FeLa-09Pov___LaSi-20Xu | 30 / 0 / 0 / 0 | 29 / 1 / 0 / 0 | 1 |
| FeSi-23Wit___FeLa-23Su___LaSi-10Zho | 30 / 0 / 0 / 0 | 29 / 1 / 0 / 0 | 1 |
| FeSi-23Wit___FeLa-23Su___LaSi-20Xu | 30 / 0 / 0 / 0 | 29 / 1 / 0 / 0 | 1 |

Points where the class differs:

| Combination | T (K) | x(Si) | desktop | Mac | desktop dG | Mac dG | desktop phases | Mac phases |
|---|---|---|---|---|---|---|---|---|
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | 800 | 0.05 | match | label_only | -1.45519e-11 | 1.01863e-10 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | 1600 | 0.15 | match | label_only | 1.45519e-11 | 2.91038e-11 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | 800 | 0.05 | match | label_only | -1.45519e-11 | 1.01863e-10 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | 1600 | 0.15 | match | label_only | 1.45519e-11 | 2.91038e-11 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | 800 | 0.05 | match | label_only | -1.45519e-11 | 1.01863e-10 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | 1600 | 0.15 | match | label_only | 1.45519e-11 | 2.91038e-11 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | 800 | 0.05 | match | label_only | -1.45519e-11 | 1.01863e-10 | B2_BCC | B2_BCC |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | 1600 | 0.15 | match | label_only | 1.45519e-11 | 2.91038e-11 | B2_BCC | B2_BCC |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | 800 | 0.05 | match | label_only | -2.91038e-11 | -2.91038e-11 | A2_BCC | B2_BCC |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | 1600 | 0.15 | match | label_only | 2.91038e-11 | -1.01863e-10 | B2_BCC | A2_BCC |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | 800 | 0.05 | match | label_only | -2.91038e-11 | -2.91038e-11 | A2_BCC | B2_BCC |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | 1600 | 0.15 | match | label_only | 2.91038e-11 | -1.01863e-10 | B2_BCC | A2_BCC |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | 800 | 0.05 | match | label_only | -2.91038e-11 | -2.91038e-11 | A2_BCC | B2_BCC |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | 1600 | 0.15 | match | label_only | 2.91038e-11 | -1.01863e-10 | B2_BCC | A2_BCC |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | 800 | 0.05 | match | label_only | -2.91038e-11 | -2.91038e-11 | A2_BCC | B2_BCC |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | 1600 | 0.15 | match | label_only | 2.91038e-11 | -1.01863e-10 | B2_BCC | A2_BCC |
| FeSi-23Wit___FeLa-09Pov___LaSi-10Zho | 800 | 0.05 | match | label_only | -3.85626e-10 | -4.80213e-10 | B2_BCC | B2_BCC |
| FeSi-23Wit___FeLa-09Pov___LaSi-20Xu | 800 | 0.05 | match | label_only | -3.85626e-10 | -4.80213e-10 | B2_BCC | B2_BCC |
| FeSi-23Wit___FeLa-23Su___LaSi-10Zho | 800 | 0.05 | match | label_only | -3.85626e-10 | -4.80213e-10 | B2_BCC | B2_BCC |
| FeSi-23Wit___FeLa-23Su___LaSi-20Xu | 800 | 0.05 | match | label_only | -3.85626e-10 | -4.80213e-10 | B2_BCC | B2_BCC |

## (d) Totals

| | match | label_only | energy | unverified | points | combinations with a mismatch |
|---|---|---|---|---|---|---|
| desktop | 480 | 0 | 0 | 0 | 480 | 0 |
| Mac replicate | 460 | 20 | 0 | 0 | 480 | 12 |

Points where the class differs between the machines: 20.

## Interpretation rule (fixed before any run; printed as text, not as a verdict)

- All Mac non-match points are label_only and none is energy: the tie explanation is supported for the C1 Fe-Si edge.
- Any Mac energy point that is match on the desktop: not a tie; report the size of dG.
- Mixed: report both counts; no single cause is claimed.
- Reference points differ between machines: the difference starts before the merge; say so.

Conditions evaluated on these files (counts and yes/no only):

- Mac non-match points: 20 (label_only 20, energy 0, unverified 0).
- All Mac non-match points are label_only and none is energy: yes.
- Mac energy points that are match on the desktop: 0.
- Mixed (both label_only and energy among the Mac non-match points): no.
- Reference points differ between machines: yes (4 points).
