# Validation examples (report + model card)

Three packages for the *Load validation* panel of the explorer. Each contains only a reference report (`report.json`, `calphad-reference-report/1`, written by `tools/check_dataset.py`), a model card (`modelcard.json`, `calphad-model-card/1`, written by hand and approved) and a README with the steps. **The TDB files and the reference CSVs are not included**: two of the TDBs are third-party files (NIMS; the parameter set of Chen et al. 2019), and the CSVs with the published reference values stay private. The explorer pairs a report and a card with a dataset by the SHA-256 of the TDB, so you compute a dataset from your own copy of the file; a wrong file shows up as a hash mismatch.

| Package | TDB (SHA-256 in the README) | Card status | Result |
|---|---|---|---|
| `NdFeB_bfend_hal` | `bfend_hal.tdb` (NIMS file after Hallemans et al.) | exploratory | hard 3/3, soft 11/11 |
| `NdFeB_Chen2019` | `Nd-Fe-B.TDB` (parameter set of Chen et al. 2019) | exploratory | hard 3/3, soft 11/11 |
| `LaFeSi_paperbuild` | `paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb` (in this repository under `stage_four/calphad_lafesi/refit_tau12/results_addD/`) | reference | hard 3/8, soft 2/6 |

Read the card before the counts: the Nd–Fe–B passes are partly structural (line compounds; the two TDBs are not independent; validation only at 873–1073 K and for the upper stability of Nd₂Fe₁₄B), and the La–Fe–Si result documents known limitations (upper stabilities 240–450 K too high, flat τ1 window). The `evidence` and `in_sample` columns of the per-row table show how each reference value is known and whether the TDB was fitted to it; `unknown` is common and means that the way the assessment was fitted has not been read.

Check the files: `python demo/calphad-3d-explorer/tools/validation_schema.py demo/calphad-3d-explorer/examples/validation/*/*.json` and `npx tsx tools/check_validation_files.mts examples/validation/*/*.json` (from `demo/calphad-3d-explorer`).
