# Stage 5 screening contract, version 1.1 (1.0 frozen 2026-11-24; 1.1 is a documentation update of 2026-11-28)

The meaning of the numbers that `general_ensemble.py` (CALPHAD side) and `dft_sisso_predictor.py`
(DFT + SISSO side) exchange. The decisions below were taken on 24 Nov 2026; code and database follow them.
This file is the reference for the technical note (`TECHNICAL_NOTE.md`) and for the methods text
(`METHODS_TEXT.md`). Anything that changes the meaning of a stored number is a new contract version
(see "Change control").

## Quantities
* ΔG_f*(T): competing-binary threshold, kJ/mol-atom, relative to the SER (GHSER) references of the binary TDBs.
  Median, p05, p95 over the surviving combinations; survivors and gates G1/G2 are reported with it.
* ΔG_f^SISSO(T): Materials Project 0 K entry + Bartel descriptor (`GibbsComputedStructureEntry`), kJ/mol-atom,
  relative to the pymatgen element references `g_els`.
* Margin ΔΔG = ΔG_f^SISSO − ΔG_f*,median. Secondary, approximate fields (labelled so everywhere):
  `ref_correction_kj` = Σ x_i (g_els_i − GHSER_i), `dgf_sisso_ser_kj` = ΔG_f^SISSO + correction,
  `margin_ser_kj` = that − median.

## Decisions
1. **Prototype margin** is taken against the threshold *at the prototype's own composition*, not at the
   experimental target. The edge check does not depend on composition, so only the threshold is re-evaluated, on the
   surviving combinations (`general_ensemble.rethreshold_at_composition`; at the target composition it reproduces the
   frozen band to 2e-4 kJ/mol-atom). Result per nearest-prototype row: `verdict_at_prototype` (same class rule, band
   edges of the prototype composition; `ensemble_unreliable` if fewer than 25 % of the survivors can be evaluated
   there) and `threshold_composition` (JSONB: composition, matched median/p05/p95, margin, n). The row itself stays
   `prototype_indicative_only`, `comparable = FALSE`; a later promotion rule may use `verdict_at_prototype`.
   An element missing from the prototype is held at 1e-6 and the composition renormalised. No new migration.
2. **SISSO is a soft, secondary axis.** The three classes come from the CALPHAD band only. SISSO error and the
   reference-axis correction never move a row between classes. Known limitation: the observed temperature slope
   of ΔG_f^SISSO against the CALPHAD threshold is about +15 J mol⁻¹ atom⁻¹ K⁻¹ (Nd2Fe14B); it comes entirely from the temperature dependence of the SISSO term itself (slope +15.11 against +0.19 for the threshold), its physical cause is untested
   and nothing in the screening code compensates for it. A pre-registered calibration on nine binary intermetallics
   (27 Nov 2026) found no common temperature slope and the correction was not adopted (section "Calibration study").
3. **Labels.** `stable_across_band` (ΔG_f^SISSO < p05), `borderline_within_band` (p05 ≤ ΔG_f^SISSO ≤ p95),
   `metastable_above_band` (> p95), `ensemble_unreliable` (gates failed: rows are written, margin NULL),
   `sisso_unavailable`, `no_dft_entry`, `prototype_indicative_only`.
   View `alloy_lab.v_stage5_screening` (migration 011) exposes the plan's column names:

   | plan name | stored as |
   |---|---|
   | system, composition, T | `calphad_ensemble_runs.system_name`, `target_composition`, `temperature_k` |
   | delta_g_star_median / p05 / p95 | `threshold_median_kj`, `threshold_p05_kj`, `threshold_p95_kj` |
   | n_survivors | `calphad_ensemble_runs.n_survivors` |
   | delta_g_sisso, delta_delta_g | `dgf_sisso_kj`, `stability_margin_kj` |
   | classification | `verdict` (`stable_outside` = `stable_across_band`, `unstable_outside` = `metastable_above_band`) |
   | prototype_mp_id, prototype_label, notes | `mp_id`, `prototype_formula`, `notes` |
4. **Wording.** The rule compares ΔG_f^SISSO with the band edges (p05, p95). "Half-width" language is
   approximate and not used in the code.
5. Numbers for the temperature grid and band widths in the methods text are corrected later, from the frozen
   reports in `results/`.

## Verdict labels (the exact meaning of every value of `verdict`)

