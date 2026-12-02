# Phase 2 campaign report (step C7b)

Contract v2.1 (Phase 1 frozen, `stage5_contract_v2_1_ref.py` sha256 `8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae`) + Phase 1b addendum + Phase 2 candidates freeze (tag `contract-v2.1-phase2-candidates`, commit ecf4269; candidate file sha256 `a37cf448ee39b872...`) + manifest amendment (desktop manifest primary, commit 95d4914). Contract version string of the module: `2.1-draft`, parameter-table hash `30b590ba10010967...`.

**Environment of record: the desktop. This run: REPLICATE (not the environment of record).** Inputs: `replicate_mac_20261202/`; manifest `BINARY_MANIFEST_DESKTOP_20261202.json` (sha256 `2cf07a9dc6697893...`), alternative `BINARY_MANIFEST_20261202.json`; Materials Project release 2026.09.28; Python 3.13.9, numpy 2.5.1, scipy 1.18.0, pycalphad 0.11.2, mp-api 0.46.4, macOS-27.2-arm64-arm-64bit-Mach-O.

**Contract v2.1 is a screening design, not a validated predictor.** Route `equilibrium_anneal` only. `g_comp` is not built: the offset gate returns `offset_unchecked` and every confidence is capped at `low_indicative`; every block rate below is a LOWER BOUND (the unrun offset gate could only add blocks). The g axis is the RAW `dGf_sisso_kJ`; the SER-corrected value is a labelled sensitivity. Polymorph spread is not computed (as in Phase 1b: `None`). The verdicts, confidences and flags below are what the frozen module returned; this code supplied the inputs.

## 1. Funnel over the 8 candidates (REPLICATE (not the environment of record))

- stopped at G_CAL (`ensemble_unreliable`): 5 of 8 (C1, C3, C5, C6, C8)
- passed G_CAL: 3 of 8 (C2, C4, C7)
- G_STRUCT scope of those that passed G_CAL: `target`: 3 of 3 (C2, C4, C7)
- G_DFT hull flag `dft_hull_fidelity_fail` (blocking): 3 of 3 that passed G_CAL (C2, C4, C7)
- G_DFT `hull_fidelity_missing_phase` (non-blocking): 2 of 3 that passed G_CAL (C2, C4)
- G_DFT `hull_fidelity_unchecked` (no compound present): 0 of 3 that passed G_CAL (none)
- slope flag `slope_drift_anomaly` (blocking): 2 of 3 that passed G_CAL (C2, C4)
- `slope_unchecked`: 1 of 3 that passed G_CAL (C7)
- offset gate `offset_unchecked`: 3 of 3 that passed G_CAL (C2, C4, C7)
- final verdict (target): `dft_unreliable`: 3 of 8 (C2, C4, C7); `ensemble_unreliable`: 5 of 8 (C1, C3, C5, C6, C8)
- final confidence: `blocked`: 8 of 8
- block rate: `dft_unreliable` 3 of 8 (C2, C4, C7) is a LOWER BOUND (the offset gate is not run); candidates carrying an `*_unchecked` flag: 3 of 8 (C2, C4, C7); `ensemble_unreliable` is counted separately above.

| candidate | system | experimental status (context only, never an input) | G_CAL | scope | target verdict | confidence | flags |
|---|---|---|---|---|---|---|---|
| C1 | Fe-La-Si | `not_assigned_here` | stop | target | `ensemble_unreliable` | blocked | - |
| C2 | B-Fe-Nd | `established_equilibrium` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked, slope_drift_anomaly |
| C3 | Mn-Ni-Sn | `established_equilibrium` | stop | target | `ensemble_unreliable` | blocked | - |
| C4 | Al-Fe-Mn | `reported_not_in_diagrams` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, hull_fidelity_missing_phase, offset_unchecked, slope_drift_anomaly |
| C5 | Mn-Ni-Si | `established_equilibrium` | stop | target | `ensemble_unreliable` | blocked | - |
| C6 | Fe-P-Si | `established_equilibrium` | stop | None | `ensemble_unreliable` | blocked | - |
| C7 | Fe-Mn-P | `established_equilibrium` | pass | target | `dft_unreliable` | blocked | dft_hull_fidelity_fail, offset_unchecked, slope_unchecked |
| C8 | Al-Fe-Si | `established_equilibrium` | stop | target | `ensemble_unreliable` | blocked | - |

