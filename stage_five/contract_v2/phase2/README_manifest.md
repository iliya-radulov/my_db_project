# stage_five/contract_v2/phase2: step C6b, binary-compound manifest

New files only (the existing `README.md` of this folder is untouched). Read-only: **no Materials Project access of any kind** (no client library, no hull energy, no entry list; a test fails if the module imports any), no network, no verdict, no candidate decision. Contract v2.1 is a screening design, not a validated predictor.

For each campaign system and each of its three edges, `binary_manifest.py` lists the intermediate binary phases that the accepted SGTE-type assessments agree are stable at 300 K. It is a **CALPHAD 300 K lineage-consensus proxy for experimentally established low-temperature binary compounds**; extrapolated assessments can show phases that are not observed. Whether an established binary is in the DFT database, and its E_hull, are evaluated only later, during the Phase 2 run (contract G_DFT); building the manifest from Materials Project data would make `dft_hull_fidelity_fail` impossible.

```
python stage_five/contract_v2/phase2/binary_manifest.py [--tdb-dir DIR] [--system A-B-C ...] [--pair A-B ...] [--out FILE.md] [--json FILE.json]
```
Default systems: Fe-La-Si, B-Fe-Nd, Mn-Ni-Sn, Al-Fe-Mn, Mn-Ni-Si, Fe-P-Si, Fe-Mn-P, Al-Fe-Si (18 distinct pairs). `--pair` restricts the edges built. Default prints; `--out` / `--json` write. `--tdb-dir` defaults to `$SGTE_BINARY_DIR`, else `data/tdb/sgte_binary`. Needs pycalphad (the engine's own import). The real manifest is produced by the author where the TDB folder is, and committed by hand.

## The unit is (campaign system, pair)
`audit_binary_candidates` of the engine is run once on each ternary system (imported; so is `extract_lineage`) and the consensus of each edge uses THAT system's accepted lineages (n = that system's accepted lineages for the edge). The engine's audit can accept different files of one pair in different ternaries (its GHSER filter votes over the files of the whole ternary). A final section lists every pair that appears in more than one system: whether the accepted file lists agree and whether the manifest compounds differ. It is informational and changes nothing.

## Rules (fixed before any run, never tuned)
- Lineage = `extract_lineage` of the file stem; several files of one lineage count as ONE lineage.
- Each distinct file (by sha256) is evaluated once and the result reused across systems. The pycalphad call is written in this module (`evaluate_file`): `Database(str(path))`, one `equilibrium` call, all phases of the file active, T = 300 K, P = 101325 Pa, N = 1, x(second element of the pair label) = 0.005 ... 0.995 (199 points), `calc_opts={"pdens": 500}` (the engine's value). The engine has no helper that returns phase fractions and compositions, so this call is not taken from it.
- A phase is STABLE at a grid point if its phase fraction is > 1e-3. Its composition range = min and max of its own x over the stable points. A phase is a TERMINAL SOLUTION (excluded) if its range reaches x <= 0.02 or x >= 0.98 (pure-element phases and their solutions, LIQUID, GAS); everything else is an INTERMEDIATE phase. Per file: name, x_min, x_max, x_center (median over its stable points).
- Intermediate phases of different files are the SAME compound if x_center differ by <= 0.02 (single linkage on the sorted x_center). A lineage supports a cluster if at least one of its files has a member in it. A cluster is in the MANIFEST if k / n >= 0.5 (exactly 0.5 is in); clusters below are listed under "not in manifest" with k/n. A file that fails to evaluate is reported with its error, counts in n and supports nothing.
- The report header carries the label above, verbatim. The JSON carries the per-file sha256 of every accepted file, the pycalphad version, the grid, the thresholds and, per system and edge, all lists.

## Tests
`python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/tests/test_binary_manifest.py`: hand-written tiny binary TDBs in a temp folder (terminal solutions plus a line compound or a non-stoichiometric intermetallic) and fake file results; the tests that call pycalphad are skipped where it is missing.

## Review aids (not pass criteria)
After the real run: spot-check the Fe-P-Si pairs against You et al., Materials 2023, 16, 4099 (Fe-P: Fe3P, Fe2P, FeP, FeP2; P-Si: SiP, SiP2; Fe-Si: FeSi, FeSi2 and the others of that table, the high-temperature-only ones expected to drop out). Differences are reported, not tuned away.
