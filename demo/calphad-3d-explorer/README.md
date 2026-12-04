# CALPHAD 3D Phase Explorer (demo)

Interactive 3D view of a ternary system: composition triangle × temperature, with surfaces, an isothermal slice, invariant points and a Gibbs-energy probe. Built-in systems: Sn–Ag–Cu, Al–Mg–Si, Fe–Cr–Ni; your own `.TDB` files can be imported.

Generated in Google AI Studio (Nov 2026) and cleaned up for this repository. **It is a qualitative demo, kept here as the front-end skeleton for a later connection to the Stage 5 CALPHAD code.** Do not use its numbers.

## Run

```bash
cd demo/calphad-3d-explorer
npm install
npm run dev        # http://localhost:3000
npm run build      # static build in dist/
```

No API key or server is needed; everything runs in the browser.

## What the numbers are — and are not

| Item | In this demo | Correct CALPHAD treatment |
|---|---|---|
| "Liquidus" surface | **T₀ surface**: temperature where the liquid and the most stable solid have equal Gibbs energy *at the same composition* | Common-tangent / lower-convex-hull construction; gives two-phase regions. Temperatures can differ by tens to hundreds of K. |
| Solidus and solvus surfaces | **Not computed**: drawn by rule-of-thumb shapes (a solidus placed a fixed fraction above an assumed eutectic floor, a power-law "solvus dome") | From the equilibrium calculation |
| Valleys, invariant points | From changes of the most stable solid on the T₀ surface | From the equilibrium calculation |
| Compounds | Parabola around the formula composition (curvature 32 000 J/mol by default) plus ¼ of the ideal mixing entropy | Line compound (or sublattice model) |
| Models | One substitutional lattice per phase, Redlich–Kister + Muggianu; site ratios of compound end-members are used to convert to per-atom energies | Full compound-energy formalism: sublattices, vacancies, ordering, magnetic contribution |
| Built-in systems | Hand-made parameters, linear in T, illustrative only (e.g. the Sn–Ag–Cu ternary eutectic comes out at 420 K; the real one is about 490 K / 217 °C) | Published assessments |
| Imported `.TDB` | Functions and parameters read; missing liquid functions are **estimated** from a built-in table of melting points and enthalpies of fusion, a missing `GHSER` function becomes 0 | — |

The app shows a "Qualitative demo" line under the title, and lists every estimate the importer had to make for an imported file.

## Changes from the AI Studio export

- Removed the unused Gemini / AI Studio parts: `@google/genai`, `express`, `dotenv`, `metadata.json`, `.env.example`, the AI-Studio-specific Vite settings.
- Removed `bun.lock` and a pinned `esbuild` that conflicted with Vite 8 under npm; `package-lock.json` added.
- `npm run dev` listens on localhost only (was all network interfaces).
- Visible "Qualitative demo" label; surface toggles renamed "Liquidus (T₀)" and "Solidus (approx.)"; probe hint no longer says "CALPHAD equilibria".
- Imported systems record where data was invented (`buildNotes`), shown in the header.
- Fonts (IBM Plex Mono, Plus Jakarta Sans; SIL OFL) are bundled with `@fontsource`, not loaded from Google Fonts: the page makes no external requests.
- With a computed dataset, the corner labels read "Tm ≤ X K": the value is the first grid temperature at which the pure element is fully liquid, so it is an upper bound with the temperature step as resolution (e.g. Fe 1811 K shows as 1820 K at 20 K steps).

## Computed datasets from real TDB files

The explorer can show real equilibria computed with pycalphad instead of the toy solver.

**1. Compute a dataset** (Python, from the repository root; `datasets/` is git-ignored, the file is regenerated from the TDB and the command). The commands below use the licence-clean demo data in `demo_data/` (see *Licence of the demo data* below); for your own TDB give its path and an output name in `datasets/`:

```bash
pip install -r demo/calphad-3d-explorer/tools/requirements.txt
python demo/calphad-3d-explorer/tools/export_ternary.py \
    --tdb demo/calphad-3d-explorer/demo_data/FeLaSi_binaries_merged.tdb \
    --elements FE LA SI --tmin 800 --tmax 2600 --dt 10 --grid 24 --workers 4 \
    --out demo/calphad-3d-explorer/demo_data/FeLaSi_binaries_dataset.json
python -m pytest demo/calphad-3d-explorer/tools/test_export_ternary.py
```

