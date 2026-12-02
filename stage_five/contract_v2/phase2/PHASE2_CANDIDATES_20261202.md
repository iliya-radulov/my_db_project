# Stage 5 contract v2.1: Phase 2 candidate file (for freeze, 2 Dec 2026)

Separate file required by contract section 9 ("Campaign candidates"): candidates, routes, MP release and assessments used. It is frozen with its own hash BEFORE any Phase 2 run. The Phase 1 files (tag `contract-v2.1-phase1`, commit 4c7ef77) and the Phase 1b addendum (tag `contract-v2.1-phase1b`, commit e0b5428) are not changed. Machine-readable twin: `PHASE2_CANDIDATES_20261202.json` (same content; the runner reads the JSON; both files are hashed).

## 1. Campaign
- Small retrospective campaign, 8 candidates: 2 Phase 1b anchors (C1, C2), 1 known G_CAL-stopped anchor (C3), 5 new candidates (C4-C8), all inside the original 14-system pool.
- Route `equilibrium_anneal` only (no `thin_film_epitaxy`, no other route). Temperature grid 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K. Contract constants as frozen (tau_fid 1.0 kJ, tau_off 3.0, tau_slope 8.0, tau_disc 1.0, sigma_SISSO 3.7, dG_kin 0, MAX_SOLID_LIQUID_FRAC 0.50, parameter-table hash 30b590ba...a7c).
- `g_comp` (binary-only DFT+SISSO hull) is NOT built: the offset gate stays `offset_unchecked`, confidence capped at `low_indicative`, and every block rate in the report is stated as a lower bound.
- The sensitivity table (contract section 8, factors 0.5, 1, 1.5 on dG_kin) is kept but is degenerate: at dG_kin = 0 all three factors give identical results. The report must say so. Per-temperature `d_band` is stored for every candidate.
- Materials Project: release 2026.09.28 (client mp_api 0.46.4, thermo type GGA_GGA+U). A different release at run time is a deviation and must be reported, not silently accepted.
- Nothing is applied to schema `alloy_lab` by this campaign without the author's explicit go.

## 2. Candidates
| id | system | formula | MP entry | integer stoichiometry; merge-priority order; composition mode | role | experimental status |
|---|---|---|---|---|---|---|
| C1 | Fe-La-Si | LaFe9Si4 | mp-662529 (I4/mcm, 28 atoms, E_hull 0.0189) | LA 1 FE 9 SI 4; order FE > SI > LA; from_stoichiometry | phase1b_anchor | `not_assigned_here` |
| C2 | B-Fe-Nd | Nd2Fe14B | mp-5182 (P4_2/mnm, 68 atoms, E_hull 0.00112) | ND 2 FE 14 B 1; order FE > ND > B; stored_report_reused_not_rerun | phase1b_anchor | `established_equilibrium` |
| C3 | Mn-Ni-Sn | MnNi2Sn | mp-20440 (Fm-3m, 4 atoms, E_hull 0.01119) | NI 2 MN 1 SN 1; order NI > MN > SN; from_stoichiometry | g_cal_anchor | `established_equilibrium` |
| C4 | Al-Fe-Mn | Fe2MnAl | mp-31185 (Fm-3m, 4 atoms, E_hull 0.0) | FE 2 MN 1 AL 1; order FE > AL > MN; from_stoichiometry | new | `reported_not_in_diagrams` |
| C5 | Mn-Ni-Si | MnNiSi | mp-20949 (Pnma, 12 atoms, E_hull 0.0) | MN 1 NI 1 SI 1; order MN > NI > SI; from_stoichiometry | new | `established_equilibrium` |
| C6 | Fe-P-Si | FeSi4P4 | mp-9198 (P1, 9 atoms, E_hull 0.0) | FE 1 SI 4 P 4; order P > SI > FE; from_stoichiometry | new | `established_equilibrium` |
| C7 | Fe-Mn-P | MnFeP | mp-1101988 (Pnma, 12 atoms, E_hull 0.0) | MN 1 FE 1 P 1; order FE > MN > P; from_stoichiometry | new | `established_equilibrium` |
| C8 | Al-Fe-Si | Al2Fe3Si3 | mp-29110 (P-1, 16 atoms, E_hull 0.0) | AL 2 FE 3 SI 3; order FE > SI > AL; from_stoichiometry | new | `established_equilibrium` |

