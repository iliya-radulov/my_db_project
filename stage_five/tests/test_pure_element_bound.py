"""Step A, item 3: pure-element bound check (stage_five/pure_element_bound.py). Offline.

Small synthetic TDBs are written into pytest's temp directory; no TDB of the repository is read or modified.
The equilibrium solver is pycalphad's (real) except in the tests that force a failure.
"""
import hashlib
import json
import os
import re
from pathlib import Path

import pytest

pytest.importorskip("pycalphad")
import general_ensemble as G                       # noqa: E402  (stage_five is on sys.path via conftest.py)
import pure_element_bound as P                     # noqa: E402

STAGE5 = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------------------------- synthetic TDBs
HEADER = """$ synthetic test database, no physical meaning
ELEMENT /-   ELECTRON_GAS              0.0000E+00  0.0000E+00  0.0000E+00 !
ELEMENT VA   VACUUM                    0.0000E+00  0.0000E+00  0.0000E+00 !
TYPE_DEFINITION % SEQ * !
"""
FE = "ELEMENT FE   BCC_A2                    5.5847E+01  4.4890E+03  2.7280E+01 !\n"
NI = "ELEMENT NI   FCC_A1                    5.8690E+01  4.7870E+03  2.9796E+01 !\n"
CR = "ELEMENT CR   BCC_A2                    5.1996E+01  4.0500E+03  2.3560E+01 !\n"
GHSER_FE = "FUNCTION GHSERFE 298.15 -8000-20*T; 6000 N !\n"          # -24.0 kJ at 800 K, -34.0 kJ at 1300 K
GHSER_NI = "FUNCTION GHSERNI 298.15 -9000-25*T; 6000 N !\n"
GHSER_CR = "FUNCTION GHSERCR 298.15 -7000-22*T; 6000 N !\n"
BCC_FE_NI = """PHASE BCC_A2 % 2 1 3 !
CONSTITUENT BCC_A2 :FE,NI : VA : !
PARAMETER G(BCC_A2,FE:VA;0) 298.15 GHSERFE; 6000 N !
PARAMETER G(BCC_A2,NI:VA;0) 298.15 GHSERNI; 6000 N !
PARAMETER L(BCC_A2,FE,NI:VA;0) 298.15 -4000; 6000 N !
"""
BCC_FE_CR = """PHASE BCC_A2 % 2 1 3 !
CONSTITUENT BCC_A2 :FE,CR : VA : !
PARAMETER G(BCC_A2,FE:VA;0) 298.15 GHSERFE; 6000 N !
PARAMETER G(BCC_A2,CR:VA;0) 298.15 GHSERCR; 6000 N !
PARAMETER L(BCC_A2,FE,CR:VA;0) 298.15 -2000; 6000 N !
"""
# a second solution phase that keeps correct end-members (it hides a defect of BCC_A2)
FCC_FE_NI = """PHASE FCC_A1 % 2 1 1 !
CONSTITUENT FCC_A1 :FE,NI : VA : !
PARAMETER G(FCC_A1,FE:VA;0) 298.15 GHSERFE; 6000 N !
PARAMETER G(FCC_A1,NI:VA;0) 298.15 GHSERNI; 6000 N !
"""
TDB_OK = HEADER + FE + NI + GHSER_FE + GHSER_NI + BCC_FE_NI
TDB_FE_CR = HEADER + FE + CR + GHSER_FE + GHSER_CR + BCC_FE_CR
TDB_DAMAGED = "".join(ln for ln in TDB_OK.splitlines(True) if "G(BCC_A2,FE:VA;0)" not in ln)      # end-member of Fe lost
TDB_NO_GHSER_NI = TDB_OK.replace("GHSERNI", "GHXXNI")                                              # valid, but no GHSER symbol for Ni
TDB_ZERO_SER = TDB_OK.replace("-8000-20*T", "0").replace("-9000-25*T", "0")                       # sum x_i GHSER_i = 0 exactly
TDB_HIDDEN = TDB_DAMAGED + FCC_FE_NI                                                              # Fe end-member kept in FCC_A1

