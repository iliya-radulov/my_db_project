# Validation demo package: Nd-Fe-B, NIMS file bfend_hal.tdb

Contents: `report.json` (calphad-reference-report/1) and `modelcard.json` (calphad-model-card/1). **Not included:** the TDB file and the reference CSV. The TDB is third-party or yours; the explorer pairs these files with a dataset computed from **your copy** of `1eadd649-bfend_hal.tdb` by the SHA-256 below.

| | |
|---|---|
| TDB file | `1eadd649-bfend_hal.tdb` |
| TDB SHA-256 | `b94f679e1d59f5ae5bbec934a53e2c79ecf2f340b445426f80b4640ff05b0019` |
| Reference set | `NdFeB_refs_bfend_hal.csv`, SHA-256 `7977b3758c2e5f213ec66258c816e73e77b1115452a76875a6c2d81fd11a27fe` |
| Result | hard: 3 rows (3 pass, 0 fail, 0 not evaluable, 0 error); soft: 11 rows (11 pass, 0 fail, 0 not evaluable, 0 error) |
| Model card | status `exploratory`, approved by Iliya Radulov, 2026-11 |

## Use
1. Check that your file has the hash above: `sha256sum 1eadd649-bfend_hal.tdb`.
2. Compute a dataset from it (repository root): `python demo/calphad-3d-explorer/tools/export_ternary.py --tdb <path to 1eadd649-bfend_hal.tdb> --elements FE ND B --tmin 800 --tmax 1800 --dt 10 --grid 30 --workers 4 --out dataset.json`
3. Start the explorer (`npm run dev` in `demo/calphad-3d-explorer`), *Load dataset* (`dataset.json`), *Load validation* (`report.json` and `modelcard.json`), open the *Validation* tab. The counts, the per-row table (state, signed difference, evidence, in-sample flag, source) and the card appear; the toggles draw markers, gap arrows and the qualitative range in 3D.
4. To reproduce the report: `python demo/calphad-3d-explorer/tools/check_dataset.py --tdb <path> --elements FE ND B --refs <your CSV in the format of tools/reference_points_TEMPLATE.csv> --tmin 800 --tmax 1800 --report report.json` (the CSV with the published reference values is not shipped; the report records its hash).

Read `modelcard.json` before relying on a number: it states where the description is only qualitative and what is known to be wrong.