Composition rule: the runner takes `stoichiometry` and `elements_priority_order` and builds the specification with `compute_spec_sha256` of the engine (fractions normalised and rounded to 12 decimals there), never from rounded decimals. Merge priority (the first file wins on conflicting parameters) is part of the spec hash and of the result; it is fixed by one rule: descending atomic fraction, ties alphabetical (this reproduces the three stored orders FE ND B, FE SI LA, AL FE MN). Temperatures are the engine defaults, equal to the grid above. C2 is not rerun: its stored frozen report is reused by file hash (see C2 notes).

Status vocabulary (fixed): `established_equilibrium`, `reported_not_in_diagrams`, `unresolved`, and `not_assigned_here` (only for a prototype anchor whose experimental status is not assessed in this file: C1); `temperature_polymorph_notes` is optional free text. The status is context for reading results; it is not a gate and does not change any verdict. Where no source is cited here, the status is the author's statement and the source was not read in this session: unverified.

## 3. Per-candidate notes
### C1: Fe-La-Si, LaFe9Si4
- Experimental status: `not_assigned_here`. Source: none cited in this file; Phase 1b benchmark (contract section 7); source not read in this session: unverified.
- Temperature/polymorph notes: none recorded
- Composition is the prototype composition (La 1/14, Fe 9/14, Si 4/14), not the stored target La7.1Fe82.1Si10.8.
- Stored Stage 5 report for Fe-La-Si exists at the TARGET composition (spec_sha256 f69a41ac...e15e669, 20 combinations, 16 survivors); it is a different specification and is not reused unless the runner finds an identical spec_sha256.
- 8 of 16 stored combinations use the leave-one-phase-out fallback (BCC_4SL dropped); FeSi-12Ohn and FeSi-17Cui fail in pycalphad 0.11.2.

### C2: B-Fe-Nd, Nd2Fe14B
- Experimental status: `established_equilibrium`. Source: stated by the author; no literature source cited in this file (not read in this session).
- Temperature/polymorph notes: none recorded
- Not rerun. spec_sha256 recomputed with the engine function from 14:2:1 in the stored order FE, ND, B gives ebba5bea..., not 316cc2db...: the stored hash comes from the fractions of the original run, which the report shows only rounded to 6 decimals and which differ from exact 14:2:1 at the fifth decimal. The frozen 78-survivor report is therefore reused by file hash (as in Phase 1b).
- Reused stored frozen report (spec_sha256 316cc2db...f8733, 84 combinations, 78 survivors, file_sha256 b338d088...dabf).
- Phase 1b result (frozen record): slope +9.1900 > 8.0, dft_unreliable by slope_drift_anomaly.

### C3: Mn-Ni-Sn, MnNi2Sn
- Experimental status: `established_equilibrium`. Source: Wachtel, Henninger, Predel, J. Magn. Magn. Mater. 38 (1983) 305-315, doi:10.1016/0304-8853(83)90372-4 (pages 305-310 read; Fig. 3 read from a figure).
- Temperature/polymorph notes: 800 K: L2_1; 1000 K: borderline B2/L2_1; 1100-1375 K: B2 (H-phase); 1450 and 1600 K: above the congruent melting point.
- Heusler phase forms from the melt as B2, melting congruently at 25 at.% Sn (about 1420 K, figure read, +-20 K); B2<->L2_1 ordering estimated by the authors at about 980-1000 K (dashed line, 'estimated').
- Expectation, not a result: G_CAL stop (Pilot v1, ledger L006: 24 of 154 combinations, one Ni-Sn lineage; the v2.1 rule differs: G1 >= 25 %).
- No stored Stage 5 report exists for Mn-Ni-Sn in stage_five/results: the ensemble must be run.
- Krenke 2005 and Schlagel 2008 were not read: unverified, not cited.