TEMPS = [800.0, 1300.0]


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def db_of(tmp_path, text, name="x.tdb"):
    return P.Database(str(write(tmp_path, name, text)))


def run(tmp_path, text, elements=("FE", "NI"), temps=TEMPS, **kw):
    return P.check_pure_element_bound(db_of(tmp_path, text), elements, temps, **kw)


def counts(res, part="total"):
    c = res["summary"]["counts"][part]
    return c["PASS"], c["FAIL"], c["NOT_EVALUATED"], c["points"]


# ---------------------------------------------------------------------------------------------- the points
def test_point_sets_follow_the_scope():
    ter = P.build_points(["FE", "LA", "SI"])
    assert [sum(p[0] == part for p in ter) for part in "ABC"] == [3, 3 + 36, 0]            # corners; mid-points + 36 grid
    assert all(abs(sum(x.values()) - 1.0) < 1e-12 for _, _, x in ter)
    corners = [x for part, _, x in ter if part == "A"]
    assert [max(x, key=x.get) for x in corners] == ["FE", "LA", "SI"]
    assert all(abs(x[max(x, key=x.get)] - (1 - 1e-4)) < 1e-15 for x in corners)
    assert all(abs(v - 5e-5) < 1e-15 for x in corners for k, v in x.items() if v < 0.5)   # the others share 1e-4
    grid = [x for _, kind, x in ter if kind == "grid"]
    assert len(grid) == 36 and all(min(x.values()) >= 0.1 - 1e-12 for x in grid)
    mids = [x for _, kind, x in ter if kind == "binary mid-point"]
    assert len(mids) == 3 and all(sorted(x.values()) == [0.0, 0.5, 0.5] for x in mids)
    binary = P.build_points(["FE", "NI"])
    assert [sum(p[0] == part for p in binary) for part in "ABC"] == [2, 9, 0]               # 0.5 is listed once
    assert sum(p[0] == "B" for p in P.build_points(list("ABCD"))) == 6 + 84                 # n-element analogue: C(9,3) = 84


def test_caller_compositions_are_part_c_and_are_checked():
    pts = P.build_points(["FE", "NI"], [{"FE": 0.5, "NI": 0.5}, {"fe": 0.7, "ni": 0.3}])
    assert [p[0] for p in pts].count("C") == 2                                              # even the grid's 0.5 point is run again
    for bad in ({"FE": 0.5, "NI": 0.6}, {"FE": 1.0, "ZZ": 0.0}, {"FE": -0.1, "NI": 1.1}):
        with pytest.raises(ValueError):
            P.build_points(["FE", "NI"], [bad])


# ---------------------------------------------------------------------------------------------- test 1
def test_correct_database_passes(tmp_path):
    res = run(tmp_path, TDB_OK)
    assert res["summary"]["overall_status"] == "PASS"
    n = len(TEMPS)
    assert counts(res, "A") == (2 * n, 0, 0, 2 * n) and counts(res, "B") == (9 * n, 0, 0, 9 * n)
    assert counts(res, "C") == (0, 0, 0, 0)
    assert all(p["excess_kJ"] <= 0.05 and p["phases"] == ["BCC_A2"] for p in res["points"])
    assert res["summary"]["largest_excess"]["excess_kJ"] <= 0.05
    assert res["settings"]["ser_functions"] == {"FE": "GHSERFE", "NI": "GHSERNI"}


# ---------------------------------------------------------------------------------------------- test 2
def test_lost_end_member_fails_and_the_corner_part_catches_it(tmp_path):
    res = run(tmp_path, TDB_DAMAGED)
    assert res["summary"]["overall_status"] == "FAIL"
    corners = {(tuple(p["composition"].values()), p["T_K"]): p for p in res["points"] if p["part"] == "A"}
    for T, missing_kj in ((800.0, 24.0), (1300.0, 34.0)):                                  # -GHSERFE(T) / 1000 is what is missing
        fe = corners[((0.9999, 0.0001), T)]
        assert fe["status"] == "FAIL" and fe["excess_kJ"] == pytest.approx(missing_kj, abs=0.05)
        ni = corners[((0.0001, 0.9999), T)]
        assert ni["status"] == "PASS"
    assert counts(res, "A")[:2] == (len(TEMPS), len(TEMPS))                                 # one corner passes, one fails, per T
    worst = res["summary"]["largest_excess"]
    assert worst["excess_kJ"] == pytest.approx(34.0, abs=0.05) and worst["T_K"] == 1300.0
    assert worst["composition"]["FE"] == pytest.approx(0.9999)