Per composition (triangular grid) and temperature: equilibrium phases and fractions, molar Gibbs energy. Corners and edges are computed as pure-element and binary systems, so the triangle edges are exactly the binary diagrams (a ternary calculation needs X > 0 for every element, and in La–Fe–Si even 1e-4 La precipitates TAU1/TAU2 on the Fe–Si edge and moves the liquidus by up to ~250 K). Results that are not the minimum are rejected: an equilibrium G(T) is concave, so a point more than 200 J/mol above the chord of its temperature neighbours is a solver failure (seen in La–Fe at 1070 K: "all liquid", 5.6 kJ/mol too high); such points are stored as missing and counted separately. Per composition: liquidus and solidus (from the liquid fraction; resolution = temperature step), primary phase, solid assemblage below the solidus. Provenance in the file: TDB name, path and SHA-256, script SHA-256, package versions, command line, grid, number of points where pycalphad did not converge (stored as missing, not filled). Choose `--tmax` above the highest liquidus: in the paper-build La–Fe–Si study database (not shipped), LaSi₂ (`LASI2_X`) and TAU1 are still solid at 2000 K over a large part of the triangle, so 2600 K is used above (grid 30, 10 K steps: about 80 s on 4 cores).

**Licence of the demo data.** `demo_data/` holds `FeLaSi_binaries_merged.tdb` and the dataset computed from it (`FeLaSi_binaries_dataset.json`; rebuild both with `demo_data/make_demo_data.py`). They are built only from three binary datasets of the open-access SGTE collection of binary datasets (Hallstedt, Calphad 89 (2025) 102833, CC BY 4.0): Fe–La (Su et al. 2023), La–Si (Zhou et al. 2010), Fe–Si (Ohnuma et al. 2012). Sources, licence, SHA-256 of every input and output and the changes (merged into one file; one number of `FeSi-12Ohn` changed so that pycalphad accepts it) are in [`demo_data/ATTRIBUTION.md`](demo_data/ATTRIBUTION.md). **The demo data are not the La–Fe–Si study databases:** they contain only the three binaries, no ternary parameters and none of the TAU1/TAU2 terms of the La–Fe–Si literature, so TAU1 and TAU2 do not appear in them and their ternary liquidus is that of three merged binaries, not a ternary assessment. Before the TDB is written, `make_demo_data.py` runs the merge's own edge check (the merged file reproduces each binary along its edge: 30 points per edge, no mismatch) and a safety check: no calculated equilibrium lies above the mixture of the pure elements in their reference states (792 equilibria on a 10-subdivision grid, 400–2600 K, largest difference −17.5 J/mol-atom) and the Gibbs energy of the pure elements at 1373 K is not zero.

**2. Load it** with the *Load dataset* button. With a dataset:

- liquidus and solidus surfaces, valleys and the primary-phase colouring come from the computed grid;
- the isothermal slice is coloured by the actual equilibrium phase set at the nearest grid point and temperature (stripes = two or more phases, grey = not converged);
- the probe shows the computed phases, fractions and molar Gibbs energy at the nearest grid point and temperature (chemical potentials are not stored);
- invariant-point markers are only grid extrema ("lowest liquidus"), not identified invariant reactions;
- the header shows the TDB file, its SHA-256, the pycalphad version, the resolution and how many points did not converge or lie outside the temperature range (drawn at the range edge);
- the interaction slider is disabled (the equilibria come from the TDB as it is); the data tab shows the dataset provenance.

**3. Check the mapping** (TypeScript, from `demo/calphad-3d-explorer`): `npx tsx tools/check_viewer_mapping.ts demo_data/FeLaSi_binaries_dataset.json` (or `datasets/<file>.json`) compares the probe at grid-node compositions with the stored states (demo data: 235 checks, 0 mismatches; paper-build La–Fe–Si study dataset, 2600 K: 355 checks, 0 mismatches). It probes the temperature indices 0, 40, 80, 120 and 180, so the dataset needs the 181 temperatures of 800–2600 K in 10 K steps.