### C4: Al-Fe-Mn, Fe2MnAl
- Experimental status: `reported_not_in_diagrams`. Source: Yin, Hasier, Nash, J. Mater. Sci. 51 (2016) 50-70, doi:10.1007/s10853-015-9389-y: reported experimentally, absent from the experimental ternary diagrams 1473-298 K; Jiraskova et al., Materials 12 (2019) 710, doi:10.3390/ma12050710 (room-temperature L2_1 by XRD, a = 0.584 nm, paramagnetic at room temperature; no high-temperature data).
- Temperature/polymorph notes: none recorded
- Stored Al-Fe-Mn report is at Al16Fe5Mn5 (spec_sha256 a414f295...4aac): different composition, not reused.
- Al-Mn edge: three files (AlMn-18Zhe, AlMn-18Zhe-mod, AlMn-12Dju), i.e. two of the eight lineages (Zhe18, Dju12), fail to evaluate (BCC_4SL interstitial-ratio error); see section 5.

### C5: Mn-Ni-Si, MnNiSi
- Experimental status: `established_equilibrium`. Source: Johnson, Inorg. Chem. 14 (1975) 1117-1120 (Table II, Fig. 1 read).
- Temperature/polymorph notes: Co2P->Ni2In transition on heating at 1206 K (Table II; Fig. 1 label 1218 K); melting 1368 K (Fig. 1 label 1095 C). So 1300 K is hexagonal; 1375 K and above lie above the quoted melting point.
- Pnma (Co2P-type) is the low-temperature phase; first-order, reversible transition to hexagonal Ni2In-type on heating with large hysteresis.
- Annotation only; no rule change.

### C6: Fe-P-Si, FeSi4P4
- Experimental status: `established_equilibrium`. Source: You, Zhang, Cui, Jiang, Jung, Materials 2023, 16, 4099, doi:10.3390/ma16114099 (only ternary compound of Si-Fe-P, triclinic P1; melts at 1483 K per Vogel and Giessen 1959, quoted there).
- Temperature/polymorph notes: 1450 K below the quoted melting point of 1483 K; 1600 K above.
- Condensed-phase calculation cannot represent P vapour (SiP dissociation pressure about 1 atm near 1400 K); results at high T do not describe an open atmosphere.
- The published liquid is an MQM model (FactSage) that pycalphad cannot read; the TDB ensemble is independent of it.

### C7: Fe-Mn-P, MnFeP
- Experimental status: `established_equilibrium`. Source: Chenevier, Soubeyroux, Bacmann, Fruchart, Fruchart, Solid State Commun. 64 (1987) 57-61, doi:10.1016/0038-1098(87)90519-9 (read).
- Temperature/polymorph notes: Pnma (Co2P-type) at room temperature; on heating O->H at 1463 K, complete above 1473 K; on cooling H->O at about 1413 K with two-phase coexistence 1413-1363 K; the orthorhombic cell is refined between 300 and 1363 K. 1375 K: two-phase range on cooling, orthorhombic on heating; 1450 K lies between the cooling onset (1413 K) and the heating onset (1463 K): hysteresis. 1600 K: hexagonal.
- Metal-site disorder 1.5 % (300 K), 16.8 % (1363 K), 26 % (1473 K): the ordered DFT structure is the idealised end member.

### C8: Al-Fe-Si, Al2Fe3Si3 (tau1)
- Experimental status: `established_equilibrium`. Source: Marker et al., Intermetallics 19 (2011) 1919-1929 (open access): tau1 (aP16, P-1) in equilibrium at 800 and 900 C; homogeneity range Al21-41.5 Fe37.5-38.5 Si21-41.5.
- Temperature/polymorph notes: none recorded
- Identity of mp-29110 with tau1 accepted on space group, atom count, formula and angles; MP cell volume 190.8 A^3 is about 4 % smaller than the reported 197.7-205.7 A^3.
- Replaces Fe2AlSi (no clean experimental status).

