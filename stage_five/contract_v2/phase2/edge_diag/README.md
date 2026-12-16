# stage_five/contract_v2/phase2/edge_diag: Fe-Si edge-check diagnosis for C1 (La-Fe-Si)

New files only (brief of 16 Dec 2026). Nothing that already exists is edited, and no frozen verdict or result changes. This is a **diagnosis**: it records, point by point, what the engine's Fe-Si edge check sees, so that the working explanation can be confirmed or rejected with evidence.

## Why
On the same frozen inputs C1 (LaFe9Si4) gives 16 of 20 surviving combinations on the desktop and 4 of 20 on the Mac (`../runs/C1/ensemble_C1.json` and `../replicate_mac_20261202/C1/ensemble_C1.json`; same pycalphad 0.11.2, same spec hash, same engine rules version). The 12 combinations that differ all fail on the Mac at `edge_check` on the Fe-Si edge (FeSi-14Yua: 2 mismatches, FeSi-17Cui: 2, FeSi-23Wit: 1; FeSi-12Ohn passes on both). The committed files give only the counts. The working explanation ("probable cause") is an ordered/disordered phase-label tie within 1 J/mol while the energy agrees.

## What it is
| File | Needs | Does |
|---|---|---|
| `edge_diag.py` | pycalphad (the engine), the TDB folder | For the 16 combinations that contain FeSi-12Ohn, FeSi-14Yua, FeSi-17Cui or FeSi-23Wit: the 30 reference points of each Fe-Si file (single file, no merge), the 30 merged points of each combination (merged exactly as the engine does), and a per-point class. |
| `edge_diag_compare.py` | nothing (pure JSON) | Compares the desktop output with the Mac output. |
| `tests/` | nothing (no pycalphad, no TDB) | Synthetic data only. |

The engine is **imported** (`general_ensemble`: `compute_binary_references`, `solve_with_fallback`, `merge_databases`, `EDGE_TEMPS`, `EDGE_XS`, `EDGE_TOL_J`, `MAX_UNVERIFIED`, `ENGINE_RULES_VERSION`); nothing is copied or re-implemented. No network, no key, no Materials Project API, no database write.

## Classes (fixed before any run)
For each of the 30 points (T in `EDGE_TEMPS`, x(Si) in `EDGE_XS`) of each combination, the merged point is compared with the reference of the combination's Fe-Si file (the engine compares each file with its own reference). dG = G_merged - G_reference, in J/mol-atom (pycalphad `GM` at N = 1, the unit `EDGE_TOL_J` is written in).

| Class | Rule |
|---|---|
| `match` | same phase set and \|dG\| <= `EDGE_TOL_J` (1.0) |
| `label_only` | phase sets differ and \|dG\| <= `EDGE_TOL_J` |
| `energy` | \|dG\| > `EDGE_TOL_J`, whatever the phase sets |
| `unverified` | the reference G or the merged G is missing |

The engine's own count is `n_mis = label_only + energy`, plus `n_unv = unverified`. The output also says whether these reproduce the `failure_reason` of the committed ensemble file on the same machine (a difference is shown, never hidden).

## Commands
The TDB folder is the one used for the C1 run: take it from the environment variable `SGTE_BINARY_DIR`, or ask the author. Do not guess it. Files are found **by name** under that folder (the run stops if a name is missing or not unique). Run from the repository root. `--out-dir` must not exist.

Desktop:
```
python -I stage_five/contract_v2/phase2/edge_diag/edge_diag.py \
  --tdb-dir "$SGTE_BINARY_DIR" \
  --ensemble stage_five/contract_v2/phase2/runs/C1/ensemble_C1.json \
  --out-dir /path/to/new/edge_diag_desktop --label desktop
```
Mac (replicate):
```
python -I stage_five/contract_v2/phase2/edge_diag/edge_diag.py \
  --tdb-dir "$SGTE_BINARY_DIR" \
  --ensemble stage_five/contract_v2/phase2/replicate_mac_20261202/C1/ensemble_C1.json \
  --out-dir /path/to/new/edge_diag_mac --label mac_replicate
```
Each machine uses its own committed ensemble file for the reproduction check. Output: `edge_diag_<label>.json` (everything, ordered by combo_id and point) and `edge_diag_<label>.md` (one table: combination, engine count, match, label_only, energy, unverified; the reproduction check; the list of non-match points). The JSON holds the sha256 of every TDB file used (by name and by path relative to `--tdb-dir`, no absolute path), an environment block (platform, machine, Python, numpy, scipy, pycalphad, symengine, `ENGINE_RULES_VERSION`, `spec_sha256`), and the 30 reference points per Fe-Si file (phases, G, status).

Compare (any machine, no pycalphad):
```
python -I stage_five/contract_v2/phase2/edge_diag/edge_diag_compare.py \
  --desktop /path/to/new/edge_diag_desktop/edge_diag_desktop.json \
  --mac /path/to/new/edge_diag_mac/edge_diag_mac_replicate.json \
  --out-dir /path/to/new/edge_diag_comparison
```
It writes `edge_diag_comparison.md` and `.json`: (a) whether the TDB hashes agree (if not, that is written first, nothing else is compared, exit code 3); (b) the reference points that differ between the machines (phase set, or |dG| above `EDGE_TOL_J`; the largest |dG| over all points is given too, so a difference below the tolerance stays visible); (c) per combination the class of every point on both machines and the points where it differs; (d) totals. It prints the interpretation rule below as text and evaluates its conditions mechanically (counts, yes/no); it gives no verdict.

## Interpretation rule (fixed before any run)
- All Mac non-match points are `label_only` and none is `energy`: the tie explanation is supported for the C1 Fe-Si edge.
- Any Mac `energy` point that is `match` on the desktop: not a tie; report the size of dG.
- Mixed: report both counts; no single cause is claimed.
- Reference points differ between machines: the difference starts before the merge; say so.

This covers C1's Fe-Si edge only and says nothing about C5 or the other candidates. **The Mac output is a replicate and cannot change any verdict.**

## Tests
```
python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/edge_diag/tests
```
Synthetic data only: the classification (each class, the boundary at exactly `EDGE_TOL_J`, missing G), the counts, the reproduction check, the file lookup, the refusals, the comparison on small hand-made outputs, and a mutation check of the classification boundary (broken copies of the classifier must fail the same checks the real one passes).