def test_a_defect_hidden_by_another_phase_with_a_correct_end_member_is_not_seen(tmp_path):
    """Documented limit (necessary, not sufficient): FCC_A1 still carries a correct Fe end-member, so nothing lies above the bound."""
    assert run(tmp_path, TDB_DAMAGED)["summary"]["overall_status"] == "FAIL"                  # BCC_A2 alone: caught
    res = run(tmp_path, TDB_HIDDEN)                                                           # BCC_A2 still lacks Fe, FCC_A1 has it
    fe_corner = [p for p in res["points"] if p["part"] == "A" and p["composition"]["FE"] > 0.5]
    assert all(p["phases"] == ["FCC_A1"] and p["status"] == "PASS" for p in fe_corner)
    assert res["summary"]["overall_status"] == "PASS"


# ---------------------------------------------------------------------------------------------- test 3
def test_an_element_without_a_ghser_symbol_is_not_evaluated_not_passed(tmp_path):
    res = run(tmp_path, TDB_NO_GHSER_NI)
    assert res["settings"]["ser_functions"] == {"FE": "GHSERFE", "NI": None}
    assert res["summary"]["overall_status"] == "NOT_EVALUATED"
    p, f, e, n = counts(res)
    assert (p, f) == (0, 0) and e == n == 11 * len(TEMPS)
    assert {pt["reason"] for pt in res["points"]} == {"no GHSER symbol for NI"}
    assert all(pt["excess_kJ"] is None and pt["status"] == "NOT_EVALUATED" for pt in res["points"])


def test_points_that_do_not_involve_a_missing_element_are_still_evaluated(tmp_path):
    res = run(tmp_path, TDB_OK, elements=("FE", "NI", "CR"), temps=[800.0])               # CR is not in the database
    by = {tuple(sorted(k for k, v in p["composition"].items() if v > 0)): p for p in res["points"] if p["kind"] == "binary mid-point"}
    assert by[("FE", "NI")]["status"] == "PASS"
    assert by[("CR", "FE")]["status"] == "NOT_EVALUATED" and "CR is not in the database" in by[("CR", "FE")]["reason"]
    assert res["summary"]["overall_status"] == "NOT_EVALUATED" and counts(res)[0] == 1


# ---------------------------------------------------------------------------------------------- test 4
@pytest.mark.parametrize("fake, reason", [
    (lambda db, comps, cond, phases=None: (None, None, "failed"), "solver failure (status=failed)"),
    (lambda db, comps, cond, phases=None: (("BCC_A2",), float("nan"), "direct"), "non-finite equilibrium energy"),
    (lambda db, comps, cond, phases=None: (_ for _ in ()).throw(RuntimeError("solver blew up")), "RuntimeError: solver blew up"),
])
def test_a_solver_failure_is_not_evaluated_counted_and_never_a_pass(tmp_path, monkeypatch, fake, reason):
    monkeypatch.setattr(P, "solve_with_fallback", fake)
    res = run(tmp_path, TDB_OK)
    p, f, e, n = counts(res)
    assert (p, f, e) == (0, 0, n) and n == 11 * len(TEMPS)
    assert {pt["reason"] for pt in res["points"]} == {reason}
    assert res["summary"]["overall_status"] == "NOT_EVALUATED" and res["summary"]["largest_excess"] is None
    assert "overall: NOT_EVALUATED" in P.format_report(res) and "NOT_EVALUATED x%d: %s" % (n, reason) in P.format_report(res)


