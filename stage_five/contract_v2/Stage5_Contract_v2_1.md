# Stage 5 Screening Contract v2.1: frozen for Phase 1 (30 Nov 2026)

**Status:** frozen for Phase 1 (implementation and replay only) from the moment the author records the SHA-256 of this file in the manifest (section 9). Decisions D1–D9 accepted by the author on 30 Nov 2026. **Not frozen for any campaign:** the candidate list does not exist yet. Supersedes the v2.0 text of 30 Nov (08:36), which was never frozen.
**Relation to earlier versions:** Stage 5 Technical Note v1.1 (`v5.0-stage5`, `CONTRACT.md` 1.0/1.1, doi:10.5281/zenodo.24633281) and the Protocol Paper v1.1 stay as they are. This contract is a **new, additive version**: new files, new label names, no edit of any frozen file. Results are always labelled with the contract version that produced them.
**Source used for the DFT-fidelity part:** J. C. Ejeka, *Can Public DFT Databases Guide Composition Selection for Metastable Magnets?* (manuscript dated 23 Oct 2026; data and code: doi:10.5281/zenodo.23456632, v0.1.0, data CC BY 4.0, code MIT). Numbers below are taken from its Tables III, IV and V (read 30 Nov).
**Units:** kJ mol⁻¹ atom⁻¹ relative to SGTE SER unless stated; 1 eV/atom = 96.485 kJ mol⁻¹ atom⁻¹; 10 meV/atom = 0.965 kJ mol⁻¹ atom⁻¹.

---

## 0. What this contract is, and is not

It is a **screening design**: it fixes what is computed, in which order, what blocks a verdict, and what is stored. It is **not a validated predictor**.

- There is no independent set of formable and non-formable phases on which it could be validated. In Ejeka's curated table only **one** of 30 scored observations is a non-formation (bulk SmFe₁₂ by melt spinning), so specificity cannot be measured from it.
- Several thresholds were set **after** seeing the calibration or Nd₂Fe₁₄B (table in section 2). By the project rule, a rule written after a result is a sensitivity result. They are defaults, not findings.
- The benchmark rows of section 7 are **expected outcomes, not computed ones**, except where stated. In particular `g_comp_dft` (the binary-only DFT+SISSO hull at the target composition) does not exist anywhere in the project yet.

## 1. Design principle

The Stage 5 calibration (27 Nov) gave a mean absolute error of the SISSO term of 3.7 kJ (about 38 meV/atom) over 800–1600 K. Three facts about that number: it is a **mean absolute error, not a standard deviation** (the symbol σ_SISSO is kept for continuity); it is **pulled up by one compound** (CoSi, MAE 10.96; without CoSi the mean is 2.81; the median over the nine compounds is 3.20); and it describes nine stoichiometric binaries against one CALPHAD assessment each.

Adding it to a kinetic ceiling gives ΔG_kin + σ = 6.7 / 7.7 / 10.7 kJ (69 / 80 / 111 meV) for rapid solidification / mechanical alloying / thin film. Ejeka's primary window is 50 meV (4.8 kJ), and at that window Materials Project, OQMD and Alexandria accept equilibrium Sm₂Fe₁₇, metastable TbCu₇ SmFe₉ and non-formable SmFe₁₂ alike (spread 3.8–4.4 meV). A single combined cutoff of 70–110 meV is therefore a stronger version of the failure he demonstrates, and this contract does not build one.

Keeping ΔG_kin and σ in **separate fields** is only bookkeeping. What actually protects against the flat-cutoff failure is (a) the DFT-fidelity gate (G_DFT), (b) the polymorph-discrimination flag, and (c) the confidence tier. Note also that ΔG_kin = 3.0 kJ (31 meV) is itself about eight times Ejeka's observed spread, so if DFT passes the gate the kinetic window is an unanchored default. Every stored row therefore carries `d_band` itself, never only a class, and a sensitivity table (section 8) shows how classes move with ΔG_kin.

