# Funnel cards, Phase 2 candidates

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

## Overview

| Candidate | G_CAL | Hull flag | Slope flag | Offset gate | Verdict | Confidence |
|---|---|---|---|---|---|---|
| C1 LaFe9Si4 | pass (16/20) | hull_fidelity_missing_phase | no slope flag stored | unchecked | stable_outside_band | low_indicative |
| C2 Nd2Fe14B | pass (78/84) | dft_hull_fidelity_fail, hull_fidelity_missing_phase | slope_drift_anomaly | unchecked | dft_unreliable | blocked |
| C3 MnNi2Sn | stop (G1) | not reached | not reached | not reached | ensemble_unreliable | blocked |
| C4 Fe2MnAl | pass (252/594) | dft_hull_fidelity_fail, hull_fidelity_missing_phase | slope_drift_anomaly | unchecked | dft_unreliable | blocked |
| C5 MnNiSi | pass (145/350) | dft_hull_fidelity_fail, hull_fidelity_missing_phase | no slope flag stored | unchecked | dft_unreliable | blocked |
| C6 FeSi4P4 | stop (G1, G2) | not reached | not reached | not reached | ensemble_unreliable | blocked |
| C7 MnFeP | pass (60/72) | dft_hull_fidelity_fail | slope_unchecked | unchecked | dft_unreliable | blocked |
| C8 Al2Fe3Si3 | stop (G1) | not reached | not reached | not reached | ensemble_unreliable | blocked |

On the desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43): 3 of 8 stopped at G_CAL; 5 of 8 passed G_CAL. Verdict values as stored: dft_unreliable 4, ensemble_unreliable 3, stable_outside_band 1.

Mac replicate: G_CAL result differs from the desktop for C1, C5.

---

## C1: LaFe9Si4 (Fe-La-Si)

- Composition: LA 0.0714, FE 0.6429, SI 0.2857; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): not_assigned_here

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | pass (16/20) | survival 16/20 (min required 5); lineages per edge FE-LA: Pov09, Su23; FE-SI: Cui17, Ohn12, Wit23, Yua14; LA-SI: Xu20, Zho10 | ac04d1af90f5 ensemble_C1.json (ok) |
| structure scope | target | outcome: complete | c7498ef48cb0 screen_C1.json (ok) |
| G_DFT hull fidelity | hull_fidelity_missing_phase | audit value 0.495 kJ/mol-atom; threshold: not in the stored results; absent compounds: LA-SI@x=0.633 | 435ae8a0f11b hull_audit_C1.json; manifest 2cf07a9dc669 BINARY_MANIFEST_DESKTOP_20261202.json (ok) |
| slope drift | no slope flag stored | OLS slope +5.063 J/mol-atom/K; mask 800, 1000, 1100, 1200, 1300, 1375, 1450 K | 811010737899 classify_C1.json |
| offset gate | unchecked | g_comp: not built | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):

| Pair | Entry | Formula | x | E_hull |
|---|---|---|---|---|
| FE-SI | mp-871-GGA | FeSi | 0.5000 | 0.00000 |
| FE-SI | mp-1714-GGA | FeSi2 | 0.6667 | 0.00000 |
| LA-SI | mp-10961-GGA | La5Si3 | 0.3750 | 0.00000 |
| LA-SI | mp-10162-GGA | La3Si2 | 0.4000 | 0.00513 |
| LA-SI | mp-18345-GGA | La5Si4 | 0.4444 | 0.00124 |
| LA-SI | mp-7083-GGA | LaSi | 0.5000 | 0.00000 |
| LA-SI | mp-2062-GGA | LaSi2 | 0.6667 | 0.00000 |
| LA-SI | absent | - | 0.6325 | absent |

### Verdict

Verdict: stable_outside_band; confidence: low_indicative; flags: hull_fidelity_missing_phase, offset_unchecked; blocking flags: none

Result: stable_outside_band (low_indicative). Unchecked: offset_unchecked.

