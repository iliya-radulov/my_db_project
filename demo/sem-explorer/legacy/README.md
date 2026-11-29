# legacy/: the existing grain analyzer, unchanged

`sem_grain_analyzer.py` is a **byte-for-byte copy** of `stage_two/tools/sem_grain_analyzer.py` of this repository at commit
`bf5f4f4ae8162b8526e17536a2641b685ad33770` (the integrated version used by the main pipeline; the copy in `standalone/` differs from it
only in the metadata import lines, not in the algorithm).

SHA-256: `6fd54bcf83404a36d2eff694e19cee52f3d2ff6bb39d7f8a79a6349d4b3743d1` (checked by `tests/test_baseline.py` and by `tools/run_baseline.py`).

It is here only as the **baseline** that the new work is measured against. Do not edit it; improvements go into new modules.
