# Binary-compound manifest (Phase 2, step C6b)

**CALPHAD 300 K lineage-consensus proxy for experimentally established low-temperature binary compounds; extrapolated assessments can show phases that are not observed; independent of Materials Project; the presence of these compounds in a DFT database and their E_hull are NOT evaluated here**

Date: 2026-12-02
Timing: 37.0 s

pycalphad 0.11.2; T = 300 K, P = 101325 Pa; x of the SECOND element of each pair label on 199 points 0.005 ... 0.995; stable = phase fraction > 0.001; terminal solution if its range reaches x <= 0.02 or x >= 0.98; same compound if x_center differ by <= 0.02; in the manifest if k/n >= 0.5 (k lineages supporting, n accepted lineages of that edge in that system). The unit is (campaign system, pair): each system's own audit. 100 distinct files were evaluated (cached by sha256). No Materials Project data is used.

## Fe-La-Si

### Fe-La-Si, edge FE-LA: 0 compound(s) in the manifest (n = 2 accepted lineages: Pov09, Su23)

none

### Fe-La-Si, edge FE-SI: 2 compound(s) in the manifest (n = 5 accepted lineages: Cui17, Lac91, Ohn12, Wit23, Yua14)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5000 | 0.4999 - 0.5000 | Lac91: MSI_B20; Wit23: MSI_B20; Yua14: MSI_B20 | 3 / 5 | FeSi-14Yua.tdb, FeSi-23Wit.tdb, FeSi-91Lac-LB.tdb |
| 0.6667 | 0.6667 - 0.6667 | Lac91: FESI2_L; Wit23: FESI2_L; Yua14: FESI2_L | 3 / 5 | FeSi-14Yua.tdb, FeSi-23Wit.tdb, FeSi-91Lac-LB.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2675 | 0.0400 - 0.3027 | Lac91: B2_BCC; Yua14: B2_BCC | 2 / 5 | FeSi-14Yua.tdb, FeSi-91Lac-LB.tdb |

Files that failed to evaluate (counted in n, support nothing): FeSi-17Cui.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0); FeSi-12Ohn.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0)

### Fe-La-Si, edge LA-SI: 6 compound(s) in the manifest (n = 2 accepted lineages: Xu20, Zho10)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.3750 | 0.3750 - 0.3750 | Xu20: LA5SI3_D8L; Zho10: LA5SI3_D8L | 2 / 2 | LaSi-10Zho.tdb, LaSi-20Xu.tdb |
| 0.4000 | 0.4000 - 0.4000 | Xu20: LA3SI2_D5A; Zho10: LA3SI2_D5A | 2 / 2 | LaSi-10Zho.tdb, LaSi-20Xu.tdb |
| 0.4444 | 0.4444 - 0.4444 | Xu20: LA5SI4; Zho10: LA5SI4 | 2 / 2 | LaSi-10Zho.tdb, LaSi-20Xu.tdb |
| 0.5000 | 0.5000 - 0.5000 | Xu20: LASI_B27; Zho10: LASI_B27 | 2 / 2 | LaSi-10Zho.tdb, LaSi-20Xu.tdb |
| 0.6325 | 0.6250 - 0.6400 | Xu20: LA3SI5; Zho10: LASI2_X | 2 / 2 | LaSi-10Zho.tdb, LaSi-20Xu.tdb |
| 0.6667 | 0.6667 - 0.6667 | Xu20: LASI2_CC; Zho10: LASI2_CC | 2 / 2 | LaSi-10Zho.tdb, LaSi-20Xu.tdb |

## B-Fe-Nd

### B-Fe-Nd, edge B-FE: 2 compound(s) in the manifest (n = 7 accepted lineages: Hal94, Pal01, Pan91, Rom02, Tak20, Wit19, Yos08)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5000 | 0.5000 - 0.5000 | Hal94: MB_B27; Pal01: MB_B27; Pan91: MB_B27; Rom02: MB_B27; Tak20: MB_B27; Wit19: MB_B33; Yos08: MB_B27 | 7 / 7 | FeB-01Pal.tdb, FeB-02Rom.tdb, FeB-08Yos.tdb, FeB-19Wit.tdb, FeB-20Tak.tdb, FeB-91Pan.tdb, FeB-94Hal-LB.tdb |
| 0.6667 | 0.6667 - 0.6667 | Hal94: M2B_C16; Pal01: M2B_C16; Pan91: M2B_C16; Rom02: M2B_C16; Tak20: M2B_C16; Wit19: M2B_C16; Yos08: M2B_C16 | 7 / 7 | FeB-01Pal.tdb, FeB-02Rom.tdb, FeB-08Yos.tdb, FeB-19Wit.tdb, FeB-20Tak.tdb, FeB-91Pan.tdb, FeB-94Hal-LB.tdb |

