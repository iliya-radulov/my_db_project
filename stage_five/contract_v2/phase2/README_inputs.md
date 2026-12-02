# stage_five/contract_v2/phase2: step C7a, per-candidate inputs runner

New files only (`run_inputs.py`, this file, `tests/test_run_inputs.py`, guard outputs under `runs/`); no existing file is edited. The runner **classifies nothing and writes no verdict, flag or class** (that is C7b); it produces the inputs the frozen contract needs for the 8 Phase 2 candidates of `PHASE2_CANDIDATES_20261202.json`:
the CALPHAD ensemble report (Gate 3), the hashed liquid-fraction record and the SISSO screen of the Materials Project entry named in the JSON, plus a small provenance file. No database access; nothing is written to schema `alloy_lab`. It runs on the author's desktop (TDB folder and MP key are local). **The output of the real run is not part of the pull request**; the author runs it, removes local paths from the outputs and commits them by hand.

```
python -I -B stage_five/contract_v2/phase2/run_inputs.py --dry-run [--only C3] [--workers N] [--tdb-dir DIR] [--sec-per-combination S]
python -I -B stage_five/contract_v2/phase2/run_inputs.py [--only C3] [--resume] [--workers N] [--tdb-dir DIR]
```
Outputs go to `stage_five/contract_v2/phase2/runs/<id>/`: `ensemble_<id>.json`, `liquid_fraction_<id>.json` (the `{"payload","payload_sha256","meta"}` record of `liquid_fraction.make_record`), `screen_<id>.json`, `inputs_<id>.json`.

## Gates (nothing is written if one fails; exit code 3)
1. **Fixed inputs, hash-checked first:** the candidate JSON and `.md` (frozen sha256 in the code, also compared with `PHASE2_CANDIDATES_FREEZE.sha256`), the four files pinned inside the JSON (inventory and binary manifest, `.md` and `.json`), the frozen contract files of `CONTRACT_V2_1_FREEZE.sha256`, and for C2 the stored ensemble report, its liquid-fraction record (file hash, payload hash, `verify_record`) and `stage_five/ndfeb_sisso.json`; the engine rules version and the grid must equal the JSON's.
2. **TDB files:** before any equilibrium, the engine's own audit (`audit_binary_candidates`, JSON merge-priority order) is run per candidate and every accepted file is hashed and compared with `INVENTORY_20261202.json` (per system, per pair); a different list or hash stops.
3. **Materials Project release:** read once from the client before the first write; a release different from the JSON (`2026.09.28`) is a deviation: the run stops and reports. A different client version is only recorded. The key is never printed, logged or stored (error texts are scrubbed; every write refuses a text that contains it).

## Per candidate (each independent; one failure does not stop the others)
- **Spec:** `compute_spec_sha256(order, stoichiometry, grid)` of the engine; the engine's report must carry the same hash. **C2 is never recomputed:** its stored report, record and `ndfeb_sisso.json` are referenced by hash (outcome `reused_stored`).
- **Ensemble:** `run_binary_ensemble(elements=<JSON order>, fractions=<JSON stoichiometry>, temperatures=<JSON grid>, ...)`. No survivors is a RESULT (`no_survivors`): the candidate goes no further and is never rerun with other settings.
- **Liquid fractions:** `liquid_fraction.evaluate_report(..., allow_fallback=True)` as in C2 / Phase 1b; fallback counts and dropped phases are stored.
- **Screen:** the existing screen builder `screen_ternary.screen_ternary` (exact matches only) is given the already computed report, so the ensemble is not computed twice and the builder refuses a merge-priority order different from the JSON's. The named `mp_id` is selected from its candidates (other polymorphs at the same composition are not stored). Per temperature: raw `dGf_sisso_kJ` (primary), SER-corrected value (sensitivity), threshold p05 / median / p95, plus the screen's own rows; `scope` is `target` (exact match, delta_x <= 5e-4), `prototype_only` or `none`; `proxy_only` is never assigned by the runner (it needs a decision of the author). E_hull, space group, MP release, and the atom count of the candidate file.
- **Provenance** `inputs_<id>.json`: candidate id, spec hash, hashes of ensemble report / liquid record / screen file, pycalphad, engine and MP versions, counts, the engine's G1/G2 as it states them, runtime, scope, outcome (`complete`, `no_survivors`, `reused_stored`, `failed`), per-step status and error text.

## Running again
Without `--resume` an existing `inputs_<id>.json` is never overwritten. With `--resume` a candidate whose outcome is a result and whose recorded hashes match is skipped; a failed one (software fault), one with an altered file, or one with a changed spec hash is run again with the same settings. A failing gate or an empty ensemble is a result.

## Dry run
Hash-checks everything, then lists per candidate the spec hash and the number of combinations the engine would evaluate (from the audit, no equilibrium) and a runtime estimate, and writes nothing. The estimate is `combinations x --sec-per-combination / workers` with an ASSUMED default of 6 s (no timing exists in the repository; set it from your own timings). More than 3000 combinations or an estimate above 12 hours per candidate prints a STOP line and exits with code 4: report to the author, do not run.

Exit codes: 0 ok, 1 a candidate failed, 2 usage, 3 a gate stopped the run, 4 dry-run limits exceeded.