| label | row type | meaning | margin | `comparable` |
|---|---|---|---|---|
| `stable_across_band` | exact match, gates passed | ΔG_f^SISSO < p05 of the CALPHAD band at the target composition | stored | TRUE |
| `borderline_within_band` | exact match, gates passed | p05 ≤ ΔG_f^SISSO ≤ p95; difference smaller than the assessment scatter, inconclusive | stored | TRUE |
| `metastable_above_band` | exact match, gates passed | ΔG_f^SISSO > p95: above the competing binaries | stored | TRUE |
| `prototype_indicative_only` | nearest prototype | the entry is at another composition; no stability verdict at the target. Read `verdict_at_prototype` | at the target band, for orientation only | FALSE |
| `ensemble_unreliable` | any row | the ensemble failed G1 or G2; the band may be shown, no class and no margin | NULL | FALSE |
| `sisso_unavailable` | one row per temperature, `mp_id = NO_MP_ENTRY` | the Materials Project / SISSO step could not run (key, network, package); the CALPHAD band is complete | none | FALSE |
| `no_dft_entry` | one row per temperature, `mp_id = NO_MP_ENTRY` | no entry at the target composition and none within the prototype filter | none | FALSE |

A run whose gates failed and that has no DFT entry has no comparison rows at all; its run row carries
`gate_passed = FALSE`.

`verdict_at_prototype` (nearest-prototype rows only, with the matched check): `stable_across_band`,
`borderline_within_band`, `metastable_above_band` against the band at the prototype's own composition, or
`ensemble_unreliable` if fewer than 25 % of the surviving combinations can be evaluated there. It describes the
structure type at that composition, not the target.

## Exact versus prototype rows
* `exact_match`: distance ≤ 5·10⁻⁴ in atomic fractions (absorbs rounded at.% input). Gets a class.
* `nearest_prototype`: passes the anchor guard (minority element present, within 0.03; dopants < 3 at.% are never
  anchors) and the composition distance ≤ 0.16, optionally with elements that share a site grouped (opt-in
  `--site-group FE,SI`). Never gets a class at the target; its energy is compared with the band re-evaluated at the
  prototype's own composition. Ranking: exact before nearest, then 0 K hull energy (0.01 eV/atom ties), then
  lowest-temperature ΔG_f^SISSO, then Δx; at most 3 prototypes are kept.
* `listed_other_ternary` (option `include_subsystems`) is listed and never compared or stored.

## Display rules (CLI, desktop preview, Stage 5 tab)
* Provenance label: `mp-1 (Nd2Fe14B, exact_match)`; `mp-2 (LaFe13, nearest_prototype Δx=0.152)`. With site groups,
  when the grouped distance and the Euclidean distance differ by more than 0.005, both are shown:
  `Δx=0.001 (grouped), Euclid 0.252`. The grouped Δx only says that the site-group totals agree; the Euclidean
  distance says how far the Fe:Si split is from the target (LaFe9Si4 is 0.252 from La7.1Fe82.1Si10.8).
* `‡` marks a nearest-prototype row whose median, band, margin and class are those of the prototype's own
  composition; a footnote says so. Without the matched check the target-composition values are shown with the
  note "for orientation only". In the methods table `§` marks an indicative margin (`†` is used only for the magnetic badge).
* `Margin(ref)` is the approximate reference-axis value; it never decides a class.
* Stored values are not changed by display rules: `threshold_*` hold the band at the target composition;
  the matched band, margin, composition and the Euclidean distance are in `threshold_composition` (JSONB).
* The display adds a liquid-fraction note read from a stored, hash-verified record (`stage_five/records/`); without a matching
  record it says so; it never computes a fraction and never changes a class.

## Stability window (`stability_window.py`)
Per exact-match candidate on the temperature grid: temperature of the most negative margin; runs where
ΔG_f^SISSO ≤ p95 and where ΔG_f^SISSO < p05; whether and where the class changes. Rows of nearest prototypes
and `ensemble_unreliable` rows are excluded.

## Other rules in this PR
* Dopants (< 3 at.%) are never prototype anchors; the smallest remaining element is an anchor only if ≤ 25 at.%
  (Mn45Al54C1 → no anchor → MnAl found; Nd2Fe14B → B; La7.1Fe82.1Si10.8 → La).
* The GUI hands Stage 5 the typed formula when it equals the resolved composition, otherwise a 12-digit formula,
  so GUI and CLI share one cache entry.
* `sisso_uncertainty_kJ` and `--sisso-uncertainty-kj` are removed.

