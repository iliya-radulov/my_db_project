# legacy/: the existing grain analyzer, unchanged

`sem_grain_analyzer.py` is a **byte-for-byte copy** of `stage_two/tools/sem_grain_analyzer.py` of this repository at commit
`bf5f4f4ae8162b8526e17536a2641b685ad33770` (the integrated version used by the main pipeline; the copy in `standalone/` differs from it
only in the metadata import lines, not in the algorithm).

SHA-256: `6fd54bcf83404a36d2eff694e19cee52f3d2ff6bb39d7f8a79a6349d4b3743d1` (checked by `tests/test_baseline.py` and by `tools/run_baseline.py`).

It is here only as the **baseline** that the new work is measured against. Do not edit it; improvements go into new modules.

## Also copied unchanged: the metadata parsers (added with `semexp/metadata.py`)
`sem_metadata_universal.py` (from `stage_two/tools/`) and `parse_sem_v2.py` (from `stage_two/parsers/`), byte for byte, from the same main-repository state (the commit of `master` when this was added is recorded in the pull request). They read Zeiss files (proprietary tags 34118/34119) and, from **sidecar files**, JEOL (`.txt`) and Tescan (`-tif.hdr`). Their SHA-256: `sem_metadata_universal.py` `03b53e1412615ab44d544cc5336a59e8b2b2224eec45d92dc06c862264c460b6`, `parse_sem_v2.py` `2ac4a7ec2830419b0ecc40fd12737205b952f80b22f79127270ffecac5f36f2d`. The Tescan and FEI-style files seen so far carry the information **inside the TIFF**, which these parsers do not read; `semexp/metadata.py` does.
