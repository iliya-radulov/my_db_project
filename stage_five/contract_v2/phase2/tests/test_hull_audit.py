"""Tests of hull_audit.py (Phase 2, step C7b): synthetic compounds and entries only; no Materials Project, no network.

The three regression cases of the scope are run against the REAL frozen reference module (imported by path): a compound with E_hull above the
threshold gives `dft_hull_fidelity_fail`, an absent compound gives `hull_fidelity_missing_phase` and not a fail, no compound present gives
`hull_fidelity_unchecked`. Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/tests/test_hull_audit.py
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PHASE2 = HERE.parent
REPO = PHASE2.parents[2]
MODULE = PHASE2 / "hull_audit.py"
sys.path.insert(0, str(PHASE2))
sys.path.insert(0, str(REPO / "stage_five"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


HA = load("phase2_hull_audit", MODULE)
FROZEN = load("frozen_ref_for_c7b_tests", REPO / "stage_five/contract_v2/stage5_contract_v2_1_ref.py")
EV = 96.48533212331002                    # the pipeline's constant (dft_sisso_predictor.EV_PER_ATOM_TO_KJ_PER_MOL)


def comp(lo, hi, center=None, k=3, n=4):
    return {"x_lo": lo, "x_hi": hi, "x_center": (lo + hi) / 2 if center is None else center, "k": k, "n": n, "phase_names_by_lineage": {}, "files": []}


def rec(eid, x, e_hull, formula="AB"):
    return {"material_id": eid, "formula": formula, "x": x, "e_hull_eV_atom": e_hull}


def audit(compounds, records, system="S-T-U", pair="S-T"):
    return HA.audit_system(system, {(system, pair): compounds}, {pair: records}, EV)


# ------------------------------------------------------------------------------------------------ matching tolerance
@pytest.mark.parametrize("x,matches", [(0.519, True), (0.52, True), (0.521, False), (0.461, True), (0.459, False), (0.46, True), (0.50, True)])
def test_the_matching_window_is_the_cluster_range_plus_minus_0_02(x, matches):
    m = HA.match_compound(comp(0.48, 0.50), [rec("e1", x, 0.0)])
    assert m["present"] is matches


def test_an_entry_at_x_hi_plus_0_019_matches_and_at_plus_0_021_does_not():
    c = comp(0.30, 0.40)
    assert HA.match_compound(c, [rec("e", 0.419, 0.0)])["present"] is True
    assert HA.match_compound(c, [rec("e", 0.421, 0.0)])["present"] is False
    assert HA.match_compound(c, [rec("e", 0.281, 0.0)])["present"] is True and HA.match_compound(c, [rec("e", 0.279, 0.0)])["present"] is False


def test_the_centre_of_the_cluster_is_not_used():
    records = [rec("e", 0.455, 0.0)]
    a = HA.match_compound(comp(0.40, 0.50, center=0.41), records)           # centre far from the entry, entry inside the range
    b = HA.match_compound(comp(0.40, 0.50, center=0.49), records)
    assert a["present"] and b["present"] and a["entry_id"] == b["entry_id"] == "e"
    far = [rec("e", 0.60, 0.0)]                                              # near neither the range nor ... the window ends at 0.52
    assert not HA.match_compound(comp(0.40, 0.50, center=0.5), far)["present"]
    assert not HA.match_compound(comp(0.40, 0.50, center=0.59), far)["present"]  # a centre next to the entry does not make it match


def test_the_lowest_e_hull_among_the_candidates_is_taken_not_the_highest():
    records = [rec("high", 0.50, 0.050), rec("low", 0.51, 0.003), rec("mid", 0.49, 0.020), rec("out", 0.60, 0.0)]
    m = HA.match_compound(comp(0.49, 0.51), records)
    assert m["entry_id"] == "low" and m["e_hull_eV_atom"] == 0.003 and m["n_candidates"] == 3
    assert {c["material_id"] for c in m["candidates"]} == {"high", "low", "mid"}


def test_ties_in_e_hull_go_to_the_first_id():
    m = HA.match_compound(comp(0.49, 0.51), [rec("b", 0.5, 0.01), rec("a", 0.5, 0.01)])
    assert m["entry_id"] == "a"


def test_no_candidate_entry_is_absent():
    m = HA.match_compound(comp(0.49, 0.51), [rec("far", 0.9, 0.0)])
    assert m["present"] is False and m["n_candidates"] == 0 and "entry_id" not in m


# ------------------------------------------------------------------------------------------------ the audit value and its unit
def test_the_audit_value_is_the_max_over_present_compounds_in_kj_per_mol_atom():
    a = audit([comp(0.25, 0.26), comp(0.50, 0.51), comp(0.75, 0.76)], [rec("a", 0.25, 0.004), rec("b", 0.50, 0.012), rec("c", 0.75, 0.002)])
    assert abs(a["max_binary_hull_err_kj"] - 0.012 * EV) < 1e-12 and len(a["matched"]) == 3 and a["absent"] == []
    assert a["ev_to_kj"] == EV and HA.gate_numbers(a) == (a["max_binary_hull_err_kj"], ())


def test_an_absent_compound_does_not_change_the_audit_value_and_is_named():
    a = audit([comp(0.25, 0.26), comp(0.50, 0.51)], [rec("a", 0.25, 0.004)])
    assert abs(a["max_binary_hull_err_kj"] - 0.004 * EV) < 1e-12 and len(a["absent"]) == 1
    assert a["missing_equilibrium_binaries"] == ("S-T@x=0.505",) and HA.gate_numbers(a)[1] == ("S-T@x=0.505",)


def test_no_compound_present_gives_none_not_zero():
    a = audit([comp(0.25, 0.26)], [rec("far", 0.9, 0.0)])
    assert a["max_binary_hull_err_kj"] is None and len(a["absent"]) == 1
    assert audit([], [rec("x", 0.5, 0.0)])["max_binary_hull_err_kj"] is None and audit([], [])["n_compounds"] == 0


def test_a_pair_whose_query_failed_is_not_audited_neither_present_nor_absent():
    a = HA.audit_system("S-T-U", {("S-T-U", "S-T"): [comp(0.5, 0.51)], ("S-T-U", "T-U"): [comp(0.3, 0.31)]},
                        {"S-T": {"error": "RuntimeError: timeout"}, "T-U": [rec("z", 0.3, 0.001)]}, EV)
    assert len(a["not_audited"]) == 1 and a["not_audited"][0]["reason"].startswith("RuntimeError") and len(a["matched"]) == 1 and a["absent"] == []
    assert abs(a["max_binary_hull_err_kj"] - 0.001 * EV) < 1e-12


def test_only_the_systems_own_compounds_are_audited():
    comps = {("S-T-U", "S-T"): [comp(0.5, 0.51)], ("OTHER", "A-B"): [comp(0.2, 0.21)]}
    a = HA.audit_system("S-T-U", comps, {"S-T": [rec("a", 0.5, 0.0)], "A-B": [rec("b", 0.2, 0.9)]}, EV)
    assert len(a["matched"]) == 1 and a["matched"][0]["pair"] == "S-T" and a["max_binary_hull_err_kj"] == 0.0


def test_every_matched_and_absent_compound_lists_its_cluster_and_entry():
    a = audit([comp(0.25, 0.26, k=2, n=4), comp(0.5, 0.51, k=4, n=4)], [rec("mp-1-GGA", 0.255, 0.01, "A3B")])
    m, ab = a["matched"][0], a["absent"][0]
    assert (m["entry_id"], m["formula"], m["x"], m["k"], m["n"], m["pair"]) == ("mp-1-GGA", "A3B", 0.255, 2, 4, "S-T") and m["window"] == [0.23, 0.28]
    assert (ab["x_lo"], ab["x_hi"], ab["k"], ab["n"], ab["pair"]) == (0.5, 0.51, 4, 4, "S-T")


# ------------------------------------------------------------------------------------------------ the three regression cases against the frozen module
def points(c):
    return [c.TempPoint(800.0, -9.2, -8.8, -8.4, 0.0, -12.0), c.TempPoint(1000.0, -9.0, -8.6, -8.2, 0.0, -12.0), c.TempPoint(1100.0, -8.9, -8.5, -8.1, 0.0, -12.0)]


def classify(audit_result):
    max_kj, missing = HA.gate_numbers(audit_result)
    gates = FROZEN.GateInputs(g1_survival_pass=True, g2_lineage_pass=True, scope="target", sisso_available=True, max_binary_hull_err_kj=max_kj,
                              polymorph_spread_kj=None, missing_equilibrium_binaries=missing)
    return FROZEN.classify_candidate(points(FROZEN), gates, "equilibrium_anneal")


def test_a_compound_with_e_hull_above_the_threshold_gives_dft_hull_fidelity_fail():
    res = classify(audit([comp(0.5, 0.51)], [rec("a", 0.5, 0.020)]))                  # 20 meV = 1.93 kJ > 1.0 kJ
    assert "dft_hull_fidelity_fail" in res["flags"] and res["target_verdict"] == FROZEN.Verdict.DFT_UNRELIABLE and "dft_hull_fidelity_fail" in res["blocking_flags"]


def test_an_absent_compound_gives_hull_fidelity_missing_phase_and_not_a_fail():
    res = classify(audit([comp(0.5, 0.51), comp(0.25, 0.26)], [rec("a", 0.5, 0.001)]))
    assert "hull_fidelity_missing_phase" in res["flags"] and "dft_hull_fidelity_fail" not in res["flags"] and res["blocking_flags"] == []
    assert "hull_fidelity_unchecked" not in res["flags"]


def test_no_compound_present_gives_hull_fidelity_unchecked():
    res = classify(audit([comp(0.5, 0.51)], [rec("far", 0.9, 0.0)]))
    assert "hull_fidelity_unchecked" in res["flags"] and "hull_fidelity_missing_phase" in res["flags"] and "dft_hull_fidelity_fail" not in res["flags"]
    assert "hull_fidelity_unchecked" in classify(audit([], []))["flags"]


def test_the_unit_convention_the_threshold_is_one_kj_about_ten_mev():
    ok = classify(audit([comp(0.5, 0.51)], [rec("a", 0.5, 0.0103)]))                  # 0.0103 eV = 0.994 kJ: below the threshold
    bad = classify(audit([comp(0.5, 0.51)], [rec("a", 0.5, 0.0104)]))                 # 1.0034 kJ: above
    assert "dft_hull_fidelity_fail" not in ok["flags"] and "dft_hull_fidelity_fail" in bad["flags"]
    assert FROZEN.TAU_HULL_FIDELITY_KJ == 1.0


def test_the_audit_supplies_numbers_only_the_frozen_module_decides():
    src = MODULE.read_text(encoding="utf-8")
    doc = src.split('"""', 2)[1]
    code = src.split('"""', 2)[2]
    for bad in ("TAU_", "Verdict", "classify_candidate", "dft_hull_fidelity_fail", "hull_fidelity_missing_phase", "hull_fidelity_unchecked"):
        assert bad not in code, bad                                                 # flag names and thresholds are only named in the module docstring
    assert "dft_hull_fidelity_fail" in doc and "1.0" not in code.replace("1.0e", "")