### Per temperature

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | Verdict | In solid mask |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -37.6817 | -35.0577 | -33.1337 | -31.2098 | -2.6240 | stable_outside_band | yes |
| 1000 | 0.0000 | -37.8846 | -35.1361 | -33.1463 | -31.1566 | -2.7485 | stable_outside_band | yes |
| 1100 | 0.0000 | -37.6824 | -35.2738 | -33.2158 | -31.1579 | -2.4086 | stable_outside_band | yes |
| 1200 | 0.0000 | -37.1054 | -35.4423 | -33.2643 | -31.0863 | -1.6631 | stable_outside_band | yes |
| 1300 | 0.0000 | -36.3397 | -35.6340 | -33.3352 | -31.0364 | -0.7057 | stable_outside_band | yes |
| 1375 | 0.0000 | -35.6448 | -35.7910 | -33.4013 | -31.0116 | 0.0000 | borderline_within_band | yes |
| 1450 | 0.0000 | -34.8824 | -35.9588 | -33.4779 | -30.9971 | 0.0000 | borderline_within_band | yes |
| 1600 | 0.9084 | -33.1459 | -37.2411 | -34.9793 | -32.3663 | not in the stored results | not in the stored results | no (masked) |

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): stop (G1, G2), ensemble_unreliable, blocked
Environment dependent: this candidate's G_CAL result differs between the machines; the desktop result is quoted only with its environment.

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C2: Nd2Fe14B (B-Fe-Nd)

- Composition: ND 0.1176, FE 0.8235, B 0.0588; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): established_equilibrium

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | pass (78/84) | survival 78/84 (min required 21); lineages per edge B-FE: Hal94, Pal01, Pan91, Rom02, Tak20, Wit19, Yos08; B-ND: Che19, Che98, Hal95, Zho16; FE-ND: Che16, Hal95, Wan16 | b338d08881a9 ensemble_B-Fe-Nd_Nd2Fe14B.json (ok) |
| structure scope | target | outcome: reused_stored | not in the stored results |
| G_DFT hull fidelity | dft_hull_fidelity_fail, hull_fidelity_missing_phase | audit value 4.156 kJ/mol-atom; threshold: not in the stored results; absent compounds: FE-ND@x=0.227 | 5dc7ffee4dbd hull_audit_C2.json; manifest 2cf07a9dc669 BINARY_MANIFEST_DESKTOP_20261202.json (ok) |
| slope drift | slope_drift_anomaly | OLS slope +9.190 J/mol-atom/K; mask 800, 1000, 1100, 1200, 1300, 1375 K | 7799e12a114b classify_C2.json |
| offset gate | unchecked | g_comp: not built | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):

| Pair | Entry | Formula | x | E_hull |
|---|---|---|---|---|
| B-FE | mp-1080525-GGA | FeB | 0.5000 | 0.00000 |
| B-FE | mp-1915-GGA | Fe2B | 0.6667 | 0.00000 |
| B-ND | mp-1929-GGA | NdB6 | 0.1429 | 0.00000 |
| B-ND | mp-1632-GGA | NdB4 | 0.2000 | 0.00000 |
| B-ND | mp-567415-GGA | Nd2B5 | 0.2857 | 0.00000 |
| FE-ND | mp-13494-GGA | Nd3Fe29 | 0.0938 | 0.04307 |
| FE-ND | absent | - | 0.2273 | absent |

### Verdict

Verdict: dft_unreliable; confidence: blocked; flags: dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked, slope_drift_anomaly; blocking flags: dft_hull_fidelity_fail, slope_drift_anomaly

Result: dft_unreliable (blocked). Unchecked: offset_unchecked.

