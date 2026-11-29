# WP4b — Pre-registration (FROZEN v1.0, 16 Nov 2026, approved by the user 13:59 Berlin) — nothing run at the time of freezing

**Status.** Frozen. From here, changes only as dated amendments at the end. The descriptor had not been computed for the x series at the time of freezing. The dark-phase data **have** been seen (13 Nov pilot), so this pre-registers the descriptor side only, not a blind test. That is a stated limit.

**Decisions taken by the user at freezing (16 Nov, 13:59):**
1. Thresholds kept as drafted: pass ρ ≤ −0.5 (with p ≤ 0.05 and ≥ 16/20 band agreement); inconclusive −0.5 < ρ < −0.3; fail ρ ≥ −0.3. Reasoning: 15 points, 5 compositions × 3 temperatures, not independent, so a moderate correlation is already a strong signal; the prior (section 6) is a weak relationship, so −0.5 demands a clear signal; −0.6 would make almost everything inconclusive, −0.3 would accept visually weak correlations.
2. 1200 °C, x = 1.8 stays in the primary set (all 15), flagged for pores; sensitivity run without it (14 points); both results recorded and reported. Reason: the pores are real but it is a legitimate measurement under the same protocol; dropping it a priori removes a high-temperature condition from a small set.
3. Primary descriptor: D from the self-contained Feng TDB (faithful reconstruction of Table 5; the published assessment is what is tested). The 20-combination merged-binary band is a robustness check only (sign agreement in ≥ 16/20), not the primary, otherwise the test becomes an ensemble exercise. ΔG_f(τ1) vs SER is secondary and descriptive.

## 1. Question
Does a CALPHAD-based descriptor of 1:13 phase stability, computed from the La–Fe–Si model (Feng 2023 Table 5, corrected, step 2 and 3 notes) with no fitting to this data, rank-correlate with the dark-phase (non-1:13) area fraction measured in the 13 Nov microstructure pilot?

## 2. Data entering the test (fixed now)
- **Primary set:** `141118` temperature series, LaFe₁₃₋ₓSiₓ, x = 1.2, 1.4, 1.6, 1.8, 2.0; 1050, 1150, 1200 °C; 12 h; 15 kV, 2000×. 15 conditions, each = mean of field A and field B dark-phase area at k = 4. Cast from the 14 Nov batch (nominal La 1.10; user, 16 Nov).
- **Held-out secondary set:** `141209`, 1150 °C, 12 h, nominal La 1.07, 30 kV; 5 conditions (field A only). Different batch and imaging, so used only as a replicate check, never pooled with the primary set.
- **Excluded, reason stated:** the 1100 °C point (the Temperature-deck slides are 24 h images; the 12 h value comes from the 30 kV time series, which did not reproduce between fields) and the whole time series. The 1200 °C, x = 1.8 value has pores 3.8/7.1 % and is kept but flagged (sensitivity: rerun without it).
- Composition for the descriptor: La₁/₁₄ Fe₍₁₃₋ₓ₎/₁₄ Siₓ/₁₄ (stoichiometric 1:13; nominal La excess not an input; assumption that evaporation removes the excess is the user's, not measured).

## 3. Descriptor (fixed now)
- **Primary:** driving force D(x,T) = [G(competing assemblage, τ1/τ2 suspended) − G(τ1)] at frozen composition, kJ/mol-atom, from the self-contained `LaFeSi_feng2023.tdb` (Fe-substitution included). T = 1323, 1423, 1473 K. Prediction: larger D means more stable 1:13, hence **less** dark phase.
- **Robustness band:** the same D from the 20 merged-binary combinations (FeLa × LaSi × FeSi, `build_merged_tdb_fixed.py`). Reported, not used to choose.
- **Secondary (descriptive only, no pass/fail):** ΔG_f(τ1) versus SER.
- Not used: τ3–τ6 (not reconstructable), B2/D03 (intentionally dropped; exception to edge-check rule v3, reason: Table 5 bcc Fe–Si differs from Cui and the ordered phases are not reconstructable from the paper; stated as a limit: bcc ordering competes with τ1 on the Fe-rich side and is absent).

## 4. Gate before the test
If the primary D varies across the 15 conditions by less than 0.05 kJ/mol-atom (peak to peak) or does not separate the five x values at any one T, the test is **not run**; result recorded as "descriptor cannot discriminate".

## 5. Test and thresholds
- Statistic: Spearman ρ between D and dark-phase area over the 15 primary conditions.
- Null: 100,000 permutations of dark-phase values over the 15 conditions (one-sided, H1: ρ < 0). Note the 15 points are 5 compositions × 3 temperatures, not independent.
- **Pass:** ρ ≤ −0.5, permutation p ≤ 0.05, and sign of ρ negative in at least 16 of the 20 band combinations.
- **Inconclusive:** −0.5 < ρ < −0.3, or pass on primary but fewer than 16/20 band combinations.
- **Fail:** ρ ≥ −0.3. A fail is recorded as a result and goes in the ledger.
- Also reported, not decisive: within-T and within-x Spearman (n = 3 and 5, too small for p-values); secondary set (5 points) as direction check; rerun without the flagged point.

## 6. Prior expectation (written before computing)
Probably weak. The dark phase is non-monotonic in x (e.g. 1150 °C: 16–18, 0.15, 10–11, 0.05–0.2, 6–7 %) and the low-T side is kinetic (dendritic α-Fe still dissolving), which a thermodynamic D cannot represent; a smooth D in x will not reproduce the zigzag. A pass would mostly mean a T trend; a fail is the expected outcome and is informative about the limit of a binary-only descriptor, not a failure of the method.

## 7. Limits (stated first)
One or two fields (about 55 × 37 µm) per condition, no replicate samples; threshold choice shifts absolute areas about 2× (ordering stable); area fraction ≠ volume fraction; dark phase identity unconfirmed (not shown to be α-Fe); La content assumed stoichiometric; nominal La differs between batches (1.10 vs 1.07); x = 1.6 at 1150 °C is dirty in `141118` and clean in `141209`, cause unresolved (decomposition vs batch); data seen before registration.

## 8. Outputs
Result note `WP4b_Result_<date>.md`, script, CSV of D per condition and combination, ledger entry (WP6), no change to this document after freeze.
