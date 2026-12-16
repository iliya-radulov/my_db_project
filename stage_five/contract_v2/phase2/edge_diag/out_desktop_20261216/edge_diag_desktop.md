# Fe-Si edge check, per-point record (desktop)

Diagnosis only; nothing here changes a frozen verdict or result. Classes: match / label_only (phase sets differ, |dG| <= tol) / energy (|dG| > tol) / unverified (a G is missing). tol = EDGE_TOL_J = 1.0 J/mol-atom (pycalphad GM at N = 1), the unit EDGE_TOL_J is written in. dG = merged - reference of the combination's Fe-Si file.

Python 3.13.18, pycalphad 0.11.2, numpy 2.5.3, scipy 1.18.1, symengine 0.13.0, Linux-7.0.0-48-generic-x86_64-with-glibc2.43 (x86_64); engine rules stage5-engine/edge-rule-v2/fix1-2026-11-23; spec_sha256 77e723a318bedc02768c7808c823af647c499c6b1ad59c31d9ed89b962cd8a73.

| Combination | Engine count (committed file) | match | label_only | energy | unverified |
|---|---|---|---|---|---|
| FeSi-12Ohn___FeLa-09Pov___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-12Ohn___FeLa-09Pov___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-12Ohn___FeLa-23Su___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-12Ohn___FeLa-23Su___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-23Wit___FeLa-09Pov___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-23Wit___FeLa-09Pov___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-23Wit___FeLa-23Su___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-23Wit___FeLa-23Su___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |

## Reproduction check (recomputed n_mis / n_unv against the committed ensemble file, same machine)

Reproduces: 16 of 16; does not reproduce: 0; not comparable: 0.

## Non-match points

None: every point of every combination is a match.

Totals over 480 points: match 480, label_only 0, energy 0, unverified 0.