### Per temperature

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | Verdict | In solid mask |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -3.0052 | -9.2043 | -8.7896 | -8.4014 | 5.3962 | unstable_outside_window | yes |
| 1000 | 0.0000 | -1.6549 | -8.1815 | -7.8792 | -7.5133 | 5.8584 | unstable_outside_window | yes |
| 1100 | 0.0000 | -0.6089 | -7.8575 | -7.4862 | -7.0629 | 6.4540 | unstable_outside_window | yes |
| 1200 | 0.0223 | 0.9034 | -7.6059 | -7.1721 | -6.5849 | 7.4883 | unstable_outside_window | yes |
| 1300 | 0.1827 | 2.6008 | -7.5884 | -6.9397 | -6.2268 | 8.8276 | unstable_outside_window | yes |
| 1375 | 0.4540 | 4.0556 | -7.8853 | -7.0630 | -6.2302 | 10.2858 | unstable_outside_window | yes |
| 1450 | 0.6721 | 5.5900 | -8.4559 | -7.4500 | -6.5923 | not in the stored results | not in the stored results | no (masked) |
| 1600 | 1.0000 | 8.9050 | -9.8532 | -8.7615 | -7.8526 | not in the stored results | not in the stored results | no (masked) |

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): pass (78/84), dft_unreliable, blocked

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C3: MnNi2Sn (Mn-Ni-Sn)

- Composition: NI 0.5000, MN 0.2500, SN 0.2500; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): established_equilibrium

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | stop (G1) | survival 24/154 (min required 39); lineages per edge MN-NI: Liu08, Mie01, Wal19; MN-SN: Liu04, Mie01; NI-SN: Gho99, Liu05, Mie03; stop reason: ensemble_unreliable | 28a7dc633ac8 ensemble_C3.json (ok) |
| structure scope | not reached | - | - |
| G_DFT hull fidelity | not reached | - | - |
| slope drift | not reached | - | - |
| offset gate | not reached | - | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

### Verdict

Verdict: ensemble_unreliable; confidence: blocked; flags: not in the stored results; blocking flags: not in the stored results

Result: ensemble_unreliable (blocked). Unchecked: all gates after G_CAL (not reached).

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): stop (G1), ensemble_unreliable, blocked

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C4: Fe2MnAl (Al-Fe-Mn)

- Composition: FE 0.5000, MN 0.2500, AL 0.2500; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): reported_not_in_diagrams

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | pass (252/594) | survival 252/594 (min required 149); lineages per edge AL-FE: Ila23, Jac09, Mie15, Mur21, Ran19, Sei93, Sun09, Zha07, Zhe17, Zie18; AL-MN: Cui17, Dju12, Du07, Jan92, Jan98, Liu99, Mie19, Zhe18; FE-MN: Hua87, Hua89, Jac23, Wit04 | e90e006ec2ba ensemble_C4.json (ok) |
| structure scope | target | outcome: complete | 7a59869a8db7 screen_C4.json (ok) |
| G_DFT hull fidelity | dft_hull_fidelity_fail, hull_fidelity_missing_phase | audit value 1.337 kJ/mol-atom; threshold: not in the stored results; absent compounds: AL-FE@x=0.286, AL-FE@x=0.333 | ba865695e7a3 hull_audit_C4.json; manifest 2cf07a9dc669 BINARY_MANIFEST_DESKTOP_20261202.json (ok) |
| slope drift | slope_drift_anomaly | OLS slope +20.665 J/mol-atom/K; mask 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K | 4307ea69b8c8 classify_C4.json |
| offset gate | unchecked | g_comp: not built | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):

| Pair | Entry | Formula | x | E_hull |
|---|---|---|---|---|
| AL-FE | mp-1202900-GGA | Al13Fe4 | 0.2353 | 0.00000 |
| AL-MN | mp-1104165-GGA | MnAl12 | 0.0769 | 0.00000 |
| AL-MN | mp-30526-GGA | Mn4Al19 | 0.1739 | 0.01386 |
| AL-MN | mp-2856-GGA | Mn4Al11 | 0.2667 | 0.00000 |
| AL-FE | absent | - | 0.2857 | absent |
| AL-FE | absent | - | 0.3333 | absent |

### Verdict

Verdict: dft_unreliable; confidence: blocked; flags: dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked, slope_drift_anomaly; blocking flags: dft_hull_fidelity_fail, slope_drift_anomaly

Result: dft_unreliable (blocked). Unchecked: offset_unchecked.