## Linking a run to a sample (migration 012)
`Submit to Database` links the Stage 5 run of the submitted preview to the new sample (only if the run belongs to
that exact preview; if Stage 5 is still running, the link is made when it finishes). `calphad_run_samples` is
many-to-many because a cached run is reused for every sample with the same composition and options; the view
`v_stage5_sample_runs` lists run, system, gates and survivors per sample code, and Quick Lookup shows them. Without
012 the old single column is used and a run that already belongs to another sample is not re-linked.

## Calibration study (27 Nov 2026; recorded in contract version 1.1)
A pre-registered test of whether a global linear temperature correction α of ΔG_f^SISSO helps, with the CALPHAD
assessments as the reference: nine binary intermetallics (Fe₃Si, Fe₂B, CoSi, TiB₂, LaB₆, NiAl, YAl₂, Ti₅Si₃, Mg₂Si),
68 compound–temperature points, one Materials Project entry per compound (E_hull 0), database release 2026.09.28.
Decision rule v1.4 (frozen before the run): adopt α only if the mean absolute error falls by at least
1.5 kJ mol⁻¹ atom⁻¹ and no compound worsens by more than the mean gain.

* **Outcome: the correction is not adopted; SISSO stays uncorrected.** α = +1.56 J mol⁻¹ atom⁻¹ K⁻¹ (scatter SD 6.72);
  mean gain +0.003 kJ mol⁻¹ atom⁻¹ against the required 1.5; largest worsening 0.666 kJ mol⁻¹ atom⁻¹. Without Fe₃Si
  α = +0.27; for 800–1300 K only α = −0.42 (exploratory; neither would be adopted).
* **There is no common slope**: six compounds have positive and three negative slopes, between −7.3 and +11.9
  J mol⁻¹ atom⁻¹ K⁻¹. The error is mainly an offset (mean absolute residual 2.8 kJ mol⁻¹ atom⁻¹ at 800 K; CoSi about
  −11, cause not investigated), which a temperature term cannot remove. The +15 of Nd₂Fe₁₄B is larger than any slope in
  the set.
* **Hypothesis, not a finding** (noticed after the result, two compounds): the two magnetic compounds have slopes of
  about +10 to +12 and the seven non-magnetic ones average −1.2, which could point to a magnetic contribution on the
  CALPHAD side that the SISSO temperature term does not know. Testing it needs a new pre-registration with more
  magnetic compounds that have a CALPHAD description.
* **Consequence for the screening:** nothing changes. Classes, margins and stored values are as in 1.0; the observed
  slopes and their scatter are a documented limitation.

## Frozen artefacts (contract versions 1.0 and 1.1)

| item | value |
|---|---|
| engine rules version | `stage5-engine/edge-rule-v2/fix1-2026-11-23` (`ENGINE_RULES_VERSION`) |
| ensemble reports | `results/ensemble_*.json`, hashes in `results/SHA256SUMS`; produced with pycalphad 0.11.2 |
| screening export | `results/screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json` (ensemble, SISSO report, comparison rows with the composition-matched check, windows); same hash file |
| three-system table | `results/methods_table_800K.md` / `.tsv` (regenerated from the reports above) |
| migrations | 009 tables; 010 prototype provenance and `prototype_filter`; 011 secondary fields and view `v_stage5_screening`; 012 run-sample links and view `v_stage5_sample_runs` |
| reproduction | the three reports are reproduced by the current engine (survivors per combination, bands; see `results/README.md`) |
| release tag | `v5.0-stage5` (proposed; the tag, not this file, identifies the archived code) |
| calibration study (1.1) | pre-registration `SISSO_T_Calibration_PreReg.md` (sha256 `22e867c3…`, rule v1.4, freeze commit `6e0014a`), manifest `SISSO_T_Calibration_Manifest.json`, script `sisso_t_calibration.py` (sha256 `96e797e9…`), results `results/sisso_t_calibration.md` / `.json` and `results/sisso_t_calibration_calphad_check.json` |

## Change control
Versions 1.0 and 1.1 fix the definitions above (1.1 changes no definition). A change to a label, a class rule, the gate defaults, the merge-order rule,
the prototype filter or the units is a new contract version with a changelog entry here, and old results stay
labelled with the version they were produced under (`engine_rules_version`, `spec_sha256`). Additive display
changes do not need a new version. Not part of 1.0 or 1.1: any promotion of nearest-prototype rows to verdicts, and
any SISSO temperature correction (the calibration of 27 Nov 2026 did not support one).

