"""Tests of edge_diag.py and edge_diag_compare.py on SYNTHETIC data only: no pycalphad, no TDB, no network, nothing from the repository's results.

Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/edge_diag/tests
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path.insert(0, str(PKG))
import edge_diag as ed            # noqa: E402
import edge_diag_compare as cmp   # noqa: E402

TOL = 1.0


def P(T, x, phases, G, status="direct"):
    return {"T": T, "x": x, "phases": phases, "G": G, "status": status}


# ---- classification --------------------------------------------------------------------------------------------

def boundary_assertions(mod):
    """The checks that pin the boundary at exactly EDGE_TOL_J; also run against deliberately broken copies (see below)."""
    c = mod.classify_point
    assert c(["A"], -1000.0, ["A"], -1000.0 + TOL, TOL) == ("match", TOL)                 # |dG| == tol is inside
    assert c(["A"], -1000.0, ["A"], -1000.0 - TOL, TOL)[0] == "match"                     # and on the negative side
    assert c(["A"], -1000.0, ["B"], -1000.0 + TOL, TOL)[0] == "label_only"                # differing phases at exactly tol
    assert c(["A"], 0.0, ["A"], 1.0000000000000002, TOL)[0] == "energy"                   # the next float above tol
    assert c(["A"], 0.0, ["A"], -1.0000000000000002, TOL)[0] == "energy"
    assert c(["A"], 0.0, ["B"], 1.0000000000000002, TOL)[0] == "energy"                   # energy whatever the phase sets
    assert c(["A"], 0.0, ["A"], 5.0, TOL)[0] == "energy"
    assert c(["A"], 0.0, ["A"], -5.0, TOL)[0] == "energy"


def test_boundary_at_exactly_the_tolerance():
    boundary_assertions(ed)


def test_each_of_the_four_classes():
    assert ed.classify_point(["BCC_A2"], -5000.0, ["BCC_A2"], -5000.0, TOL) == ("match", 0.0)
    assert ed.classify_point(["BCC_A2"], -5000.0, ["BCC_B2"], -5000.5, TOL) == ("label_only", -0.5)
    assert ed.classify_point(["BCC_A2"], -5000.0, ["BCC_A2"], -4990.0, TOL) == ("energy", 10.0)
    assert ed.classify_point(["BCC_A2"], -5000.0, ["FCC_A1"], -4990.0, TOL)[0] == "energy"
    assert ed.classify_point(["BCC_A2"], -5000.0, ["BCC_A2"], None, TOL) == ("unverified", None)


@pytest.mark.parametrize("ref_g,mer_g", [(None, -1.0), (-1.0, None), (None, None)])
def test_a_missing_g_is_unverified_whatever_the_phases(ref_g, mer_g):
    assert ed.classify_point(["A"], ref_g, ["B"], mer_g, TOL) == ("unverified", None)
    assert ed.classify_point(None, ref_g, None, mer_g, TOL) == ("unverified", None)


def test_phase_sets_compare_as_sets_not_as_ordered_lists():
    assert ed.classify_point(["A", "B"], 0.0, ["B", "A"], 0.0, TOL)[0] == "match"
    assert ed.classify_point(["A", "B"], 0.0, ["A"], 0.0, TOL)[0] == "label_only"


def test_dg_is_merged_minus_reference():
    assert ed.classify_point(["A"], 100.0, ["A"], 100.25, TOL)[1] == pytest.approx(0.25)
    assert ed.classify_point(["A"], 100.0, ["A"], 99.75, TOL)[1] == pytest.approx(-0.25)


def test_classify_points_records_and_guards():
    ref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -30.0), P(800.0, 0.35, None, None, "failed")]
    mer = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["B"], -20.5), P(800.0, 0.25, ["A"], -40.0), P(800.0, 0.35, ["A"], -1.0)]
    recs = ed.classify_points(ref, mer, TOL)
    assert [r["class"] for r in recs] == ["match", "label_only", "energy", "unverified"]
    assert recs[1]["ref_phases"] == ["A"] and recs[1]["phases"] == ["B"] and recs[1]["dG"] == pytest.approx(-0.5)   # both phase sets and dG kept
    assert recs[3]["dG"] is None and recs[3]["ref_G"] is None
    with pytest.raises(ValueError):
        ed.classify_points(ref, mer[:3], TOL)
    with pytest.raises(ValueError):
        ed.classify_points(ref[:1], [P(800.0, 0.06, ["A"], -10.0)], TOL)


def test_counts_and_the_engine_number():
    recs = [{"class": c} for c in ["match"] * 25 + ["label_only"] * 2 + ["energy"] * 1 + ["unverified"] * 2]
    k = ed.count_classes(recs)
    assert (k["match"], k["label_only"], k["energy"], k["unverified"]) == (25, 2, 1, 2)
    assert k["n_mis"] == 3 and k["n_unv"] == 2 and k["n_points"] == 30    # n_mis = label_only + energy


def test_non_match_points_are_everything_but_match():
    recs = [{"class": "match"}, {"class": "label_only"}, {"class": "unverified"}, {"class": "energy"}]
    assert [r["class"] for r in ed.non_match_points(recs)] == ["label_only", "unverified", "energy"]


# ---- mutation check of the boundary (the tests above must notice a broken classifier) ------------------------------

def _mutant(replace_from, replace_to):
    src = (PKG / "edge_diag.py").read_text(encoding="utf-8")
    assert src.count(replace_from) == 1, replace_from
    spec = importlib.util.spec_from_loader("edge_diag_mutant", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(PKG / "edge_diag.py")
    exec(compile(src.replace(replace_from, replace_to), "edge_diag_mutant", "exec"), mod.__dict__)
    return mod


@pytest.mark.parametrize("old,new", [
    ("if abs(dg) > tol:", "if abs(dg) >= tol:"),             # the boundary moved inside
    ("if abs(dg) > tol:", "if abs(dg) > tol * 1.5:"),        # too loose
    ("if abs(dg) > tol:", "if dg > tol:"),                   # sign ignored on the negative side
    ("if abs(dg) > tol:", "if abs(dg) > tol + 1e-9:"),       # just above the boundary is let through
    ("""    same = tuple(sorted(ref_phases or ())) == tuple(sorted(merged_phases or ()))