### B-Fe-Nd, edge B-ND: 3 compound(s) in the manifest (n = 4 accepted lineages: Che19, Che98, Hal95, Zho16)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.1429 | 0.1429 - 0.1429 | Che19: NDB6_D21; Che98: NDB6_D21; Hal95: NDB6_D21; Zho16: NDB6_D21 | 4 / 4 | NdB-16Zho-corrected.tdb, NdB-19Che.tdb, NdB-95Hal-LB.tdb, NdB-98Che.tdb |
| 0.2000 | 0.2000 - 0.2000 | Che19: NDB4_D1E; Che98: NDB4_D1E; Hal95: NDB4_D1E; Zho16: NDB4_D1E | 4 / 4 | NdB-16Zho-corrected.tdb, NdB-19Che.tdb, NdB-95Hal-LB.tdb, NdB-98Che.tdb |
| 0.2857 | 0.2857 - 0.2857 | Che19: ND2B5; Che98: ND2B5; Hal95: ND2B5; Zho16: ND2B5 | 4 / 4 | NdB-16Zho-corrected.tdb, NdB-19Che.tdb, NdB-95Hal-LB.tdb, NdB-98Che.tdb |

### B-Fe-Nd, edge FE-ND: 2 compound(s) in the manifest (n = 3 accepted lineages: Che16, Hal95, Wan16)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.1053 | 0.1053 - 0.1053 | Che16: FE17ND2; Hal95: FE17ND2; Wan16: FE17ND2 | 3 / 3 | FeNd-16Che.tdb, FeNd-16Wan.tdb, FeNd-95Hal-LB.tdb |
| 0.2273 | 0.2273 - 0.2273 | Che16: FE17ND5; Hal95: FE17ND5; Wan16: FE17ND5 | 3 / 3 | FeNd-16Che.tdb, FeNd-16Wan.tdb, FeNd-95Hal-LB.tdb |

## Mn-Ni-Sn

### Mn-Ni-Sn, edge MN-NI: 3 compound(s) in the manifest (n = 4 accepted lineages: Fra07, Liu08, Mie01, Wal19)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5000 | 0.5000 - 0.5010 | Fra07: L10_SOLO; Liu08: L10_SOLO; Mie01: MNNI; Wal19: L10_SOLO | 4 / 4 | MnNi-01Mie.tdb, MnNi-07Fra-2SL.tdb, MnNi-08Liu.tdb, MnNi-19Wal.tdb |
| 0.6668 | 0.6667 - 0.6780 | Liu08: MNNI2; Mie01: MNNI2; Wal19: MNNI2 | 3 / 4 | MnNi-01Mie.tdb, MnNi-08Liu.tdb, MnNi-19Wal-4sl.tdb, MnNi-19Wal.tdb |
| 0.7559 | 0.7454 - 0.7931 | Fra07: L12_FCC; Liu08: L12_FCC; Wal19: L12_FCC | 3 / 4 | MnNi-07Fra-2SL.tdb, MnNi-08Liu.tdb, MnNi-19Wal.tdb |

### Mn-Ni-Sn, edge MN-SN: 3 compound(s) in the manifest (n = 2 accepted lineages: Liu04, Mie01)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2500 | 0.2500 - 0.2500 | Liu04: MN3SN_D019 | 1 / 2 | MnSn-04Liu.tdb |
| 0.3333 | 0.3333 - 0.3333 | Mie01: MN2SN_B82 | 1 / 2 | MnSn-01Mie.tdb |
| 0.6667 | 0.6667 - 0.6667 | Liu04: MNSN2_C16; Mie01: MNSN2_C16 | 2 / 2 | MnSn-01Mie.tdb, MnSn-04Liu.tdb |

