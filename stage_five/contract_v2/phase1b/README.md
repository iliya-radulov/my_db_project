# stage_five/contract_v2/phase1b — Phase 1b replay with stored liquid fractions

New files only; nothing outside this folder changes. Phase 1 stays frozen (the three v2.1 files, `../replay/replay_c3.py`, `../replay/C3_replay_report.md`). Read-only: no Materials Project call, no SISSO or CALPHAD run, no database, no network. Contract v2.1 is a screening design, not a validated predictor. See `PHASE1B_ADDENDUM.md` for what Phase 1b is and is not.

| file | what |
|---|---|
| `PHASE1B_ADDENDUM.md` | definitions, decisions, fallback provenance, input manifest |
| `replay_c3_phase1b.py` | the replay (hash-checks every input first; imports the frozen module by path; copies no logic) |
| `C3_phase1b_report.md` | generated report (committed; deterministic, no timestamp) |
| `tests/test_phase1b.py` | tests of the script |
| `runs/PRE_*.sha256`, `runs/POST_check.txt` | frozen-files guard: record before any file was created, check at the end |

Run (repository root):
```
python -I -B stage_five/contract_v2/phase1b/replay_c3_phase1b.py                       # prints the report
python -I -B stage_five/contract_v2/phase1b/replay_c3_phase1b.py --out stage_five/contract_v2/phase1b/C3_phase1b_report.md
python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase1b/tests/test_phase1b.py
```
Exit code 0 when every input and record is usable and the Phase 1 numbers are reproduced; 1 otherwise (the reason goes to stderr and nothing is written).
