"""Tests of binary_manifest.py (Phase 2, step C6b): synthetic data only.

Hand-written tiny binary TDBs in a temp folder (a terminal solution pair FCC_A1/BCC_A2 plus a line compound or a non-stoichiometric
intermetallic), fake engine functions and fake file results. No real TDB, no Materials Project, no network. The tests that need pycalphad are
skipped where it is missing. Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/tests/test_binary_manifest.py
"""
import ast
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PHASE2 = HERE.parent
REPO = PHASE2.parents[2]
MODULE = PHASE2 / "binary_manifest.py"
spec = importlib.util.spec_from_file_location("phase2_binary_manifest", MODULE)
BM = importlib.util.module_from_spec(spec)
sys.modules["phase2_binary_manifest"] = BM
spec.loader.exec_module(BM)

needs_pycalphad = pytest.mark.skipif(importlib.util.find_spec("pycalphad") is None, reason="pycalphad is not installed")


# ------------------------------------------------------------------------------------------------ synthetic TDB files
def gh(el, variant=0):
    """GHSER of an element: the same in every file for one element, except the `variant` of Fe (to make the engine's GHSER filter vote)."""
    return f"-{7000 + sum(map(ord, el))}+1.5*T" + (f"+{variant}*T" if variant else "")


def tdb_text(a, b, *, compound=None, p=1, q=1, variants=None):
    """A binary TDB of elements a, b (upper case): FCC_A1 (a-rich) and BCC_A2 (b-rich) terminal solutions and, optionally, a line compound
    LINE (sites p, q: x_b = q / (p + q)) or a non-stoichiometric intermetallic GAMMA (two sublattices, antisite defects)."""
    variants = variants or {}
    A, B = a.upper(), b.upper()
    t = f"""
ELEMENT /-   ELECTRON_GAS              0.0000E+00  0.0000E+00  0.0000E+00 !
ELEMENT VA   VACUUM                    0.0000E+00  0.0000E+00  0.0000E+00 !
ELEMENT {A}    FCC_A1                    10.0  0.0  0.0 !
ELEMENT {B}    BCC_A2                    20.0  0.0  0.0 !
FUNCTION GHSER{A} 298.15 {gh(A, variants.get(A, 0))}; 6000 N !
FUNCTION GHSER{B} 298.15 {gh(B, variants.get(B, 0))}; 6000 N !
TYPE_DEFINITION % SEQ * !
PHASE FCC_A1 % 2 1 1 !
CONSTITUENT FCC_A1 :{A},{B} : VA : !
PARAMETER G(FCC_A1,{A}:VA;0) 298.15 GHSER{A}; 6000 N !
PARAMETER G(FCC_A1,{B}:VA;0) 298.15 GHSER{B}+8000; 6000 N !
PARAMETER L(FCC_A1,{A},{B}:VA;0) 298.15 30000; 6000 N !
PHASE BCC_A2 % 2 1 1 !
CONSTITUENT BCC_A2 :{A},{B} : VA : !
PARAMETER G(BCC_A2,{A}:VA;0) 298.15 GHSER{A}+8000; 6000 N !
PARAMETER G(BCC_A2,{B}:VA;0) 298.15 GHSER{B}; 6000 N !
PARAMETER L(BCC_A2,{A},{B}:VA;0) 298.15 30000; 6000 N !
"""
    if compound == "line":
        t += f"""PHASE LINE % 2 {p} {q} !
CONSTITUENT LINE :{A}:{B}: !
PARAMETER G(LINE,{A}:{B};0) 298.15 +{p}*GHSER{A}+{q}*GHSER{B}-{15000 * (p + q)}; 6000 N !
"""
    elif compound == "gamma":
        t += f"""PHASE GAMMA % 2 1 1 !
CONSTITUENT GAMMA :{A},{B}:{A},{B}: !
PARAMETER G(GAMMA,{A}:{A};0) 298.15 +2*GHSER{A}+9000; 6000 N !
PARAMETER G(GAMMA,{B}:{B};0) 298.15 +2*GHSER{B}+9000; 6000 N !
PARAMETER G(GAMMA,{A}:{B};0) 298.15 +GHSER{A}+GHSER{B}-20000; 6000 N !
PARAMETER G(GAMMA,{B}:{A};0) 298.15 +GHSER{A}+GHSER{B}+3000; 6000 N !
"""
    return t


