# stage_five/contract_v2 — Stage 5 screening contract v2.1 (Phase 1)

This folder holds the **frozen** contract v2.1 text, its pure-Python reference implementation and its synthetic tests,
plus the Phase 1 helpers: a frozen-files guard and a read-only replay of two stored cases. Phase 1 computes nothing new:
no Materials Project call, no SISSO or CALPHAD run, no database access, no network. Contract v2.1 is a screening design,
not a validated predictor (contract section 0). Phase 1 only adds files here; nothing outside this folder is changed.

## Frozen files (SHA-256, from `CONTRACT_V2_1_FREEZE.sha256`; never edited)
| file | SHA-256 |
|---|---|
| `Stage5_Contract_v2_1.md` | `4a9e41b7256baa59495594e1c60ffc4fba19cfde8cc0d8faebc52a03d47d0e9f` |
| `stage5_contract_v2_1_ref.py` | `8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae` |
| `test_contract_v2_1.py` | `04246cc0da7b3095aa6fe21f3cb8bc93c05fdd80e28bc42ea8bb5a38b9c4b07f` |

Check: `cd stage_five/contract_v2 && sha256sum -c CONTRACT_V2_1_FREEZE.sha256`

## Layout
- `tools/verify_frozen.py`, `tests/test_verify_frozen.py` — the guard and its test (temp git repositories only).
- `runs/PRE_*.sha256`, `runs/POST_check.txt` — guard record before any other file was created, and the check at the end.
- `replay/replay_c3.py` → `replay/C3_replay_report.md` — read-only replay of the stored LaFe9Si4 and Nd2Fe14B values.

## Run (from the repository root; `-I` ignores the user environment, `-B` writes no bytecode)
```
python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/test_contract_v2_1.py        # frozen tests (24)
python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/tests/test_verify_frozen.py  # guard tests
python -I -B stage_five/contract_v2/tools/verify_frozen.py record --out FILE                   # SHA-256 of every tracked file outside this folder + HEAD
python -I -B stage_five/contract_v2/tools/verify_frozen.py check --record FILE --base origin/master --out FILE2
python -I -B stage_five/contract_v2/replay/replay_c3.py                                        # regenerates the replay report
```
`check` exits non-zero on a modified, deleted or extra file outside this folder, or if `git diff --name-status BASE...HEAD`
contains anything but `A` inside it. `replay_c3.py` verifies the SHA-256 of every input first and stops that part on a mismatch.
