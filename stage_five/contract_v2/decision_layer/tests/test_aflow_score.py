"""Tests of aflow_score.py on SYNTHETIC data only: every run folder is built under pytest's tmp_path.

The real runs_aflow_20261214 folder is never opened by these tests, and the scorer is not run on it here.
Run (from the repository root):  python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/decision_layer/tests
"""
import ast
import hashlib
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import aflow_score as sc  # noqa: E402

F = Fraction
RUN = "runs_aflow_20261214"
MISSING = object()
EV_PER_KJ = 1 / 96.485


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def E(compound, hf, auid=None, pearson="cP2", sg=221, **extra):
    d = {"compound": compound, "auid": auid or f"aflow:{compound}_{hf}", "aurl": "x",
         "spacegroup_relax": sg, "Pearson_symbol_relax": pearson}
    if hf is not MISSING:
        d["enthalpy_formation_atom"] = hf
    d.update(extra)
    return d


def flanks(a, b):
    """Two entries at Hf = -0.2 eV/atom, x2 = 0.05 and 0.9: with the endpoints they make a flat hull at -0.2 between them."""
    return [E(f"{a}19{b}1", -0.2), E(f"{a}1{b}9", -0.2)]


CENTRE = {"Fe-Nd": "Fe34Nd4", "Al-Mn": "Al8Mn2", "Mn-Si": "Mn10Si6", "Mn-Ni": "Mn2Ni2", "Mn-P": "Mn6P2"}  # cell formulas
LABEL_BINARY = {"C2": "Fe-Nd", "C4": "Al-Mn", "C5a": "Mn-Si", "C5b": "Mn-Ni", "C7": "Mn-P"}


def spec(**d):
    """d[C2|C4|C5a|C5b|C7] = hf at the centre (a number), or a list of entries, or None for no entry at the centre."""
    out = {}
    for key, name in LABEL_BINARY.items():
        a, b = name.split("-")
        v = d.get(key, None)
        entries = flanks(a, b)
        if isinstance(v, list):
            entries += v
        elif v is not None:
            entries.append(E(CENTRE[name], v, auid=f"aflow:centre_{name}"))
        out[name] = [entries]
    return out


