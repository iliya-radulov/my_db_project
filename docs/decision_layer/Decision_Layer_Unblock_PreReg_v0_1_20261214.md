# Decision layer v0.1, unblock track: pre-registration (freeze text)

Text date: 14 Dec 2026. Ledger entry: L016 (assigned at commit). The block is frozen when it is committed; the commit hash and the sha256 of this file are recorded in ledger row L016 and in a sidecar `.sha256` file, not inside this block.
Environment of record: desktop. The Mac replicate is recorded but never feeds a prediction.
Nothing in this entry changes a confidence tier, a funnel flag or a funnel card. No result exists at the time of writing.
Origin: the author's own idea, to say something at low cost about candidates the funnel blocks on the DFT side, not only about those it passes. A colleague's earlier suggestion (game theory) led to the decision-theory framing.

## 1. Question
For each candidate that passed `G_CAL` and carries a `dft_hull_fidelity_fail` flag at the primary tolerance (window 0.02): C2, C4, C5, C7. Will an independent look-up in a second DFT database (AFLOW) leave the excess above 1.0 kJ/mol-atom (the flag stands) or bring it to 1.0 kJ/mol-atom or below (the flag clears)?
The object of the prediction is the flag, not the candidate's overall block. C2 and C4 also carry the slope flag and stay blocked by it whatever the hull audit says (StepC7b record).

## 2. Scope
In: C2 Nd2Fe14B, C4 Fe2MnAl, C5 MnNiSi, C7 MnFeP.
Out: C1 (classified; not hull-blocked); C3, C6, C8 (stopped at `G_CAL`, a calculation-side stop).

## 3. Inputs the layer may use (nothing else)
Block reason; flagged phase(s); hull excess in kJ/mol-atom from the audit (desktop); match type of each flagged phase; `G_CAL` pass.
Source: the StepC7b classification outputs and the desktop campaign report (`stage_five/contract_v2/phase2/c7b/runs_c7b/PHASE2_CAMPAIGN_REPORT.md`), not the funnel cards. The cards apply the lowest-E_hull rule and show 4.156 for C2, where the exact Nd2Fe17 entry is 31.17.
Match type, defined here: exact if the entry's composition equals the manifest centre composition of the edge (to 1e-4); neighbour if it lies inside the manifest range but off-centre.
Threshold: 1.0 kJ/mol-atom is `tau_fid` in `stage_five/contract_v2/Stage5_Contract_v2_1.md` (line 39: "Ejeka's 10 meV hull tolerance", 10 meV = 0.965 kJ; a literature default, not measured by us).
The layer must not use the experimental-status field, any Mac value, or any value from the second database before this block is frozen.

## 4. Rule (written before any AFLOW look-up for the scored phases)
Per flagged phase:
- Match type exact -> predict the flag stands.
- Match type neighbour -> predict the flag clears.
Per candidate: the flag is predicted to clear only if every scored phase is predicted to clear; otherwise it is predicted to stand.
Reason (the author's deliberate pick, not derived from a broader principle): an exact-composition excess is a statement about that phase itself; a neighbour excess may come from the matching rule, as the 4.16 vs 31.17 kJ case at C2 showed.

| Cand. | Flagged phase(s), excess (kJ/mol-atom) | Match type | Phase scored in the re-check | Predicted |
|---|---|---|---|---|
| C2 | Nd2Fe17 (mp-1510) 31.17, x 0.105263 = centre (2/19) | exact | Nd2Fe17 | stands |
| C4 | Mn4Al19 (mp-30526) 1.337, x 0.1739, centre 0.2000 | neighbour | Al4Mn (centre phase) | clears |
| C5 | Mn5Si3 (mp-1111) 5.056, x 0.3750 = centre; MnNi (mp-11500) 3.410, x 0.5000 = centre | exact; exact | Mn5Si3; MnNi | stands |
| C7 | Mn3P (mp-19884) 2.557, x 0.2500 = centre | exact | Mn3P | stands |

Only C4 is predicted to clear; C2, C5 and C7 are predicted to stand. Five phases are scored: Nd2Fe17, Al4Mn, Mn5Si3, MnNi, Mn3P.
C4 is the neighbour case, so the rule predicts "clears" and the re-check looks at the centre phase of the edge (Al4Mn), which the Materials Project set lacks (`hull_fidelity_missing_phase`). An AFLOW E_hull for Al4Mn at or below 1.0 counts as "clears"; above 1.0 counts as "stands"; no entry counts as inconclusive.
C4 caveat: the StepC7b tolerance sensitivity already shows no hull fail at windows of 0.01 or narrower, so this prediction is not independent of data we hold.
Exploratory item (no prediction, outside every tally): AFLOW's value for the flagged neighbour Mn4Al19, recorded for information only.
Values read 14 Dec from the desktop campaign report (C4, C5, C7) and the StepC7b record (C2: mp-1510, E_hull 0.323 eV = 31.17 kJ).

## 5. Scoring step (run only after the freeze)
Second database: AFLOW (AFLUX API; reachable from the desktop on 14 Dec). OQMD timed out on 14 Dec. JARVIS-DFT is not used because it employs a different functional, as far as I know.
Procedure: AFLOW returns `enthalpy_formation_atom` in eV/atom; compound strings are cell formulas (Mn2Si2, Mn8Si4) and are reduced to the primitive stoichiometry; where several entries exist at one composition, take the lowest; build the convex hull of all AFLOW entries returned for the binary; report E_hull of the lowest entry at the reduced composition in kJ/mol-atom (x 96.485).
This compares two databases' own hulls; it is not a recomputation of the original audit (whose reference is the Materials Project hull).
Score per phase: stands (excess above 1.0), clears (at or below 1.0), or inconclusive (no entry, or no comparable energy). A missing entry is inconclusive, never "stands". Inconclusive is a result and is recorded as such.
Provenance: AFLOW has no versioned snapshot. Save the raw responses, their sha256 values, the exact query URLs and the date.
Disclosure: the 14 Dec connectivity test displayed the first Mn-Si entries (Mn28Si46, Mn1Si2, Mn2Si2, Mn8Si4); none is Mn5Si3 and no energy of a scored phase was seen.

## 6. Reporting
Counts of correct, wrong and inconclusive predictions per phase (5) and per candidate (4). The report is descriptive only: no statistic, and no claim that the layer predicts anything beyond these cases. The exploratory Mn4Al19 look-up is reported separately.

## 7. What this entry is not
Not a claim that any candidate is a good material, nor that a block is wrong. It does not change a tier or a flag. It does not use experimental status; whether a compound exists is a separate literature query to the RAG advisor, logged under its own entry.

## 8. Order of work
Freeze (commit this block, open L016) -> test the formula-reduction function -> page through the AFLOW entries of each binary and save raw responses -> score -> close the ledger entry. The formula-reduction function may be tested on formula strings alone, without energies, before the freeze; nothing else touches AFLOW before it.