def test_a_failure_at_one_temperature_only_leaves_the_other_points_as_they_are(tmp_path, monkeypatch):
    real = P.solve_with_fallback
    monkeypatch.setattr(P, "solve_with_fallback",
                        lambda db, comps, cond, phases=None: (None, None, "failed") if cond[P.v.T] == 1300.0 else real(db, comps, cond, phases))
    res = run(tmp_path, TDB_OK)
    assert counts(res) == (11, 0, 11, 22) and res["summary"]["overall_status"] == "NOT_EVALUATED"
    assert all(p["status"] == ("PASS" if p["T_K"] == 800.0 else "NOT_EVALUATED") for p in res["points"])


def test_fail_wins_over_not_evaluated(tmp_path, monkeypatch):
    real = P.solve_with_fallback
    monkeypatch.setattr(P, "solve_with_fallback",
                        lambda db, comps, cond, phases=None: (None, None, "failed") if cond[P.v.T] == 1300.0 else real(db, comps, cond, phases))
    res = run(tmp_path, TDB_DAMAGED)
    assert counts(res)[1] > 0 and counts(res)[2] > 0 and res["summary"]["overall_status"] == "FAIL"


# ---------------------------------------------------------------------------------------------- test 5
def test_tolerance_edge_at_the_tolerance_passes_just_above_fails(tmp_path, monkeypatch):
    db = db_of(tmp_path, TDB_ZERO_SER)                                                        # sum x_i GHSER_i = 0 exactly
    for g_j, tol, expected in ((50.0, 0.05, "PASS"), (50.001, 0.05, "FAIL"), (49.999, 0.05, "PASS"),
                               (50.001, 0.06, "PASS"), (60.001, 0.06, "FAIL")):
        monkeypatch.setattr(P, "solve_with_fallback", lambda d, comps, cond, phases=None, g=g_j: (("BCC_A2",), g, "direct"))
        res = P.check_pure_element_bound(db, ["FE", "NI"], [800.0], tol_kj=tol)
        assert {p["status"] for p in res["points"]} == {expected}, (g_j, tol)
        assert res["settings"]["tol_kJ_per_mol_atom"] == tol


def test_default_tolerance_is_the_engines_bound_tolerance(tmp_path):
    assert P.DEFAULT_TOL_KJ == G.BOUND_TOL_KJ == 0.05
    assert P.check_pure_element_bound.__defaults__[-1] == 0.05 and P.DEFAULT_TEMPS == (800.0, 1000.0, 1300.0)