### Mn-Ni-Sn, edge NI-SN: 3 compound(s) in the manifest (n = 10 accepted lineages: Ber16, Don13, Gho99, Lia22, Liu04, Liu05, Liu13, Mie03, Zem12, Zha21)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2500 | 0.2479 - 0.2500 | Ber16: NI3SN_D019; Don13: NI3SN_D019; Gho99: NI3SN_D019; Lia22: NI3SN_D019; Liu04: NI3SN_D019; Liu05: NI3SN_D019; Liu13: NI3SN_D019; Mie03: NI3SN_D019; Zem12: NI3SN_D019; Zha21: NI3SN_D019 | 10 / 10 | NiSn-03Mie.tdb, NiSn-04Liu.tdb, NiSn-05Liu.tdb, NiSn-12Zem.tdb, NiSn-13Don.tdb, NiSn-13Liu-fractional.tdb, NiSn-13Liu.tdb, NiSn-16Ber.tdb, NiSn-21Zha.tdb, NiSn-22Lia.tdb, NiSn-99Gho.tdb |
| 0.4000 | 0.3841 - 0.4335 | Ber16: NI3SN2_LT; Don13: NI3SN2; Gho99: NI3SN2_LT; Lia22: NI3SN2_LT; Liu04: NI3SN2_LT; Liu05: NI3SN2; Liu13: NI3SN2_LT; Mie03: NI3SN2; Zem12: NI3SN2; Zha21: NI3SN2_LT | 10 / 10 | NiSn-03Mie.tdb, NiSn-04Liu.tdb, NiSn-05Liu.tdb, NiSn-12Zem.tdb, NiSn-13Don.tdb, NiSn-13Liu-fractional.tdb, NiSn-13Liu.tdb, NiSn-16Ber.tdb, NiSn-21Zha.tdb, NiSn-22Lia.tdb, NiSn-99Gho.tdb |
| 0.5714 | 0.5269 - 0.5806 | Ber16: NI3SN4; Don13: NI3SN4; Gho99: NI3SN4; Lia22: NI3SN4; Liu04: NI3SN4; Liu05: NI3SN4; Liu13: NI3SN4; Mie03: NI3SN4; Zem12: NI3SN4; Zha21: NI3SN4 | 10 / 10 | NiSn-03Mie.tdb, NiSn-04Liu.tdb, NiSn-05Liu.tdb, NiSn-12Zem.tdb, NiSn-13Don.tdb, NiSn-13Liu-fractional.tdb, NiSn-13Liu.tdb, NiSn-16Ber.tdb, NiSn-21Zha.tdb, NiSn-22Lia.tdb, NiSn-99Gho.tdb |

## Al-Fe-Mn

### Al-Fe-Mn, edge AL-FE: 3 compound(s) in the manifest (n = 10 accepted lineages: Ila23, Jac09, Mie15, Mur21, Ran19, Sei93, Sun09, Zha07, Zhe17, Zie18)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2350 | 0.2350 - 0.2487 | Ila23: AL13FE4; Jac09: AL13FE4; Mie15: AL13FE4; Mur21: AL13FE4; Ran19: AL13FE4; Sei93: AL13FE4; Sun09: AL13FE4; Zha07: AL13FE4; Zhe17: AL13FE4; Zie18: AL13FE4 | 10 / 10 | AlFe-07Zha.tdb, AlFe-09Jac.tdb, AlFe-09Sun-no-option-F.tdb, AlFe-09Sun.tdb, AlFe-15Mie.tdb, AlFe-17Zhe.tdb, AlFe-18Zie.tdb, AlFe-19Ran.tdb, AlFe-21Mur.tdb, AlFe-23Ila.tdb, AlFe-93Sei-LB.tdb |
| 0.2857 | 0.2724 - 0.2955 | Jac09: AL5FE2; Mie15: AL5FE2; Mur21: AL5FE2; Ran19: AL5FE2; Sei93: AL5FE2; Sun09: AL5FE2; Zha07: AL5FE2; Zhe17: AL5FE2; Zie18: AL5FE2 | 9 / 10 | AlFe-07Zha.tdb, AlFe-09Jac.tdb, AlFe-09Sun-no-option-F.tdb, AlFe-09Sun.tdb, AlFe-15Mie.tdb, AlFe-17Zhe.tdb, AlFe-18Zie.tdb, AlFe-19Ran.tdb, AlFe-21Mur.tdb, AlFe-93Sei-LB.tdb |
| 0.3333 | 0.3333 - 0.3333 | Mie15: AL2FE; Mur21: AL2FE; Ran19: AL2FE; Sun09: AL2FE; Zha07: AL2FE; Zhe17: AL2FE | 6 / 10 | AlFe-07Zha.tdb, AlFe-09Sun-no-option-F.tdb, AlFe-09Sun.tdb, AlFe-15Mie.tdb, AlFe-17Zhe.tdb, AlFe-19Ran.tdb, AlFe-21Mur.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5725 | 0.5000 - 0.8550 | Jac09: B2_BCC | 1 / 10 | AlFe-09Jac.tdb |
| 0.6377 | 0.4999 - 0.9700 | Ila23: B2_BCC; Zha07: B2_BCC; Zhe17: BCC_4SL; Zie18: B2_BCC | 4 / 10 | AlFe-07Zha.tdb, AlFe-17Zhe.tdb, AlFe-18Zie.tdb, AlFe-23Ila.tdb |
| 0.9550 | 0.9450 - 0.9650 | Sei93: BCC_A2 | 1 / 10 | AlFe-93Sei-LB.tdb |