# ------------------------------------------------------------------------------------------------ the manifest: anti-circularity and membership
def manifest(systems, convention="second element of the pair label"):
    return {"meta": {"grid": {"component": convention}, "label": "CALPHAD 300 K lineage-consensus proxy ...; their E_hull are NOT evaluated here"},
            "systems": {s: {"audit_error": None, "edges": {p: {"manifest": [{"x_min": lo, "x_max": hi, "x_center": (lo + hi) / 2, "k": 3, "n": 4, "files": ["f.tdb"],
                                                                      "phase_names_by_lineage": {"L": ["P"]}} for lo, hi in rs]} for p, rs in edges.items()}}
                        for s, edges in systems.items()}}


def test_the_real_manifests_have_no_materials_project_field():
    for p in (PHASE2 / "manifest_desktop_20261202/BINARY_MANIFEST_DESKTOP_20261202.json", PHASE2 / "BINARY_MANIFEST_20261202.json"):
        m = json.loads(p.read_text())
        assert HA.manifest_mp_fields(m) == [] and HA.manifest_problems(m, "real") == []
        assert "E_hull" in m["meta"]["label"]                                       # the word in the label text is not a field


@pytest.mark.parametrize("path,value", [(("meta", "e_above_hull"), 0.01), (("systems", "S-T-U", "entry_id"), "x"), (("systems", "S-T-U", "edges", "S-T", "mp_id"), "mp-1"),
                                        (("meta", "note"), "taken from mp-12345"), (("systems", "S-T-U", "material_id"), 3), (("meta", "mp_release"), "2026.09.28"),
                                        (("meta", "E_hull"), 0.0)])
