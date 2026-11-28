# Validation demo package: Nd-Fe-B, Nd-Fe-B.TDB (Chen et al. 2019 parameter set)

Contents: `report.json` (calphad-reference-report/1) and `modelcard.json` (calphad-model-card/1). **Not included:** the TDB file and the reference CSV. The TDB is third-party or yours; the explorer pairs these files with a dataset computed from **your copy** of `5c5f06f8-Nd-Fe-B.TDB` by the SHA-256 below.

| | |
|---|---|
| TDB file | `5c5f06f8-Nd-Fe-B.TDB` |
| TDB SHA-256 | `a9fcd84995e0b7bae9b7cbaf7b9b27e05cce07d731d5c6f018903d19d02ac4ac` |
| Reference set | `NdFeB_refs_Chen2019.csv`, SHA-256 `c032c15da44a04dd4889e66dbf18f25e4504633e00a5d25e4526d0160897ed4e` |
| Result | hard: 3 rows (3 pass, 0 fail, 0 not evaluable, 0 error); soft: 11 rows (11 pass, 0 fail, 0 not evaluable, 0 error) |
| Model card | status `exploratory`, approved by Iliya Radulov, 2026-11 |

## Use
1. Check that your file has the hash above: `sha256sum 5c5f06f8-Nd-Fe-B.TDB`.
2. Compute a dataset from it (repository root): `python demo/calphad-3d-explorer/tools/export_ternary.py --tdb <path to 5c5f06f8-Nd-Fe-B.TDB> --elements FE ND B --tmin 800 --tmax 1800 --dt 10 --grid 30 --workers 4 --out dataset.json`
3. Start the explorer (`npm run dev` in `demo/calphad-3d-explorer`), *Load dataset* (`dataset.json`), *Load validation* (`report.json` and `modelcard.json`), open the *Validation* tab. The counts, the per-row table (state, signed difference, evidence, in-sample flag, source) and the card appear; the toggles draw markers, gap arrows and the qualitative range in 3D.
4. To reproduce the report: `python demo/calphad-3d-explorer/tools/check_dataset.py --tdb <path> --elements FE ND B --refs <your CSV in the format of tools/reference_points_TEMPLATE.csv> --tmin 800 --tmax 1800 --report report.json` (the CSV with the published reference values is not shipped; the report records its hash).

Read `modelcard.json` before relying on a number: it states where the description is only qualitative and what is known to be wrong.