### Al-Fe-Mn, edge AL-MN: 3 compound(s) in the manifest (n = 8 accepted lineages: Cui17, Dju12, Du07, Jan92, Jan98, Liu99, Mie19, Zhe18)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.0769 | 0.0769 - 0.0769 | Cui17: AL12MN; Du07: AL12MN; Jan92: AL12MN; Jan98: AL12MN; Liu99: AL12MN; Mie19: AL12MN | 6 / 8 | AlMn-07Du.tdb, AlMn-17Cui.tdb, AlMn-19Mie.tdb, AlMn-92Jan.tdb, AlMn-98Jan.tdb, AlMn-99Liu-LB.tdb |
| 0.2000 | 0.1884 - 0.2000 | Cui17: AL4MN_LAMBDA, AL4MN_MU; Du07: AL4MN_LAMBDA, AL4MN_MU; Jan92: AL4MN_MU; Liu99: AL4MN_MU; Mie19: AL4MN_MU | 5 / 8 | AlMn-07Du.tdb, AlMn-17Cui.tdb, AlMn-19Mie.tdb, AlMn-92Jan.tdb, AlMn-99Liu-LB.tdb |
| 0.2667 | 0.2667 - 0.2667 | Cui17: AL11MN4_LT; Du07: AL11MN4_LT; Jan92: AL11MN4_LT; Jan98: AL11MN4_LT; Mie19: AL11MN4_LT | 5 / 8 | AlMn-07Du.tdb, AlMn-17Cui.tdb, AlMn-19Mie.tdb, AlMn-92Jan.tdb, AlMn-98Jan.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.1429 | 0.1429 - 0.1429 | Cui17: AL6MN_D2H; Du07: AL6MN_D2H; Jan98: AL6MN_D2H | 3 / 8 | AlMn-07Du.tdb, AlMn-17Cui.tdb, AlMn-98Jan.tdb |
| 0.4271 | 0.4271 - 0.4944 | Jan92: AL8MN5_D810; Jan98: AL8MN5_D810 | 2 / 8 | AlMn-92Jan.tdb, AlMn-98Jan.tdb |
| 0.4575 | 0.3634 - 0.4887 | Mie19: AL8MN5_D810 | 1 / 8 | AlMn-19Mie.tdb |
| 0.5150 | 0.4536 - 0.5385 | Cui17: AL8MN5_D810; Du07: AL8MN5_D810 | 2 / 8 | AlMn-07Du.tdb, AlMn-17Cui.tdb |
| 0.5925 | 0.4568 - 0.8339 | Liu99: BCC_B2 | 1 / 8 | AlMn-99Liu-LB.tdb |
| 0.6625 | 0.6452 - 0.7874 | Mie19: CUB_A13 | 1 / 8 | AlMn-19Mie.tdb |
| 0.6875 | 0.5805 - 0.8302 | Jan92: CUB_A13; Jan98: CUB_A13 | 2 / 8 | AlMn-92Jan.tdb, AlMn-98Jan.tdb |
| 0.7675 | 0.7620 - 0.8754 | Cui17: CUB_A13; Du07: CUB_A13 | 2 / 8 | AlMn-07Du.tdb, AlMn-17Cui.tdb |

Files that failed to evaluate (counted in n, support nothing): AlMn-18Zhe-mod.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0); AlMn-18Zhe.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0); AlMn-12Dju.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0)

### Al-Fe-Mn, edge FE-MN: 0 compound(s) in the manifest (n = 5 accepted lineages: Hua87, Hua89, Jac23, Lee89, Wit04)

none

Excluded by the engine's audit in this system: FeMn-19Big-3g.tdb: 3rd-generation assessment (-3g); FeMn-23Wal-3g.tdb: 3rd-generation assessment (-3g)

## Mn-Ni-Si

### Mn-Ni-Si, edge MN-NI: 3 compound(s) in the manifest (n = 4 accepted lineages: Fra07, Liu08, Mie01, Wal19)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5000 | 0.5000 - 0.5010 | Fra07: L10_SOLO; Liu08: L10_SOLO; Mie01: MNNI; Wal19: L10_SOLO | 4 / 4 | MnNi-01Mie.tdb, MnNi-07Fra-2SL.tdb, MnNi-08Liu.tdb, MnNi-19Wal.tdb |
| 0.6668 | 0.6667 - 0.6780 | Liu08: MNNI2; Mie01: MNNI2; Wal19: MNNI2 | 3 / 4 | MnNi-01Mie.tdb, MnNi-08Liu.tdb, MnNi-19Wal-4sl.tdb, MnNi-19Wal.tdb |
| 0.7559 | 0.7454 - 0.7931 | Fra07: L12_FCC; Liu08: L12_FCC; Wal19: L12_FCC | 3 / 4 | MnNi-07Fra-2SL.tdb, MnNi-08Liu.tdb, MnNi-19Wal.tdb |