Four orthogonal layers, all stored explicitly: (1) pre-comparison gates, (2) per-temperature band-edge classification, (3) confidence tier, (4) processing-window filter.

## 2. Parameters and where each value comes from (locked decision C2-2)

**Locked decision C2-2 (frozen parameter table).** The values in the table below are fixed for the duration of the campaign and may not be altered without a new dated contract version. Every pass, fail and blocked outcome written to the append-only ledger carries the parameter-table hash. (C2-1, strict blocking, is in section 3; the two decisions are numbered symmetrically.)

| Parameter | Value | Origin | Status |
|---|---:|---|---|
| ΔG_kin equilibrium_anneal | 0.0 | definition (pure band comparison) | definition |
| ΔG_kin rapid_solidification | 3.0 | engineering default ("tighter than 50 meV") | default, no data |
| ΔG_kin mechanical_alloying | 4.0 | engineering default | default, no data |
| ΔG_kin thin_film_epitaxy | 7.0 | engineering default; **no processing window defined, not in first campaign** | default, no data |
| σ_SISSO | 3.7 | mean MAE of the pre-registered 27 Nov calibration (nine compounds) | data-based, in-sample, outlier-driven |
| τ_fid | 1.0 | Ejeka's 10 meV hull tolerance | literature default |
| τ_disc | 1.0 | Ejeka's order-of-magnitude argument (spread vs DFT error); no polymorph error measured by us | literature default, unmeasured |
| τ_off | 3.0 | set after the calibration (mean residual at 800 K = 2.8) | **post-hoc** |
| τ_slope | 8.0 | set after seeing Nd₂Fe₁₄B (+14.9); the calibration set has slopes −7.3…+11.9 | **post-hoc** |
| min_contiguous_pts | 2 | engineering default | default |
| MAX_SOLID_LIQUID_FRAC | 0.50 | engineering default (display default of v1.1) | default |
| mechanical-alloying window | 800–1100 K, f_L = 0 | engineering default | default |
| rapid-solidification retention window | 800–1000 K, f_L = 0 | engineering default | default |
| slope min. points | 3 | needed for a least-squares slope | definition |

Parameter-table hash (draft values; computed by `stage5_contract_v2_1_ref.py`): `30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c`. It covers **parameters only**; the contract text and the code are hashed separately (section 9).

## 3. Layer 1: gates (evaluated before any class)

**G_CAL (carried from v1.1; engineering defaults, not pre-registered values).** G1: at least 25 % of the binary combinations survive Edge-Check Rule v2. G2: at least two surviving lineages per edge. Failure: `ensemble_unreliable`, no class, no margin. Non-fatal: `band_collapsed` when p95 − p05 < 0.05 ("no scatter available", never "high confidence").

**G_STRUCT (v1.1 plus disordered proxy).** No entry passes the prototype filter: `no_dft_entry`. MP/SISSO step fails: `sisso_unavailable`. Otherwise one scope: `target` (exact match, Δx ≤ 5·10⁻⁴); `proxy_only` (disordered target represented by the lower convex envelope of ordered relatives, Ejeka Eq. 6, with the ideal-entropy bracket [g − T·S_conf, g]; T·S_conf is an upper bound, never silently subtracted); `prototype_only` (nearest prototype, band re-evaluated at the prototype composition as in Stage 5 v1.1 decision 1; the target row stays `prototype_indicative_only`).

