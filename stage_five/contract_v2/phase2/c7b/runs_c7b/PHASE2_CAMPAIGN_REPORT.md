# Phase 2 campaign report (step C7b)

Contract v2.1 (Phase 1 frozen, `stage5_contract_v2_1_ref.py` sha256 `8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae`) + Phase 1b addendum + Phase 2 candidates freeze (tag `contract-v2.1-phase2-candidates`, commit ecf4269; candidate file sha256 `a37cf448ee39b872...`) + manifest amendment (desktop manifest primary, commit 95d4914). Contract version string of the module: `2.1-draft`, parameter-table hash `30b590ba10010967...`.

**Environment of record: the desktop. This run: desktop (primary, environment of record).** Inputs: `runs/`; manifest `BINARY_MANIFEST_DESKTOP_20261202.json` (sha256 `2cf07a9dc6697893...`), alternative `BINARY_MANIFEST_20261202.json`; Materials Project release 2026.09.28; Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp-api 0.46.5, Linux-7.0.0-44-generic-x86_64-with-glibc2.43.

**Contract v2.1 is a screening design, not a validated predictor.** Route `equilibrium_anneal` only. `g_comp` is not built: the offset gate returns `offset_unchecked` and every confidence is capped at `low_indicative`; every block rate below is a LOWER BOUND (the unrun offset gate could only add blocks). The g axis is the RAW `dGf_sisso_kJ`; the SER-corrected value is a labelled sensitivity. Polymorph spread is not computed (as in Phase 1b: `None`). The verdicts, confidences and flags below are what the frozen module returned; this code supplied the inputs.

## 1. Funnel over the 8 candidates (desktop (primary, environment of record))

- stopped at G_CAL (`ensemble_unreliable`): 3 of 8 (C3, C6, C8)
- passed G_CAL: 5 of 8 (C1, C2, C4, C5, C7)
- G_STRUCT scope of those that passed G_CAL: `target`: 5 of 5 (C1, C2, C4, C5, C7)
- G_DFT hull flag `dft_hull_fidelity_fail` (blocking): 4 of 5 that passed G_CAL (C2, C4, C5, C7)
- G_DFT `hull_fidelity_missing_phase` (non-blocking): 4 of 5 that passed G_CAL (C1, C2, C4, C5)
- G_DFT `hull_fidelity_unchecked` (no compound present): 0 of 5 that passed G_CAL (none)
- slope flag `slope_drift_anomaly` (blocking): 2 of 5 that passed G_CAL (C2, C4)
- `slope_unchecked`: 1 of 5 that passed G_CAL (C7)
- offset gate `offset_unchecked`: 5 of 5 that passed G_CAL (C1, C2, C4, C5, C7)
- final verdict (target): `dft_unreliable`: 4 of 8 (C2, C4, C5, C7); `ensemble_unreliable`: 3 of 8 (C3, C6, C8); `stable_outside_band`: 1 of 8 (C1)
- final confidence: `blocked`: 7 of 8; `low_indicative`: 1 of 8
- block rate: `dft_unreliable` 4 of 8 (C2, C4, C5, C7) is a LOWER BOUND (the offset gate is not run); candidates carrying an `*_unchecked` flag: 5 of 8 (C1, C2, C4, C5, C7); `ensemble_unreliable` is counted separately above.

| candidate | system | experimental status (context only, never an input) | G_CAL | scope | target verdict | confidence | flags |
|---|---|---|---|---|---|---|---|
| C1 | Fe-La-Si | `not_assigned_here` | pass | target | `stable_outside_band` | low_indicative | hull_fidelity_missing_phase, offset_unchecked |
| C2 | B-Fe-Nd | `established_equilibrium` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked, slope_drift_anomaly |
| C3 | Mn-Ni-Sn | `established_equilibrium` | stop | target | `ensemble_unreliable` | blocked | - |
| C4 | Al-Fe-Mn | `reported_not_in_diagrams` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked, slope_drift_anomaly |
| C5 | Mn-Ni-Si | `established_equilibrium` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked |
| C6 | Fe-P-Si | `established_equilibrium` | stop | None | `ensemble_unreliable` | blocked | - |
| C7 | Fe-Mn-P | `established_equilibrium` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, offset_unchecked, slope_unchecked |
| C8 | Al-Fe-Si | `established_equilibrium` | stop | target | `ensemble_unreliable` | blocked | - |