### Changelog
* 1.0 (2026-11-24): first frozen version.
* 1.1 (2026-11-28): documentation update. The SISSO temperature calibration of 27 Nov 2026 (nine compounds, α = +1.56
  J mol⁻¹ atom⁻¹ K⁻¹, SD 6.7; correction not adopted) is recorded under decision 2 and in "Calibration study", the
  frozen study files are listed, and the planned items are updated. No label, class rule, gate, merge-order rule,
  prototype filter, unit, engine rules version or stored value changed.
* 1.1 addendum (2026-11-30): additive display and tooling changes (Step A, PRs #73 to #76, merge commits 64d72dc,
  f665737, 6bbe4da, 83a4372); no new contract version. (a) Magnetic badge: `†` after the row label and one footnote
  when abs(MP total_magnetization) / nsites > 0.1 µB/atom (an engineering default, not a finding; display only,
  not in the ledger; cached runs print "not available"). The same symbol also marks an indicative margin in the
  methods table (see Display rules); each footnote says which meaning applies. (b) One caveat line under the
  `Margin(ref)` footnote (text only). (c) Two diagnostic tools, not wired into the engine and not results:
  `pure_element_bound.py` (no equilibrium above the pure-element mixture; necessary, not sufficient; tolerance
  0.05 kJ/mol-atom = `BOUND_TOL_KJ`) and `ternary_lookup.py` (lists TDB files that mention all three elements in a
  parameter; they are not loaded, not validated and not used, the competing side stays the binary ensemble).
  No label, class rule, gate, merge-order rule, prototype filter, unit, engine rules version, stored value or
  frozen file changed. Not done: liquid-fraction dimming (no liquid fraction is stored; the same gap blocks the
  f_L <= 0.50 rule of Contract v2.1 Phase 2).
* 1.1 addendum (2026-12-01): funnel ledger and Track B gates (Step B, PRs #78 to #81, merge commits e29be24,
  219a559, fad98f9, 0e74ffc); no new contract version. (a) Track B prediction (`track_b_predict.py`): Tc (ridge) and
  |dS| (gradient boosting) refitted on every call from Snapshot v2 (NIMS, minus the two held-out papers), with the
  snapshot hash and library versions in every output; a frozen domain rule v1 (half-L1 distance to the nearest
  training composition; cutoffs P95 = 0.0207 and P99 = 0.0403 from 1038 training samples, 643 unique compositions;
  engineering defaults, not findings): in_family, borderline_domain ("extrapolation risk"), out_of_domain and
  not_run give no number. (b) Migration 013 (`funnel_predictions`, `funnel_outcomes`, `v_funnel_outcomes`,
  `v_funnel_pending`; applied to alloy_lab on 2026-12-01 after a dump): immutable rows (UPDATE, DELETE and TRUNCATE
  refused), `contract_version` free text, non-blank; payload hash = sha256 of the canonical JSON text, computed in
  Python (`funnel_freeze.py`), no timestamp inside; the database recomputes it from the stored text (never from JSONB) and a CHECK refuses a
  mismatch; no verdict list in SQL. (c) Gate routing
  v1 (`funnel_routing.py`): Gate 3 runs on the parent ternary after removing elements below 0.03 (total removed
  below 0.05), otherwise not applicable with a reason; Gate 4 always receives the full composition; the Gate 2
  tier is recorded and never blocks. `funnel_run.py`: dry run by default, `--commit` needs the typed hash; Gate 3 is
  read from the Stage 5 cache only (never computed). `gate1_verdict` and `gate3_verdict` stay empty: no Gate 1
  vocabulary exists, and the v2.1 labels need liquid fractions that are not stored. (d) Ledger rows 2 to 4 are
  retrospective demonstration rows, not a validation (ids 2 and 3 have measured outcomes). No label, class rule,
  engine gate, merge-order rule, prototype filter, unit, engine rules version, stored Stage 5 value or frozen file
  changed.
* 1.1 addendum (2026-12-01, display): the methods-table indicative-margin mark changed from `†` to `§`, so `†` now
  means only the magnetic badge; printed footers of the comparison table are wrapped at 100 characters. Display
  only. The stored table `results/methods_table_800K.md` and `.tsv` keep the old mark (they are listed in
  `SHA256SUMS` and are not regenerated); no label, class rule, engine gate, merge-order rule, prototype filter,
  unit, engine rules version, stored value or frozen file changed.