### Mn-Ni-Si, edge MN-SI: 5 compound(s) in the manifest (n = 5 accepted lineages: Ber14, Che95, Lon18, Tib91, Zhe15)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.1489 | 0.1429 - 0.1508 | Ber14: MN6SI; Che95: MN6SI; Lon18: MN6SI; Tib91: MN6SI; Zhe15: MN6SI | 5 / 5 | MnSi-14Ber.tdb, MnSi-15Zhe.tdb, MnSi-18Lon.tdb, MnSi-91Tib-LB.tdb, MnSi-95Che.tdb |
| 0.2500 | 0.2500 - 0.2500 | Ber14: M3SI_D03; Che95: M3SI_D03; Lon18: M3SI_D03; Tib91: M3SI_D03; Zhe15: M3SI_D03 | 5 / 5 | MnSi-14Ber.tdb, MnSi-15Zhe.tdb, MnSi-18Lon.tdb, MnSi-91Tib-LB.tdb, MnSi-95Che.tdb |
| 0.3750 | 0.3750 - 0.3750 | Ber14: M5SI3_D88; Che95: M5SI3_D88; Lon18: M5SI3_D88; Tib91: M5SI3_D88; Zhe15: M5SI3_D88 | 5 / 5 | MnSi-14Ber.tdb, MnSi-15Zhe.tdb, MnSi-18Lon.tdb, MnSi-91Tib-LB.tdb, MnSi-95Che.tdb |
| 0.5000 | 0.5000 - 0.5000 | Ber14: MSI_B20; Che95: MSI_B20; Lon18: MSI_B20; Tib91: MSI_B20; Zhe15: MSI_B20 | 5 / 5 | MnSi-14Ber.tdb, MnSi-15Zhe.tdb, MnSi-18Lon.tdb, MnSi-91Tib-LB.tdb, MnSi-95Che.tdb |
| 0.6333 | 0.6333 - 0.6340 | Ber14: MN11SI19; Che95: MN11SI19; Lon18: MN11SI19; Tib91: MN11SI19; Zhe15: MN11SI19 | 5 / 5 | MnSi-14Ber.tdb, MnSi-15Zhe.tdb, MnSi-18Lon.tdb, MnSi-91Tib-LB.tdb, MnSi-95Che.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.1784 | 0.1750 - 0.1818 | Che95: MN9SI2; Tib91: MN9SI2 | 2 / 5 | MnSi-91Tib-LB.tdb, MnSi-95Che.tdb |
| 0.2857 | 0.2857 - 0.2857 | Che95: MN5SI2 | 1 / 5 | MnSi-95Che.tdb |