**4. Check the dataset against the model and reference data** (`tools/check_dataset.py`):

```bash
python demo/calphad-3d-explorer/tools/check_dataset.py \
    --dataset demo/calphad-3d-explorer/demo_data/FeLaSi_binaries_dataset.json \
    --tdb demo/calphad-3d-explorer/demo_data/FeLaSi_binaries_merged.tdb \
    [--refs my_reference_points.csv] --workers 4 --out demo/calphad-3d-explorer/datasets/FeLaSi_binaries_check
# reference points only (no dataset needed, e.g. to compare several TDBs):
python demo/calphad-3d-explorer/tools/check_dataset.py --tdb <file.tdb> --elements FE LA SI \
    --refs my_reference_points.csv --tmin 800 --tmax 2600 --workers 4 --out <report>
```

Two kinds of check, reported separately:

- **A. Pipeline (pass/fail):** TDB hash; corners and every edge point against an independent pure-element / binary calculation from the same TDB (coarse scan, then 1 K steps), for liquidus, solidus and primary phase, tolerance = step + 2 K. Exit code 1 if the hash, a corner or an edge liquidus fails.
- **B. Model vs reference data (comparison only):** pure-element melting points against the SGTE unary values; optional sourced reference points from a CSV (`tools/reference_points_TEMPLATE.csv`), each with tolerance, source and an optional class (hard / soft, reported separately). Reference points are **computed directly with pycalphad at the given composition**, not read from the dataset grid (on a grid of 30, x(La) = 1/14 never occurs). Quantities:
  - `t_liquidus_K`, `t_solidus_K` at a composition;
  - `phases_at_T`: phase set at a composition and T; phases below a minimum fraction (default 0.01, `--min-fraction`) are listed but not counted;
  - `solubility_limit`: edge of the single-phase region of a phase along one element with the others fixed (e.g. TAU1, x(La) = 1/14, low edge in x(Si)); scan in steps of 0.002, edge refined to 0.0001, reported with the signed difference. A single-phase test at the nominal edge (`phases_at_T`) would only fail models that are too narrow, never ones that are too wide;
  - `t_upper_stability_K`: highest temperature at which a phase is present (fraction ≥ 0.001), 10 K scan then 1 K.

  Thresholds (single phase ≥ 0.999, present ≥ 0.001, minimum fraction 0.01) are defaults and are written into the report.

Demo data (grid 24, 800–2600 K, 10 K, 325 compositions × 181 temperatures, 2.4 MB): **A passes** — hash yes, corners 3/3, edge liquidus 69/69, solidus 69/69, primary phase 63/69 (the six differences are the ordered and disordered forms of the same bcc phase carrying different names, `B2_BCC` / `BCC_4SL` / `BCC_A2`, and two near-degenerate solids: no difference in the liquidus or solidus beyond 8 K). 102 of 58 825 points did not converge, 104 were rejected as not the minimum. B: Fe 1811 / La 1194 / Si 1688 K against SGTE 1811 / 1193 / 1687 K. No sourced reference points are shipped for the demo data, so there is no validation report for it in `examples/validation/` (the existing reports belong to other TDB files by SHA-256).

Study database, paper-build La–Fe–Si (the TDB is tracked in `stage_four/calphad_lafesi/refit_tau12/results_addD/` under the attribution in `stage_four/calphad_lafesi/ATTRIBUTION.md`; the computed dataset, grid 30, 800–2600 K, 10 K, is not shipped): **A passes** — hash yes, corners 3/3, edge liquidus 87/87, solidus 86/87, primary phase 86/87 (the two differences are within one or two grid steps: two solids appearing within one 10 K step at Fe–Si x(Si) = 0.30, and a rejected neighbour point at La-rich Fe–La). 160 of 89 776 points did not converge, 17 were rejected as not the minimum. B: Fe 1811 / La 1194 / Si 1688 K against SGTE 1811 / 1193 / 1687 K. Sourced La–Fe–Si reference points (Niitsu 2012, Feng 2023) are kept outside the repository (filled CSVs stay private); the template contains format examples only.