## 2.1 C1: Fe-La-Si, LaFe9Si4 (MP entry mp-662529; role phase1b_anchor; experimental status `not_assigned_here`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 16 of 20 survived, minimum 5 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"FE-LA": ["Pov09", "Su23"], "FE-SI": ["Cui17", "Ohn12", "Wit23", "Yua14"], "LA-SI": ["Xu20", "Zho10"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 0.4950 kJ/mol-atom | missing binaries: ['LA-SI@x=0.633'] |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `stable_outside_band` | confidence low_indicative; flags ['hull_fidelity_missing_phase', 'offset_unchecked']; blocking - |

Hull audit, primary manifest (desktop (primary, environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

| pair | manifest cluster x range | k/n | entry id | formula | entry x | E_hull (eV/atom) | E_hull (kJ/mol-atom) | candidates in window |
|---|---|---|---|---|---|---|---|---|
| FE-SI | 0.4999-0.5000 (centre 0.5000) | 3/5 | mp-871-GGA | FeSi | 0.5000 | 0.00000 | 0.000 | 1 |
| FE-SI | 0.6667-0.6667 (centre 0.6667) | 3/5 | mp-1714-GGA | FeSi2 | 0.6667 | 0.00000 | 0.000 | 2 |
| LA-SI | 0.3750-0.3750 (centre 0.3750) | 2/2 | mp-10961-GGA | La5Si3 | 0.3750 | 0.00000 | 0.000 | 2 |
| LA-SI | 0.4000-0.4000 (centre 0.4000) | 2/2 | mp-10162-GGA | La3Si2 | 0.4000 | 0.00513 | 0.495 | 1 |
| LA-SI | 0.4444-0.4444 (centre 0.4444) | 2/2 | mp-18345-GGA | La5Si4 | 0.4444 | 0.00124 | 0.120 | 1 |
| LA-SI | 0.5000-0.5000 (centre 0.5000) | 2/2 | mp-7083-GGA | LaSi | 0.5000 | 0.00000 | 0.000 | 2 |
| LA-SI | 0.6667-0.6667 (centre 0.6667) | 2/2 | mp-2062-GGA | LaSi2 | 0.6667 | 0.00000 | 0.000 | 1 |
| LA-SI | 0.6250-0.6400 (centre 0.6325) | 2/2 | ABSENT |  |  |  |  | 0 |

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -37.6817 | -35.0577 | -33.1337 | -31.2098 | -2.6240 | stable_outside_band | low_indicative |
| 1000 | 0.0000 | -37.8846 | -35.1361 | -33.1463 | -31.1566 | -2.7485 | stable_outside_band | low_indicative |
| 1100 | 0.0000 | -37.6824 | -35.2738 | -33.2158 | -31.1579 | -2.4086 | stable_outside_band | low_indicative |
| 1200 | 0.0000 | -37.1054 | -35.4423 | -33.2643 | -31.0863 | -1.6631 | stable_outside_band | low_indicative |
| 1300 | 0.0000 | -36.3397 | -35.6340 | -33.3352 | -31.0364 | -0.7057 | stable_outside_band | low_indicative |
| 1375 | 0.0000 | -35.6448 | -35.7910 | -33.4013 | -31.0116 | +0.0000 | borderline_within_band | low_indicative |
| 1450 | 0.0000 | -34.8824 | -35.9588 | -33.4779 | -30.9971 | +0.0000 | borderline_within_band | low_indicative |
| 1600 | 0.9084 | -33.1459 | -37.2411 | -34.9793 | -32.3663 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200, 1300, 1375, 1450 K. OLS slope of (g - p50) over the mask: +5.063 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 1000.0, "best_d_band_kj": -2.748, "blocking_flags": [], "confidence": "low_indicative", "contract_version": "2.1-draft", "flags": ["hull_fidelity_missing_phase", "offset_unchecked"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": null, "target_verdict": "stable_outside_band", "verdict_at_eval_comp": "stable_outside_band"}`

## 2.2 C2: B-Fe-Nd, Nd2Fe14B (MP entry mp-5182; role phase1b_anchor; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 78 of 84 survived, minimum 21 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"B-FE": ["Hal94", "Pal01", "Pan91", "Rom02", "Tak20", "Wit19", "Yos08"], "B-ND": ["Che19", "Che98", "Hal95", "Zho16"], "FE-ND": ["Che16", "Hal95", "Wan16"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 4.1556 kJ/mol-atom | missing binaries: ['FE-ND@x=0.227'] |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly']; blocking ['dft_hull_fidelity_fail', 'slope_drift_anomaly'] |

Hull audit, primary manifest (desktop (primary, environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

| pair | manifest cluster x range | k/n | entry id | formula | entry x | E_hull (eV/atom) | E_hull (kJ/mol-atom) | candidates in window |
|---|---|---|---|---|---|---|---|---|
| B-FE | 0.5000-0.5000 (centre 0.5000) | 7/7 | mp-1080525-GGA | FeB | 0.5000 | 0.00000 | 0.000 | 4 |
| B-FE | 0.6667-0.6667 (centre 0.6667) | 7/7 | mp-1915-GGA | Fe2B | 0.6667 | 0.00000 | 0.000 | 2 |
| B-ND | 0.1429-0.1429 (centre 0.1429) | 4/4 | mp-1929-GGA | NdB6 | 0.1429 | 0.00000 | 0.000 | 1 |
| B-ND | 0.2000-0.2000 (centre 0.2000) | 4/4 | mp-1632-GGA | NdB4 | 0.2000 | 0.00000 | 0.000 | 3 |
| B-ND | 0.2857-0.2857 (centre 0.2857) | 4/4 | mp-567415-GGA | Nd2B5 | 0.2857 | 0.00000 | 0.000 | 1 |
| FE-ND | 0.1053-0.1053 (centre 0.1053) | 3/3 | mp-13494-GGA | Nd3Fe29 | 0.0938 | 0.04307 | 4.156 | 2 |
| FE-ND | 0.2273-0.2273 (centre 0.2273) | 3/3 | ABSENT |  |  |  |  | 0 |

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -3.0052 | -9.2043 | -8.7896 | -8.4014 | +5.3962 | unstable_outside_window | low_indicative |
| 1000 | 0.0000 | -1.6549 | -8.1815 | -7.8792 | -7.5133 | +5.8584 | unstable_outside_window | low_indicative |
| 1100 | 0.0000 | -0.6089 | -7.8575 | -7.4862 | -7.0629 | +6.4540 | unstable_outside_window | low_indicative |
| 1200 | 0.0223 | 0.9034 | -7.6059 | -7.1721 | -6.5849 | +7.4883 | unstable_outside_window | low_indicative |
| 1300 | 0.1827 | 2.6008 | -7.5884 | -6.9397 | -6.2268 | +8.8276 | unstable_outside_window | low_indicative |
| 1375 | 0.4540 | 4.0556 | -7.8853 | -7.0630 | -6.2302 | +10.2858 | unstable_outside_window | low_indicative |
| 1450 | 0.6721 | 5.5900 | -8.4559 | -7.4500 | -6.5923 | masked (liquid) | - | - |
| 1600 | 1.0000 | 8.9050 | -9.8532 | -8.7615 | -7.8526 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200, 1300, 1375 K. OLS slope of (g - p50) over the mask: +9.190 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 800.0, "best_d_band_kj": 5.396, "blocking_flags": ["dft_hull_fidelity_fail", "slope_drift_anomaly"], "confidence": "blocked", "contract_version": "2.1-draft", "flags": ["dft_hull_fidelity_fail", "hull_fidelity_missing_phase", "offset_unchecked", "slope_drift_anomaly"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": {"confidence": "low_indicative", "note": "diagnostic only; not a result", "verdict": "unstable_outside_window", "verdict_at_eval_comp": "unstable_outside_window"}, "target_verdict": "dft_unreliable", "verdict_at_eval_comp": "dft_unreliable"}`

## 2.3 C3: Mn-Ni-Sn, MnNi2Sn (MP entry mp-20440; role g_cal_anchor; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | FAIL | 24 of 154 survived, minimum 39 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"MN-NI": ["Liu08", "Mie01", "Wal19"], "MN-SN": ["Liu04", "Mie01"], "NI-SN": ["Gho99", "Liu05", "Mie03"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -14.5810 | -23.9320 | -21.8175 | -21.5841 | - | - | - |
| 1000 | 0.0000 | -13.1290 | -24.4081 | -22.7056 | -22.5431 | - | - | - |
| 1100 | 0.7242 | -12.1326 | -24.9424 | -23.3338 | -23.2048 | masked (liquid) | - | - |
| 1200 | 0.8868 | -10.9797 | -26.0595 | -24.6472 | -24.5302 | masked (liquid) | - | - |
| 1300 | 1.0000 | -9.6677 | -27.4874 | -26.3285 | -26.1876 | masked (liquid) | - | - |
| 1375 | 1.0000 | -8.5431 | -28.6003 | -27.6489 | -27.4981 | masked (liquid) | - | - |
| 1450 | 1.0000 | -7.3161 | -29.7421 | -28.9982 | -28.8374 | masked (liquid) | - | - |
| 1600 | 1.0000 | -4.4326 | -32.1111 | -31.7821 | -31.6014 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000 K. OLS slope of (g - p50) over the mask: +11.701 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

## 2.4 C4: Al-Fe-Mn, Fe2MnAl (MP entry mp-31185; role new; experimental status `reported_not_in_diagrams`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 252 of 594 survived, minimum 149 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"AL-FE": ["Ila23", "Jac09", "Mie15", "Mur21", "Ran19", "Sei93", "Sun09", "Zha07", "Zhe17", "Zie18"], "AL-MN": ["Cui17", "Dju12", "Du07", "Jan92", "Jan98", "Liu99", "Mie19", "Zhe18"], "FE-MN": ["Hua87", "Hua89", "Jac23", "Wit04"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 1.3373 kJ/mol-atom | missing binaries: ['AL-FE@x=0.286', 'AL-FE@x=0.333'] |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly']; blocking ['dft_hull_fidelity_fail', 'slope_drift_anomaly'] |

Hull audit, primary manifest (desktop (primary, environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

| pair | manifest cluster x range | k/n | entry id | formula | entry x | E_hull (eV/atom) | E_hull (kJ/mol-atom) | candidates in window |
|---|---|---|---|---|---|---|---|---|
| AL-FE | 0.2350-0.2487 (centre 0.2350) | 10/10 | mp-1202900-GGA | Al13Fe4 | 0.2353 | 0.00000 | 0.000 | 2 |
| AL-MN | 0.0769-0.0769 (centre 0.0769) | 6/8 | mp-1104165-GGA | MnAl12 | 0.0769 | 0.00000 | 0.000 | 1 |
| AL-MN | 0.1884-0.2000 (centre 0.2000) | 5/8 | mp-30526-GGA | Mn4Al19 | 0.1739 | 0.01386 | 1.337 | 1 |
| AL-MN | 0.2667-0.2667 (centre 0.2667) | 5/8 | mp-2856-GGA | Mn4Al11 | 0.2667 | 0.00000 | 0.000 | 1 |
| AL-FE | 0.2724-0.2955 (centre 0.2857) | 9/10 | ABSENT |  |  |  |  | 0 |
| AL-FE | 0.3333-0.3333 (centre 0.3333) | 6/10 | ABSENT |  |  |  |  | 0 |

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -15.5447 | -22.3730 | -22.1095 | -21.8306 | +6.2859 | unstable_outside_window | low_indicative |
| 1000 | 0.0000 | -13.9774 | -23.0363 | -22.8407 | -22.7427 | +8.7653 | unstable_outside_window | low_indicative |
| 1100 | 0.0000 | -12.6281 | -23.3727 | -23.2325 | -23.1270 | +10.4989 | unstable_outside_window | low_indicative |
| 1200 | 0.0000 | -10.9447 | -23.7559 | -23.6364 | -23.4624 | +12.5177 | unstable_outside_window | low_indicative |
| 1300 | 0.0000 | -9.0942 | -24.1805 | -24.0404 | -23.7993 | +14.7051 | unstable_outside_window | low_indicative |
| 1375 | 0.0000 | -7.5604 | -24.5353 | -24.3042 | -24.0527 | +16.4923 | unstable_outside_window | low_indicative |
| 1450 | 0.0000 | -5.9212 | -24.8923 | -24.5794 | -24.3067 | +18.3855 | unstable_outside_window | low_indicative |
| 1600 | 0.0000 | -2.2044 | -25.6097 | -25.1189 | -24.8185 | +22.6141 | unstable_outside_window | low_indicative |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K. OLS slope of (g - p50) over the mask: +20.665 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 800.0, "best_d_band_kj": 6.286, "blocking_flags": ["dft_hull_fidelity_fail", "slope_drift_anomaly"], "confidence": "blocked", "contract_version": "2.1-draft", "flags": ["dft_hull_fidelity_fail", "hull_fidelity_missing_phase", "offset_unchecked", "slope_drift_anomaly"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": {"confidence": "low_indicative", "note": "diagnostic only; not a result", "verdict": "unstable_outside_window", "verdict_at_eval_comp": "unstable_outside_window"}, "target_verdict": "dft_unreliable", "verdict_at_eval_comp": "dft_unreliable"}`

## 2.5 C5: Mn-Ni-Si, MnNiSi (MP entry mp-20949; role new; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 145 of 350 survived, minimum 88 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"MN-NI": ["Liu08", "Mie01", "Wal19"], "MN-SI": ["Ber14", "Che95", "Lon18", "Tib91", "Zhe15"], "NI-SI": ["Du99", "Lin96", "Mie05", "Tan19", "Tok01", "Tok04", "Wit23", "Yua12"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 5.0558 kJ/mol-atom | missing binaries: ['MN-NI@x=0.667', 'MN-SI@x=0.149'] |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked']; blocking ['dft_hull_fidelity_fail'] |

Hull audit, primary manifest (desktop (primary, environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

| pair | manifest cluster x range | k/n | entry id | formula | entry x | E_hull (eV/atom) | E_hull (kJ/mol-atom) | candidates in window |
|---|---|---|---|---|---|---|---|---|
| MN-NI | 0.5000-0.5010 (centre 0.5000) | 4/4 | mp-11500-GGA | MnNi | 0.5000 | 0.03534 | 3.410 | 4 |
| MN-NI | 0.7500-0.7559 (centre 0.7559) | 2/4 | mp-11501-GGA | MnNi3 | 0.7500 | 0.00000 | 0.000 | 1 |
| MN-SI | 0.2500-0.2500 (centre 0.2500) | 5/5 | mp-20211-GGA | Mn3Si | 0.2500 | 0.00000 | 0.000 | 2 |
| MN-SI | 0.3750-0.3750 (centre 0.3750) | 5/5 | mp-1111-GGA | Mn5Si3 | 0.3750 | 0.05240 | 5.056 | 2 |
| MN-SI | 0.5000-0.5000 (centre 0.5000) | 5/5 | mp-1431-GGA | MnSi | 0.5000 | 0.00000 | 0.000 | 1 |
| MN-SI | 0.6333-0.6340 (centre 0.6333) | 5/5 | mp-680339-GGA | Mn4Si7 | 0.6364 | 0.00000 | 0.000 | 5 |
| NI-SI | 0.0750-0.2527 (centre 0.2450) | 6/9 | mp-828-GGA | SiNi3 | 0.2500 | 0.00000 | 0.000 | 3 |
| NI-SI | 0.2857-0.2857 (centre 0.2857) | 9/9 | mp-27276-GGA | Si12Ni31 | 0.2791 | 0.00000 | 0.000 | 1 |
| NI-SI | 0.3333-0.3333 (centre 0.3333) | 9/9 | mp-1118-GGA | SiNi2 | 0.3333 | 0.00000 | 0.000 | 2 |
| NI-SI | 0.3813-0.4000 (centre 0.4000) | 9/9 | mp-29667-GGA | Si2Ni3 | 0.4000 | 0.00625 | 0.603 | 1 |
| NI-SI | 0.5000-0.5000 (centre 0.5000) | 9/9 | mp-351-GGA | SiNi | 0.5000 | 0.00000 | 0.000 | 3 |
| NI-SI | 0.6667-0.6667 (centre 0.6667) | 9/9 | mp-2291-GGA | Si2Ni | 0.6667 | 0.00000 | 0.000 | 1 |
| MN-NI | 0.6667-0.6780 (centre 0.6668) | 3/4 | ABSENT |  |  |  |  | 0 |
| MN-SI | 0.1429-0.1508 (centre 0.1489) | 5/5 | ABSENT |  |  |  |  | 0 |

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -46.7814 | -42.5117 | -38.5166 | -35.3452 | -4.2697 | stable_outside_band | low_indicative |
| 1000 | 0.1559 | -46.3374 | -42.7839 | -38.5945 | -36.2216 | -3.5535 | stable_outside_band | low_indicative |
| 1100 | 0.2523 | -45.8374 | -43.2196 | -39.2671 | -36.9444 | -2.6178 | stable_outside_band | low_indicative |
| 1200 | 0.9440 | -45.1854 | -43.8735 | -40.8733 | -38.5283 | masked (liquid) | - | - |
| 1300 | 1.0000 | -44.3783 | -45.5044 | -42.5966 | -40.4526 | masked (liquid) | - | - |
| 1375 | 1.0000 | -43.6310 | -47.1770 | -43.9460 | -41.8980 | masked (liquid) | - | - |
| 1450 | 1.0000 | -42.7728 | -48.8520 | -45.2601 | -43.3457 | masked (liquid) | - | - |
| 1600 | 1.0000 | -40.5630 | -52.2119 | -47.9822 | -46.2510 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100 K. OLS slope of (g - p50) over the mask: +5.214 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 800.0, "best_d_band_kj": -4.27, "blocking_flags": ["dft_hull_fidelity_fail"], "confidence": "blocked", "contract_version": "2.1-draft", "flags": ["dft_hull_fidelity_fail", "hull_fidelity_missing_phase", "offset_unchecked"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": {"confidence": "low_indicative", "note": "diagnostic only; not a result", "verdict": "stable_outside_band", "verdict_at_eval_comp": "stable_outside_band"}, "target_verdict": "dft_unreliable", "verdict_at_eval_comp": "dft_unreliable"}`

## 2.6 C6: Fe-P-Si, FeSi4P4 (MP entry mp-9198; role new; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | FAIL | 0 of 80 survived, minimum 20 (as the engine states) |
| G_CAL G2 (lineages) | FAIL | surviving lineages per edge {"FE-P": [], "FE-SI": [], "P-SI": []}, minimum 2 |
| G_STRUCT scope |  | delta_x None |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Note: no survivors: no liquid-fraction record and no screen exist; the frozen module stops at G_CAL.

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

## 2.7 C7: Fe-Mn-P, MnFeP (MP entry mp-1101988; role new; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 60 of 72 survived, minimum 18 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"FE-MN": ["Hua87", "Hua89", "Jac23", "Lee89", "Wit04"], "FE-P": ["Gus90", "Mie14", "Oht06", "Shi96"], "MN-P": ["Mie01", "Mie14", "Tok07"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 2.5569 kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'offset_unchecked', 'slope_unchecked']; blocking ['dft_hull_fidelity_fail'] |

Hull audit, primary manifest (desktop (primary, environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

| pair | manifest cluster x range | k/n | entry id | formula | entry x | E_hull (eV/atom) | E_hull (kJ/mol-atom) | candidates in window |
|---|---|---|---|---|---|---|---|---|
| FE-P | 0.2500-0.2500 (centre 0.2500) | 4/4 | mp-18708-GGA | Fe3P | 0.2500 | 0.00000 | 0.000 | 1 |
| FE-P | 0.3333-0.3333 (centre 0.3333) | 4/4 | mp-1189340-GGA | Fe2P | 0.3333 | 0.00000 | 0.000 | 2 |
| FE-P | 0.5000-0.5000 (centre 0.5000) | 4/4 | mp-1005-GGA | FeP | 0.5000 | 0.00000 | 0.000 | 1 |
| MN-P | 0.2500-0.2500 (centre 0.2500) | 3/3 | mp-19884-GGA | Mn3P | 0.2500 | 0.02650 | 2.557 | 1 |
| MN-P | 0.3333-0.3333 (centre 0.3333) | 3/3 | mp-1849-GGA | Mn2P | 0.3333 | 0.00000 | 0.000 | 1 |
| MN-P | 0.5000-0.5000 (centre 0.5000) | 2/3 | mp-2662-GGA | MnP | 0.5000 | 0.00000 | 0.000 | 3 |

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -47.1108 | -56.7815 | -50.8855 | -49.2210 | +2.1102 | unstable_outside_window | low_indicative |
| 1000 | 0.0000 | -44.8985 | -55.7687 | -49.4353 | -47.3854 | +2.4869 | unstable_outside_window | low_indicative |
| 1100 | 1.0000 | -43.4529 | -56.2399 | -49.5012 | -46.8037 | masked (liquid) | - | - |
| 1200 | 1.0000 | -41.4073 | -56.7129 | -49.9453 | -47.0185 | masked (liquid) | - | - |
| 1300 | 1.0000 | -37.7611 | -57.1888 | -50.3923 | -47.2491 | masked (liquid) | - | - |
| 1375 | 1.0000 | -34.9014 | -57.5484 | -50.7302 | -47.4246 | masked (liquid) | - | - |
| 1450 | 1.0000 | -31.9419 | -57.9112 | -51.0713 | -47.6034 | masked (liquid) | - | - |
| 1600 | 1.0000 | -25.5624 | -58.6498 | -51.7665 | -47.9739 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000 K. OLS slope of (g - p50) over the mask: +3.810 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 800.0, "best_d_band_kj": 2.11, "blocking_flags": ["dft_hull_fidelity_fail"], "confidence": "blocked", "contract_version": "2.1-draft", "flags": ["dft_hull_fidelity_fail", "offset_unchecked", "slope_unchecked"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": {"confidence": "low_indicative", "note": "diagnostic only; not a result", "verdict": "unstable_outside_window", "verdict_at_eval_comp": "unstable_outside_window"}, "target_verdict": "dft_unreliable", "verdict_at_eval_comp": "dft_unreliable"}`

## 2.8 C8: Al-Fe-Si, Al2Fe3Si3 (MP entry mp-29110; role new; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | FAIL | 60 of 275 survived, minimum 69 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"AL-FE": ["Ila23", "Mie15", "Ran19", "Zhe17", "Zie18"], "AL-SI": ["Feu97", "Jac96", "Lia14", "Mey86", "Tan12"], "FE-SI": ["Cui17", "Ohn12", "Wit23", "Yua14"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -42.9234 | -33.0130 | -30.2827 | -28.0125 | - | - | - |
| 1000 | 0.0000 | -42.3247 | -31.7849 | -29.5494 | -27.6092 | - | - | - |
| 1100 | 0.2894 | -41.5872 | -31.1691 | -29.6133 | -27.9098 | - | - | - |
| 1200 | 0.4994 | -40.5910 | -31.5061 | -30.2520 | -28.7031 | - | - | - |
| 1300 | 0.6010 | -39.4586 | -32.3174 | -31.1869 | -29.8162 | masked (liquid) | - | - |
| 1375 | 0.7186 | -38.4968 | -33.1303 | -32.0852 | -30.8365 | masked (liquid) | - | - |
| 1450 | 0.9094 | -37.4731 | -34.1980 | -33.2471 | -32.1258 | masked (liquid) | - | - |
| 1600 | 1.0000 | -35.2317 | -37.2212 | -36.2325 | -35.1720 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200 K. OLS slope of (g - p50) over the mask: +5.213 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

## 3. Sensitivity (labelled; not results)

**3a. Raw g against SER-corrected g.**

| candidate | raw g (primary) | SER-corrected g | result |
|---|---|---|---|
| C1 | `stable_outside_band` / low_indicative / ['hull_fidelity_missing_phase', 'offset_unchecked'] | `stable_outside_band` / low_indicative / ['hull_fidelity_missing_phase', 'offset_unchecked'] | same |
| C2 | `dft_unreliable` / blocked | not available | - |
| C3 | `ensemble_unreliable` / blocked / - | `ensemble_unreliable` / blocked / - | same |
| C4 | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly'] | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly'] | same |
| C5 | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked'] | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked'] | same |
| C6 | `ensemble_unreliable` / blocked | not available | - |
| C7 | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'offset_unchecked', 'slope_unchecked'] | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'offset_unchecked', 'slope_unchecked'] | same |
| C8 | `ensemble_unreliable` / blocked / - | `ensemble_unreliable` / blocked / - | same |

**3b. Desktop manifest against the other manifest (the hull audit run with each).**

| candidate | audit value, primary manifest (kJ/mol-atom) | audit value, alternative manifest | alternative result | result |
|---|---|---|---|---|
| C1 | 0.4950 | 0.4950 | `stable_outside_band` / low_indicative | same |
| C2 | 4.1556 | 4.1556 | `dft_unreliable` / blocked | same |
| C3 | audit not run |  |  |  |
| C4 | 1.3373 | 1.3373 | `dft_unreliable` / blocked | same |
| C5 | 5.0558 | 5.0558 | `dft_unreliable` / blocked | same |
| C6 | audit not run |  |  |  |
| C7 | 2.5569 | 2.5569 | `dft_unreliable` / blocked | same |
| C8 | audit not run |  |  |  |

**3c. Delta G_kin x {0.5, 1, 1.5} (contract section 8).** For `equilibrium_anneal` the frozen module defines delta G_kin = 0.0 (contract section 2): the factors 0.5, 1 and 1.5 all give 0.0, the table is DEGENERATE at delta G_kin = 0 and shows nothing else; nothing is invented to fill it.

## 4. Environment finding

The Gate 3 (G_CAL) results depend on the environment. This run (desktop (primary, environment of record)): passed G_CAL 5 of 8. The other environment's provenance files (`replicate_mac_20261202/`, read only for this statement) give a different G_CAL result for 2 of 8 candidates (C1, C5); no comparison for C2 (stored C2 report or no gate in the provenance). No Gate 3 count is meaningful without its environment.

## 5. Not claimed

No experimental validation, no synthesis claim, no ranking of candidates, no claim about prediction quality. The experimental status column is context only. A failing gate or an empty ensemble is a result and was not rerun with other settings. Nothing was written to a database or a ledger.