def write_run(root, sp, *, complete=True, name=RUN):
    run = Path(root) / name
    (run / "raw").mkdir(parents=True)
    blocks = []
    for a, b in sc.BINARIES:
        bn = f"{a}-{b}"
        pages = []
        bodies = list(sp.get(bn, [[]])) + [[]]  # the final empty page, as the fetch script saves it
        for i, body in enumerate(bodies, 1):
            data = json.dumps(body).encode()
            rel = f"raw/{bn}_page{i:02d}.json"
            (run / rel).write_bytes(data)
            pages.append({"page": i, "file": rel, "bytes": len(data), "sha256": sha(data)})
        blocks.append({"binary": bn, "species": [a, b], "pages": pages, "complete": True})
    manifest = {"tool": "aflow_fetch.py", "run_date_utc": "20261214", "complete": complete, "error": None, "binaries": blocks}
    (run / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return run


def go(run):
    return sc.main(["--run-dir", str(run)])


def result(run):
    return json.loads((run / "scoring" / "scoring_result.json").read_text())


def phase(res, label):
    return next(p for p in res["phases"] if p["phase"] == label)


def cand(res, c):
    return next(p for p in res["candidates"] if p["candidate"] == c)


def snapshot(run):
    return sorted((str(p.relative_to(run)), sha(p.read_bytes()) if p.is_file() else "dir") for p in run.rglob("*"))


# ---- hull ------------------------------------------------------------------------------------

TOY = [(F(1, 4), F(-1)), (F(3, 4), F(-1)), (F(1, 2), F(-1, 2)), (F(1, 2), F(1, 2)), (F(1, 8), F(-1, 4))]
ENDS = [(F(0), F(0)), (F(1), F(0))]


def test_toy_hull_vertices_points_above_positive_hf_and_endpoints():
    v = sc.lower_hull(ENDS + TOY)
    assert v == [(F(0), F(0)), (F(1, 4), F(-1)), (F(3, 4), F(-1)), (F(1), F(0))]  # endpoints are vertices
    assert sc.e_hull(v, F(1, 2), F(-1, 2)) == F(1, 2)       # above the flat edge
    assert sc.e_hull(v, F(1, 8), F(-1, 4)) == F(1, 4)       # above the first edge (hull there is -1/2)
    assert sc.e_hull(v, F(1, 2), F(1, 2)) == F(3, 2)        # a positive Hf is above the hull
    assert all(sc.e_hull(v, x, y) >= 0 for x, y in ENDS + TOY)


def test_entry_on_a_vertex_has_zero_e_hull_and_so_does_an_entry_on_an_edge():
    v = sc.lower_hull(ENDS + TOY)
    assert sc.e_hull(v, F(1, 4), F(-1)) == 0 and sc.e_hull(v, F(3, 4), F(-1)) == 0
    on_edge = (F(1, 2), F(-1))
    assert sc.e_hull(v, *on_edge) == 0
    assert on_edge not in sc.lower_hull(ENDS + TOY + [on_edge])  # collinear point: not a vertex


def test_hull_without_entries_is_the_two_endpoints_and_x_outside_is_an_error():
    v = sc.lower_hull(ENDS)
    assert v == ENDS and sc.hull_value(v, F(1, 3)) == 0
    with pytest.raises(ValueError):
        sc.hull_value(v, F(3, 2))


def test_same_x_keeps_the_lowest_and_a_positive_only_set_gives_the_endpoint_line():
    v = sc.lower_hull(ENDS + [(F(1, 2), F(1, 10)), (F(1, 2), F(3, 10))])
    assert v == ENDS
    v = sc.lower_hull(ENDS + [(F(1, 2), F(-1, 10)), (F(1, 2), F(-3, 10))])
    assert v[1] == (F(1, 2), F(-3, 10))


def test_hull_matches_scipy_on_random_points():
    spatial = pytest.importorskip("scipy.spatial")
    rng = random.Random(7)
    for _ in range(25):
        pts = [(F(rng.uniform(0.01, 0.99)), F(rng.uniform(-1, 0.4))) for _ in range(rng.randint(3, 30))]
        mine = sc.lower_hull(ENDS + pts)
        sentinel = [(0.0, 10.0), (1.0, 10.0)]
        arr = [(float(x), float(y)) for x, y in ENDS + pts] + sentinel
        hull = spatial.ConvexHull(arr)
        theirs = sorted(arr[i] for i in hull.vertices if arr[i] not in sentinel)
        assert [(float(x), float(y)) for x, y in mine] == theirs


# ---- classification at the boundary -------------------------------------------------------------

def test_classify_at_exactly_one_kj_clears_and_just_above_stands():
    exact = F(1) / F("96.485")                       # exactly 1.0 kJ/mol-atom
    assert sc.classify_kj(exact) == "clears"
    assert sc.classify_kj(exact + F(1, 10**12)) == "stands"
    assert sc.classify_kj(exact - F(1, 10**12)) == "clears"
    assert sc.classify_kj(F(0)) == "clears"


def test_boundary_end_to_end_with_json_decimals(tmp_path):
    # the hull is flat at -0.2 eV/atom; Hf -0.189636 is 0.010364 eV above it (0.99997 kJ), -0.189635 is 0.010365 eV (1.00007 kJ)
    assert F("0.010364") * F("96.485") < 1 < F("0.010365") * F("96.485")
    run = write_run(tmp_path, spec(C2=-0.189636, C7=-0.189635))
    assert go(run) == 0
    r = result(run)
    assert phase(r, "Nd2Fe17")["outcome"] == "clears"
    assert phase(r, "Mn3P")["outcome"] == "stands"
    exact = F("0.010364") * F("96.485")
    assert phase(r, "Nd2Fe17")["chosen"]["e_hull_kJ_per_mol_atom_exact"] == f"{exact.numerator}/{exact.denominator}"


# ---- end to end on synthetic data -----------------------------------------------------------------

def test_known_scenario_every_phase_and_candidate(tmp_path):
    # C2 stands (0.1 eV above), C4 clears (centre is a vertex), C5a stands, C5b clears (0.005 eV = 0.48 kJ above), C7 inconclusive (no entry)
    run = write_run(tmp_path, spec(C2=-0.1, C4=-0.3, C5a=-0.1, C5b=-0.195, C7=None))
    assert go(run) == 0
    r = result(run)
    want = {"Nd2Fe17": ("stands", "correct"), "Al4Mn": ("clears", "correct"), "Mn5Si3": ("stands", "correct"),
            "MnNi": ("clears", "wrong"), "Mn3P": ("inconclusive", "inconclusive")}
    for label, (outcome, res) in want.items():
        p = phase(r, label)
        assert (p["outcome"], p["result"]) == (outcome, res), label
    assert phase(r, "Nd2Fe17")["chosen"]["e_hull_kJ_per_mol_atom"] == pytest.approx(0.1 * 96.485)
    assert phase(r, "Nd2Fe17")["chosen"]["e_hull_eV_per_atom"] == pytest.approx(0.1)
    assert phase(r, "Al4Mn")["chosen"]["e_hull_eV_per_atom"] == 0.0  # a vertex
    assert phase(r, "MnNi")["chosen"]["e_hull_kJ_per_mol_atom"] == pytest.approx(0.005 * 96.485)
    # candidates: C2 stands/stands correct; C4 clears/clears correct; C5 = stands + clears -> stands, correct; C7 inconclusive
    assert [(c["candidate"], c["outcome"], c["result"]) for c in r["candidates"]] == [
        ("C2", "stands", "correct"), ("C4", "clears", "correct"), ("C5", "stands", "correct"), ("C7", "inconclusive", "inconclusive")]
    assert r["tallies"] == {"phases": {"correct": 3, "wrong": 1, "inconclusive": 1},
                            "candidates": {"correct": 3, "wrong": 0, "inconclusive": 1}}


def test_wrong_prediction_is_counted_wrong(tmp_path):
    run = write_run(tmp_path, spec(C2=-0.2, C4=-0.1, C5a=-0.2, C5b=-0.2, C7=-0.2))  # C2,C5,C7 clear (predicted stands); C4 stands (predicted clears)
    assert go(run) == 0
    r = result(run)
    assert r["tallies"]["phases"] == {"correct": 0, "wrong": 5, "inconclusive": 0}
    assert r["tallies"]["candidates"] == {"correct": 0, "wrong": 4, "inconclusive": 0}


def test_no_entry_at_the_centre_is_inconclusive_with_zero_counts(tmp_path):
    run = write_run(tmp_path, spec())
    assert go(run) == 0
    p = phase(result(run), "Nd2Fe17")
    assert p["outcome"] == "inconclusive" and p["result"] == "inconclusive" and p["chosen"] is None
    assert p["n_entries_at_centre"] == 0 and "no entry" in p["reason"]


@pytest.mark.parametrize("bad", [MISSING, None, "-0.1", True, [-0.1], {"v": -0.1}, "NaN", float("nan")])
def test_entry_without_a_numeric_energy_is_inconclusive_and_counted(tmp_path, bad):
    entry = E("Fe34Nd4", bad, auid="aflow:noE")  # for float("nan") json.dumps writes NaN, which the scorer reads as no number
    run = write_run(tmp_path, spec(C2=[entry]))
    assert go(run) == 0
    r = result(run)
    p = phase(r, "Nd2Fe17")
    assert p["outcome"] == "inconclusive" and p["n_entries_at_centre"] == 1 and p["n_entries_at_centre_with_energy"] == 0
    assert "none with a numeric enthalpy" in p["reason"]
    b = r["binaries"]["Fe-Nd"]
    assert b["skipped_no_numeric_enthalpy"] == 1 and b["used_in_hull"] == 2 and b["entries_total"] == 3  # the two flanks are used


def test_entry_without_energy_never_enters_the_hull_and_is_not_imputed(tmp_path):
    a = write_run(tmp_path, spec(C2=[E("Fe34Nd4", -0.1)]), name="a")
    b = write_run(tmp_path, spec(C2=[E("Fe34Nd4", -0.1), E("Fe17Nd2", MISSING, auid="aflow:noE")]), name="b")
    assert go(a) == 0 and go(b) == 0
    pa, pb = phase(result(a), "Nd2Fe17"), phase(result(b), "Nd2Fe17")
    assert pb["n_entries_at_centre"] == 2 and pb["n_entries_at_centre_with_energy"] == 1
    assert pa["chosen"]["e_hull_eV_per_atom"] == pb["chosen"]["e_hull_eV_per_atom"]
    assert pb["outcome"] == "stands"


def test_lowest_hf_at_the_centre_is_chosen_and_reported(tmp_path):
    entries = [E("Fe34Nd4", -0.05, auid="aflow:hi", pearson="hP2", sg=194),
               E("Fe17Nd2", -0.12, auid="aflow:lo", pearson="hR19", sg=166),
               E("Fe68Nd8", -0.08, auid="aflow:mid", pearson="oP4", sg=62)]
    run = write_run(tmp_path, spec(C2=entries))
    assert go(run) == 0
    p = phase(result(run), "Nd2Fe17")
    c = p["chosen"]
    assert (c["auid"], c["compound"], c["pearson_symbol"], c["spacegroup"]) == ("aflow:lo", "Fe17Nd2", "hR19", 166)
    assert c["reduced_formula"] == "Fe17Nd2" and c["x2"] == "2/19" and c["hf_eV_per_atom"] == -0.12
    assert c["e_hull_eV_per_atom"] == pytest.approx(0.08)  # the hull is the flat -0.2 line
    assert p["n_entries_at_centre"] == 3 and p["n_distinct_auid_at_centre"] == 3


def test_tie_is_broken_by_auid_deterministically(tmp_path):
    entries = [E("Fe17Nd2", -0.1, auid="aflow:b"), E("Fe34Nd4", -0.1, auid="aflow:a")]  # the auid, not the compound string, decides
    run = write_run(tmp_path, spec(C2=entries))
    assert go(run) == 0
    assert phase(result(run), "Nd2Fe17")["chosen"]["auid"] == "aflow:a"


def test_duplicate_auid_counts_entries_and_distinct_auid_separately(tmp_path):
    entries = [E("Fe34Nd4", -0.1, auid="aflow:same"), E("Fe34Nd4", -0.1, auid="aflow:same")]
    run = write_run(tmp_path, spec(C2=entries))
    assert go(run) == 0
    p = phase(result(run), "Nd2Fe17")
    assert p["n_entries_at_centre"] == 2 and p["n_distinct_auid_at_centre"] == 1


def test_centre_matching_at_1e_minus_4(tmp_path):
    # Mn-Ni centre 1/2: x2 = 5001/10000-ish. 50005/100000 is 5e-5 off (matches); 5002/10000 is 2e-4 off (does not)
    near, far = E("Mn49995Ni50005", -0.3, auid="aflow:near"), E("Mn4998Ni5002", -0.3, auid="aflow:far")
    run = write_run(tmp_path, spec(C5b=[far]))
    assert go(run) == 0 and phase(result(run), "MnNi")["n_entries_at_centre"] == 0
    run2 = write_run(tmp_path, spec(C5b=[far, near]), name="r2")
    assert go(run2) == 0
    p = phase(result(run2), "MnNi")
    assert p["n_entries_at_centre"] == 1 and p["chosen"]["auid"] == "aflow:near"


def test_at_centre_is_used_with_the_manifest_centres():
    assert [(p[1], p[2], p[3], p[4]) for p in sc.SCORED_PHASES] == [
        ("Nd2Fe17", "Fe-Nd", F(2, 19), "stands"), ("Al4Mn", "Al-Mn", F(1, 5), "clears"), ("Mn5Si3", "Mn-Si", F(3, 8), "stands"),
        ("MnNi", "Mn-Ni", F(1, 2), "stands"), ("Mn3P", "Mn-P", F(1, 4), "stands")]
    assert [p[0] for p in sc.SCORED_PHASES] == ["C2", "C4", "C5", "C5", "C7"]
    assert sc.CANDIDATE_PREDICTIONS == {"C2": "stands", "C4": "clears", "C5": "stands", "C7": "stands"}
    assert sc.KJ_PER_EV == F("96.485") and sc.TAU_KJ == 1 and sc.CENTRE_TOL == 1e-4


def test_x2_comes_from_the_reduced_formula_with_alphabetical_second_element(tmp_path):
    # Si3Mn5 (written the other way round) is Mn5Si3: x2 = Si fraction = 3/8
    run = write_run(tmp_path, spec(C5a=[E("Si6Mn10", -0.1, auid="aflow:flip")]))
    assert go(run) == 0
    p = phase(result(run), "Mn5Si3")
    assert p["chosen"]["auid"] == "aflow:flip" and p["chosen"]["x2"] == "3/8" and p["chosen"]["reduced_formula"] == "Mn5Si3"


def test_object_shaped_page_and_odd_entries_are_counted(tmp_path):
    sp = spec(C2=-0.1)
    sp["Fe-Nd"] = [{str(i): e for i, e in enumerate(sp["Fe-Nd"][0])}]  # an object page: the values are the entries
    sp["Fe-Nd"][0].update({"x1": {"compound": "Fe2"}, "x2": {"compound": "Al2Mn2", "enthalpy_formation_atom": -9}, "x3": "not an entry"})
    run = write_run(tmp_path, sp)
    assert go(run) == 0
    b = result(run)["binaries"]["Fe-Nd"]
    assert b["entries_total"] == 6 and b["skipped_bad_compound"] == 2 and b["skipped_wrong_elements"] == 1 and b["used_in_hull"] == 3
    assert b["entries_total"] == b["used_in_hull"] + b["skipped_no_numeric_enthalpy"] + b["skipped_bad_compound"] + b["skipped_wrong_elements"]
    assert phase(result(run), "Nd2Fe17")["outcome"] == "stands"  # the foreign-element entry (-9 eV) did not enter the hull


def test_malformed_page_is_an_error_and_writes_nothing(tmp_path):
    run = write_run(tmp_path, spec())
    bad = b"[not json"
    (run / "raw" / "Fe-Nd_page01.json").write_bytes(bad)
    m = json.loads((run / "manifest.json").read_text())
    m["binaries"][0]["pages"][0].update(bytes=len(bad), sha256=sha(bad))
    (run / "manifest.json").write_text(json.dumps(m))
    assert go(run) == 1
    assert not (run / "scoring").exists()


# ---- candidate-level rule ---------------------------------------------------------------------------

@pytest.mark.parametrize("outcomes,expected", [
    (["stands"], "stands"), (["clears"], "clears"), (["inconclusive"], "inconclusive"),
    (["stands", "clears"], "stands"), (["clears", "stands"], "stands"),
    (["stands", "inconclusive"], "stands"), (["inconclusive", "stands"], "stands"),
    (["clears", "clears"], "clears"),
    (["clears", "inconclusive"], "inconclusive"), (["inconclusive", "clears"], "inconclusive"),
    (["inconclusive", "inconclusive"], "inconclusive"), (["stands", "stands"], "stands"),
])
def test_candidate_rule(outcomes, expected):
    assert sc.candidate_outcome(outcomes) == expected


@pytest.mark.parametrize("c5a,c5b,expected", [
    (-0.1, -0.2, "stands"), (-0.2, -0.2, "clears"), (-0.2, None, "inconclusive"), (-0.1, None, "stands"), (None, None, "inconclusive")])
def test_candidate_rule_end_to_end_for_c5(tmp_path, c5a, c5b, expected):
    run = write_run(tmp_path, spec(C5a=c5a, C5b=c5b))
    assert go(run) == 0
    assert cand(result(run), "C5")["outcome"] == expected


@pytest.mark.parametrize("pred,outcome,expected", [
    ("stands", "stands", "correct"), ("clears", "clears", "correct"), ("stands", "clears", "wrong"), ("clears", "stands", "wrong"),
    ("stands", "inconclusive", "inconclusive"), ("clears", "inconclusive", "inconclusive")])
def test_compare_prediction(pred, outcome, expected):
    assert sc.compare_prediction(pred, outcome) == expected


# ---- exploratory ---------------------------------------------------------------------------------------

def test_exploratory_is_reported_separately_and_not_in_any_tally(tmp_path):
    base = spec(C2=-0.1, C4=-0.3, C5a=-0.1, C5b=-0.2, C7=-0.1)
    with_x = spec(C2=-0.1, C4=-0.3, C5a=-0.1, C5b=-0.2, C7=-0.1)
    with_x["Al-Mn"][0].append(E("Al38Mn8", -0.1, auid="aflow:explore", pearson="oC", sg=63))  # x2 = 4/23, 0.1 eV above the hull
    a, b = write_run(tmp_path, base, name="a"), write_run(tmp_path, with_x, name="b")
    assert go(a) == 0 and go(b) == 0
    ra, rb = result(a), result(b)
    assert ra["exploratory"]["status"] == "no entry" and ra["exploratory"]["lowest_entry"] is None
    x = rb["exploratory"]
    assert x["status"] == "entry found" and x["phase"] == "Al19Mn4" and x["centre"] == "4/23"
    e = x["lowest_entry"]
    assert (e["auid"], e["compound"], e["pearson_symbol"], e["spacegroup"]) == ("aflow:explore", "Al38Mn8", "oC", 63)
    hull_at = F(-1, 5) + F(-1, 10) * (F(4, 23) - F(1, 20)) / F(3, 20)  # Al-Mn hull between the vertices (1/20, -0.2) and (1/5, -0.3)
    assert e["e_hull_kJ_per_mol_atom"] == pytest.approx(float((F(-1, 10) - hull_at) * F("96.485"))) and "prediction" in x["note"]
    # tallies, phases and candidates are identical with and without it, and still 5 and 4 long
    for key in ("tallies", "phases", "candidates"):
        assert ra[key] == rb[key]
    assert sum(rb["tallies"]["phases"].values()) == 5 and sum(rb["tallies"]["candidates"].values()) == 4
    assert all(p["phase"] != "Al19Mn4" for p in rb["phases"])
    table = (b / "scoring" / "scoring_table.md").read_text()
    assert table.index("## Exploratory") > table.index("## Counts")


def test_exploratory_entries_without_energy_are_reported_as_such(tmp_path):
    sp = spec(C4=-0.3)
    sp["Al-Mn"][0].append(E("Al19Mn4", MISSING, auid="aflow:noE"))
    run = write_run(tmp_path, sp)
    assert go(run) == 0
    x = result(run)["exploratory"]
    assert x["status"] == "entries without a numeric enthalpy" and x["n_entries_at_centre"] == 1


# ---- pre-flight --------------------------------------------------------------------------------------------

def refused(run, tmp_path, capsys, code=2):
    before = snapshot(run)
    assert go(run) == code
    assert not (run / "scoring").exists()
    assert snapshot(run) == before
    return capsys.readouterr().err


def test_refuses_when_frozen_note_differs(tmp_path, monkeypatch, capsys):
    run = write_run(tmp_path, spec(C2=-0.1))
    bad = tmp_path / "note.md"
    bad.write_bytes(b"edited")
    monkeypatch.setattr(sc, "FROZEN_NOTE_PATH", bad)
    assert "frozen note sha256 mismatch" in refused(run, tmp_path, capsys)


def test_refuses_when_frozen_note_missing(tmp_path, monkeypatch, capsys):
    run = write_run(tmp_path, spec())
    monkeypatch.setattr(sc, "FROZEN_NOTE_PATH", tmp_path / "absent.md")
    assert "frozen note cannot be read" in refused(run, tmp_path, capsys)


def test_real_frozen_note_matches_the_constant():
    assert sha(sc.FROZEN_NOTE_PATH.read_bytes()) == sc.FROZEN_NOTE_SHA256


def test_refuses_without_manifest(tmp_path, capsys):
    run = write_run(tmp_path, spec())
    (run / "manifest.json").unlink()
    assert "manifest.json cannot be read" in refused(run, tmp_path, capsys)


def test_refuses_manifest_that_is_not_json(tmp_path, capsys):
    run = write_run(tmp_path, spec())
    (run / "manifest.json").write_text("{nope")
    assert "not valid JSON" in refused(run, tmp_path, capsys)


@pytest.mark.parametrize("complete", [False, None, "true", 1])
def test_refuses_when_manifest_is_not_complete(tmp_path, capsys, complete):
    run = write_run(tmp_path, spec(), complete=complete)
    assert "complete == true" in refused(run, tmp_path, capsys)


def test_refuses_when_complete_key_is_absent(tmp_path, capsys):
    run = write_run(tmp_path, spec())
    m = json.loads((run / "manifest.json").read_text())
    del m["complete"]
    (run / "manifest.json").write_text(json.dumps(m))
    assert "complete == true" in refused(run, tmp_path, capsys)


def test_refuses_when_a_raw_file_is_missing(tmp_path, capsys):
    run = write_run(tmp_path, spec(C2=-0.1))
    (run / "raw" / "Mn-P_page01.json").unlink()
    assert "raw file cannot be read" in refused(run, tmp_path, capsys)


def test_refuses_when_a_raw_file_changed_with_the_same_size(tmp_path, capsys):
    run = write_run(tmp_path, spec(C2=-0.1))
    p = run / "raw" / "Fe-Nd_page01.json"
    data = bytearray(p.read_bytes())
    data[-3] ^= 1
    p.write_bytes(bytes(data))
    assert "sha256 differs" in refused(run, tmp_path, capsys)


def test_refuses_when_a_raw_file_has_another_byte_count(tmp_path, capsys):
    run = write_run(tmp_path, spec(C2=-0.1))
    p = run / "raw" / "Fe-Nd_page01.json"
    p.write_bytes(p.read_bytes() + b" ")
    assert "byte count" in refused(run, tmp_path, capsys)


def test_refuses_when_a_binary_is_missing_from_the_manifest(tmp_path, capsys):
    run = write_run(tmp_path, spec())
    m = json.loads((run / "manifest.json").read_text())
    m["binaries"] = [b for b in m["binaries"] if b["binary"] != "Mn-P"]
    (run / "manifest.json").write_text(json.dumps(m))
    assert "no pages for Mn-P" in refused(run, tmp_path, capsys)


def test_refuses_a_page_path_that_leaves_the_run_folder(tmp_path, capsys):
    run = write_run(tmp_path, spec())
    (tmp_path / "outside.json").write_bytes(b"[]")
    m = json.loads((run / "manifest.json").read_text())
    m["binaries"][0]["pages"][0].update(file="../outside.json", bytes=2, sha256=sha(b"[]"))
    (run / "manifest.json").write_text(json.dumps(m))
    assert "outside the run folder" in refused(run, tmp_path, capsys)


def test_refuses_when_scoring_folder_exists_and_leaves_it_alone(tmp_path, capsys):
    run = write_run(tmp_path, spec(C2=-0.1))
    (run / "scoring").mkdir()
    (run / "scoring" / "keep.txt").write_text("mine")
    before = snapshot(run)
    assert go(run) == 1
    assert snapshot(run) == before
    assert "already exists" in capsys.readouterr().err


def test_a_successful_run_cannot_be_repeated_over_itself(tmp_path):
    run = write_run(tmp_path, spec())
    assert go(run) == 0
    before = snapshot(run)
    assert go(run) == 1 and snapshot(run) == before


# ---- outputs ------------------------------------------------------------------------------------------------

def test_output_files_hashes_and_hull_vertices(tmp_path):
    run = write_run(tmp_path, spec(C2=-0.1, C4=-0.3))
    assert go(run) == 0
    out = run / "scoring"
    assert sorted(p.name for p in out.iterdir()) == sorted(
        ["scoring_result.json", "scoring_table.md"] + [f"hull_vertices_{a}-{b}.json" for a, b in sc.BINARIES])
    r = result(run)
    pr = r["provenance"]
    assert pr["script_sha256"] == sha(Path(sc.__file__).read_bytes())
    assert pr["manifest_sha256"] == sha((run / "manifest.json").read_bytes())
    assert pr["frozen_note_sha256"] == sc.FROZEN_NOTE_SHA256 == sha(sc.FROZEN_NOTE_PATH.read_bytes())
    assert pr["run_folder"] == RUN
    for name, b in r["binaries"].items():
        assert b["hull_file_sha256"] == sha((out / b["hull_file"]).read_bytes())
    h = json.loads((out / "hull_vertices_Al-Mn.json").read_text())
    kinds = [(v["x2"], v["kind"], v["hf_eV_per_atom"]) for v in h["vertices"]]
    assert kinds == [("0", "endpoint", 0.0), ("1/20", "entry", -0.2), ("1/5", "entry", -0.3), ("9/10", "entry", -0.2), ("1", "endpoint", 0.0)]
    assert h["vertices"][2]["entry"]["auid"] == "aflow:centre_Al-Mn" and h["n_vertices"] == 5
    h2 = json.loads((out / "hull_vertices_Fe-Nd.json").read_text())
    assert [v["x2"] for v in h2["vertices"]] == ["0", "1/20", "9/10", "1"]  # the centre entry at -0.1 is above the hull
    table = (out / "scoring_table.md").read_text()
    assert "Nd2Fe17" in table and "aflow:centre_Al-Mn" in table and "## Exploratory" in table


def test_output_is_deterministic_and_has_no_absolute_path_or_clock(tmp_path):
    sp = spec(C2=-0.1, C4=-0.3, C5a=-0.1, C5b=-0.2, C7=-0.1)
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    a, b = write_run(tmp_path / "one", sp), write_run(tmp_path / "two", sp)
    assert go(a) == 0 and go(b) == 0
    for p in sorted((a / "scoring").iterdir()):
        assert p.read_bytes() == (b / "scoring" / p.name).read_bytes(), p.name
        text = p.read_text()
        assert str(tmp_path) not in text and not any(root in text for root in ("/" + "home/", "/" + "Users/", "/" + "tmp/"))
    assert "started_utc" not in (a / "scoring" / "scoring_result.json").read_text()


# ---- scope of the module -------------------------------------------------------------------------------------------

def test_module_is_stdlib_only_with_no_network_import_and_uses_aflow_formula():
    tree = ast.parse(Path(sc.__file__).read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "hashlib", "json", "sys", "fractions", "pathlib", "aflow_formula"}
    assert "aflow_formula" in mods
    assert not mods & {"urllib", "http", "socket", "ssl", "requests", "scipy", "numpy", "aflow_fetch"}
