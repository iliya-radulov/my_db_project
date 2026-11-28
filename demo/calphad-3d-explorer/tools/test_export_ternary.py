"""Tests for export_ternary.py: helpers offline, the pycalphad path on a toy ternary.

Run: python -m pytest demo/calphad-3d-explorer/tools/test_export_ternary.py
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_ternary as ex  # noqa: E402


def test_triangle_grid_covers_the_triangle_and_stays_off_zero():
    pts = ex.triangle_grid(4)
    assert len(pts) == 15  # (n+1)(n+2)/2
    for _, _, xa, xb, xc in pts:
        assert xa + xb + xc == pytest.approx(1.0)
        assert min(xa, xb, xc) >= ex.VERTEX_EPS * 0.99


def test_crossings_interpolate_and_handle_out_of_range():
    temps = [1000, 1100, 1200, 1300]
    assert ex.crossing_up(temps, [0.0, 0.2, 0.8, 1.0], 0.999) == pytest.approx(1299.5, abs=0.1)
    assert ex.crossing_up(temps, [0.0, 0.1, 0.2, 0.3], 0.999) is None          # never all liquid
    assert ex.crossing_up(temps, [1.0, 1.0, 1.0, 1.0], 0.999) == 1000.0         # liquid already at T_min
    assert ex.crossing_down(temps, [0.0, 0.0, 0.5, 1.0], 0.001) == pytest.approx(1100.2, abs=0.1)
    assert ex.crossing_down(temps, [0.0, 0.0, 0.0, 0.0], 0.001) == 1300.0       # never liquid in range
    assert ex.crossing_down(temps, [0.5, 0.6, 0.9, 1.0], 0.001) is None         # liquid even at T_min
    assert ex.crossing_up(temps, [0.0, None, 0.5, 1.0], 0.999) == pytest.approx(1299.8, abs=0.1)


def test_node_summary_reads_primary_phase_and_assemblage():
    temps = [900, 1000, 1100, 1200]
    states = [{"FCC_A1": 0.7, "BCC_A2": 0.3}, {"FCC_A1": 0.6, "LIQUID": 0.4},
              {"FCC_A1": 0.2, "LIQUID": 0.8}, {"LIQUID": 1.0}]
    s = ex.node_summary(temps, states, {"LIQUID"})
    assert s["primary_phase"] == "FCC_A1"
    assert s["solid_assemblage"] == ["BCC_A2", "FCC_A1"]
    assert 1100 < s["t_liquidus_K"] <= 1200
    assert 900 <= s["t_solidus_K"] < 1000


TOY = """
ELEMENT VA VACUUM 0 0 0 !
ELEMENT AL FCC_A1 27 0 0 !
ELEMENT CU FCC_A1 63.5 0 0 !
ELEMENT NI FCC_A1 58.7 0 0 !
FUNCTION GHSERAL 298.15 -1000-20*T; 4000 N !
FUNCTION GHSERCU 298.15 -2000-22*T; 4000 N !
FUNCTION GHSERNI 298.15 -3000-24*T; 4000 N !
TYPE_DEFINITION % SEQ * !
PHASE LIQUID % 1 1 !
CONSTITUENT LIQUID :AL,CU,NI: !
PARAMETER G(LIQUID,AL;0) 298.15 +GHSERAL+10000-10*T; 4000 N !
PARAMETER G(LIQUID,CU;0) 298.15 +GHSERCU+12000-10*T; 4000 N !
PARAMETER G(LIQUID,NI;0) 298.15 +GHSERNI+14000-10*T; 4000 N !
PHASE FCC_A1 % 1 1 !
CONSTITUENT FCC_A1 :AL,CU,NI: !
PARAMETER G(FCC_A1,AL;0) 298.15 +GHSERAL; 4000 N !
PARAMETER G(FCC_A1,CU;0) 298.15 +GHSERCU; 4000 N !
PARAMETER G(FCC_A1,NI;0) 298.15 +GHSERNI; 4000 N !
"""
# Melting points by construction: dH / dS = 10000/10 = 1000 K (Al), 1200 K (Cu), 1400 K (Ni)


def test_toy_ternary_reproduces_the_constructed_melting_points(tmp_path):
    pytest.importorskip("pycalphad")
    tdb = tmp_path / "toy.tdb"
    tdb.write_text(TOY)
    data = ex.build_dataset(tdb, ["AL", "CU", "NI"], 900, 1500, 10, 4, 1, [], ["test"])
    assert data["schema"] == ex.SCHEMA
    assert data["system"]["source"]["tdb_sha256"] == ex.sha256_file(tdb)
    assert data["provenance"]["failed_points"] == 0
    corners = {(0, 0): 1000.0, (4, 0): 1200.0, (0, 4): 1400.0}   # A=Al, B=Cu (i), C=Ni (j)
    for n in data["nodes"]:
        if (n["i"], n["j"]) in corners:
            assert n["t_liquidus_K"] == pytest.approx(corners[(n["i"], n["j"])], abs=10)
            assert n["t_solidus_K"] == pytest.approx(corners[(n["i"], n["j"])], abs=10)
            assert n["primary_phase"] == "FCC_A1"
        if n["t_liquidus_K"] is not None and n["t_solidus_K"] is not None:
            assert n["t_solidus_K"] <= n["t_liquidus_K"] + 1e-6
    json.dumps(data)  # serialisable


# --- check_dataset.py -------------------------------------------------------
import check_dataset as chk  # noqa: E402
import validation_schema as vs  # noqa: E402


def _toy_dataset(tmp_path):
    tdb = tmp_path / "toy.tdb"
    tdb.write_text(TOY)
    return tdb, ex.build_dataset(tdb, ["AL", "CU", "NI"], 900, 1500, 10, 4, 1, [], ["test"])


def test_check_passes_on_a_correct_dataset_and_catches_a_wrong_liquidus(tmp_path):
    pytest.importorskip("pycalphad")
    tdb, ds = _toy_dataset(tmp_path)
    res = chk.run_checks(ds, tdb, None, 1)
    assert res["A1_tdb_hash"]["pass"]
    assert res["A_summary"]["edges_liquidus_ok"] == res["A_summary"]["edge_points"] == 9
    assert res["A_pass"]
    sgte_al = [m for m in res["B1_melting_points"] if m["element"] == "AL"][0]
    assert sgte_al["model_K"] == pytest.approx(1000, abs=2)   # toy model, not the real Al (933 K)
    # corrupt one edge liquidus by 50 K: the check must fail
    edge = [n for n in ds["nodes"] if n["j"] == 0 and 0 < n["i"] < 4][0]
    edge["t_liquidus_K"] += 50
    assert not chk.run_checks(ds, tdb, None, 1)["A_pass"]


def test_check_reads_reference_points(tmp_path):
    pytest.importorskip("pycalphad")
    tdb, ds = _toy_dataset(tmp_path)
    refs = tmp_path / "refs.csv"
    refs.write_text(
        "# comment\n"
        "id,quantity,composition,T_K,value,tolerance,phase,vary,side,class,source,note\n"
        "al_melt,t_liquidus_K,AL:1;CU:0;NI:0,,1000,15,,,,hard,toy construction,\n"
        "al_wrong,t_liquidus_K,AL:1;CU:0;NI:0,,1100,15,,,,soft,deliberately wrong,\n"
        "ni_solid,phases_at_T,AL:0;CU:0;NI:1,1300,FCC_A1,,,,,,toy construction,\n"
        "al_fcc_top,t_upper_stability_K,AL:1,,1000,3,FCC_A1,,,hard,toy construction,\n")
    b2 = chk.run_checks(ds, tdb, refs, 1)["B2"]
    rows = {r["id"]: r for r in b2["rows"]}
    assert rows["al_melt"]["state"] == "pass" and rows["al_melt"]["class"] == "hard"
    assert rows["al_wrong"]["state"] == "fail"
    assert rows["ni_solid"]["state"] == "pass" and rows["ni_solid"]["model"] == "FCC_A1"
    assert rows["ni_solid"]["class"] == "unclassified"
    assert rows["al_fcc_top"]["model"] == pytest.approx(1000, abs=1.5)
    assert b2["summary"]["hard"] == {"total": 2, "pass": 2, "fail": 0, "not_evaluable": 0, "error": 0}
    assert b2["tdb"]["sha256"] == ex.sha256_file(tdb)
    assert b2["reference_set"]["csv_sha256"] == ex.sha256_file(refs)
    assert "| al_fcc_top |" in "\n".join(chk.markdown_b2(b2))


# Two ideal solutions, no liquid: AL prefers FCC by 2000 J/mol, CU prefers BCC by 2000 J/mol.
TOY_FB = """
ELEMENT VA VACUUM 0 0 0 !
ELEMENT AL FCC_A1 27 0 0 !
ELEMENT CU FCC_A1 63.5 0 0 !
ELEMENT NI FCC_A1 58.7 0 0 !
FUNCTION GHSERAL 298.15 -1000-20*T; 4000 N !
FUNCTION GHSERCU 298.15 -2000-22*T; 4000 N !
FUNCTION GHSERNI 298.15 -3000-24*T; 4000 N !
TYPE_DEFINITION % SEQ * !
PHASE FCC_A1 % 1 1 !
CONSTITUENT FCC_A1 :AL,CU,NI: !
PARAMETER G(FCC_A1,AL;0) 298.15 +GHSERAL; 4000 N !
PARAMETER G(FCC_A1,CU;0) 298.15 +GHSERCU; 4000 N !
PARAMETER G(FCC_A1,NI;0) 298.15 +GHSERNI; 4000 N !
PHASE BCC_A2 % 1 1 !
CONSTITUENT BCC_A2 :AL,CU,NI: !
PARAMETER G(BCC_A2,AL;0) 298.15 +GHSERAL+2000; 4000 N !
PARAMETER G(BCC_A2,CU;0) 298.15 +GHSERCU-2000; 4000 N !
PARAMETER G(BCC_A2,NI;0) 298.15 +GHSERNI+5000; 4000 N !
"""


def _ideal_two_phase_edges(dga, dgb, T, R=8.314462618):
    """Ideal FCC/BCC: x(B) of the FCC and BCC edges, dg = G(BCC) - G(FCC) of each element."""
    import math
    ka, kb = math.exp(dga / (R * T)), math.exp(dgb / (R * T))
    xb = (ka - 1) / (ka - kb)
    return kb * xb, xb


def test_solubility_limit_and_minimum_fraction_on_an_analytic_toy(tmp_path):
    pytest.importorskip("pycalphad")
    tdb = tmp_path / "fb.tdb"
    tdb.write_text(TOY_FB)
    x_fcc, x_bcc = _ideal_two_phase_edges(2000, -2000, 1000)      # 0.4401, 0.5599
    # just above the FCC edge: lever rule 0.0008 / 0.1198 = 0.7 % BCC, below the default minimum 0.01
    x_tiny = x_fcc + 0.0008
    refs = tmp_path / "refs.csv"
    refs.write_text(
        "id,quantity,composition,T_K,value,tolerance,phase,vary,side,class,source,note\n"
        f"fcc_edge,solubility_limit,NI:0,1000,{x_fcc:.4f},0.001,FCC_A1,CU,high,hard,analytic,\n"
        f"bcc_edge,solubility_limit,NI:0,1000,{x_bcc:.4f},0.001,BCC_A2,CU,low,hard,analytic,\n"
        "fcc_low,solubility_limit,NI:0,1000,0.0,0.001,FCC_A1,CU,low,soft,analytic,\n"
        "bcc_off,solubility_limit,NI:0,1000,0.50,0.01,BCC_A2,CU,low,soft,deliberately wrong,\n"
        f"tiny,phases_at_T,AL:{1 - x_tiny:.5f};CU:{x_tiny:.5f};NI:0,1000,FCC_A1,,,,,hard,analytic,\n"
        f"ternary_ok,solubility_limit,NI:0.05,1000,0.45,0.05,FCC_A1,CU,high,soft,smoke test,\n")
    b2 = chk.run_reference_points(tdb, ["AL", "CU", "NI"], refs, 800, 1200)
    rows = {r["id"]: r for r in b2["rows"]}
    assert rows["fcc_edge"]["model"] == pytest.approx(x_fcc, abs=2e-4) and rows["fcc_edge"]["state"] == "pass"
    assert rows["bcc_edge"]["model"] == pytest.approx(x_bcc, abs=2e-4) and rows["bcc_edge"]["state"] == "pass"
    assert rows["fcc_edge"]["balance"] == "AL"
    assert rows["fcc_low"]["detail"] == "edge at the end of the scan"
    # too-wide/too-narrow both fail: the signed difference is reported
    assert rows["bcc_off"]["state"] == "fail"
    assert rows["bcc_off"]["difference"] == pytest.approx(x_bcc - 0.50, abs=2e-4)
    assert rows["tiny"]["model"] == "FCC_A1" and rows["tiny"]["minor_phases"] == ["BCC_A2"]
    assert rows["tiny"]["state"] == "pass"
    assert "error" not in rows["ternary_ok"] and rows["ternary_ok"]["model"] is not None
    # with a stricter minimum fraction the small BCC fraction counts and the row fails
    strict = chk.run_reference_points(tdb, ["AL", "CU", "NI"], refs, 800, 1200, min_fraction=0.001)
    tiny = [r for r in strict["rows"] if r["id"] == "tiny"][0]
    assert tiny["model"] == "BCC_A2+FCC_A1" and tiny["state"] == "fail"


def test_single_phase_regions_bridges_one_point_gaps():
    xs = [0.1 * k for k in range(10)]
    fr = [0, 1, 1, None, 1, 1, 0, 0, 1, 1]
    regions, bridged = chk.single_phase_regions(xs, fr)
    assert regions == [(1, 5), (8, 9)] and bridged == 1
    assert chk.pick_region(xs, regions, 0.85) == (8, 9)
    assert chk.pick_region(xs, regions, 0.65) == (1, 5)   # nearest edge (0.5 vs 0.8)
    assert chk.parse_number("1/14") == pytest.approx(0.0714286, abs=1e-6)


def test_non_minimal_points_flags_a_point_far_above_the_chord():
    temps = [1040, 1050, 1060, 1070, 1080, 1090]
    # La-Fe x=0.1 from the paper-build file: 1070 K came back "all liquid", 5.6 kJ/mol too high
    gms = [-48030.3, -48751.8, -49478.1, -44617.4, -50955.6, -51706.6]
    assert ex.non_minimal_points(temps, gms) == [3]
    states = [{"A": 1.0}] * 6
    states = list(states)
    assert ex.reject_non_minimal(temps, states, gms) == 1 and states[3] is None and gms[3] is None
    # a smooth concave G (with a small kink, like a phase transition) is kept
    smooth = [-1000 - 50 * t - 0.001 * t * t for t in temps]
    smooth[3] += 20
    assert ex.non_minimal_points(temps, smooth) == []


# --- validation layer: reference report and model card ------------------------------------------------
def _toy_report(tmp_path, extra_rows=""):
    tdb = tmp_path / "fb.tdb"
    tdb.write_text(TOY_FB)
    refs = tmp_path / "refs.csv"
    x_fcc, x_bcc = _ideal_two_phase_edges(2000, -2000, 1000)
    refs.write_text(
        "id,quantity,composition,T_K,value,tolerance,phase,vary,side,class,evidence,in_sample,ref_id,source,note\n"
        f"edge,solubility_limit,NI:0,1000,{x_fcc:.4f},0.001,FCC_A1,CU,high,hard,inferred,no,Toy1,analytic,\n"
        "phase,phases_at_T,AL:0.5;CU:0.5;NI:0,1000,BCC_A2+FCC_A1,,,,,hard,measured,yes,Toy2,analytic,\n"
        "wrong,phases_at_T,AL:1;CU:0;NI:0,1000,BCC_A2,,,,,soft,assessment_target,unknown,,deliberately wrong,\n"
        "top,t_upper_stability_K,AL:0.5;CU:0.5;NI:0,,2000,30,FCC_A1,,,soft,measured,no,,never melts in the toy,\n"
        "line_only,solubility_limit,NI:0,1000,0.5,0.01,BCC_A2,CU,low,soft,model_formula,unknown,,x,\n" + extra_rows)
    return chk.run_reference_points(tdb, ["AL", "CU", "NI"], refs, 800, 1200), tdb, refs


def test_report_has_schema_states_evidence_and_positions(tmp_path):
    pytest.importorskip("pycalphad")
    rep, tdb, refs = _toy_report(tmp_path)
    assert vs.validate_report(rep) == []
    assert rep["schema"] == vs.REPORT_SCHEMA and rep["checker"]["script_sha256"] == ex.sha256_file(Path(chk.__file__))
    rows = {r["id"]: r for r in rep["rows"]}
    assert rows["edge"]["state"] == "pass" and rows["edge"]["evidence"] == "inferred" and rows["edge"]["in_sample"] == "no"
    assert rows["edge"]["ref_id"] == "Toy1"
    assert rows["phase"]["state"] == "pass" and rows["wrong"]["state"] == "fail"
    assert rows["wrong"]["evidence"] == "assessment_target"
    # FCC_A1 is still present at the top of the scanned range: no upper-stability value -> not evaluable
    assert rows["top"]["state"] == "not_evaluable" and rows["top"]["model"] is None
    assert rows["line_only"]["state"] == "fail"
    # positions
    pe = rows["edge"]["position"]
    assert pe["T_K"] == 1000 and sum(pe["composition"].values()) == pytest.approx(1.0)
    assert pe["composition"]["CU"] == pytest.approx(float(rows["edge"]["reference"]), abs=1e-6)
    assert pe["model_composition"]["CU"] == pytest.approx(rows["edge"]["model"], abs=1e-6)
    assert rows["phase"]["position"]["composition"] == {"AL": 0.5, "CU": 0.5, "NI": 0.0}
    pt = rows["top"]["position"]
    assert pt["T_reference_K"] == 2000 and pt["T_model_K"] is None and pt["T_K"] is None
    # summary counts every state
    assert rep["summary"]["hard"] == {"total": 2, "pass": 2, "fail": 0, "not_evaluable": 0, "error": 0}
    assert rep["summary"]["soft"] == {"total": 3, "pass": 0, "fail": 2, "not_evaluable": 1, "error": 0}


def test_report_validator_catches_corruption(tmp_path):
    pytest.importorskip("pycalphad")
    import copy
    rep, _, _ = _toy_report(tmp_path)
    assert vs.validate_report(rep) == []
    bad = copy.deepcopy(rep); bad["rows"][0]["state"] = "maybe"
    assert any("state" in m for m in vs.validate_report(bad))
    bad = copy.deepcopy(rep); bad["tdb"]["sha256"] = "abc"
    assert any("tdb" in m for m in vs.validate_report(bad))
    bad = copy.deepcopy(rep); bad["summary"]["hard"]["pass"] = 5
    assert any("summary" in m for m in vs.validate_report(bad))
    bad = copy.deepcopy(rep); bad["rows"][1]["position"]["composition"]["AL"] = 0.9
    assert any("sum" in m for m in vs.validate_report(bad))
    bad = copy.deepcopy(rep); bad["schema"] = "other/1"
    assert vs.validate_report(bad)


def test_csv_schema_columns_are_optional_but_values_are_checked(tmp_path):
    csv_ok = tmp_path / "a.csv"
    csv_ok.write_text("id,quantity,composition,T_K,value,tolerance,source\nr1,t_liquidus_K,AL:1,,1000,10,toy\n")
    row = chk.read_reference_rows(csv_ok)[0]
    assert row["evidence"] == "unknown" and row["in_sample"] == "unknown" and row["ref_id"] == ""
    bad = tmp_path / "b.csv"
    bad.write_text("id,quantity,composition,T_K,value,tolerance,evidence,source\nr1,t_liquidus_K,AL:1,,1000,10,guess,toy\n")
    with pytest.raises(ValueError, match="evidence"):
        chk.read_reference_rows(bad)
    dup = tmp_path / "c.csv"
    dup.write_text("id,quantity,composition,T_K,value,tolerance,source\nr1,t_liquidus_K,AL:1,,1000,10,t\nr1,t_liquidus_K,AL:1,,1000,10,t\n")
    with pytest.raises(ValueError, match="duplicate"):
        chk.read_reference_rows(dup)


def test_error_rows_are_reported_not_raised(tmp_path):
    pytest.importorskip("pycalphad")
    rep, _, _ = _toy_report(tmp_path, "bad_q,wiggle,AL:1,1000,1,1,,,,soft,unknown,unknown,,x,\n"
                                       "bad_comp,t_liquidus_K,AL:abc,,1000,10,,,,soft,unknown,unknown,,x,\n")
    rows = {r["id"]: r for r in rep["rows"]}
    assert rows["bad_q"]["state"] == "error" and rows["bad_comp"]["state"] == "error"
    assert rows["bad_q"]["position"] is None
    assert vs.validate_report(rep) == []


CARD = {
    "schema": vs.CARD_SCHEMA, "title": "Toy card",
    "system": {"elements": ["AL", "CU", "NI"], "label": "Al-Cu-Ni"},
    "tdb": {"file": "toy.tdb", "sha256": "0" * 64, "source_note": "constructed for the tests"},
    "reference_sets": [{"csv_sha256": "1" * 64, "description": "toy rows"}],
    "validity": {"qualitative_min_K": None, "qualitative_max_K": 1323.0, "note": "toy"},
    "status": "exploratory", "limitations": ["not a real system"], "approval": {"by": None, "date": None},
}


def test_model_card_validator():
    import copy
    assert vs.validate_model_card(CARD) == []
    c = copy.deepcopy(CARD); c["approval"] = {"by": "someone", "date": None}
    assert any("approval" in m for m in vs.validate_model_card(c))
    c = copy.deepcopy(CARD); c["limitations"] = []
    assert any("limitations" in m for m in vs.validate_model_card(c))
    c = copy.deepcopy(CARD); c["validity"]["qualitative_min_K"] = 2000.0
    assert any("below" in m for m in vs.validate_model_card(c))
    c = copy.deepcopy(CARD); c["tdb"]["sha256"] = "xyz"
    assert any("sha256" in m for m in vs.validate_model_card(c))
    c = copy.deepcopy(CARD); c["status"] = "great"
    assert any("status" in m for m in vs.validate_model_card(c))
    c = copy.deepcopy(CARD); c["approval"] = {"by": "someone", "date": "2026-11-28"}
    assert vs.validate_model_card(c) == []


def test_validate_cli_and_report_flag(tmp_path, capsys):
    pytest.importorskip("pycalphad")
    tdb = tmp_path / "fb.tdb"; tdb.write_text(TOY_FB)
    refs = tmp_path / "refs.csv"
    refs.write_text("id,quantity,composition,T_K,value,tolerance,class,source\n"
                    "p,phases_at_T,AL:1;CU:0;NI:0,1000,FCC_A1,,hard,toy\n")
    out = tmp_path / "rep.json"
    assert chk.main(["--tdb", str(tdb), "--elements", "AL", "CU", "NI", "--refs", str(refs), "--tmin", "800",
                     "--tmax", "1200", "--report", str(out)]) == 0
    assert vs.main([str(out)]) == 0
    card = tmp_path / "card.json"; card.write_text(json.dumps(CARD))
    assert vs.main([str(card)]) == 0
    card.write_text(json.dumps({**CARD, "limitations": []}))
    assert vs.main([str(card)]) == 1