def write_tdb(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    p.write_text(text, encoding="utf-8")
    return p


# ------------------------------------------------------------------------------------------------ fake file results
def fres(file, lineage, centers=(), error=None):
    return {"file": file, "sha256": hashlib.sha256(file.encode()).hexdigest(), "lineage": lineage, "error": error,
            "intermediates": [{"phase": f"P{i}", "x_min": c - 0.01, "x_max": c + 0.01, "x_center": c, "n_points": 5} for i, c in enumerate(centers)],
            "terminals": []}


# ------------------------------------------------------------------------------------------------ rules (pure)
@pytest.mark.parametrize("lo,hi,terminal", [(0.02, 0.5, True), (0.0201, 0.5, False), (0.3, 0.98, True), (0.3, 0.9799, False), (0.0, 0.0, True),
                                            (1.0, 1.0, True), (0.45, 0.55, False)])
def test_terminal_solution_test_at_the_thresholds(lo, hi, terminal):
    assert BM.is_terminal(lo, hi) is terminal


def test_classify_phases_excludes_terminal_solutions_and_keeps_intermediates():
    pts = {"FCC_A1": [0.0, 0.001, 0.01], "BCC_A2": [0.99, 0.999], "LINE": [0.5, 0.5, 0.5], "GAMMA": [0.40, 0.42, 0.44, 0.50], "LIQUID": [0.005, 0.5, 0.995]}
    inter, term = BM.classify_phases(pts)
    assert term == ["BCC_A2", "FCC_A1", "LIQUID"]
    assert [i["phase"] for i in inter] == ["GAMMA", "LINE"]
    g = inter[0]
    assert (g["x_min"], g["x_max"], g["x_center"], g["n_points"]) == (0.40, 0.50, 0.43, 4)      # median of 0.40, 0.42, 0.44, 0.50
    assert inter[1]["x_center"] == 0.5 and inter[1]["x_min"] == inter[1]["x_max"] == 0.5


def test_a_phase_with_no_stable_point_is_not_listed():
    assert BM.classify_phases({"X": []}) == ([], [])


@pytest.mark.parametrize("centers,expected", [((0.50, 0.52), 1), ((0.50, 0.5201), 2), ((0.50, 0.52, 0.54), 1), ((0.50, 0.52, 0.5401), 2),
                                              ((0.30, 0.60), 2), ((0.5, 0.5), 1)])
def test_clustering_threshold_0_02_joins_and_0_0201_does_not(centers, expected):
    members = [{"x_center": c, "lineage": f"L{i}", "file": f"f{i}", "phase": "P"} for i, c in enumerate(centers)]
    assert len(BM.cluster_members(members)) == expected


def test_clustering_is_deterministic_in_any_input_order():
    members = [{"x_center": c, "lineage": f"L{i}", "file": f"f{i}", "phase": "P"} for i, c in enumerate((0.7, 0.5, 0.52, 0.3, 0.71))]
    a = BM.cluster_members(members)
    b = BM.cluster_members(list(reversed(members)))
    assert [[m["x_center"] for m in c] for c in a] == [[m["x_center"] for m in c] for c in b] == [[0.3], [0.5, 0.52], [0.7, 0.71]]


@pytest.mark.parametrize("k,n,inside", [(1, 2, True), (1, 3, False), (2, 3, True), (2, 4, True), (2, 5, False), (3, 5, True), (1, 1, True), (0, 2, False)])
def test_k_over_n_at_one_half_is_in_and_just_below_is_out(k, n, inside):
    assert BM.supports(k, n) is inside


def lineage_files(n, supporting, center=0.5):
    return [fres(f"f{i}", f"L{i}", [center] if i < supporting else []) for i in range(n)]


@pytest.mark.parametrize("n,k,inside", [(2, 1, True), (3, 1, False), (4, 2, True), (5, 2, False)])
def test_consensus_exactly_at_one_half_is_in(n, k, inside):
    c = BM.consensus(lineage_files(n, k))
    assert (len(c["manifest"]), len(c["not_in_manifest"])) == ((1, 0) if inside else (0, 1))
    entry = (c["manifest"] or c["not_in_manifest"])[0]
    assert (entry["k"], entry["n"]) == (k, n) and c["n_lineages"] == n


def test_not_in_manifest_clusters_are_listed_with_k_over_n_never_dropped():
    c = BM.consensus(lineage_files(4, 1))
    assert c["manifest"] == [] and c["not_in_manifest"][0]["k"] == 1 and c["not_in_manifest"][0]["n"] == 4 and c["not_in_manifest"][0]["files"] == ["f0"]


def test_several_files_of_one_lineage_count_once():
    files = [fres("a1", "Che16", [0.5]), fres("a2", "Che16", [0.5]), fres("b1", "Pov09", [])]
    c = BM.consensus(files)
    assert c["n_lineages"] == 2 and c["lineages"] == ["Che16", "Pov09"]
    e = c["manifest"][0]
    assert e["k"] == 1 and e["n"] == 2 and e["files"] == ["a1", "a2"] and e["phase_names_by_lineage"] == {"Che16": ["P0"]}
    # two files of one lineage must not make a 1-of-3 cluster look like 2-of-3
    c3 = BM.consensus([fres("a1", "L1", [0.5]), fres("a2", "L1", [0.5]), fres("b", "L2", []), fres("c", "L3", [])])
    assert c3["manifest"] == [] and c3["not_in_manifest"][0]["k"] == 1 and c3["not_in_manifest"][0]["n"] == 3


def test_a_failing_file_counts_in_n_and_supports_nothing():
    files = [fres("a", "L1", [0.5]), fres("b", "L2", error="RuntimeError: boom")]
    c = BM.consensus(files)
    assert c["n_lineages"] == 2 and len(c["manifest"]) == 1 and c["manifest"][0]["k"] == 1            # 1/2: in
    assert c["failed_files"] == [{"file": "b", "lineage": "L2", "error": "RuntimeError: boom"}]
    c2 = BM.consensus(files + [fres("c", "L3", error="x")])
    assert c2["n_lineages"] == 3 and c2["manifest"] == [] and len(c2["not_in_manifest"]) == 1          # 1/3: out
    assert BM.consensus([fres("b", "L2", error="x")])["manifest"] == []


def test_a_file_with_an_error_supports_no_cluster_even_if_it_carries_phases():
    c = BM.consensus([fres("a", "L1", [0.5]), fres("b", "L2", [0.5], error="RuntimeError: partial result")])
    assert c["n_lineages"] == 2 and c["manifest"][0]["k"] == 1 and c["manifest"][0]["files"] == ["a"]


def test_consensus_cluster_summary_fields():
    files = [fres("a", "L1", [0.50]), fres("b", "L2", [0.52]), fres("c", "L3", [0.9])]
    c = BM.consensus(files)
    e = c["manifest"][0]
    assert e["x_center"] == 0.51 and e["x_min"] == 0.49 and e["x_max"] == 0.53 and e["k"] == 2 and e["n"] == 3
    assert e["phase_names_by_lineage"] == {"L1": ["P0"], "L2": ["P0"]} and e["files"] == ["a", "b"]


# ------------------------------------------------------------------------------------------------ evaluator cache
def test_each_distinct_file_is_evaluated_once_cached_by_sha256(tmp_path):
    calls = []
    ev = BM.Evaluator(lambda p, label: calls.append(p.name) or {"file": p.name, "sha256": BM.sha256_file(p), "error": None, "intermediates": []})
    a = write_tdb(tmp_path, "FeSi-12Ohn.tdb", "same text")
    b = write_tdb(tmp_path / "copy", "FeSi-12Ohn-copy.tdb", "same text")
    c = write_tdb(tmp_path, "FeSi-17Cui.tdb", "other text")
    for p in (a, a, b, c, c):
        ev(p, "FE-SI")
    assert ev.n_evaluations == 2 and calls == ["FeSi-12Ohn.tdb", "FeSi-17Cui.tdb"]


# ------------------------------------------------------------------------------------------------ systems, per-system unit (fake engine)
def fake_engine(per_system):
    """audit(elements, dir) -> the accepted lists given per ternary (sorted element key)."""
    def audit(elements, tdb_dir):
        key = "-".join(sorted(e.title() for e in elements))
        if key not in per_system:
            raise RuntimeError(f"Need 3 binary pairs for {elements}, found 0")
        return {label: [Path(tdb_dir) / n for n in names] for label, names in per_system[key].items()}, []
    return BM.Engine(audit, lambda stem: stem.split("-")[1])


def fake_evaluator(centers_by_file, calls=None):
    def ev(path, label):
        if calls is not None:
            calls.append(path.name)
        spec = centers_by_file.get(path.name, [])
        return {"file": path.name, "sha256": BM.sha256_file(path), "pair": label, "error": spec if isinstance(spec, str) else None,
                "intermediates": [] if isinstance(spec, str) else [{"phase": "P", "x_min": c, "x_max": c, "x_center": c, "n_points": 3} for c in spec], "terminals": []}
    return BM.Evaluator(ev)


def touch_all(folder, names):
    for n in names:
        write_tdb(folder, n, "text " + n)


def test_the_manifest_of_an_edge_uses_the_accepted_lineages_of_that_system(tmp_path):
    names = ["FeSi-12Ohn.tdb", "FeSi-17Cui.tdb", "FeSi-20Xyz.tdb", "FeLa-09Pov.tdb", "LaSi-10Zho.tdb", "FePs-11Abc.tdb", "PSi-20Xu.tdb"]
    touch_all(tmp_path, names)
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-17Cui.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]},
           "Fe-P-Si": {"FE-P": ["FePs-11Abc.tdb"], "FE-SI": ["FeSi-12Ohn.tdb", "FeSi-20Xyz.tdb"], "P-SI": ["PSi-20Xu.tdb"]}}
    ev = fake_evaluator({"FeSi-17Cui.tdb": [0.5], "FeSi-12Ohn.tdb": [0.5], "FeSi-20Xyz.tdb": []})
    man = BM.build_manifest([("Fe", "La", "Si"), ("Fe", "P", "Si")], tmp_path, fake_engine(per), ev, today="d")
    x, y = man["systems"]["Fe-La-Si"]["edges"]["FE-SI"], man["systems"]["Fe-P-Si"]["edges"]["FE-SI"]
    assert [f["file"] for f in x["accepted_files"]] == ["FeSi-17Cui.tdb"] and x["n_lineages"] == 1 and x["manifest"][0]["k"] == 1
    assert [f["file"] for f in y["accepted_files"]] == ["FeSi-12Ohn.tdb", "FeSi-20Xyz.tdb"] and y["n_lineages"] == 2
    assert (y["manifest"][0]["k"], y["manifest"][0]["n"]) == (1, 2)                           # in: exactly 1/2 of THIS system's lineages
    row = [r for r in man["informational"] if r["pair"] == "FE-SI"][0]
    assert row["lists_agree"] is False and row["manifest_agrees"] is True
    assert row["lists"]["Fe-La-Si"] == ["FeSi-17Cui.tdb"] and row["lists"]["Fe-P-Si"] == ["FeSi-12Ohn.tdb", "FeSi-20Xyz.tdb"]