### Mn-Ni-Si, edge NI-SI: 6 compound(s) in the manifest (n = 9 accepted lineages: Du99, Lin96, Mie05, Tan19, Tok01, Tok03, Tok04, Wit23, Yua12)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2500 | 0.0500 - 0.2527 | Du99: L12_FCC; Lin96: L12_FCC; Mie05: NI3SI_L12; Tan19: L12_FCC; Tok01: NI3SI_L12; Tok03: L12_FCC; Tok04: NI3SI_L12; Wit23: NI3SI_L12 | 8 / 9 | NiSi-01Tok.tdb, NiSi-03Tok.tdb, NiSi-04Tok.tdb, NiSi-05Mie.tdb, NiSi-19Tan.tdb, NiSi-23Wit.tdb, NiSi-96Lin-LB.tdb, NiSi-99Du.tdb |
| 0.2857 | 0.2857 - 0.2857 | Du99: NI5SI2; Lin96: NI5SI2; Mie05: NI5SI2; Tan19: NI5SI2; Tok01: NI5SI2; Tok03: NI5SI2; Tok04: NI5SI2; Wit23: NI5SI2; Yua12: NI5SI2 | 9 / 9 | NiSi-01Tok.tdb, NiSi-03Tok.tdb, NiSi-04Tok.tdb, NiSi-05Mie.tdb, NiSi-12Yua-condensed.tdb, NiSi-12Yua.tdb, NiSi-19Tan.tdb, NiSi-23Wit.tdb, NiSi-96Lin-LB.tdb, NiSi-99Du.tdb |
| 0.3333 | 0.3333 - 0.3333 | Du99: NI2SI_C37; Lin96: NI2SI_C37; Mie05: NI2SI_C37; Tan19: NI2SI_C37; Tok01: NI2SI_C37; Tok03: NI2SI_C37; Tok04: NI2SI_C37; Wit23: NI2SI_C37; Yua12: NI2SI_C37 | 9 / 9 | NiSi-01Tok.tdb, NiSi-03Tok.tdb, NiSi-04Tok.tdb, NiSi-05Mie.tdb, NiSi-12Yua-condensed.tdb, NiSi-12Yua.tdb, NiSi-19Tan.tdb, NiSi-23Wit.tdb, NiSi-96Lin-LB.tdb, NiSi-99Du.tdb |
| 0.4000 | 0.3813 - 0.4000 | Du99: NI3SI2; Lin96: NI3SI2; Mie05: NI3SI2; Tan19: NI3SI2; Tok01: NI3SI2; Tok03: NI3SI2; Tok04: NI3SI2; Wit23: NI3SI2_L; Yua12: NI3SI2 | 9 / 9 | NiSi-01Tok.tdb, NiSi-03Tok.tdb, NiSi-04Tok.tdb, NiSi-05Mie.tdb, NiSi-12Yua-condensed.tdb, NiSi-12Yua.tdb, NiSi-19Tan.tdb, NiSi-23Wit.tdb, NiSi-96Lin-LB.tdb, NiSi-99Du.tdb |
| 0.5000 | 0.5000 - 0.5000 | Du99: NISI_B31; Lin96: NISI_B31; Mie05: NISI_B31; Tan19: NISI_B31; Tok01: NISI_B31; Tok03: NISI_B31; Tok04: NISI_B31; Wit23: NISI_B31; Yua12: NISI_B31 | 9 / 9 | NiSi-01Tok.tdb, NiSi-03Tok.tdb, NiSi-04Tok.tdb, NiSi-05Mie.tdb, NiSi-12Yua-condensed.tdb, NiSi-12Yua.tdb, NiSi-19Tan.tdb, NiSi-23Wit.tdb, NiSi-96Lin-LB.tdb, NiSi-99Du.tdb |
| 0.6667 | 0.6667 - 0.6667 | Du99: NISI2_C1; Lin96: NISI2_C1; Mie05: NISI2_C1; Tan19: NISI2_C1; Tok01: NISI2_C1; Tok03: NISI2_C1; Tok04: NISI2_C1; Wit23: NISI2_C1; Yua12: NISI2_C1 | 9 / 9 | NiSi-01Tok.tdb, NiSi-03Tok.tdb, NiSi-04Tok.tdb, NiSi-05Mie.tdb, NiSi-12Yua-condensed.tdb, NiSi-12Yua.tdb, NiSi-19Tan.tdb, NiSi-23Wit.tdb, NiSi-96Lin-LB.tdb, NiSi-99Du.tdb |

## Fe-P-Si

### Fe-P-Si, edge FE-P: 3 compound(s) in the manifest (n = 4 accepted lineages: Gus90, Mie14, Oht06, Shi96)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2500 | 0.2500 - 0.2500 | Gus90: M3P_D0E; Mie14: M3P_D0E; Oht06: M3P_D0E; Shi96: M3P_D0E | 4 / 4 | FeP-06Oht.tdb, FeP-14Mie.tdb, FeP-90Gus-LB.tdb, FeP-96Shi.tdb |
| 0.3333 | 0.3333 - 0.3333 | Gus90: M2P_C22; Mie14: M2P_C22; Oht06: M2P_C22; Shi96: M2P_C22 | 4 / 4 | FeP-06Oht.tdb, FeP-14Mie.tdb, FeP-90Gus-LB.tdb, FeP-96Shi.tdb |
| 0.5000 | 0.5000 - 0.5000 | Gus90: FEP_B31; Mie14: FEP_B31; Oht06: FEP_B31; Shi96: FEP_B31 | 4 / 4 | FeP-06Oht.tdb, FeP-14Mie.tdb, FeP-90Gus-LB.tdb, FeP-96Shi.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.6667 | 0.6667 - 0.6667 | Oht06: FEP2_C18 | 1 / 4 | FeP-06Oht.tdb |
| 0.8000 | 0.8000 - 0.8000 | Oht06: FEP4 | 1 / 4 | FeP-06Oht.tdb |

### Fe-P-Si, edge FE-SI: 2 compound(s) in the manifest (n = 5 accepted lineages: Cui17, Lac91, Ohn12, Wit23, Yua14)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5000 | 0.4999 - 0.5000 | Lac91: MSI_B20; Wit23: MSI_B20; Yua14: MSI_B20 | 3 / 5 | FeSi-14Yua.tdb, FeSi-23Wit.tdb, FeSi-91Lac-LB.tdb |
| 0.6667 | 0.6667 - 0.6667 | Lac91: FESI2_L; Wit23: FESI2_L; Yua14: FESI2_L | 3 / 5 | FeSi-14Yua.tdb, FeSi-23Wit.tdb, FeSi-91Lac-LB.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2675 | 0.0400 - 0.3027 | Lac91: B2_BCC; Yua14: B2_BCC | 2 / 5 | FeSi-14Yua.tdb, FeSi-91Lac-LB.tdb |

