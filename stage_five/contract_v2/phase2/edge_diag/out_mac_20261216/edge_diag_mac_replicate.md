# Fe-Si edge check, per-point record (mac_replicate)

Diagnosis only; nothing here changes a frozen verdict or result. Classes: match / label_only (phase sets differ, |dG| <= tol) / energy (|dG| > tol) / unverified (a G is missing). tol = EDGE_TOL_J = 1.0 J/mol-atom (pycalphad GM at N = 1), the unit EDGE_TOL_J is written in. dG = merged - reference of the combination's Fe-Si file.

Python 3.13.9, pycalphad 0.11.2, numpy 2.5.1, scipy 1.18.0, symengine 0.13.0, macOS-27.2-arm64-arm-64bit-Mach-O (arm64); engine rules stage5-engine/edge-rule-v2/fix1-2026-11-23; spec_sha256 77e723a318bedc02768c7808c823af647c499c6b1ad59c31d9ed89b962cd8a73.

| Combination | Engine count (committed file) | match | label_only | energy | unverified |
|---|---|---|---|---|---|
| FeSi-12Ohn___FeLa-09Pov___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-12Ohn___FeLa-09Pov___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-12Ohn___FeLa-23Su___LaSi-10Zho | survived | 30 | 0 | 0 | 0 |
| FeSi-12Ohn___FeLa-23Su___LaSi-20Xu | survived | 30 | 0 | 0 | 0 |
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | 2 mismatches | 28 | 2 | 0 | 0 |
| FeSi-23Wit___FeLa-09Pov___LaSi-10Zho | 1 mismatches | 29 | 1 | 0 | 0 |
| FeSi-23Wit___FeLa-09Pov___LaSi-20Xu | 1 mismatches | 29 | 1 | 0 | 0 |
| FeSi-23Wit___FeLa-23Su___LaSi-10Zho | 1 mismatches | 29 | 1 | 0 | 0 |
| FeSi-23Wit___FeLa-23Su___LaSi-20Xu | 1 mismatches | 29 | 1 | 0 | 0 |

## Reproduction check (recomputed n_mis / n_unv against the committed ensemble file, same machine)

Reproduces: 16 of 16; does not reproduce: 0; not comparable: 0.

## Non-match points

| Combination | T (K) | x(Si) | class | reference phases | merged phases | reference G | merged G | dG |
|---|---|---|---|---|---|---|---|---|
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36244.650 | -36244.650 | 0.000000 |
| FeSi-14Yua___FeLa-09Pov___LaSi-10Zho | 1600 | 0.15 | label_only | BCC_A2 | B2_BCC | -103672.159 | -103672.159 | 0.000000 |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36244.650 | -36244.650 | 0.000000 |
| FeSi-14Yua___FeLa-09Pov___LaSi-20Xu | 1600 | 0.15 | label_only | BCC_A2 | B2_BCC | -103672.159 | -103672.159 | 0.000000 |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36244.650 | -36244.650 | 0.000000 |
| FeSi-14Yua___FeLa-23Su___LaSi-10Zho | 1600 | 0.15 | label_only | BCC_A2 | B2_BCC | -103672.159 | -103672.159 | 0.000000 |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36244.650 | -36244.650 | 0.000000 |
| FeSi-14Yua___FeLa-23Su___LaSi-20Xu | 1600 | 0.15 | label_only | BCC_A2 | B2_BCC | -103672.159 | -103672.159 | 0.000000 |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | 800 | 0.05 | label_only | A2_BCC | B2_BCC | -36159.295 | -36159.295 | -0.000000 |
| FeSi-17Cui___FeLa-09Pov___LaSi-10Zho | 1600 | 0.15 | label_only | B2_BCC | A2_BCC | -103868.407 | -103868.407 | -0.000000 |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | 800 | 0.05 | label_only | A2_BCC | B2_BCC | -36159.295 | -36159.295 | -0.000000 |
| FeSi-17Cui___FeLa-09Pov___LaSi-20Xu | 1600 | 0.15 | label_only | B2_BCC | A2_BCC | -103868.407 | -103868.407 | -0.000000 |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | 800 | 0.05 | label_only | A2_BCC | B2_BCC | -36159.295 | -36159.295 | -0.000000 |
| FeSi-17Cui___FeLa-23Su___LaSi-10Zho | 1600 | 0.15 | label_only | B2_BCC | A2_BCC | -103868.407 | -103868.407 | -0.000000 |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | 800 | 0.05 | label_only | A2_BCC | B2_BCC | -36159.295 | -36159.295 | -0.000000 |
| FeSi-17Cui___FeLa-23Su___LaSi-20Xu | 1600 | 0.15 | label_only | B2_BCC | A2_BCC | -103868.407 | -103868.407 | -0.000000 |
| FeSi-23Wit___FeLa-09Pov___LaSi-10Zho | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36074.449 | -36074.449 | -0.000000 |
| FeSi-23Wit___FeLa-09Pov___LaSi-20Xu | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36074.449 | -36074.449 | -0.000000 |
| FeSi-23Wit___FeLa-23Su___LaSi-10Zho | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36074.449 | -36074.449 | -0.000000 |
| FeSi-23Wit___FeLa-23Su___LaSi-20Xu | 800 | 0.05 | label_only | BCC_A2 | B2_BCC | -36074.449 | -36074.449 | -0.000000 |

Totals over 480 points: match 460, label_only 20, energy 0, unverified 0.