# ---------------------------------------------------------------------------------------------- test 6
def test_output_is_deterministic_and_every_setting_is_in_the_report(tmp_path, capsys):
    f = write(tmp_path, "ok.tdb", TDB_OK)
    out1, out2 = tmp_path / "r1.json", tmp_path / "r2.json"
    args = [str(f), "--elements", "FE", "NI", "--temps", "800", "1300", "--tol", "0.07"]
    assert P.main(args + ["--out", str(out1)]) == 0
    text1 = capsys.readouterr().out
    assert P.main(args + ["--out", str(out2)]) == 0
    text2 = capsys.readouterr().out
    assert text1 == text2 and out1.read_bytes() == out2.read_bytes()
    for needle in ("elements FE NI", "T 800 1300 K", "tolerance 0.07 kJ/mol-atom", "FAIL if excess > tolerance", "x_i = 1 - 0.0001",
                   "grid step 0.1", "P 101325 Pa", "FE GHSERFE, NI GHSERNI", "ok.tdb sha256 " + hashlib.sha256(f.read_bytes()).hexdigest()[:16],
                   "part A (corners): 4 points", "part B (grid): 18 points", "part C (caller compositions): 0 points",
                   "largest excess:", "overall: PASS", "necessary, not sufficient: a PASS does not prove the database is faithful"):
        assert needle in text1, needle
    rep = json.loads(out1.read_text(encoding="utf-8"))
    s = rep["settings"]
    assert (s["elements"], s["temperatures_K"], s["tol_kJ_per_mol_atom"], s["grid_step"], s["pressure_Pa"]) == (["FE", "NI"], [800.0, 1300.0], 0.07, 0.1, 101325)
    assert "1 - 0.0001" in s["corner"] and rep["note"].startswith("necessary, not sufficient")
    assert rep["inputs"] == [{"file": "ok.tdb", "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}]
    assert not re.search(r"(?i)time|date|stamp", json.dumps(rep).replace("temperatures_K", "").replace("kJ/mol-atom", ""))
    assert str(tmp_path) not in text1 and str(tmp_path) not in out1.read_text(encoding="utf-8")        # no absolute paths


def test_two_runs_give_identical_results(tmp_path):
    a = json.dumps(run(tmp_path, TDB_DAMAGED), sort_keys=False)
    b = json.dumps(run(tmp_path, TDB_DAMAGED), sort_keys=False)
    assert a == b


# ---------------------------------------------------------------------------------------------- test 7
def test_the_tool_does_not_modify_its_inputs_and_writes_nothing_without_out(tmp_path, monkeypatch, capsys):
    inputs = [write(tmp_path, "a_FeNi.tdb", TDB_OK), write(tmp_path, "b_FeCr.tdb", TDB_FE_CR)]
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    listing = sorted(os.listdir(tmp_path))
    stage5 = sorted(os.listdir(STAGE5))
    monkeypatch.chdir(cwd)
    assert P.main([str(p) for p in inputs] + ["--elements", "FE", "NI", "CR", "--temps", "800"]) == 0
    capsys.readouterr()
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs} == before
    assert sorted(os.listdir(tmp_path)) == listing and os.listdir(cwd) == []         # nothing new beside the inputs or in the cwd
    assert sorted(os.listdir(STAGE5)) == stage5                                           # nothing written into the repository tree
    out = tmp_path / "report.json"
    assert P.main([str(p) for p in inputs] + ["--elements", "FE", "NI", "--temps", "800", "--out", str(out)]) == 0
    capsys.readouterr()
    assert sorted(os.listdir(tmp_path)) == sorted(listing + ["report.json"])              # exactly the path that was given
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs} == before


# ---------------------------------------------------------------------------------------------- merge, helpers, exit codes
def test_several_files_are_merged_by_the_repository_merge_and_a_ternary_is_checked(tmp_path, capsys):
    a, b = write(tmp_path, "a_FeNi.tdb", TDB_OK), write(tmp_path, "b_FeCr.tdb", TDB_FE_CR)
    out = tmp_path / "r.json"
    assert P.main([str(a), str(b), "--elements", "FE", "NI", "CR", "--temps", "800", "--out", str(out)]) == 0
    text = capsys.readouterr().out
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert [i["file"] for i in rep["inputs"]] == ["a_FeNi.tdb", "b_FeCr.tdb"] and rep["merge_conflicts"] == []
    c = rep["summary"]["counts"]
    assert (c["A"]["points"], c["B"]["points"], c["total"]["PASS"], c["total"]["points"]) == (3, 3 + 36, 42, 42)
    assert "inputs (in merge order, the first file wins" in text and "merge conflicts reported by tdb_merge: 0" in text
    assert set(rep["settings"]["database_elements"]) >= {"FE", "NI", "CR", "VA"}


def test_helpers_are_imported_from_the_engine_not_copied():
    for name in ("ser_function", "g_ser_at", "solve_with_fallback"):
        assert getattr(P, name) is getattr(G, name)
    src = (STAGE5 / "pure_element_bound.py").read_text(encoding="utf-8")
    assert not re.search(r"^def (ser_function|g_ser_at|solve_with_fallback|merge_databases|_eq_point)\b", src, re.M)


def test_exit_codes(tmp_path, capsys):
    ok, bad = write(tmp_path, "ok.tdb", TDB_OK), write(tmp_path, "dmg.tdb", TDB_DAMAGED)
    noser = write(tmp_path, "noser.tdb", TDB_NO_GHSER_NI)
    common = ["--elements", "FE", "NI", "--temps", "800"]
    assert P.main([str(ok)] + common) == 0
    assert P.main([str(bad)] + common) == 1
    assert P.main([str(noser)] + common) == 3
    assert P.main([str(tmp_path / "missing.tdb")] + common) == 4
    err = capsys.readouterr().err
    assert "error:" in err