Files that failed to evaluate (counted in n, support nothing): FeSi-17Cui.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0); FeSi-12Ohn.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0)

### Fe-P-Si, edge P-SI: 2 compound(s) in the manifest (n = 4 accepted lineages: Din04, Don21, Fav24, Lia14)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.3333 | 0.3333 - 0.3333 | Don21: SIP2; Fav24: SIP2; Lia14: SIP2 | 3 / 4 | SiP-14Lia.tdb, SiP-21Don.tdb, SiP-24Fav.tdb |
| 0.5000 | 0.5000 - 0.5000 | Din04: SIP; Don21: SIP; Fav24: SIP; Lia14: SIP | 4 / 4 | SiP-04Din-LB.tdb, SiP-14Lia.tdb, SiP-21Don.tdb, SiP-24Fav.tdb |

## Fe-Mn-P

### Fe-Mn-P, edge FE-MN: 0 compound(s) in the manifest (n = 5 accepted lineages: Hua87, Hua89, Jac23, Lee89, Wit04)

none

Excluded by the engine's audit in this system: FeMn-19Big-3g.tdb: 3rd-generation assessment (-3g); FeMn-23Wal-3g.tdb: 3rd-generation assessment (-3g)

### Fe-Mn-P, edge FE-P: 3 compound(s) in the manifest (n = 4 accepted lineages: Gus90, Mie14, Oht06, Shi96)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2500 | 0.2500 - 0.2500 | Gus90: M3P_D0E; Mie14: M3P_D0E; Oht06: M3P_D0E; Shi96: M3P_D0E | 4 / 4 | FeP-06Oht.tdb, FeP-14Mie.tdb, FeP-90Gus-LB.tdb, FeP-96Shi.tdb |
| 0.3333 | 0.3333 - 0.3333 | Gus90: M2P_C22; Mie14: M2P_C22; Oht06: M2P_C22; Shi96: M2P_C22 | 4 / 4 | FeP-06Oht.tdb, FeP-14Mie.tdb, FeP-90Gus-LB.tdb, FeP-96Shi.tdb |
| 0.5000 | 0.5000 - 0.5000 | Gus90: FEP_B31; Mie14: FEP_B31; Oht06: FEP_B31; Shi96: FEP_B31 | 4 / 4 | FeP-06Oht.tdb, FeP-14Mie.tdb, FeP-90Gus-LB.tdb, FeP-96Shi.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.6667 | 0.6667 - 0.6667 | Oht06: FEP2_C18 | 1 / 4 | FeP-06Oht.tdb |
| 0.8000 | 0.8000 - 0.8000 | Oht06: FEP4 | 1 / 4 | FeP-06Oht.tdb |

### Fe-Mn-P, edge MN-P: 3 compound(s) in the manifest (n = 3 accepted lineages: Mie01, Mie14, Tok07)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2500 | 0.2500 - 0.2500 | Mie01: MN3P_D0E; Mie14: MN3P_D0E; Tok07: MN3P_D0E | 3 / 3 | MnP-01Mie.tdb, MnP-07Tok.tdb, MnP-14Mie.tdb |
| 0.3333 | 0.3333 - 0.3333 | Mie01: MN2P_C22; Mie14: MN2P_C22; Tok07: MN2P_C22 | 3 / 3 | MnP-01Mie.tdb, MnP-07Tok.tdb, MnP-14Mie.tdb |
| 0.5000 | 0.5000 - 0.5000 | Mie14: MNP_B31; Tok07: MNP_B31 | 2 / 3 | MnP-07Tok.tdb, MnP-14Mie.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.6650 | 0.5434 - 0.8341 | Mie01: LIQUID | 1 / 3 | MnP-01Mie.tdb |
| 0.7500 | 0.6547 - 0.8337 | Mie14: LIQUID | 1 / 3 | MnP-14Mie.tdb |
| 0.8000 | 0.8000 - 0.8000 | Tok07: MNP4 | 1 / 3 | MnP-07Tok.tdb |

## Al-Fe-Si