## 2.1 C1: Fe-La-Si, LaFe9Si4 (MP entry mp-662529; role phase1b_anchor; experimental status `not_assigned_here`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | FAIL | 4 of 20 survived, minimum 5 (as the engine states) |
| G_CAL G2 (lineages) | FAIL | surviving lineages per edge {"FE-LA": ["Pov09", "Su23"], "FE-SI": ["Ohn12"], "LA-SI": ["Xu20", "Zho10"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -37.6817 | -35.0577 | -33.9719 | -32.8861 | - | - | - |
| 1000 | 0.0000 | -37.8846 | -35.1361 | -33.7862 | -32.4363 | - | - | - |
| 1100 | 0.0000 | -37.6824 | -35.2738 | -33.7910 | -32.3083 | - | - | - |
| 1200 | 0.0000 | -37.1054 | -35.4423 | -33.8261 | -32.2100 | - | - | - |
| 1300 | 0.0000 | -36.3397 | -35.6340 | -33.8839 | -32.1338 | - | - | - |
| 1375 | 0.0000 | -35.6448 | -35.7910 | -33.9400 | -32.0891 | - | - | - |
| 1450 | 0.0000 | -34.8824 | -35.9588 | -34.0067 | -32.0546 | - | - | - |
| 1600 | 0.9361 | -33.1459 | -37.2625 | -35.5345 | -33.6360 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200, 1300, 1375, 1450 K. OLS slope of (g - p50) over the mask: +4.630 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

## 2.2 C2: B-Fe-Nd, Nd2Fe14B (MP entry mp-5182; role phase1b_anchor; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 78 of 84 survived, minimum 21 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"B-FE": ["Hal94", "Pal01", "Pan91", "Rom02", "Tak20", "Wit19", "Yos08"], "B-ND": ["Che19", "Che98", "Hal95", "Zho16"], "FE-ND": ["Che16", "Hal95", "Wan16"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 4.1556 kJ/mol-atom | missing binaries: ['FE-ND@x=0.227'] |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly']; blocking ['dft_hull_fidelity_fail', 'slope_drift_anomaly'] |

Hull audit, primary manifest (REPLICATE (not the environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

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
| G_CAL G1 (survival) | FAIL | 9 of 154 survived, minimum 39 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"MN-NI": ["Liu08", "Mie01", "Wal19"], "MN-SN": ["Liu04", "Mie01"], "NI-SN": ["Gho99", "Liu05", "Mie03"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -14.5810 | -23.9991 | -23.6211 | -21.5841 | - | - | - |
| 1000 | 0.0000 | -13.1290 | -24.4627 | -24.2145 | -22.5522 | - | - | - |
| 1100 | 0.7366 | -12.1326 | -24.9983 | -24.8193 | -23.2166 | masked (liquid) | - | - |
| 1200 | 0.8944 | -10.9797 | -26.0796 | -25.9414 | -24.5391 | masked (liquid) | - | - |
| 1300 | 1.0000 | -9.6677 | -27.4874 | -27.3465 | -26.1876 | masked (liquid) | - | - |
| 1375 | 1.0000 | -8.5431 | -28.6003 | -28.4495 | -27.4981 | masked (liquid) | - | - |
| 1450 | 1.0000 | -7.3161 | -29.7421 | -29.5813 | -28.8374 | masked (liquid) | - | - |
| 1600 | 1.0000 | -4.4326 | -32.1111 | -31.9304 | -31.6014 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000 K. OLS slope of (g - p50) over the mask: +10.227 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

## 2.4 C4: Al-Fe-Mn, Fe2MnAl (MP entry mp-31185; role new; experimental status `reported_not_in_diagrams`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | pass | 192 of 594 survived, minimum 149 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"AL-FE": ["Jac09", "Mie15", "Mur21", "Sei93", "Sun09", "Zha07"], "AL-MN": ["Cui17", "Du07", "Jan92", "Jan98", "Liu99", "Mie19"], "FE-MN": ["Hua87", "Hua89", "Jac23", "Wit04"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 1.3373 kJ/mol-atom | missing binaries: ['AL-FE@x=0.286', 'AL-FE@x=0.333'] |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly']; blocking ['dft_hull_fidelity_fail', 'slope_drift_anomaly'] |

Hull audit, primary manifest (REPLICATE (not the environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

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
| 800 | 0.0000 | -15.5447 | -22.5347 | -22.1468 | -21.8321 | +6.2874 | unstable_outside_window | low_indicative |
| 1000 | 0.0000 | -13.9774 | -23.0417 | -22.8802 | -22.7623 | +8.7849 | unstable_outside_window | low_indicative |
| 1100 | 0.0000 | -12.6281 | -23.3897 | -23.2693 | -23.1304 | +10.5023 | unstable_outside_window | low_indicative |
| 1200 | 0.0000 | -10.9447 | -23.7677 | -23.6556 | -23.4662 | +12.5215 | unstable_outside_window | low_indicative |
| 1300 | 0.0000 | -9.0942 | -24.1797 | -24.0472 | -23.8033 | +14.7091 | unstable_outside_window | low_indicative |
| 1375 | 0.0000 | -7.5604 | -24.5352 | -24.3042 | -24.0569 | +16.4965 | unstable_outside_window | low_indicative |
| 1450 | 0.0000 | -5.9212 | -24.8922 | -24.5618 | -24.3111 | +18.3899 | unstable_outside_window | low_indicative |
| 1600 | 0.0000 | -2.2044 | -25.6079 | -25.1071 | -24.8225 | +22.6181 | unstable_outside_window | low_indicative |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K. OLS slope of (g - p50) over the mask: +20.584 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 800.0, "best_d_band_kj": 6.287, "blocking_flags": ["dft_hull_fidelity_fail", "slope_drift_anomaly"], "confidence": "blocked", "contract_version": "2.1-draft", "flags": ["dft_hull_fidelity_fail", "hull_fidelity_missing_phase", "offset_unchecked", "slope_drift_anomaly"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": {"confidence": "low_indicative", "note": "diagnostic only; not a result", "verdict": "unstable_outside_window", "verdict_at_eval_comp": "unstable_outside_window"}, "target_verdict": "dft_unreliable", "verdict_at_eval_comp": "dft_unreliable"}`

## 2.5 C5: Mn-Ni-Si, MnNiSi (MP entry mp-20949; role new; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | FAIL | 72 of 350 survived, minimum 88 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"MN-NI": ["Fra07", "Liu08", "Mie01", "Wal19"], "MN-SI": ["Ber14", "Che95", "Lon18", "Tib91", "Zhe15"], "NI-SI": ["Du99", "Lin96", "Mie05", "Tan19", "Tok01", "Tok04", "Wit23", "Yua12"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -46.7814 | -42.5887 | -38.3898 | -35.3315 | - | - | - |
| 1000 | 0.1849 | -46.3374 | -42.7839 | -38.7925 | -36.4004 | - | - | - |
| 1100 | 0.4145 | -45.8374 | -43.2196 | -39.4283 | -37.0247 | - | - | - |
| 1200 | 0.9627 | -45.1854 | -43.8735 | -40.9190 | -38.5896 | masked (liquid) | - | - |
| 1300 | 1.0000 | -44.3783 | -45.5044 | -42.6529 | -40.5442 | masked (liquid) | - | - |
| 1375 | 1.0000 | -43.6310 | -47.1770 | -43.9905 | -42.0123 | masked (liquid) | - | - |
| 1450 | 1.0000 | -42.7728 | -48.8520 | -45.3036 | -43.4827 | masked (liquid) | - | - |
| 1600 | 1.0000 | -40.5630 | -52.2119 | -47.9822 | -46.3030 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100 K. OLS slope of (g - p50) over the mask: +6.269 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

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
| G_CAL G1 (survival) | pass | 63 of 72 survived, minimum 18 (as the engine states) |
| G_CAL G2 (lineages) | pass | surviving lineages per edge {"FE-MN": ["Hua87", "Hua89", "Jac23", "Lee89", "Wit04"], "FE-P": ["Gus90", "Mie14", "Oht06", "Shi96"], "MN-P": ["Mie01", "Mie14", "Tok07"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | 2.5569 kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `dft_unreliable` | confidence blocked; flags ['dft_hull_fidelity_fail', 'offset_unchecked', 'slope_unchecked']; blocking ['dft_hull_fidelity_fail'] |

Hull audit, primary manifest (REPLICATE (not the environment of record)); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with 96.48533212331002 kJ/mol per eV:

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
| 800 | 0.0000 | -47.1108 | -56.7815 | -50.8856 | -49.2210 | +2.1102 | unstable_outside_window | low_indicative |
| 1000 | 0.0000 | -44.8985 | -55.7558 | -49.4347 | -47.3854 | +2.4869 | unstable_outside_window | low_indicative |
| 1100 | 1.0000 | -43.4529 | -56.2263 | -49.5012 | -46.8037 | masked (liquid) | - | - |
| 1200 | 1.0000 | -41.4073 | -56.6987 | -49.9453 | -47.0185 | masked (liquid) | - | - |
| 1300 | 1.0000 | -37.7611 | -57.1739 | -50.3923 | -47.2491 | masked (liquid) | - | - |
| 1375 | 1.0000 | -34.9014 | -57.5330 | -50.7302 | -47.4246 | masked (liquid) | - | - |
| 1450 | 1.0000 | -31.9419 | -57.8952 | -51.0713 | -47.6034 | masked (liquid) | - | - |
| 1600 | 1.0000 | -25.5624 | -58.6328 | -51.7665 | -47.9739 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000 K. OLS slope of (g - p50) over the mask: +3.807 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"best_T_K": 800.0, "best_d_band_kj": 2.11, "blocking_flags": ["dft_hull_fidelity_fail"], "confidence": "blocked", "contract_version": "2.1-draft", "flags": ["dft_hull_fidelity_fail", "offset_unchecked", "slope_unchecked"], "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "shadow": {"confidence": "low_indicative", "note": "diagnostic only; not a result", "verdict": "unstable_outside_window", "verdict_at_eval_comp": "unstable_outside_window"}, "target_verdict": "dft_unreliable", "verdict_at_eval_comp": "dft_unreliable"}`

## 2.8 C8: Al-Fe-Si, Al2Fe3Si3 (MP entry mp-29110; role new; experimental status `established_equilibrium`, context only)

| gate | value | detail |
|---|---|---|
| G_CAL G1 (survival) | FAIL | 5 of 275 survived, minimum 69 (as the engine states) |
| G_CAL G2 (lineages) | FAIL | surviving lineages per edge {"AL-FE": ["Mie15"], "AL-SI": ["Feu97", "Jac96", "Lia14", "Mey86", "Tan12"], "FE-SI": ["Ohn12"]}, minimum 2 |
| G_STRUCT scope | target | delta_x 0.0 |
| G_DFT audit input | - kJ/mol-atom | missing binaries: none |
| offset (g_comp) | not built | `offset_unchecked` expected from the frozen module |
| result | `ensemble_unreliable` | confidence blocked; flags -; blocking - |

Hull audit: no MP audit: stopped at G_CAL or no points; the frozen module decides.

| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence |
|---|---|---|---|---|---|---|---|---|
| 800 | 0.0000 | -42.9234 | -32.3065 | -32.3065 | -32.3065 | - | - | - |
| 1000 | 0.0000 | -42.3247 | -31.1055 | -31.1055 | -31.1055 | - | - | - |
| 1100 | 0.0000 | -41.5872 | -30.5050 | -30.5050 | -30.5050 | - | - | - |
| 1200 | 0.4358 | -40.5910 | -30.7674 | -30.7628 | -30.7561 | - | - | - |
| 1300 | 0.5752 | -39.4586 | -31.7121 | -31.7103 | -31.7022 | masked (liquid) | - | - |
| 1375 | 0.6938 | -38.4968 | -32.6341 | -32.6275 | -32.6198 | masked (liquid) | - | - |
| 1450 | 0.8931 | -37.4731 | -33.8361 | -33.8193 | -33.8039 | masked (liquid) | - | - |
| 1600 | 1.0000 | -35.2317 | -36.9208 | -36.9170 | -36.8927 | masked (liquid) | - | - |

Solid-state mask (f_L <= 0.50): 800, 1000, 1100, 1200 K. OLS slope of (g - p50) over the mask: +1.351 J mol^-1 atom^-1 K^-1 (the frozen module flags it above 8.0 in magnitude).

Frozen module returned: `{"confidence": "blocked", "contract_version": "2.1-draft", "param_table_sha256": "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c", "target_verdict": "ensemble_unreliable"}`

## 3. Sensitivity (labelled; not results)

**3a. Raw g against SER-corrected g.**

| candidate | raw g (primary) | SER-corrected g | result |
|---|---|---|---|
| C1 | `ensemble_unreliable` / blocked / - | `ensemble_unreliable` / blocked / - | same |
| C2 | `dft_unreliable` / blocked | not available | - |
| C3 | `ensemble_unreliable` / blocked / - | `ensemble_unreliable` / blocked / - | same |
| C4 | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly'] | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'hull_fidelity_missing_phase', 'offset_unchecked', 'slope_drift_anomaly'] | same |
| C5 | `ensemble_unreliable` / blocked / - | `ensemble_unreliable` / blocked / - | same |
| C6 | `ensemble_unreliable` / blocked | not available | - |
| C7 | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'offset_unchecked', 'slope_unchecked'] | `dft_unreliable` / blocked / ['dft_hull_fidelity_fail', 'offset_unchecked', 'slope_unchecked'] | same |
| C8 | `ensemble_unreliable` / blocked / - | `ensemble_unreliable` / blocked / - | same |

**3b. Desktop manifest against the other manifest (the hull audit run with each).**

| candidate | audit value, primary manifest (kJ/mol-atom) | audit value, alternative manifest | alternative result | result |
|---|---|---|---|---|
| C1 | audit not run |  |  |  |
| C2 | 4.1556 | 4.1556 | `dft_unreliable` / blocked | same |
| C3 | audit not run |  |  |  |
| C4 | 1.3373 | 1.3373 | `dft_unreliable` / blocked | same |
| C5 | audit not run |  |  |  |
| C6 | audit not run |  |  |  |
| C7 | 2.5569 | 2.5569 | `dft_unreliable` / blocked | same |
| C8 | audit not run |  |  |  |

**3c. Delta G_kin x {0.5, 1, 1.5} (contract section 8).** For `equilibrium_anneal` the frozen module defines delta G_kin = 0.0 (contract section 2): the factors 0.5, 1 and 1.5 all give 0.0, the table is DEGENERATE at delta G_kin = 0 and shows nothing else; nothing is invented to fill it.

## 4. Environment finding

The Gate 3 (G_CAL) results depend on the environment. This run (REPLICATE (not the environment of record)): passed G_CAL 3 of 8. The other environment's provenance files (`runs/`, read only for this statement) give a different G_CAL result for 2 of 8 candidates (C1, C5); no comparison for C2 (stored C2 report or no gate in the provenance). No Gate 3 count is meaningful without its environment.

## 5. Not claimed

No experimental validation, no synthesis claim, no ranking of candidates, no claim about prediction quality. The experimental status column is context only. A failing gate or an empty ensemble is a result and was not rerun with other settings. Nothing was written to a database or a ledger.