## 4. Pinned inputs (sha256, computed on master f785f45 and confirmed on the desktop for the manifest files)
| file (stage_five/contract_v2/phase2/) | sha256 |
|---|---|
| INVENTORY_20261202.md | 889245524f20e26de9ee2f50097f8b7738df775e2271d15778533c4314f07df6 |
| INVENTORY_20261202.json | 9d299e154426bccb62901bb28e17b75dcb202082cc82c91aa39dac60c52945c9 |
| BINARY_MANIFEST_20261202.md | 2e7e12403a8234490ed46b98be18b954caa83ef23367f8c20ad4016950dab1d1 |
| BINARY_MANIFEST_20261202.json | c48ba453b6945638242f367252d886e2404c53b96fd625f2329e60da73ea6c4c |

- Assessments used: the TDB files listed per system in the inventory (accepted binary files with per-file sha256). The runner must hash every TDB file it loads and stop on any difference from the inventory listing. (The inventory lists per-file hashes, not the engine's `tdb_collection_sha256`.)
- Hull-audit binaries: the manifest above, per (campaign system, pair), built from CALPHAD only (300 K lineage-consensus proxy; no Materials Project data, no E_hull). Anti-circularity: Materials Project E_hull and entries are first evaluated in the Phase 2 run, never to choose or filter manifest compounds. Only manifest compounds present in the DFT database enter the hull-fidelity audit; a manifest compound absent from MP gives `hull_fidelity_missing_phase` (non-blocking, contract D9).

## 5. Known manifest limitations (stated before the run)
The manifest is a proxy for "experimentally established at low or room temperature". It omits or may misjudge:
- Ordered bcc phases (FeAl, Fe3Al, Fe3Si, B2 in Fe-Si and Al-Fe), removed by the terminal-solution rule (they are modelled continuously with the disordered phase).
- Al6Mn (3/8) and Al8Mn5 (split into three clusters of 2/8, 1/8, 2/8 by the clustering rule because of its wide range): both established compounds, absent from the Al-Mn manifest. Three Al-Mn files (AlMn-18Zhe, AlMn-18Zhe-mod, AlMn-12Dju), i.e. two of the eight lineages (Zhe18, Dju12), fail to evaluate (BCC_4SL interstitial-ratio error in pycalphad 0.11.2) and count in n; without them Al6Mn would be 3/6.
- FeP2 and FeP4 (Fe-P), Mn5Si2 (Mn-Si), MnP4 (Mn-P): supported by one lineage only. FeSi-17Cui and FeSi-12Ohn (two files, two lineages) fail in the same way (Fe-Si).
- A LIQUID cluster at 300 K appears for two Mn-P files (extrapolation artefact; 1/3 each, not in the manifest).
- Possibly questionable entries: Fe17Nd5 (Fe-Nd, 3/3): unverified, I recall it as a narrow-temperature phase, source not read; Mn2Sn B82 and Mn3Sn D019 (Mn-Sn) enter with 1/2 because n = 2.
Direction of the bias: every omission removes a binary from the audit, so the audit is lenient: it can only miss a failure, and cannot create a false `dft_hull_fidelity_fail` or a `hull_fidelity_missing_phase` (that flag fires only for a manifest binary that is absent from the DFT database). A listed compound that is not truly established (Fe17Nd5) could create a false fail; if it does, it is reported as such, not removed.

## 6. Rules for the run
- No candidate, route, composition, status, threshold or manifest entry is changed after the freeze. A necessary change is a recorded deviation with its reason, and the run is labelled accordingly.
- Software faults (a crash, a wrong path) may be fixed and the run repeated; a fault is not a result. A failing gate is a result.
- Expectation, not result: C3 is expected to stop at G_CAL (Pilot v1, ledger L006). The author's decision D19 is quoted by the author; its text was not located in the project in this session.
- The report states, per candidate: gates reached, verdict, flags, confidence, status, polymorph notes, and for the whole campaign the lower-bound block rate.
- Not claimed: discrimination between formable and non-formable phases (contract C5); agreement of any verdict with experiment beyond the stated status; anything outside the 14-system pool.

## 7. Freeze (author, on the Mac or the desktop)
`shasum -a 256` of this file and the JSON into `PHASE2_CANDIDATES_FREEZE.sha256`; commit; annotated tag `contract-v2.1-phase2-candidates`; push. Claude Code never edits these files afterwards.