### Al-Fe-Si, edge AL-FE: 3 compound(s) in the manifest (n = 10 accepted lineages: Ila23, Jac09, Mie15, Mur21, Ran19, Sei93, Sun09, Zha07, Zhe17, Zie18)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2350 | 0.2350 - 0.2487 | Ila23: AL13FE4; Jac09: AL13FE4; Mie15: AL13FE4; Mur21: AL13FE4; Ran19: AL13FE4; Sei93: AL13FE4; Sun09: AL13FE4; Zha07: AL13FE4; Zhe17: AL13FE4; Zie18: AL13FE4 | 10 / 10 | AlFe-07Zha.tdb, AlFe-09Jac.tdb, AlFe-09Sun-no-option-F.tdb, AlFe-09Sun.tdb, AlFe-15Mie.tdb, AlFe-17Zhe.tdb, AlFe-18Zie.tdb, AlFe-19Ran.tdb, AlFe-21Mur.tdb, AlFe-23Ila.tdb, AlFe-93Sei-LB.tdb |
| 0.2857 | 0.2724 - 0.2955 | Jac09: AL5FE2; Mie15: AL5FE2; Mur21: AL5FE2; Ran19: AL5FE2; Sei93: AL5FE2; Sun09: AL5FE2; Zha07: AL5FE2; Zhe17: AL5FE2; Zie18: AL5FE2 | 9 / 10 | AlFe-07Zha.tdb, AlFe-09Jac.tdb, AlFe-09Sun-no-option-F.tdb, AlFe-09Sun.tdb, AlFe-15Mie.tdb, AlFe-17Zhe.tdb, AlFe-18Zie.tdb, AlFe-19Ran.tdb, AlFe-21Mur.tdb, AlFe-93Sei-LB.tdb |
| 0.3333 | 0.3333 - 0.3333 | Mie15: AL2FE; Mur21: AL2FE; Ran19: AL2FE; Sun09: AL2FE; Zha07: AL2FE; Zhe17: AL2FE | 6 / 10 | AlFe-07Zha.tdb, AlFe-09Sun-no-option-F.tdb, AlFe-09Sun.tdb, AlFe-15Mie.tdb, AlFe-17Zhe.tdb, AlFe-19Ran.tdb, AlFe-21Mur.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5725 | 0.5000 - 0.8550 | Jac09: B2_BCC | 1 / 10 | AlFe-09Jac.tdb |
| 0.6377 | 0.4999 - 0.9700 | Ila23: B2_BCC; Zha07: B2_BCC; Zhe17: BCC_4SL; Zie18: B2_BCC | 4 / 10 | AlFe-07Zha.tdb, AlFe-17Zhe.tdb, AlFe-18Zie.tdb, AlFe-23Ila.tdb |
| 0.9550 | 0.9450 - 0.9650 | Sei93: BCC_A2 | 1 / 10 | AlFe-93Sei-LB.tdb |

### Al-Fe-Si, edge AL-SI: 0 compound(s) in the manifest (n = 5 accepted lineages: Feu97, Jac96, Lia14, Mey86, Tan12)

none

Excluded by the engine's audit in this system: AlSi-24Zob-3g.tdb: 3rd-generation assessment (-3g)

### Al-Fe-Si, edge FE-SI: 2 compound(s) in the manifest (n = 5 accepted lineages: Cui17, Lac91, Ohn12, Wit23, Yua14)

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.5000 | 0.4999 - 0.5000 | Lac91: MSI_B20; Wit23: MSI_B20; Yua14: MSI_B20 | 3 / 5 | FeSi-14Yua.tdb, FeSi-23Wit.tdb, FeSi-91Lac-LB.tdb |
| 0.6667 | 0.6667 - 0.6667 | Lac91: FESI2_L; Wit23: FESI2_L; Yua14: FESI2_L | 3 / 5 | FeSi-14Yua.tdb, FeSi-23Wit.tdb, FeSi-91Lac-LB.tdb |

Not in manifest (below k/n = 0.5):

| x_center | x range | phase names by lineage | k / n | files |
|---|---|---|---|---|
| 0.2675 | 0.0400 - 0.3027 | Lac91: B2_BCC; Yua14: B2_BCC | 2 / 5 | FeSi-14Yua.tdb, FeSi-91Lac-LB.tdb |

Files that failed to evaluate (counted in n, support nothing): FeSi-17Cui.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0); FeSi-12Ohn.tdb (ValueError: Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios. 1.0 != 3.0)

## Pairs that appear in more than one system (informational; changes nothing)

| pair | systems | accepted file lists agree | manifest compounds agree | detail |
|---|---|---|---|---|
| AL-FE | Al-Fe-Mn, Al-Fe-Si | yes | yes |  |
| FE-MN | Al-Fe-Mn, Fe-Mn-P | yes | yes |  |
| FE-P | Fe-Mn-P, Fe-P-Si | yes | yes |  |
| FE-SI | Al-Fe-Si, Fe-La-Si, Fe-P-Si | yes | yes |  |
| MN-NI | Mn-Ni-Si, Mn-Ni-Sn | yes | yes |  |