def test_an_mp_field_in_a_manifest_is_found(path, value):
    m = manifest({"S-T-U": {"S-T": [(0.5, 0.51)]}})
    d = m
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = value
    assert HA.manifest_mp_fields(m) and HA.manifest_problems(m, "x")


def test_a_manifest_with_another_x_convention_or_an_audit_error_is_refused():
    assert HA.manifest_problems(manifest({"S-T-U": {"S-T": [(0.5, 0.51)]}}, convention="first element"), "m")
    m = manifest({"S-T-U": {"S-T": [(0.5, 0.51)]}})
    m["systems"]["S-T-U"]["audit_error"] = "RuntimeError: x"
    assert any("audit error" in p for p in HA.manifest_problems(m, "m"))
    assert HA.x_convention(manifest({})) == "second element of the pair label"


def test_identical_membership_with_different_ranges_and_centres_is_accepted():
    a = manifest({"S-T-U": {"S-T": [(0.50, 0.50), (0.75, 0.756)]}})
    b = manifest({"S-T-U": {"S-T": [(0.50, 0.50), (0.745, 0.793)]}})                # the same compounds: overlapping ranges, other centre
    assert HA.membership_differences(a, b) == []


def test_the_membership_stop_rule_number_of_compounds_and_overlap():
    a = manifest({"S-T-U": {"S-T": [(0.5, 0.51), (0.75, 0.76)]}})
    assert "2 compounds in the primary manifest, 1 in the other" in HA.membership_differences(a, manifest({"S-T-U": {"S-T": [(0.5, 0.51)]}}))[0]
    d = HA.membership_differences(a, manifest({"S-T-U": {"S-T": [(0.5, 0.51), (0.80, 0.81)]}}))
    assert len(d) == 1 and "compound 2" in d[0] and "does not overlap" in d[0]
    assert HA.membership_differences(a, manifest({"S-T-U": {"S-T": [(0.5, 0.51), (0.75, 0.76)]}, "X-Y-Z": {"X-Y": [(0.3, 0.31)]}}))[0].startswith("X-Y-Z X-Y: present in only one")