### Per temperature

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | Verdict | In solid mask |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -15.5447 | -22.3730 | -22.1095 | -21.8306 | 6.2859 | unstable_outside_window | yes |
| 1000 | 0.0000 | -13.9774 | -23.0363 | -22.8407 | -22.7427 | 8.7653 | unstable_outside_window | yes |
| 1100 | 0.0000 | -12.6281 | -23.3727 | -23.2325 | -23.1270 | 10.4989 | unstable_outside_window | yes |
| 1200 | 0.0000 | -10.9447 | -23.7559 | -23.6364 | -23.4624 | 12.5177 | unstable_outside_window | yes |
| 1300 | 0.0000 | -9.0942 | -24.1805 | -24.0404 | -23.7993 | 14.7051 | unstable_outside_window | yes |
| 1375 | 0.0000 | -7.5604 | -24.5353 | -24.3042 | -24.0527 | 16.4923 | unstable_outside_window | yes |
| 1450 | 0.0000 | -5.9212 | -24.8923 | -24.5794 | -24.3067 | 18.3855 | unstable_outside_window | yes |
| 1600 | 0.0000 | -2.2044 | -25.6097 | -25.1189 | -24.8185 | 22.6141 | unstable_outside_window | yes |

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): pass (192/594), dft_unreliable, blocked

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C5: MnNiSi (Mn-Ni-Si)

- Composition: MN 0.3333, NI 0.3333, SI 0.3333; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): established_equilibrium

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | pass (145/350) | survival 145/350 (min required 88); lineages per edge MN-NI: Liu08, Mie01, Wal19; MN-SI: Ber14, Che95, Lon18, Tib91, Zhe15; NI-SI: Du99, Lin96, Mie05, Tan19, Tok01, Tok04, Wit23, Yua12 | 66d50ce52caa ensemble_C5.json (ok) |
| structure scope | target | outcome: complete | 200e7c388dee screen_C5.json (ok) |
| G_DFT hull fidelity | dft_hull_fidelity_fail, hull_fidelity_missing_phase | audit value 5.056 kJ/mol-atom; threshold: not in the stored results; absent compounds: MN-NI@x=0.667, MN-SI@x=0.149 | ad778536e94a hull_audit_C5.json; manifest 2cf07a9dc669 BINARY_MANIFEST_DESKTOP_20261202.json (ok) |
| slope drift | no slope flag stored | OLS slope +5.214 J/mol-atom/K; mask 800, 1000, 1100 K | 5a893ba54712 classify_C5.json |
| offset gate | unchecked | g_comp: not built | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):

| Pair | Entry | Formula | x | E_hull |
|---|---|---|---|---|
| MN-NI | mp-11500-GGA | MnNi | 0.5000 | 0.03534 |
| MN-NI | mp-11501-GGA | MnNi3 | 0.7500 | 0.00000 |
| MN-SI | mp-20211-GGA | Mn3Si | 0.2500 | 0.00000 |
| MN-SI | mp-1111-GGA | Mn5Si3 | 0.3750 | 0.05240 |
| MN-SI | mp-1431-GGA | MnSi | 0.5000 | 0.00000 |
| MN-SI | mp-680339-GGA | Mn4Si7 | 0.6364 | 0.00000 |
| NI-SI | mp-828-GGA | SiNi3 | 0.2500 | 0.00000 |
| NI-SI | mp-27276-GGA | Si12Ni31 | 0.2791 | 0.00000 |
| NI-SI | mp-1118-GGA | SiNi2 | 0.3333 | 0.00000 |
| NI-SI | mp-29667-GGA | Si2Ni3 | 0.4000 | 0.00625 |
| NI-SI | mp-351-GGA | SiNi | 0.5000 | 0.00000 |
| NI-SI | mp-2291-GGA | Si2Ni | 0.6667 | 0.00000 |
| MN-NI | absent | - | 0.6668 | absent |
| MN-SI | absent | - | 0.1489 | absent |

### Verdict

Verdict: dft_unreliable; confidence: blocked; flags: dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked; blocking flags: dft_hull_fidelity_fail

Result: dft_unreliable (blocked). Unchecked: offset_unchecked.