## Validation layer: reference report and model card

The explorer is browser-only; pycalphad runs offline. Validation results therefore travel as files that the explorer pairs with a loaded dataset by comparing `tdb.sha256` (report, card) with `system.source.tdb_sha256` (dataset). A hash mismatch means "not this model": no panel is shown.

**Reference report** (`calphad-reference-report/1`, written by `check_dataset.py --refs … --report report.json`):

- `schema`, `created_utc`, `checker` (name, version, script SHA-256, pycalphad/numpy/python versions), `tdb` (file, SHA-256), `reference_set` (CSV name, SHA-256), `dataset` (file, SHA-256, when a dataset was given), `elements`, `settings` (thresholds), `summary`, `rows`.
- Per row: `id`, `class` (hard / soft / …), `quantity` (one of five: `t_liquidus_K`, `t_solidus_K`, `phases_at_T`, `solubility_limit`, `t_upper_stability_K`), `state`, `reference`, `model`, `difference`, `tolerance`, `evidence`, `in_sample`, `ref_id`, `source`, `note`, `detail`, and `position` for display.
- `state`: **pass** / **fail** (the quantity was determined and compared with the tolerance, or with the exact phase set), **not_evaluable** (the model gave no value: phase absent or never single phase in the scan, outside the temperature range, point not converged), **error** (the row could not be processed). `summary` counts the states per class; the explorer is meant to show counts (hard pass/total, soft pass/total) and an expandable per-row list, not one colour per model.
- `evidence`: `measured`, `inferred` (from neighbouring measurements), `assessment_target` (a value the assessment was fitted to), `model_formula` (the model's own formula), or `unknown`. `in_sample`: `yes` / `no` / `unknown` (was the TDB fitted to this datum). Together they show where a pass is structural (line compounds, fitted targets) rather than a test.
- `position`: `composition` (mole fractions of all three elements) and `T_K` for `phases_at_T` and `solubility_limit` (here also `model_composition`, the edge the model gives); `T_reference_K` and `T_model_K` at `composition` for the three temperature quantities. Everything the explorer shows comes from the report.

**Reference CSV**: see `tools/reference_points_TEMPLATE.csv` (columns `id, quantity, composition, T_K, value, tolerance, phase, vary, side, class, evidence, in_sample, ref_id, source, note`; `evidence`, `in_sample` and `ref_id` are optional, ids must be unique). Filled CSVs stay private.

**Model card** (`calphad-model-card/1`, written by hand, `tools/model_card_TEMPLATE.json`): the judgements the checker cannot make: `title`, `system`, `tdb` (file, SHA-256, source note), `reference_sets` (SHA-256 of the CSVs behind the report), `validity` (`qualitative_min_K`, `qualitative_max_K`, note: where the description is only qualitative), `status` (`reference`, `exploratory`, `not_recommended`), `limitations` (list), `approval` (`by`, `date`; both null while the card is a draft).

Validate any report or card: `python demo/calphad-3d-explorer/tools/validation_schema.py FILE.json` (exit 1 on problems; `check_dataset.py --report` validates before it writes).

**In the explorer** (*Load validation* next to *Load dataset*; the *Validation* tab of the dock): reports and cards (several files at once, JSON) are validated with the same rules as `validation_schema.py` and paired with the active dataset by the TDB SHA-256. The tab shows
- the model card, if one matches: title, status, draft or approved, the range where the description is only qualitative, and the limitations;
- per matching report: counts per class (e.g. `hard 3/8 pass (5 fail)`, `soft 2/6 pass (4 fail)`), and an expandable per-row table (state, reference, model, signed difference, tolerance, evidence, in-sample flag, source; the note and detail are in the tooltip). There is no single colour per model;
- files loaded for other TDB files are listed as not matching; the active system being a toy or imported TDB (no hash) gets an explanation instead of a panel; an invalid file is rejected with the first problems named. Loading a file again replaces the earlier one for the same TDB and reference set.

**In the 3D scene** (three toggles in the Validation tab, all off by default; they act only for files paired with the active dataset):
- *Check markers*: the reference point of each row at its composition and temperature; shape = kind of quantity (sphere: phase set at T, diamond: solubility edge, cube: melting / upper-stability temperature), colour = state (green pass, red fail, grey not evaluable). Hover shows the row (id, class, state, reference, model, difference, evidence, in-sample).
- *Gap arrows*: from the reference value to what the model gives: along the temperature axis for liquidus, solidus and upper-stability rows (the La–Fe–Si upper stabilities show as long arrows upward), along the composition for solubility edges; coloured by state, not drawn for gaps smaller than 0.03 scene units.
- *Qualitative range*: a translucent amber slab over the part of the temperature range that the model card gives as qualitative only, with the boundary outlined and labelled.
Markers and arrows are drawn through the surfaces (no depth test) so that they stay readable; the explode slider does not move them (they sit at true compositions and temperatures). Rows whose elements are not those of the system, or that have no position (errors), are not drawn; temperatures outside the diagram are drawn at its edge.

Check the placement of rows without WebGL (element symbols to vertices, temperature to height, model versus reference, qualitative intervals): `npx tsx tools/check_validation_geometry.mts`.

Check the TypeScript validators against files written by Python (and that corrupted copies are rejected): `npx tsx tools/check_validation_files.mts report.json card.json` (from `demo/calphad-3d-explorer`).

Examples: `examples/validation/` has three packages (Nd–Fe–B for two TDBs, La–Fe–Si paper build) with report, model card and steps to reproduce.

**Comparing TDBs** (*Compare* tab of the dock). Two things, both from files computed offline:
- *Liquidus against another dataset*: load a second dataset of the same elements and the same grid (each computed from its own TDB with the same `--grid`); choose it under *Compare with*. The tab gives the statistics of ΔT = T_liq(other) − T_liq(this) (nodes compared, mean, mean |ΔT|, maximum and where, share of nodes above 50 K), and *Colour the liquidus by ΔT* paints the liquidus surface on a diverging scale (blue: the other liquidus is lower, red: higher, grey: not comparable; the scale is the 95th percentile of |ΔT| rounded to a round number). Nodes are matched by element symbol and grid node, so the order of the elements does not matter; nodes whose liquidus is above the computed range in either dataset are left out. Datasets with other elements or another grid are listed as not comparable, with the reason.
- *Validation reports side by side*: with two or more loaded reports for the same elements, the rows are matched by id and shown as one table with a column per TDB (counts and card status in the header; state and model value in each cell). *Only rows where the TDBs differ* hides the rest. A `≠` marks a row whose question differs between the reference sets (quantity, composition, temperature, reference, tolerance), so the TDBs were not asked the same thing. Reports for the same TDB but different reference sets are told apart by the CSV name.

Check the comparison logic without WebGL (liquidus difference on synthetic datasets, element order, skipped nodes, report alignment on the example packages): `npx tsx tools/check_compare.mts` (from `demo/calphad-3d-explorer`).

What is shipped: reports and model cards only. Reference CSVs (published measurements with their sources) and third-party TDB files are not part of this repository, except the licence-clean demo data in `demo_data/` (CC BY 4.0, see `demo_data/ATTRIBUTION.md`) and the La–Fe–Si reconstruction TDBs in `stage_four/calphad_lafesi/` (built on SGTE binary datasets, CC BY 4.0, see `stage_four/calphad_lafesi/ATTRIBUTION.md`); the user loads their own copy of any other TDB and the hash check confirms its identity.

## Status of the connection to the real pipeline

- Step 1, pycalphad export (`tools/export_ternary.py`): done.
- Step 2, loading datasets in the explorer: done.
- Step 3, checks: done for the pipeline (A) and for sourced reference points (B2, direct evaluation).
- Validation layer: schemas and checker output done (report, model card, validator); explorer panel (Load validation, Validation tab) done; 3D markers, gap arrows and range shading done; example packages done; TDB comparison (liquidus difference, reports side by side) done.
- Later: link datasets to the project database (dataset hash, TDB hash), and decide which files are shown for the hand-in.