def test_compounds_are_paired_by_sorted_x_not_by_list_position():
    a = manifest({"S-T-U": {"S-T": [(0.75, 0.76), (0.5, 0.51)]}})
    b = manifest({"S-T-U": {"S-T": [(0.5, 0.51), (0.75, 0.76)]}})
    assert HA.membership_differences(a, b) == []


def test_the_real_manifests_have_the_same_membership():
    a = json.loads((PHASE2 / "manifest_desktop_20261202/BINARY_MANIFEST_DESKTOP_20261202.json").read_text())
    b = json.loads((PHASE2 / "BINARY_MANIFEST_20261202.json").read_text())
    assert HA.membership_differences(a, b) == [] and len(HA.manifest_compounds(a)) == 24


# ------------------------------------------------------------------------------------------------ the pipeline's own helper (real pymatgen entries)
def test_pipeline_records_uses_the_pipelines_helper_and_x_of_the_second_element():
    pytest.importorskip("pymatgen")
    from pymatgen.entries.computed_entries import ComputedEntry
    entries = [ComputedEntry("Fe", 0.0, entry_id="mp-fe"), ComputedEntry("Si", 0.0, entry_id="mp-si"), ComputedEntry("FeSi", -0.8, entry_id="mp-1-GGA"),
               ComputedEntry("Fe3Si", -0.6, entry_id="mp-2-GGA")]                    # Fe3Si is above the hull (FeSi + Fe), FeSi is on it
    recs = HA.pipeline_records(entries, ("FE", "SI"))
    by = {r["material_id"]: r for r in recs}
    assert set(by) == {"mp-1-GGA", "mp-2-GGA"} and abs(by["mp-1-GGA"]["x"] - 0.5) < 1e-6 and abs(by["mp-2-GGA"]["x"] - 0.25) < 1e-6     # x = fraction of Si
    assert abs(by["mp-1-GGA"]["e_hull_eV_atom"]) < 1e-9 and by["mp-2-GGA"]["e_hull_eV_atom"] > 0.0
    swapped = HA.pipeline_records(entries, ("SI", "FE"))                               # the pair is sorted: the second element is still Si
    assert {r["material_id"]: round(r["x"], 6) for r in swapped} == {k: round(v["x"], 6) for k, v in by.items()}
    assert [r["x"] for r in recs] == sorted(r["x"] for r in recs)


def test_no_materials_project_access_in_the_module():
    src = MODULE.read_text(encoding="utf-8")
    for bad in ("MPRester", "mp_api", "get_entries_in_chemsys", "requests", "urllib", "socket", "psycopg2"):
        assert bad not in src, bad