**G_DFT (new).** Computed once per candidate:
1. **Hull fidelity.** `max E_hull^DFT` over the experimentally established binary compounds on the three edges that are **stable at low or room temperature** (phases that exist only at high temperature are not used for this audit, because a 0 K hull cannot be expected to reproduce them) **and present in the DFT database**. If > τ_fid: `dft_hull_fidelity_fail` (blocking). If an established binary is **absent** from the database (Ejeka's Table III: no SmFe₃ entry in JARVIS-DFT): the maximum is taken over the present entries and the flag `hull_fidelity_missing_phase` is raised; it is **non-blocking** and caps the confidence at `low_indicative`. If no established binary is present at all, or the audit was not done: `hull_fidelity_unchecked` (not a pass; same cap). *Reasoning for non-blocking (decision D9):* the present entries are still tested and a failure among them blocks; the offset gate (`dft_offset_high`) still sees an incomplete hull through b_sys; blocking on absence would penalise a database for a phase that may not belong to the candidate's competing assemblage. The cost is that a missing phase can lower, but never raise, the confidence.
2. **Cross-engine decomposition** at (x_eval, T), exact algebra, no fitting: `g − p50 = (g − g_comp) + (g_comp − p50)`, i.e. margin_med = margin_rel + b_sys, with g_comp the binary-only convex hull inside the same DFT+SISSO database. `dft_offset_high` if |b_sys| > τ_off at **any** valid temperature (unchanged from v2.0). If g_comp was not computed: `offset_unchecked`.
3. **Slope drift.** Ordinary least-squares slope of (g − p50) against T over **all solid-state points** (f_L ≤ 0.50) of the grid, at least 3 points. `slope_drift_anomaly` if |slope| > τ_slope (8.0 J mol⁻¹ atom⁻¹ K⁻¹). Fewer than 3 points: `slope_unchecked`. (The +14.92 of Nd₂Fe₁₄B is an OLS slope over all eight grid temperatures, 800–1600 K; under the mask it is a slope over 800–1375 K and has to be recomputed. The interpretation "magnetic drift" is a post-hoc hypothesis, n = 2 vs 7, not a finding.)
4. **Flat landscape.** If competing structure families exist near x_eval and max − min of their g < τ_disc: `dft_flat_landscape`. If none exist: not applicable.

**Locked decision C2-1 (strict blocking).** `dft_hull_fidelity_fail`, `dft_offset_high` and `slope_drift_anomaly` are hard blocks: verdict `dft_unreliable`, confidence `blocked`, no class. All raw numbers (margin_med, margin_rel, b_sys, d_band per temperature) are stored. In addition the **shadow verdict** (what the candidate would have received without the block) is stored in a separate field, labelled diagnostic, never reported as a result. Softening a flag may be reconsidered only after the campaign's statistics exist, and only by a new contract version.

*Naming:* this decision (C2-1) and the parameter-table decision (C2-2, section 2) were called "Locked Decision 1/2" in v2.0. The Stage 5 note already has a Locked Decision 1 (prototype margin at the prototype's own composition), so they are renamed C2-1 and C2-2.

## 4. Layer 2: per-temperature classification

d_band(T) = g − p05 if g < p05 (negative); 0 if p05 ≤ g ≤ p95; g − p95 if g > p95. d_band^conf is the same with g − T·S_conf^ideal (disordered phases only).

| Verdict (v2.1) | Rule | v1.1 label |
|---|---|---|
| `stable_outside_band` | d_band < 0 | `stable_across_band` |
| `borderline_within_band` | d_band = 0 | `borderline_within_band` |
| `metastable_within_window` | 0 < d_band ≤ ΔG_kin (or d_band^conf ≤ ΔG_kin, flag `entropy_assisted`) | no equivalent |
| `unstable_outside_window` | otherwise | `metastable_above_band` when route = `equilibrium_anneal` |

The v1.1 label `metastable_above_band` means "above p95" at any distance, and the v2 word "metastable" means "above p95 but within the kinetic ceiling". Ledger rows must carry the contract version so the two uses are never mixed. Gate and stop labels (`ensemble_unreliable`, `sisso_unavailable`, `no_dft_entry`, `prototype_indicative_only`) are unchanged; new: `dft_unreliable`, `no_valid_processing_window`.

**Verdict order** (used wherever "weaker of" or "better than" appears): `stable_outside_band` > `metastable_within_window` > `borderline_within_band` > `unstable_outside_window`.

Route ceilings ΔG_kin: section 2. Diagnostic only: when competing families exist, also store Δ_poly(T) = g − min g_c (Ejeka's rule 2, ranking against competitors in the same database). It does not change a class in this contract (open decision D8).

## 5. Layer 3: confidence tier

| Tier | Condition |
|---|---|
| `high` | scope = target; no gate flag; no `band_collapsed`, `dft_flat_landscape`, `hull_fidelity_missing_phase`, `*_unchecked`; not entropy-assisted; clearance beyond σ_SISSO (d_band < −σ for stable; d_band > ΔG_kin + σ for unstable) |
| `moderate` | scope = target, verdict outside the band, clearance within σ, or `entropy_assisted`, or any metastable verdict |
| `low_indicative` | scope `prototype_only` / `proxy_only`; or `borderline_within_band`; or `band_collapsed`, `dft_flat_landscape`, or any `*_unchecked` flag, or `hull_fidelity_missing_phase`; or `narrow_window` |
| `blocked` | any hard stop or block |

**Precedence (weakest to strongest): `blocked` < `low_indicative` < `moderate` < `high`.** **Run-level confidence is the weakest confidence among the temperatures that support the run-level verdict** (v2.0 took the most favourable temperature); "weakest" is the lowest in this order. A gate that was not run (`*_unchecked`), or that saw an incomplete hull, cannot support more than `low_indicative`.

*Note:* the sign-agreement condition between margin_med and margin_rel of v2.0 is kept in the code but cannot trigger while τ_off (3.0) < σ_SISSO (3.7): a disagreement with |d_band| beyond σ would need |b_sys| > 3.7 and is blocked first.

## 6. Layer 4: processing window and aggregation

Valid temperatures (grid 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K), f_L = median CALPHAD liquid fraction:
- `equilibrium_anneal`: every grid point with f_L ≤ 0.50 (no extra temperature cut; for Nd₂Fe₁₄B this is 800–1375 K).
- `mechanical_alloying`: 800 ≤ T ≤ 1100 K with f_L = 0.
- `rapid_solidification`: two parts, evaluated separately.
  1. **Freeze point.** T_freeze is the highest grid temperature with f_L ≤ 0.50. It is **one grid point and is evaluated as a single point**: the contiguous-window rule does not apply to it, and it is never counted as consecutive with the retention points (800–1000 K and 1375 K are not neighbours).
  2. **Retention window.** The grid points with 800 ≤ T ≤ 1000 K and f_L = 0 (on the present grid: 800 and 1000 K, at most two points). The contiguous-window rule (min_contiguous_pts = 2) applies here, so **both** 800 K and 1000 K must be solid (f_L = 0) and satisfy the condition. If only one of them is a retention point, the retention part can reach at most `borderline_within_band` with flag `narrow_window`. No retention point at all: `no_valid_processing_window`.
  The run-level verdict is the **weaker** of the two parts, in the verdict order of section 4 (a freeze point above the ceiling, `unstable_outside_window`, makes the run unstable whatever the retention window says).
- `thin_film_epitaxy`: not defined; not in the first campaign.
- Empty set: `no_valid_processing_window`, confidence `blocked`.

Contiguous-window rule: `stable_outside_band` (or `metastable_within_window` on non-equilibrium routes) must hold at ≥ 2 consecutive valid grid points; otherwise the run-level class becomes `borderline_within_band` with flag `narrow_window` when at least one point was better than borderline. For `prototype_only` scope the target verdict is `prototype_indicative_only` and the class is stored as `verdict_at_eval_comp`.

## 7. Benchmarks (expected, not yet computed)

| Case | Route | Expected | What exists today |
|---|---|---|---|
| LaFe₉Si₄ (mp-662529) for La₇.₁Fe₈₂.₁Si₁₀.₈ | equilibrium_anneal | prototype scope; class at the prototype `stable_outside_band` to 1300 K, borderline from 1375 K; `low_indicative` | v1.1 note Table 3: g = −37.68, band [−35.06, −31.21] at 800 K, so d_band = −2.62 (checked by a test). G_DFT not computed (no g_comp). |
| LaFe₉ (ungrouped) | equilibrium_anneal | `unstable_outside_window` | v1.1 note: g = +14.5, median −1.77, so margin_med = +16.3. **+16.3 is the margin to the median, not d_band** (v2.0 mislabelled it); d_band needs p95 at that composition. |
| Nd₂Fe₁₄B (mp-5182) | equilibrium_anneal | `dft_unreliable` by `slope_drift_anomaly` **if** the OLS slope over 800–1375 K stays above 8 | Only endpoints stored in the note (margin +5.79 at 800 K, +17.93 at 1600 K; slope +14.92 over eight points). Must be replayed from the stored 23 Nov values; the result is reported whatever it is. This case also set τ_slope, so it is not a test. |
| TbCu₇ SmFe₉ (MP / OQMD / Alexandria / JARVIS) | rapid_solidification | `dft_unreliable` (`dft_hull_fidelity_fail`; `dft_flat_landscape` for the first three) | Gate-only replay possible from Ejeka's tables (acceptance test C2). No Sm–Fe CALPHAD band is involved. |
| SmFe₉ vs SmFe₁₂ given hull-faithful DFT | rapid_solidification | metastable vs unstable | **Hypothetical.** No such DFT database exists in the tables; n = 1 negative. Not a test. |
| Ni–Mn–Sn, Cr–Fe–Ni (Protocol Paper) | equilibrium_anneal | `ensemble_unreliable` | Protocol Paper v1.1. |

## 8. Reporting rules

Every ledger row stores: contract version, parameter-table hash, route, scope, all flags, per-temperature d_band, margin_med, margin_rel, b_sys, verdict, confidence, and the shadow verdict (blocked rows). Every campaign report adds a **sensitivity table**: run-level verdicts recomputed at ΔG_kin × {0.5, 1, 1.5}, labelled sensitivity, not result. The campaign report also states the **block rate** (share of candidates `dft_unreliable`) and the share carrying `*_unchecked` flags.

## 9. Acceptance tests and freeze

**Tests the contract must pass before it is frozen (defined now, before any real computation):**
- **C1** Synthetic unit tests (`test_contract_v2_1.py`, 24 tests): all gates, masks, contiguity rule, weakest-point confidence, shadow verdict, thin-film rejection. Draft status: pass.
- **C2** Ejeka gate replay (data from the paper, no calculation of ours): `dft_hull_fidelity_fail` for MP, OQMD, Alexandria and JARVIS (max E_hull of Sm₂Fe₁₇/SmFe₂: 22.9, 23.0, 22.9, 51.9 meV, all above 10.4); `dft_flat_landscape` for MP, OQMD, Alexandria (spread 4.4, 3.9, 3.8 meV) and **not** for JARVIS (208.9 meV); `hull_fidelity_missing_phase` for JARVIS only (no SmFe₃ entry). Draft status: pass (included in C1). If this failed, the gate definitions would be wrong.
- **C3** Replay of our own stored values (Phase 1, needs the 23 Nov Nd₂Fe₁₄B values and the frozen LaFe₉Si₄ export): reproduce d_band for LaFe₉Si₄ and the masked slope for Nd₂Fe₁₄B. Reported whatever the outcome.

**Recorded before the campaign (expectation, not a result):**
- **C4** In the calibration set 2 of 9 compounds (Fe₃Si +11.87, Fe₂B +10.37, both magnetic) have a slope above 8, and 4 of 9 (Fe₃Si, CoSi, YAl₂, Mg₂Si) have a mean residual at 800 K above 3.0 (compound residuals, not b_sys). A substantial share of candidates, possibly around half, may therefore be `dft_unreliable`. That is accepted by decision C2-1; the block rate is reported, nothing is softened during the campaign.

**Not claimed (C5):** discrimination between formable and non-formable phases; any statement about phases outside the tested chemistry; any physical reading of the slope flag.

**Campaign candidates:** not defined yet. A separate file (candidates, routes, MP release, assessments used) is frozen with its own hash before Phase 2. This contract can be frozen without it only for Phase 1 (implementation and replay).

**Freeze (author's act on the Mac, nothing else counts):** `shasum -a 256` of this file, `stage5_contract_v2_1_ref.py` and `test_contract_v2_1.py` into a manifest; commit; tag. The manifest lives outside this file. Claude Code never edits the three files after the freeze and writes only to a new folder (e.g. `stage_five/contract_v2/`); a before/after hash script over all frozen v1.x files must pass at the end of every run.

## 10. Decisions (all accepted by the author, 30 Nov 2026)

| # | Decision | Recommended |
|---|---|---|
| D1 | Keep strict blocking (C2-1) and store the shadow verdict | yes |
| D2 | Offset rule stays "any valid point" (as v2.0) | yes |
| D3 | `thin_film_epitaxy` out of the first campaign (no window defined) | yes |
| D4 | Missing audit (`*_unchecked`) caps confidence at `low_indicative` | yes |
| D5 | Slope = OLS over all solid-state points, minimum 3 | yes |
| D6 | Rename "Locked Decision 1/2" to C2-1 (strict blocking, §3) and C2-2 (parameter table, §2) | accepted |
| D7 | Sensitivity table for ΔG_kin (×0.5, ×1, ×1.5) in every campaign report | yes |
| D8 | Δ_poly stays a diagnostic (Ejeka's rule 2 not promoted to a rule) | yes (accepted: promoting it now would add another uncalibrated cutoff) |
| D9 | An established binary missing from the DFT database: max over present entries, flag `hull_fidelity_missing_phase`, **non-blocking**, confidence capped at `low_indicative` | accepted by the author, 30 Nov 09:29 |

## 11. Changes against v2.0 (30 Nov, 08:36)

| Change | Why |
|---|---|
| Locked decisions renamed C2-1/C2-2 | name clash with Stage 5 note decision 1 |
| Provenance column for every parameter; "magnetic" drift called a hypothesis | thresholds τ_off, τ_slope were set after the data; the benchmark was also the calibration case |
| §0 non-claims, C1–C5, block-rate expectation | v2.0 had no way to fail |
| Run-level confidence = weakest supporting point | v2.0 used the best temperature |
| Slope by OLS over solid points (was: end points) | matches how +14.92 was computed; end points are noisy |
| Layer 4 windows made exact (mechanical alloying 800–1100 K, rapid freeze + retention, no extra T cut for anneal); code now agrees with text | v2.0 code used 800–1400 K for all routes and did not implement T_freeze |
| `*_unchecked` flags | v2.0 silently skipped a missing audit |
| `thin_film_epitaxy` removed from the campaign | no window defined |
| Shadow verdict stored for blocked rows | allows a later review of C2-1 without recomputing |
| LaFe₉ "+16.3" relabelled margin_med; benchmark rows marked expected | it is not d_band; g_comp does not exist yet |
| Ejeka's numbers checked against his Tables III–V: Sm₂Fe₁₇ 19.4–22.9 meV is MP/OQMD/Alexandria, 51.9 is JARVIS (consistent; my earlier remark about two ranges was wrong). Spread 3.8–4.4 meV is 0.37–0.42 kJ (v2.0 had 0.38–0.44) | verification |
| C2-2 defined explicitly (§2), symmetric with C2-1 | v2.1 draft used C2-2 without defining it |
| Rapid solidification: T_freeze evaluated as a single point; contiguity applies to the retention window only; verdict order stated; confidence precedence stated | author review, 30 Nov 09:20 |
| Missing established binary in the DFT database: new non-blocking flag (D9) | author review, 30 Nov 09:20 |
| Cross-reference in §0 corrected (benchmarks are section 7); G_DFT hull audit restricted to binaries stable at low or room temperature | author review, 30 Nov 09:29 |
| Sign-agreement condition noted as unreachable under τ_off < σ_SISSO | found while testing |

**Files frozen with this text:** `stage5_contract_v2_1_ref.py` (sha256 `8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae`), `test_contract_v2_1.py` (sha256 `04246cc0da7b3095aa6fe21f3cb8bc93c05fdd80e28bc42ea8bb5a38b9c4b07f`); the tests load the module under this name.