### Per temperature

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | Verdict | In solid mask |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -46.7814 | -42.5117 | -38.5166 | -35.3452 | -4.2697 | stable_outside_band | yes |
| 1000 | 0.1559 | -46.3374 | -42.7839 | -38.5945 | -36.2216 | -3.5535 | stable_outside_band | yes |
| 1100 | 0.2523 | -45.8374 | -43.2196 | -39.2671 | -36.9444 | -2.6178 | stable_outside_band | yes |
| 1200 | 0.9440 | -45.1854 | -43.8735 | -40.8733 | -38.5283 | not in the stored results | not in the stored results | no (masked) |
| 1300 | 1.0000 | -44.3783 | -45.5044 | -42.5966 | -40.4526 | not in the stored results | not in the stored results | no (masked) |
| 1375 | 1.0000 | -43.6310 | -47.1770 | -43.9460 | -41.8980 | not in the stored results | not in the stored results | no (masked) |
| 1450 | 1.0000 | -42.7728 | -48.8520 | -45.2601 | -43.3457 | not in the stored results | not in the stored results | no (masked) |
| 1600 | 1.0000 | -40.5630 | -52.2119 | -47.9822 | -46.2510 | not in the stored results | not in the stored results | no (masked) |

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): stop (G1), ensemble_unreliable, blocked
Environment dependent: this candidate's G_CAL result differs between the machines; the desktop result is quoted only with its environment.

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C6: FeSi4P4 (Fe-P-Si)

- Composition: FE 0.1111, SI 0.4444, P 0.4444; route: equilibrium_anneal; scope: not in the stored results
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): established_equilibrium

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | stop (G1, G2) | survival 0/80 (min required 20); lineages per edge FE-P: none; FE-SI: none; P-SI: none; stop reason: ensemble_unreliable | 369aa62cbfed ensemble_C6.json (ok) |
| structure scope | not reached | - | - |
| G_DFT hull fidelity | not reached | - | - |
| slope drift | not reached | - | - |
| offset gate | not reached | - | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

### Verdict

Verdict: ensemble_unreliable; confidence: blocked; flags: not in the stored results; blocking flags: not in the stored results

Result: ensemble_unreliable (blocked). Unchecked: all gates after G_CAL (not reached).

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): stop (G1, G2), ensemble_unreliable, blocked

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C7: MnFeP (Fe-Mn-P)

- Composition: MN 0.3333, FE 0.3333, P 0.3333; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): established_equilibrium

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | pass (60/72) | survival 60/72 (min required 18); lineages per edge FE-MN: Hua87, Hua89, Jac23, Lee89, Wit04; FE-P: Gus90, Mie14, Oht06, Shi96; MN-P: Mie01, Mie14, Tok07 | dc509f8d684f ensemble_C7.json (ok) |
| structure scope | target | outcome: complete | bcb90f636d10 screen_C7.json (ok) |
| G_DFT hull fidelity | dft_hull_fidelity_fail | audit value 2.557 kJ/mol-atom; threshold: not in the stored results; absent compounds: none | 783a20db0329 hull_audit_C7.json; manifest 2cf07a9dc669 BINARY_MANIFEST_DESKTOP_20261202.json (ok) |
| slope drift | slope_unchecked | OLS slope +3.810 J/mol-atom/K; mask 800, 1000 K | 541607586d73 classify_C7.json |
| offset gate | unchecked | g_comp: not built | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):

| Pair | Entry | Formula | x | E_hull |
|---|---|---|---|---|
| FE-P | mp-18708-GGA | Fe3P | 0.2500 | 0.00000 |
| FE-P | mp-1189340-GGA | Fe2P | 0.3333 | 0.00000 |
| FE-P | mp-1005-GGA | FeP | 0.5000 | 0.00000 |
| MN-P | mp-19884-GGA | Mn3P | 0.2500 | 0.02650 |
| MN-P | mp-1849-GGA | Mn2P | 0.3333 | 0.00000 |
| MN-P | mp-2662-GGA | MnP | 0.5000 | 0.00000 |