""", """    same = True
"""),                                                         # label_only can never be produced
])
def test_boundary_mutants_are_caught(old, new):
    boundary_assertions(ed)            # the real function passes ...
    with pytest.raises(AssertionError):
        boundary_assertions(_mutant(old, new))   # ... and every broken copy fails


# ---- reproduction check against the committed ensemble file --------------------------------------------------------------

def test_parse_committed_failure_reason():
    combo = {"survived": False, "failure_stage": "edge_check", "failure_reason": "FE-SI (FeSi-14Yua.tdb): 2 mismatches, 1 unverified"}
    c = ed.parse_committed(combo, "FeSi-14Yua.tdb")
    assert (c["n_mis"], c["n_unv"], c["reason_file"]) == (2, 1, "FeSi-14Yua.tdb")
    assert ed.parse_committed({"survived": True, "failure_stage": None, "failure_reason": None}, "x")["n_mis"] == 0


def test_reproduction_check_cases():
    fail = ed.parse_committed({"survived": False, "failure_stage": "edge_check",
                               "failure_reason": "FE-SI (FeSi-14Yua.tdb): 2 mismatches, 0 unverified"}, "FeSi-14Yua.tdb")
    ok = ed.reproduction_check(fail, {"n_mis": 2, "n_unv": 0}, "FeSi-14Yua.tdb", 2)
    assert ok["reproduces"] is True
    bad = ed.reproduction_check(fail, {"n_mis": 0, "n_unv": 0}, "FeSi-14Yua.tdb", 2)
    assert bad["reproduces"] is False and "2 mismatches" in bad["expected"] and "0 mismatches" in bad["found"]     # a difference is shown, not hidden
    surv = ed.parse_committed({"survived": True}, "FeSi-12Ohn.tdb")
    assert ed.reproduction_check(surv, {"n_mis": 0, "n_unv": 2}, "FeSi-12Ohn.tdb", 2)["reproduces"] is True
    assert ed.reproduction_check(surv, {"n_mis": 1, "n_unv": 0}, "FeSi-12Ohn.tdb", 2)["reproduces"] is False
    assert ed.reproduction_check(surv, {"n_mis": 0, "n_unv": 3}, "FeSi-12Ohn.tdb", 2)["reproduces"] is False
    merge = ed.parse_committed({"survived": False, "failure_stage": "merge", "failure_reason": "boom"}, "FeSi-12Ohn.tdb")
    assert ed.reproduction_check(merge, {"n_mis": 0, "n_unv": 0}, "FeSi-12Ohn.tdb", 2)["reproduces"] is None
    other = ed.parse_committed({"survived": False, "failure_stage": "edge_check",
                                "failure_reason": "FE-LA (FeLa-09Pov.tdb): 1 mismatches, 0 unverified"}, "FeSi-12Ohn.tdb")
    assert ed.reproduction_check(other, {"n_mis": 0, "n_unv": 0}, "FeSi-12Ohn.tdb", 2)["reproduces"] is True      # Fe-Si passed, another file failed


# ---- combination selection and file lookup ------------------------------------------------------------------------------

def _ensemble():
    combos = []
    for fesi in ("FeSi-91Lac-LB", "FeSi-23Wit", "FeSi-12Ohn", "FeSi-14Yua", "FeSi-17Cui"):
        for fela in ("FeLa-09Pov", "FeLa-23Su"):
            for lasi in ("LaSi-10Zho", "LaSi-20Xu"):
                combos.append({"combo_id": f"{fesi}___{fela}___{lasi}", "files": [f"{fesi}.tdb", f"{fela}.tdb", f"{lasi}.tdb"]})
    return {"combinations": combos}


def test_select_combinations_takes_the_four_fesi_files_only_sorted():
    chosen = ed.select_combinations(_ensemble())
    assert len(chosen) == 16 == ed.EXPECTED_COMBINATIONS
    assert [c["combo_id"] for c, _ in chosen] == sorted(c["combo_id"] for c, _ in chosen)
    assert {f for _, f in chosen} == set(ed.FESI_FILES)
    assert all("91Lac" not in c["combo_id"] for c, _ in chosen)


def test_locate_files_unique_missing_and_duplicate(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "FeSi-12Ohn.tdb").write_text("x")
    (tmp_path / "a" / "FeLa-09Pov.tdb").write_text("y")
    got = ed.locate_files(tmp_path, ["FeSi-12Ohn.tdb", "FeLa-09Pov.tdb"])
    assert got["FeSi-12Ohn.tdb"] == tmp_path / "a" / "FeSi-12Ohn.tdb"
    with pytest.raises(LookupError, match="not found"):
        ed.locate_files(tmp_path, ["FeSi-14Yua.tdb"])
    (tmp_path / "b" / "FeSi-12Ohn.tdb").write_text("x")
    with pytest.raises(LookupError, match="2 files"):
        ed.locate_files(tmp_path, ["FeSi-12Ohn.tdb"])


def test_sha256_file(tmp_path):
    f = tmp_path / "t.tdb"
    f.write_bytes(b"abc")
    assert ed.sha256_file(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


# ---- refusals ------------------------------------------------------------------------------------------------------------

def test_refuses_an_existing_out_dir_before_anything_else(tmp_path, monkeypatch):
    out = tmp_path / "exists"
    out.mkdir()
    (out / "keep.txt").write_text("mine")
    monkeypatch.setattr(ed, "load_engine", lambda: pytest.fail("the engine was loaded before the refusal"))
    code = ed.main(["--tdb-dir", str(tmp_path), "--ensemble", str(tmp_path / "e.json"), "--out-dir", str(out), "--label", "desktop"])
    assert code == 2 and [p.name for p in out.iterdir()] == ["keep.txt"]


def test_refuses_the_same_way_as_a_script_under_python_dash_i(tmp_path):
    out = tmp_path / "exists"
    out.mkdir()
    r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "edge_diag.py"), "--tdb-dir", str(tmp_path), "--ensemble", "e.json",
                        "--out-dir", str(out), "--label", "desktop"], capture_output=True, text=True)
    assert r.returncode == 2 and "REFUSED" in r.stderr and list(out.iterdir()) == []


def test_unreadable_ensemble_and_missing_file_stop_before_the_engine(tmp_path, monkeypatch):
    monkeypatch.setattr(ed, "load_engine", lambda: pytest.fail("the engine was loaded too early"))
    assert ed.main(["--tdb-dir", str(tmp_path), "--ensemble", str(tmp_path / "none.json"), "--out-dir", str(tmp_path / "o"), "--label", "desktop"]) == 2
    (tmp_path / "e.json").write_text(json.dumps(_ensemble()))
    assert ed.main(["--tdb-dir", str(tmp_path), "--ensemble", str(tmp_path / "e.json"), "--out-dir", str(tmp_path / "o"), "--label", "desktop"]) == 2
    assert not (tmp_path / "o").exists()


def test_label_must_be_desktop_or_mac_replicate(tmp_path):
    with pytest.raises(SystemExit):
        ed.main(["--tdb-dir", str(tmp_path), "--ensemble", "e", "--out-dir", str(tmp_path / "o"), "--label", "laptop"])


def test_the_script_imports_the_engine_and_does_not_copy_it():
    src = (PKG / "edge_diag.py").read_text(encoding="utf-8")
    assert 'importlib.import_module("general_ensemble")' in src
    for name in ("compute_binary_references", "solve_with_fallback", "merge_databases", "EDGE_TEMPS", "EDGE_XS", "EDGE_TOL_J"):
        assert f"ge.{name}" in src
    for forbidden in ("def solve_with_fallback", "def compute_binary_references", "def merge_databases", "def equilibrium", "EDGE_TOL_J = 1"):
        assert forbidden not in src
    assert "urllib" not in src and "requests" not in src and "socket" not in src


# ---- the Markdown report -------------------------------------------------------------------------------------------------

def _out(label, combos, n_combos=16):
    totals = {k: sum((c["counts"] or {}).get(k, 0) for c in combos) for k in (*ed.CLASSES, "n_points")}
    return {"label": label, "environment": {"python": "3.13.0 x", "pycalphad": "0.11.2", "numpy": "2", "scipy": "1", "symengine": "0.1",
                                            "platform": "p", "machine": "m", "ENGINE_RULES_VERSION": "v", "spec_sha256": "s"},
            "engine": {"EDGE_TOL_J": 1.0, "unit": ed.UNIT}, "n_combinations": n_combos, "expected_combinations": 16,
            "combinations": combos, "totals": totals,
            "reproduction_summary": {"n_combinations": len(combos), "reproduces": 1, "differs": 0, "not_comparable": 0}}


def _combo(cid, ref, mer, fesi="FeSi-14Yua.tdb", committed=None):
    pts = ed.classify_points(ref, mer, TOL)
    counts = ed.count_classes(pts)
    committed = committed or {"survived": True, "failure_stage": None, "failure_reason": None, "n_mis": 0, "n_unv": None, "reason_file": None}
    return {"combo_id": cid, "files": [fesi], "fesi_file": fesi, "committed": committed, "merge_error": None, "counts": counts,
            "reproduction": ed.reproduction_check(committed, counts, fesi, 2), "points": pts, "non_match_points": ed.non_match_points(pts)}


def test_markdown_table_and_non_match_list():
    ref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0)]
    mer = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["B"], -20.2)]
    md = ed.render_md(_out("mac_replicate", [_combo("FeSi-14Yua___x___y", ref, mer)], n_combos=1))
    assert "| Combination | Engine count (committed file) | match | label_only | energy | unverified |" in md
    assert "| FeSi-14Yua___x___y | survived | 1 | 1 | 0 | 0 |" in md
    assert "WARNING: 1 combinations found, 16 expected" in md
    assert "| FeSi-14Yua___x___y | 800 | 0.15 | label_only | A | B | -20.000 | -20.200 | -0.200000 |" in md
    assert "Reproduces: 1 of 1" in md
    clean = ed.render_md(_out("desktop", [_combo("c", ref, ref)]))
    assert "None: every point of every combination is a match." in clean


# ---- the comparison script -------------------------------------------------------------------------------------------------

def _ref_block(points):
    return {"FeSi-14Yua.tdb": {"edge": ["FE", "SI"], "points": points}}


def make_output(label, *, tdb=None, refs=None, combos=None):
    base_ref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -30.0)]
    return {"label": label, "engine": {"EDGE_TOL_J": 1.0}, "tdb_files": tdb or {"FeSi-14Yua.tdb": {"sha256": "aa"}, "FeLa-09Pov.tdb": {"sha256": "bb"}},
            "references": refs or _ref_block(base_ref),
            "combinations": combos if combos is not None else [_combo("c1", base_ref, [dict(q) for q in base_ref])]}


def test_compare_same_hashes_identical_outputs():
    r = cmp.compare(make_output("desktop"), make_output("mac_replicate"))
    assert r["tdb_hashes"]["agree"] is True and "stopped" not in r
    assert r["references"]["FeSi-14Yua.tdb"]["differences"] == [] and r["class_differences"] == []
    assert r["totals"]["desktop"]["match"] == 3 == r["totals"]["mac_replicate"]["match"]
    assert r["conditions"]["mac_non_match_points"] == 0
    assert r["conditions"]["all_mac_non_match_are_label_only_and_none_energy"] is False      # nothing to support (vacuous case is not "yes")
    assert r["conditions"]["reference_points_differ_between_machines"] is False


@pytest.mark.parametrize("mutate", ["changed", "missing_on_mac", "missing_on_desktop"])
def test_compare_different_hashes_stops_and_says_so_first(tmp_path, mutate):
    d, m = make_output("desktop"), make_output("mac_replicate")
    if mutate == "changed":
        m["tdb_files"]["FeSi-14Yua.tdb"]["sha256"] = "zz"
    elif mutate == "missing_on_mac":
        del m["tdb_files"]["FeLa-09Pov.tdb"]
    else:
        del d["tdb_files"]["FeLa-09Pov.tdb"]
    r = cmp.compare(d, m)
    assert r["tdb_hashes"]["agree"] is False and "stopped" in r
    assert "references" not in r and "combinations" not in r and "conditions" not in r
    md = cmp.render_md(r)
    assert md.index("do NOT agree") < md.index("comparison stops here") and "(b)" not in md and "(c)" not in md
    (tmp_path / "d.json").write_text(json.dumps(d))
    (tmp_path / "m.json").write_text(json.dumps(m))
    assert cmp.main(["--desktop", str(tmp_path / "d.json"), "--mac", str(tmp_path / "m.json"), "--out-dir", str(tmp_path / "out")]) == 3
    assert (tmp_path / "out" / "edge_diag_comparison.md").exists()      # the evidence is still written


def test_compare_reference_g_noise_and_sub_tolerance_differences_are_not_listed_but_are_reported():
    d = make_output("desktop")
    mref = [P(800.0, 0.05, ["A"], -10.0 + 7e-12), P(800.0, 0.15, ["A"], -20.0 - 0.4), P(800.0, 0.25, ["A"], -30.0 + 1.0)]   # noise, 0.4 J, exactly the tolerance
    r = cmp.compare(d, make_output("mac_replicate", refs=_ref_block(mref)))
    ref = r["references"]["FeSi-14Yua.tdb"]
    assert ref["differences"] == [] and ref["max_abs_dG_all_points"] == pytest.approx(1.0)
    assert r["conditions"]["reference_points_differ_between_machines"] is False
    assert "largest |dG| over all points 1 J/mol-atom" in cmp.render_md(r)
    over = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -28.999999999999996)]  # dG just above the tolerance
    assert len(cmp.compare(d, make_output("mac_replicate", refs=_ref_block(over)))["references"]["FeSi-14Yua.tdb"]["differences"]) == 1


def test_compare_a_g_missing_on_one_machine_is_a_reference_difference():
    d = make_output("desktop")
    mref = [P(800.0, 0.05, None, None, "failed"), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -30.0)]
    r = cmp.compare(d, make_output("mac_replicate", refs=_ref_block(mref)))
    assert [x["x"] for x in r["references"]["FeSi-14Yua.tdb"]["differences"]] == [0.05]


def test_compare_warns_if_the_two_files_used_different_tolerances_and_rejects_foreign_json(tmp_path):
    m = make_output("mac_replicate")
    m["engine"]["EDGE_TOL_J"] = 2.0
    r = cmp.compare(make_output("desktop"), m)
    assert r["warnings"] and "EDGE_TOL_J differs" in cmp.render_md(r)
    (tmp_path / "d.json").write_text(json.dumps({"label": "desktop"}))
    (tmp_path / "m.json").write_text(json.dumps({"label": "mac_replicate"}))
    assert cmp.main(["--desktop", str(tmp_path / "d.json"), "--mac", str(tmp_path / "m.json"), "--out-dir", str(tmp_path / "o")]) == 2


def test_compare_an_entry_without_a_hash_on_both_machines_is_not_agreement():
    d, m = make_output("desktop"), make_output("mac_replicate")
    del d["tdb_files"]["FeLa-09Pov.tdb"]["sha256"]
    del m["tdb_files"]["FeLa-09Pov.tdb"]["sha256"]
    r = cmp.compare(d, m)
    assert r["tdb_hashes"]["agree"] is False and "stopped" in r


def test_compare_lists_a_differing_reference_point():
    d = make_output("desktop")
    mref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A", "B"], -20.0), P(800.0, 0.25, ["A"], -33.0)]
    m = make_output("mac_replicate", refs=_ref_block(mref))
    r = cmp.compare(d, m)
    diffs = r["references"]["FeSi-14Yua.tdb"]["differences"]
    assert [(x["x"], x["desktop_phases"], x["mac_phases"]) for x in diffs] == [(0.15, ["A"], ["A", "B"]), (0.25, ["A"], ["A"])]
    assert diffs[1]["dG_mac_minus_desktop"] == pytest.approx(-3.0)
    assert r["conditions"]["reference_points_differ_between_machines"] is True and r["conditions"]["n_reference_point_differences"] == 2
    md = cmp.render_md(r)
    assert "2 differ (phase set differs or |dG| > 1)" in md and "Reference points differ between machines: yes (2 points)" in md


def test_compare_label_only_on_mac_versus_match_on_desktop():
    ref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0)]
    desk = [_combo("c1", ref, [dict(q) for q in ref])]
    mac = [_combo("c1", ref, [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["B"], -20.4)])]
    r = cmp.compare(make_output("desktop", refs=_ref_block(ref), combos=desk), make_output("mac_replicate", refs=_ref_block(ref), combos=mac))
    assert [(d["T"], d["x"], d["desktop_class"], d["mac_class"]) for d in r["class_differences"]] == [(800.0, 0.15, "match", "label_only")]
    k = r["conditions"]
    assert k["mac_non_match_points"] == 1 and k["mac_label_only"] == 1 and k["mac_energy"] == 0
    assert k["all_mac_non_match_are_label_only_and_none_energy"] is True
    assert k["mac_energy_points_that_are_match_on_desktop"] == [] and k["mixed_label_only_and_energy"] is False
    assert r["totals"]["n_points_where_class_differs"] == 1
    assert r["totals"]["mac_replicate"]["combinations_with_mismatch"] == 1 and r["totals"]["desktop"]["combinations_with_mismatch"] == 0
    md = cmp.render_md(r)
    assert "| c1 | 2 / 0 / 0 / 0 | 1 / 1 / 0 / 0 | 1 |" in md
    assert "| c1 | 800 | 0.15 | match | label_only |" in md
    for line in cmp.RULE_TEXT:
        assert line in md                       # the rule is printed as text
    assert "supported" in md and "verdict" in md


def test_compare_energy_on_mac_that_is_match_on_desktop_is_listed_with_dg():
    ref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0)]
    desk = [_combo("c1", ref, [dict(q) for q in ref])]
    mac = [_combo("c1", ref, [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -25.0)])]
    r = cmp.compare(make_output("desktop", refs=_ref_block(ref), combos=desk), make_output("mac_replicate", refs=_ref_block(ref), combos=mac))
    e = r["conditions"]["mac_energy_points_that_are_match_on_desktop"]
    assert len(e) == 1 and e[0]["mac_dG"] == pytest.approx(-5.0) and e[0]["desktop_dG"] == 0.0
    assert r["conditions"]["all_mac_non_match_are_label_only_and_none_energy"] is False
    assert "Mac dG -5" in cmp.render_md(r)


def test_compare_mixed_counts_and_an_energy_point_that_is_already_energy_on_desktop():
    ref = [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -30.0)]
    desk = [_combo("c1", ref, [P(800.0, 0.05, ["A"], -10.0), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -20.0)])]
    mac = [_combo("c1", ref, [P(800.0, 0.05, ["B"], -10.0), P(800.0, 0.15, ["A"], -20.0), P(800.0, 0.25, ["A"], -20.0)])]
    r = cmp.compare(make_output("desktop", refs=_ref_block(ref), combos=desk), make_output("mac_replicate", refs=_ref_block(ref), combos=mac))
    k = r["conditions"]
    assert k["mixed_label_only_and_energy"] is True and k["mac_label_only"] == 1 and k["mac_energy"] == 1
    assert k["mac_energy_points_that_are_match_on_desktop"] == []      # the energy point is energy on the desktop too
    assert k["all_mac_non_match_are_label_only_and_none_energy"] is False


def test_compare_combination_present_on_one_machine_only():
    ref = [P(800.0, 0.05, ["A"], -10.0)]
    desk = [_combo("c1", ref, ref), _combo("c2", ref, ref)]
    mac = [_combo("c1", ref, ref)]
    r = cmp.compare(make_output("desktop", refs=_ref_block(ref), combos=desk), make_output("mac_replicate", refs=_ref_block(ref), combos=mac))
    assert {"combo_id": "c2", "only_in": "desktop"} in r["combinations"]
    assert "only in desktop" in cmp.render_md(r)


def test_compare_cli_refuses_an_existing_out_dir_and_wrong_labels(tmp_path):
    (tmp_path / "d.json").write_text(json.dumps(make_output("desktop")))
    (tmp_path / "m.json").write_text(json.dumps(make_output("mac_replicate")))
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("mine")
    args = ["--desktop", str(tmp_path / "d.json"), "--mac", str(tmp_path / "m.json"), "--out-dir", str(out)]
    assert cmp.main(args) == 2 and [p.name for p in out.iterdir()] == ["keep.txt"]
    assert cmp.main(["--desktop", str(tmp_path / "m.json"), "--mac", str(tmp_path / "d.json"), "--out-dir", str(tmp_path / "o2")]) == 2
    assert not (tmp_path / "o2").exists()
    assert cmp.main(["--desktop", str(tmp_path / "d.json"), "--mac", str(tmp_path / "m.json"), "--out-dir", str(tmp_path / "o3")]) == 0
    assert sorted(p.name for p in (tmp_path / "o3").iterdir()) == ["edge_diag_comparison.json", "edge_diag_comparison.md"]


def test_compare_runs_under_python_dash_i_without_pycalphad(tmp_path):
    (tmp_path / "d.json").write_text(json.dumps(make_output("desktop")))
    (tmp_path / "m.json").write_text(json.dumps(make_output("mac_replicate")))
    r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "edge_diag_compare.py"), "--desktop", str(tmp_path / "d.json"),
                        "--mac", str(tmp_path / "m.json"), "--out-dir", str(tmp_path / "out")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    src = (PKG / "edge_diag_compare.py").read_text(encoding="utf-8")
    assert "pycalphad" not in src.replace("no pycalphad", "") and "general_ensemble" not in src