* 1.1 addendum (2026-12-01, liquid fractions): Step C2, PRs #84 to #86 (merge commits 700bb05, b24ebf6, 3b2bda1); no
  new contract version. (a) `liquid_fraction.py` (a diagnostic, not wired into the engine, not a verdict): recomputes the
  equilibrium of every surviving combination of a frozen ensemble report at the report's target composition and
  temperatures, reads the liquid fraction from the phase amounts (sum over the liquid vertices), compares the recomputed
  threshold with the stored one (drift tolerance 0.001 kJ/mol-atom) and writes a hashed JSON record (sha256 of the
  canonical payload; timestamp and host outside the hash). (b) Records in `stage_five/records/`: Nd-Fe-B, 78 survivors
  (payload sha256 6b7d0367...39a7), and La-Fe-Si, 16 survivors (payload sha256 c59a74c8...1c40). Nd-Fe-B: all 624 points
  evaluated directly, largest drift 6.5e-5 kJ/mol-atom; medians and ranges reproduce the published values to rounding
  (median 0.183 at 1300 K, 0.454 at 1375 K, 0.672 at 1450 K, 1.0 at 1600 K; liquid in 74 of 78 at 1300 K); 1100 K and
  1200 K were never published and are new (medians 0 and 0.022). (c) La-Fe-Si: for the 8 of 16 survivors that use
  FeSi-12Ohn or FeSi-17Cui, pycalphad 0.11.2 refuses a direct call (four-sublattice phase BCC_4SL against A2_BCC); the
  engine's leave-one-phase-out fallback drops BCC_4SL for them. The recomputation with that fallback reproduces the stored
  thresholds (largest drift 5e-5 kJ/mol-atom), so the stored thresholds of these 8 combinations, and their fractions in
  the record, belong to an equilibrium without BCC_4SL; the frozen report does not record this (64 points, labelled
  `fallback` in the record). The tool's fallback is off by default. (d) Limits: fractions are at the target compositions
  of the frozen reports only (not at a prototype's own composition); the collection hash is not re-checked. Not done:
  the f_L <= 0.50 rule of Contract v2.1 Phase 2 and liquid-fraction dimming of the display. No label, class rule,
  engine gate, merge-order rule, prototype filter, unit, engine rules version, stored Stage 5 value or frozen file
  changed.
* 1.1 addendum (2026-12-01, composition override and Phase 1b): Steps C2c and C3, PRs #88 to #90 (merge commits
  11d1718, 272bb59, 7eea0c1); no new contract version. (a) `liquid_fraction.py` gained two options, both off by default:
  `--composition` (the survivors of a frozen ensemble are re-evaluated at another composition, as the engine does for a
  prototype) and `--check-band` (the recomputed p05, median and p95 are compared with the stored `threshold_composition`
  band of a material, tolerance 0.001 kJ/mol-atom, plus the number of combinations and the composition). (b) Record
  `stage_five/records/liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json` (payload sha256 07a6625f...7d76): the
  16 La-Fe-Si survivors at the LaFe9Si4 composition; the stored band is reproduced at all eight temperatures (n = 16); 8
  of 16 combinations used the leave-one-phase-out fallback (BCC_4SL dropped); the liquid fraction median is 0 up to
  1450 K and 0.908 at 1600 K. (c) Phase 1b (`stage_five/contract_v2/phase1b/`: addendum, replay script, report, tests; it
  is not the campaign, not a new contract version, and the frozen Phase 1 files are unchanged): the Phase 1 C3 replay
  repeated once with stored liquid fractions instead of assumed ones. The same code path reproduces every Phase 1 number
  under the assumed fractions. LaFe9Si4, raw g (primary): the mask becomes 800 to 1450 K (1600 K is liquid), the slope
  +5.063 instead of +7.569, d_band at 800 K -2.6240, verdict, confidence and flags unchanged, the section 7 expectation
  matches. With the SER-corrected g (labelled sensitivity) 1375 K becomes `stable_outside_band` (d_band -0.2545), so the
  section 7 expectation would not match under that axis. Nd2Fe14B (frozen 78-survivor report only): mask 800 to 1375 K
  (all 78 combinations at or below 0.50 there, all above at 1450 K), slope +9.1900 against the limit 8.0,
  `dft_unreliable` by `slope_drift_anomaly`, as in Phase 1. The fractions of the 8 fallback combinations refer to an
  equilibrium without BCC_4SL (provenance note in the report; no new flag). No label, class rule, engine gate,
  merge-order rule, prototype filter, unit, engine rules version, stored Stage 5 value or frozen file changed.