def test_a_pair_in_one_system_only_is_not_in_the_informational_section(tmp_path):
    touch_all(tmp_path, ["FeLa-09Pov.tdb", "FeSi-12Ohn.tdb", "LaSi-10Zho.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]}}
    man = BM.build_manifest([("Fe", "La", "Si")], tmp_path, fake_engine(per), fake_evaluator({}), today="d")
    assert man["informational"] == [] and "none" in BM.render(man).split("(informational; changes nothing)")[1]


def test_the_informational_section_reports_differing_manifest_compounds(tmp_path):
    touch_all(tmp_path, ["FeSi-12Ohn.tdb", "FeSi-17Cui.tdb", "FeLa-09Pov.tdb", "LaSi-10Zho.tdb", "FePs-11Abc.tdb", "PSi-20Xu.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-17Cui.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]},
           "Fe-P-Si": {"FE-P": ["FePs-11Abc.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "P-SI": ["PSi-20Xu.tdb"]}}
    ev = fake_evaluator({"FeSi-17Cui.tdb": [0.5], "FeSi-12Ohn.tdb": [0.667]})
    man = BM.build_manifest([("Fe", "La", "Si"), ("Fe", "P", "Si")], tmp_path, fake_engine(per), ev, today="d")
    row = man["informational"][0]
    assert row["pair"] == "FE-SI" and row["lists_agree"] is False and row["manifest_agrees"] is False
    assert row["manifest_x_centers"] == {"Fe-La-Si": [0.5], "Fe-P-Si": [0.667]}
    text = BM.render(man)
    assert "| FE-SI | Fe-La-Si, Fe-P-Si | NO | NO |" in text


def test_a_system_whose_audit_fails_is_reported_and_does_not_stop_the_others(tmp_path):
    touch_all(tmp_path, ["FeLa-09Pov.tdb", "FeSi-12Ohn.tdb", "LaSi-10Zho.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]}}
    man = BM.build_manifest([("Mn", "Ni", "Sn"), ("Fe", "La", "Si")], tmp_path, fake_engine(per), fake_evaluator({}), today="d")
    assert "Need 3 binary pairs" in man["systems"]["Mn-Ni-Sn"]["audit_error"] and man["systems"]["Fe-La-Si"]["audit_error"] is None
    assert "audit error (no manifest for this system)" in BM.render(man)
    bad = BM.build_manifest([("Fe", "La", "Si")], tmp_path, BM.Engine(error="ModuleNotFoundError: pycalphad"), fake_evaluator({}), today="d")
    assert "engine not importable" in bad["systems"]["Fe-La-Si"]["audit_error"]


def test_each_distinct_file_is_evaluated_once_across_systems(tmp_path):
    touch_all(tmp_path, ["FeSi-12Ohn.tdb", "FeLa-09Pov.tdb", "LaSi-10Zho.tdb", "FePs-11Abc.tdb", "PSi-20Xu.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]},
           "Fe-P-Si": {"FE-P": ["FePs-11Abc.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "P-SI": ["PSi-20Xu.tdb"]}}
    calls = []
    ev = fake_evaluator({}, calls)
    man = BM.build_manifest([("Fe", "La", "Si"), ("Fe", "P", "Si")], tmp_path, fake_engine(per), ev, today="d")
    assert sorted(calls) == sorted(set(calls)) and len(calls) == 5 and man["meta"]["n_file_evaluations"] == 5
    assert man["informational"][0]["lists_agree"] is True


def test_the_pair_restriction_builds_only_those_edges(tmp_path):
    touch_all(tmp_path, ["FeLa-09Pov.tdb", "FeSi-12Ohn.tdb", "LaSi-10Zho.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]}}
    man = BM.build_manifest([("Fe", "La", "Si")], tmp_path, fake_engine(per), fake_evaluator({}), only_pairs={"FE-SI"}, today="d")
    assert list(man["systems"]["Fe-La-Si"]["edges"]) == ["FE-SI"]


def test_the_default_campaign_is_the_eight_systems_and_eighteen_pairs():
    assert BM.CAMPAIGN_SYSTEMS == ["Fe-La-Si", "B-Fe-Nd", "Mn-Ni-Sn", "Al-Fe-Mn", "Mn-Ni-Si", "Fe-P-Si", "Fe-Mn-P", "Al-Fe-Si"]
    pairs = {p for s in BM.CAMPAIGN_SYSTEMS for p in BM.edges_of(BM.parse_system(s))}
    assert pairs == {"FE-LA", "FE-SI", "LA-SI", "B-FE", "B-ND", "FE-ND", "MN-NI", "MN-SN", "NI-SN", "AL-FE", "AL-MN", "FE-MN", "MN-SI", "NI-SI", "FE-P", "P-SI",
                     "AL-SI", "MN-P"} and len(pairs) == 18


def test_parse_arguments():
    assert BM.parse_system("sn-Ni-mn") == ("Mn", "Ni", "Sn") and BM.parse_pair("si-Fe") == "FE-SI"
    for bad in ("Fe-Si", "Fe-Fe-Si", "X1-Fe-Si"):
        with pytest.raises(ValueError):
            BM.parse_system(bad)
    for bad in ("Fe", "Fe-Fe", "Fe-Si-La"):
        with pytest.raises(ValueError):
            BM.parse_pair(bad)


# ------------------------------------------------------------------------------------------------ output
def sample_manifest(tmp_path, day="2026-12-02"):
    touch_all(tmp_path, ["FeLa-09Pov.tdb", "FeSi-12Ohn.tdb", "LaSi-10Zho.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]}}
    return BM.build_manifest([("Fe", "La", "Si")], tmp_path, fake_engine(per), fake_evaluator({"FeSi-12Ohn.tdb": [0.5], "FeLa-09Pov.tdb": [0.25, 0.4]}), today=day)


def test_the_label_is_in_the_report_header_verbatim(tmp_path):
    text = BM.render(sample_manifest(tmp_path))
    assert BM.LABEL in text.split("## ")[0]
    assert BM.LABEL == ("CALPHAD 300 K lineage-consensus proxy for experimentally established low-temperature binary compounds; extrapolated assessments "
                        "can show phases that are not observed; independent of Materials Project; the presence of these compounds in a DFT database and "
                        "their E_hull are NOT evaluated here")
    assert json.loads(json.dumps(sample_manifest(tmp_path), default=str))["meta"]["label"] == BM.LABEL


def test_the_json_carries_the_rules_the_grid_and_every_accepted_file_hash(tmp_path):
    man = sample_manifest(tmp_path)
    m = man["meta"]
    assert m["temperature_K"] == 300.0 and m["pressure_Pa"] == 101325.0 and m["grid"]["n"] == 199 and m["grid"]["first"] == 0.005 and m["grid"]["last"] == 0.995
    assert m["thresholds"] == {"fraction_stable_above": 1e-3, "terminal_x_low": 0.02, "terminal_x_high": 0.98, "cluster_tol": 0.02,
                               "min_support_k_over_n": 0.5, "pdens": 500}
    assert "pycalphad_version" in m
    for e in man["systems"]["Fe-La-Si"]["edges"].values():
        for f in e["accepted_files"]:
            assert f["sha256"] == hashlib.sha256((tmp_path / f["file"]).read_bytes()).hexdigest()


def test_the_grid_is_199_points_from_0_005_to_0_995():
    g = BM.grid()
    assert len(g) == 199 and g[0] == 0.005 and g[-1] == 0.995 and g[99] == 0.5 and len(set(g)) == 199


def test_the_output_is_deterministic_apart_from_date_and_timing(tmp_path):
    a = BM.render(sample_manifest(tmp_path / "a", "2026-12-02"))
    b = BM.render(sample_manifest(tmp_path / "b", "2030-01-01"))
    strip = lambda t: "\n".join(l for l in t.splitlines() if not l.startswith(("Date:", "Timing:")))
    assert strip(a).replace(str(tmp_path / "a"), "") == strip(b).replace(str(tmp_path / "b"), "") and a != b
    ja = json.dumps(sample_manifest(tmp_path / "c", "2026-12-02"), sort_keys=True, default=str)
    jb = json.dumps(sample_manifest(tmp_path / "c", "2026-12-02"), sort_keys=True, default=str)
    drop = lambda s: re.sub(r'"elapsed_s": [0-9.]+', "", s)
    assert drop(ja) == drop(jb)


def test_cli_prints_by_default_and_writes_only_what_is_asked(tmp_path, capsys, monkeypatch):
    touch_all(tmp_path / "tdb", ["FeLa-09Pov.tdb", "FeSi-12Ohn.tdb", "LaSi-10Zho.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]}}
    monkeypatch.chdir(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    argv = ["--tdb-dir", str(tmp_path / "tdb"), "--system", "Fe-La-Si"]
    assert BM.main(argv, engine=fake_engine(per), evaluator=fake_evaluator({})) == 0
    assert "# Binary-compound manifest" in capsys.readouterr().out and sorted(p.name for p in tmp_path.iterdir()) == before
    out, js = tmp_path / "o" / "m.md", tmp_path / "o" / "m.json"
    assert BM.main(argv + ["--out", str(out), "--json", str(js)], engine=fake_engine(per), evaluator=fake_evaluator({})) == 0
    assert out.read_text().startswith("# Binary-compound manifest") and json.loads(js.read_text())["meta"]["label"] == BM.LABEL


def tree_snapshot(root):
    snap = {}
    for p in Path(root).rglob("*"):
        parts = p.relative_to(root).parts
        if ".git" in parts or "__pycache__" in parts or ".pytest_cache" in parts or not p.is_file():
            continue
        st = p.stat()
        snap[p.relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)
    return snap


def test_nothing_outside_the_folder_is_written(tmp_path):
    touch_all(tmp_path / "tdb", ["FeLa-09Pov.tdb", "FeSi-12Ohn.tdb", "LaSi-10Zho.tdb"])
    per = {"Fe-La-Si": {"FE-LA": ["FeLa-09Pov.tdb"], "FE-SI": ["FeSi-12Ohn.tdb"], "LA-SI": ["LaSi-10Zho.tdb"]}}
    before = tree_snapshot(REPO)
    BM.main(["--tdb-dir", str(tmp_path / "tdb"), "--system", "Fe-La-Si"], engine=fake_engine(per), evaluator=fake_evaluator({}))
    BM.main(["--tdb-dir", str(tmp_path / "tdb"), "--system", "Fe-La-Si", "--out", str(tmp_path / "m.md"), "--json", str(tmp_path / "m.json")],
            engine=fake_engine(per), evaluator=fake_evaluator({}))
    assert tree_snapshot(REPO) == before


def test_bad_arguments_exit_nonzero():
    for argv in (["--system", "Fe-Si"], ["--pair", "Fe"], ["--bogus"]):
        with pytest.raises(SystemExit) as e:
            BM.main(argv, engine=BM.Engine(error="x"))
        assert e.value.code == 2


# ------------------------------------------------------------------------------------------------ anti-circularity guard
def test_the_module_imports_no_materials_project_code_in_a_fresh_interpreter():
    code = ("import importlib.util, sys\n"
            f"spec = importlib.util.spec_from_file_location('bm', {str(MODULE)!r})\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "bad = [k for k in sys.modules if k.split('.')[0] in ('mp_api', 'pymatgen', 'emmet', 'mp_api_client')]\n"
            "assert not bad, bad\n"
            "print('clean')\n")
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "clean", r.stderr


def test_the_module_source_has_no_materials_project_import_or_data_access():
    src = MODULE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names] + [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    names += [c.args[0].value for c in ast.walk(tree) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "import_module" and c.args and isinstance(c.args[0], ast.Constant)]
    for n in names:
        assert n.split(".")[0] not in ("mp_api", "pymatgen", "emmet", "requests", "urllib", "socket", "psycopg2"), n
    for pat in (r"MPRester", r"mp_api", r"e_above_hull", r"get_entries", r"pymatgen", r"dft_sisso_predictor", r"MP_API_KEY"):
        assert not re.search(pat, src), pat


def test_a_bare_pair_is_never_the_unit_in_the_source():
    src = MODULE.read_text(encoding="utf-8")
    assert "engine.audit(" in src and src.count("engine.audit(") == 1 and "def build_system" in src
    for name in ("def audit_binary_candidates", "def extract_lineage", "def build_index", "def find_binaries", "def _ghser_norm"):
        assert name not in src                                                       # engine logic is imported, never copied


def test_the_frozen_files_are_unchanged():
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / "stage_five/contract_v2/CONTRACT_V2_1_FREEZE.sha256").read_text().splitlines() if ln.strip()}
    for name, want in man.items():
        assert hashlib.sha256((REPO / "stage_five/contract_v2" / name).read_bytes()).hexdigest() == want, name


# ------------------------------------------------------------------------------------------------ pycalphad on hand-written TDBs
@pytest.fixture(scope="module")
def tdb_folder(tmp_path_factory):
    return tmp_path_factory.mktemp("tdbs")


@needs_pycalphad
def test_a_line_compound_is_found_at_the_right_x_and_terminal_solutions_are_excluded(tdb_folder):
    p = write_tdb(tdb_folder, "AB-11Aaa.tdb", tdb_text("A", "B", compound="line", p=1, q=1))
    r = BM.evaluate_file(p, "A-B")
    assert r["error"] is None and r["terminals"] == ["BCC_A2", "FCC_A1"]
    assert [i["phase"] for i in r["intermediates"]] == ["LINE"]
    i = r["intermediates"][0]
    assert abs(i["x_center"] - 0.5) < 1e-6 and abs(i["x_min"] - 0.5) < 1e-6 and abs(i["x_max"] - 0.5) < 1e-6 and i["n_points"] > 50
    assert r["sha256"] == hashlib.sha256(p.read_bytes()).hexdigest() and r["file"] == "AB-11Aaa.tdb"


@needs_pycalphad
def test_a_line_compound_at_another_composition(tdb_folder):
    p = write_tdb(tdb_folder, "AB-12Bbb.tdb", tdb_text("A", "B", compound="line", p=1, q=2))
    r = BM.evaluate_file(p, "A-B")
    assert [i["phase"] for i in r["intermediates"]] == ["LINE"] and abs(r["intermediates"][0]["x_center"] - 2 / 3) < 1e-6


@needs_pycalphad
def test_a_non_stoichiometric_intermetallic_has_a_range(tdb_folder):
    p = write_tdb(tdb_folder, "AB-13Ccc.tdb", tdb_text("A", "B", compound="gamma"))
    r = BM.evaluate_file(p, "A-B")
    assert [i["phase"] for i in r["intermediates"]] == ["GAMMA"] and r["terminals"] == ["BCC_A2", "FCC_A1"]
    g = r["intermediates"][0]
    assert 0.45 < g["x_min"] < 0.5 < g["x_max"] < 0.55 and abs(g["x_center"] - 0.5) < 0.01


@needs_pycalphad
def test_a_file_without_a_compound_has_only_terminal_solutions(tdb_folder):
    r = BM.evaluate_file(write_tdb(tdb_folder, "AB-14Ddd.tdb", tdb_text("A", "B")), "A-B")
    assert r["error"] is None and r["intermediates"] == [] and r["terminals"] == ["BCC_A2", "FCC_A1"]


@needs_pycalphad
def test_the_second_element_of_the_pair_label_is_the_grid_axis(tdb_folder):
    p = write_tdb(tdb_folder, "AB-12Bbb-again.tdb", tdb_text("A", "B", compound="line", p=1, q=2))
    r = BM.evaluate_file(p, "B-A")                                           # swapped label: x is now x(A) = 1/3
    assert abs(r["intermediates"][0]["x_center"] - 1 / 3) < 1e-6


@needs_pycalphad
def test_an_unusable_file_is_reported_not_raised(tdb_folder):
    bad = write_tdb(tdb_folder, "AB-15Eee.tdb", "this is not a tdb file")
    r = BM.evaluate_file(bad, "A-B")
    assert r["error"] and r["intermediates"] == []
    other = write_tdb(tdb_folder, "AC-15Fff.tdb", tdb_text("A", "C"))
    r2 = BM.evaluate_file(other, "A-B")
    assert r2["error"] and "does not contain both elements" in r2["error"]


@needs_pycalphad
def test_the_pycalphad_call_is_in_the_module_with_the_engines_pdens():
    src = MODULE.read_text(encoding="utf-8")
    assert src.count("equilibrium(db,") == 1 and "calc_opts={\"pdens\": PDENS}" in src and BM.PDENS == 500
    import general_ensemble as ge
    assert "pdens" in (REPO / "stage_five/general_ensemble.py").read_text() and callable(ge.audit_binary_candidates)


@needs_pycalphad
def test_a_failing_file_in_a_real_run_counts_in_n(tdb_folder):
    files = [BM.evaluate_file(write_tdb(tdb_folder, "AB-16Ggg.tdb", tdb_text("A", "B", compound="line")), "A-B"),
             BM.evaluate_file(write_tdb(tdb_folder, "AB-17Hhh.tdb", "broken"), "A-B")]
    for f, lin in zip(files, ("Ggg16", "Hhh17")):
        f["lineage"] = lin
    c = BM.consensus(files)
    assert c["n_lineages"] == 2 and len(c["manifest"]) == 1 and len(c["failed_files"]) == 1


# ---- the real engine audit on two synthetic ternaries sharing one pair (its GHSER filter votes over the whole ternary)
def ternary_folder(tmp_path):
    d = tmp_path / "tdb"
    write_tdb(d, "FeSi-12Ohn.tdb", tdb_text("FE", "SI", compound="line", p=1, q=1, variants={"FE": 1}))        # Fe GHSER variant 1
    write_tdb(d, "FeSi-17Cui.tdb", tdb_text("FE", "SI", compound="line", p=1, q=2, variants={"FE": 2}))        # Fe GHSER variant 2
    write_tdb(d, "FeLa-09Pov.tdb", tdb_text("FE", "LA", compound="line", variants={"FE": 2}))
    write_tdb(d, "LaSi-10Zho.tdb", tdb_text("LA", "SI", compound="line"))
    write_tdb(d, "FeP-23Suu.tdb", tdb_text("FE", "P", compound="line", variants={"FE": 1}))
    write_tdb(d, "PSi-20Xuu.tdb", tdb_text("P", "SI", compound="line"))
    return d


@needs_pycalphad
def test_the_same_pair_gets_different_accepted_lists_in_two_systems_and_each_manifest_uses_its_own(tmp_path):
    d = ternary_folder(tmp_path)
    engine = BM.Engine.real()
    assert engine.error is None
    man = BM.build_manifest([("Fe", "La", "Si"), ("Fe", "P", "Si")], d, engine, today="d")
    x, y = man["systems"]["Fe-La-Si"], man["systems"]["Fe-P-Si"]
    assert x["audit_error"] is None and y["audit_error"] is None
    fx, fy = x["edges"]["FE-SI"], y["edges"]["FE-SI"]
    assert [f["file"] for f in fx["accepted_files"]] == ["FeSi-17Cui.tdb"] and [f["file"] for f in fy["accepted_files"]] == ["FeSi-12Ohn.tdb"]
    assert any("conflicting GHSERFE" in e for e in fx["excluded_by_audit"]) and any("conflicting GHSERFE" in e for e in fy["excluded_by_audit"])
    assert fx["lineages"] == ["Cui17"] and fy["lineages"] == ["Ohn12"] and fx["n_lineages"] == fy["n_lineages"] == 1
    assert abs(fx["manifest"][0]["x_center"] - 2 / 3) < 1e-6 and abs(fy["manifest"][0]["x_center"] - 0.5) < 1e-6       # each from its own file
    row = [r for r in man["informational"] if r["pair"] == "FE-SI"]
    assert len(row) == 1 and row[0]["lists_agree"] is False and row[0]["manifest_agrees"] is False and row[0]["systems"] == ["Fe-La-Si", "Fe-P-Si"]
    text = BM.render(man)
    assert "| FE-SI | Fe-La-Si, Fe-P-Si | NO | NO |" in text and BM.LABEL in text
    assert man["meta"]["n_file_evaluations"] == 5 + 1 and man["meta"]["pycalphad_version"]
    other = [f for f in x["edges"]["FE-LA"]["accepted_files"]]
    assert [f["file"] for f in other] == ["FeLa-09Pov.tdb"]                                               # the shared-nothing edges are unaffected


@needs_pycalphad
def test_the_real_engine_names_are_there_to_import():
    import general_ensemble as ge
    assert BM.Engine.real().audit is ge.audit_binary_candidates and BM.Engine.real().extract_lineage is ge.extract_lineage
    assert ge.extract_lineage("FeLa-16Che") == "Che16"
