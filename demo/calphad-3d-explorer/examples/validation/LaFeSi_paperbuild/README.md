# Validation demo package: La-Fe-Si, paper build (repo file stage_four/calphad_lafesi/refit_tau12/results_addD/)

Contents: `report.json` (calphad-reference-report/1) and `modelcard.json` (calphad-model-card/1). **Not included:** the TDB file and the reference CSV. The TDB is third-party or yours; the explorer pairs these files with a dataset computed from **your copy** of `paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb` by the SHA-256 below.

| | |
|---|---|
| TDB file | `paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb` |
| TDB SHA-256 | `f5ba75a5d1aea2314e830144212e529048e1e132d0d9973149958457331a0f8b` |
| Reference set | `LaFeSi_refs_paperbuild.csv`, SHA-256 `73496a95d2967dc10b8318a7574d28ec540a3c584bcb81a1583f82d5c2d7b581` |
| Result | hard: 8 rows (3 pass, 5 fail, 0 not evaluable, 0 error); soft: 6 rows (2 pass, 4 fail, 0 not evaluable, 0 error) |
| Model card | status `reference`, approved by Iliya Radulov, 2026-11 |

## Use
1. Check that your file has the hash above: `sha256sum paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb`.
2. Compute a dataset from it (repository root): `python demo/calphad-3d-explorer/tools/export_ternary.py --tdb <path to paperbuild_FeLa-23Su_LaSi-10Zho_FeSi-12Ohn.tdb> --elements FE LA SI --tmin 800 --tmax 2600 --dt 10 --grid 30 --workers 4 --out dataset.json`
3. Start the explorer (`npm run dev` in `demo/calphad-3d-explorer`), *Load dataset* (`dataset.json`), *Load validation* (`report.json` and `modelcard.json`), open the *Validation* tab. The counts, the per-row table (state, signed difference, evidence, in-sample flag, source) and the card appear; the toggles draw markers, gap arrows and the qualitative range in 3D.
4. To reproduce the report: `python demo/calphad-3d-explorer/tools/check_dataset.py --tdb <path> --elements FE LA SI --refs <your CSV in the format of tools/reference_points_TEMPLATE.csv> --tmin 800 --tmax 2600 --report report.json` (the CSV with the published reference values is not shipped; the report records its hash).

Read `modelcard.json` before relying on a number: it states where the description is only qualitative and what is known to be wrong.