### Verdict

Verdict: dft_unreliable; confidence: blocked; flags: dft_hull_fidelity_fail, offset_unchecked, slope_unchecked; blocking flags: dft_hull_fidelity_fail

Result: dft_unreliable (blocked). Unchecked: offset_unchecked, slope_unchecked.

### Per temperature

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | Verdict | In solid mask |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -47.1108 | -56.7815 | -50.8855 | -49.2210 | 2.1102 | unstable_outside_window | yes |
| 1000 | 0.0000 | -44.8985 | -55.7687 | -49.4353 | -47.3854 | 2.4869 | unstable_outside_window | yes |
| 1100 | 1.0000 | -43.4529 | -56.2399 | -49.5012 | -46.8037 | not in the stored results | not in the stored results | no (masked) |
| 1200 | 1.0000 | -41.4073 | -56.7129 | -49.9453 | -47.0185 | not in the stored results | not in the stored results | no (masked) |
| 1300 | 1.0000 | -37.7611 | -57.1888 | -50.3923 | -47.2491 | not in the stored results | not in the stored results | no (masked) |
| 1375 | 1.0000 | -34.9014 | -57.5484 | -50.7302 | -47.4246 | not in the stored results | not in the stored results | no (masked) |
| 1450 | 1.0000 | -31.9419 | -57.9112 | -51.0713 | -47.6034 | not in the stored results | not in the stored results | no (masked) |
| 1600 | 1.0000 | -25.5624 | -58.6498 | -51.7665 | -47.9739 | not in the stored results | not in the stored results | no (masked) |

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): pass (63/72), dft_unreliable, blocked

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`

---

## C8: Al2Fe3Si3 (Al-Fe-Si)

- Composition: AL 0.2500, FE 0.3750, SI 0.3750; route: equilibrium_anneal; scope: target
- Environment of record: desktop (Linux-7.0.0-44-generic-x86_64-with-glibc2.43, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5); MP release 2026.09.28
- Experimental status (context only, not an input): established_equilibrium

> A screening design, not a validated predictor. No ranking, no experimental validation. Block rates are lower bounds (offset gate not built).

### Gate chain

| Gate | Result | Key number | Hash |
|---|---|---|---|
| G_CAL (ensemble calibration, G1/G2) | stop (G1) | survival 60/275 (min required 69); lineages per edge AL-FE: Ila23, Mie15, Ran19, Zhe17, Zie18; AL-SI: Feu97, Jac96, Lia14, Mey86, Tan12; FE-SI: Cui17, Ohn12, Wit23, Yua14; stop reason: ensemble_unreliable | 5538ba197a21 ensemble_C8.json (ok) |
| structure scope | not reached | - | - |
| G_DFT hull fidelity | not reached | - | - |
| slope drift | not reached | - | - |
| offset gate | not reached | - | - |
| Track B / ledger (funnel_predictions) | not run for the Phase 2 candidates | - | - |
| RAG advisor | optional, not wired into this funnel | - | - |

### Verdict

Verdict: ensemble_unreliable; confidence: blocked; flags: not in the stored results; blocking flags: not in the stored results

Result: ensemble_unreliable (blocked). Unchecked: all gates after G_CAL (not reached).

Replicate line: Mac replicate (macOS-27.2-arm64-arm-64bit-Mach-O): stop (G1, G2), ensemble_unreliable, blocked

### Limitations

- The manifest compounds are a CALPHAD proxy and their experimental status was not checked.
- The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.
- The experimental status column is context, not an input.

### Provenance

- Contract v2.1 Phase 1 (tag contract-v2.1-phase1, commit 4c7ef77); Phase 1b addendum (tag contract-v2.1-phase1b, commit e0b5428)
- Phase 2 candidates freeze (tag contract-v2.1-phase2-candidates, commit ecf4269); manifest amendment (desktop manifest primary, commit 95d4914)
- Run commit as stored: not in the stored results
- Card generator `funnel_card.py` sha256 `16af579167f1a41f322a5d05d5efa97bb5fe1f1c80d2c2bff8749064da309330`