* 1.1 addendum (2026-12-02, display): liquid-fraction note in the screening output (`liquid_display.py`), read from the hashed
  records of Step C2; display only; no label, class rule, engine gate, merge-order rule, prototype filter, unit, engine rules
  version, stored Stage 5 value or frozen file changed.
* 1.1 addendum (2026-12-02, database): migration 014 stores the hashed liquid-fraction records; display and records unchanged;
  no label, class rule, engine gate, unit, stored Stage 5 value or frozen file changed.
* 1.1 addendum (2026-12-02, Phase 2 candidates): Steps C6 to C7b, PRs #92, #95 to #98 (merge commits f574574, 8718369,
  f785f45, e565112, 3e79b5a); no new contract version, frozen Phase 1 and Phase 1b files unchanged. (a) PR #92: record of
  the Nd2Fe14B SISSO rerun of 27 Nov (reproduces the stored 23 Nov report); record only. (b) C6 and C6b
  (`stage_five/contract_v2/phase2/`): read-only inventory of the candidate systems and the binary-compound manifest (300 K
  lineage consensus, built without Materials Project data). (c) Candidate freeze: tag `contract-v2.1-phase2-candidates`
  (ecf4269), eight candidates C1 to C8, fixed before any classification. (d) Manifest amendment (95d4914): the manifest
  built on the desktop (Linux x86_64) is primary, the manifest pinned by the frozen candidate file (Mac) is the replicate;
  the membership of the two is identical, the differences are ordered-phase clusters (ordered/disordered label ties
  |dG| <= 1 J/mol make ensembles machine-dependent). (e) C7a: per-candidate inputs runner `run_inputs.py`. (f) C7b: hull
  audit (`hull_audit.py`) and classification runner (`run_classify.py`): per system and pair a manifest compound is
  matched to the Materials Project binary entries with x in [x_lo - 0.02, x_hi + 0.02], present if at least one entry,
  E_hull the lowest among them, audit value the maximum over present compounds in kJ per mol of atoms; the frozen
  reference module classifies; the runner stops (exit 3) on a hash, release or manifest difference, a Materials Project
  field in the manifest, a membership difference, a regression failure or a failed Materials Project pair. Results
  (desktop, commit 2da0401): C1 `stable_outside_band` (`low_indicative`; flags `hull_fidelity_missing_phase`,
  `offset_unchecked`), C2, C4, C5, C7 `dft_unreliable`, C3, C6, C8 `ensemble_unreliable`. Mac replicate (commit
  0a965a2): C1 and C5 stop at G_CAL; C2, C4 and C7 have the same verdict, confidence and flags as the desktop (C2
  numerically identical; C4 and C7 differ numerically: the CALPHAD band by up to 0.16 kJ/mol-atom in C4 and 0.02
  kJ/mol-atom in C7, d_band in C4 by up to 0.02 kJ/mol-atom and in C7 not at all, the OLS slope by up to 0.08
  J/mol-atom/K); no class. Documented limits: the lowest-E_hull
  rule can mask a failing compound, the matching window is boundary sensitive. No label, class rule, engine gate,
  threshold, unit, engine rules version, stored Stage 5 value or frozen file changed.
* 1.1 addendum (2026-12-03, funnel card): Step C', PRs #100 and #101 (merge commits e802dff, ffdbed8); no new contract
  version, frozen Phase 1, Phase 1b and Phase 2 candidate files unchanged. (a) PR #100
  (`stage_five/contract_v2/phase2/funnel_card/`): `funnel_card.py`, a read-only formatter (Python standard library only)
  that builds one card per Phase 2 candidate C1 to C8 from the committed C7b outputs (`classify_<id>.json`,
  `hull_audit_<id>.json`), the candidate file and the provenance files. It copies verdicts, confidence, flags, numbers
  and hashes and computes none; a value that is not stored prints `not in the stored results`; a hash mismatch or a
  missing key stops that candidate's card (exit code 3). It imports no frozen module, no pycalphad and no numpy, and uses
  no database, network or Materials Project key. With README, tests and the Phase 1 guard records under `runs/`.
  (b) PR #101: the generated cards `funnel_card/out/funnel_cards.md` and `funnel_cards.html`, built from the desktop
  outputs (environment of record) with the Mac replicate as one labelled line per card; the sentence "Environment
  dependent" appears for C1 and C5 only (pass versus stop). The offset gate is shown as unchecked, the Track B and ledger
  gates as not run, and the RAG advisor as optional and not wired. No label, class rule, engine gate, threshold, unit,
  engine rules version, stored Stage 5 value or frozen file changed.
