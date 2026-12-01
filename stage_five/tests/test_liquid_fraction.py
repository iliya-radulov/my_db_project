"""Step C2: the liquid-fraction record tool (stage_five/liquid_fraction.py).

The pure helper, the record, the summary, the published-values comparison and the runner (with a fake engine) need only numpy. The tests that
need pycalphad skip without it. There is NO real run against the TDB collection here (the files are not in the repository): that and the
acceptance against the published Nd-Fe-B values are run by the user on the desktop.
"""
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

import funnel_freeze as F                              # stage_five is on sys.path via conftest.py
import liquid_fraction as L

STAGE5 = Path(__file__).resolve().parents[1]
NDFEB_REPORT = STAGE5 / "results" / "ensemble_B-Fe-Nd_Nd2Fe14B.json"
LAFESI_REPORT = STAGE5 / "results" / "ensemble_Fe-La-Si_La7.1Fe82.1Si10.8.json"

# The published Nd-Fe-B numbers, pinned here independently of the module (three published decimals; 78 survivors).
# Source: the protocol paper table of the Contract and the A4 note of 16 Nov 2026. 1100 K and 1200 K were never published.
PUBLISHED = {"800.0": (0.0, None, None), "1000.0": (0.0, 0.0, 0.074), "1300.0": (0.183, 0.0, 0.346), "1375.0": (0.454, 0.411, 0.481),
             "1450.0": (0.672, 0.505, 0.736), "1600.0": (1.0, 0.774, 1.0)}      # median, min, max
PUBLISHED_N_LIQUID_1300 = 74
TOL = 0.0015


def lf(names, amounts, **kw):
    return L.liquid_fraction(names, amounts, **kw)


# ---------------------------------------------------------------------------------------------- 1. the pure helper
def test_a_single_liquid_vertex():
    out = lf(["BCC_A2", "LIQUID"], [0.6, 0.4])
    assert out["f_liquid"] == pytest.approx(0.4) and out["flags"] == [] and out["np_sum"] == pytest.approx(1.0)
    assert out["phases"] == {"BCC_A2": 0.6, "LIQUID": 0.4}


def test_two_liquid_vertices_of_a_miscibility_gap_are_added_not_the_first_taken():
    out = lf(["LIQUID", "BCC_A2", "LIQUID"], [0.25, 0.5, 0.25])
    assert out["f_liquid"] == pytest.approx(0.5) and out["phases"]["LIQUID"] == 0.5 and out["flags"] == []


def test_no_liquid_vertex_is_exactly_zero_and_not_none():
    out = lf(["FE17ND2", "M2B_C16", "ND2B5"], [0.5, 0.3, 0.2])
    assert out["f_liquid"] == 0.0 and out["f_liquid"] is not None and out["flags"] == []


def test_padding_vertices_with_an_empty_name_are_ignored_whatever_their_amount():
    out = lf(["LIQUID", "", "BCC_A2", ""], [0.3, np.nan, 0.7, 5.0])
    assert out["f_liquid"] == pytest.approx(0.3) and out["flags"] == [] and out["np_sum"] == pytest.approx(1.0)
    assert "" not in out["phases"]
    assert lf(["LIQUID", " "], [1.0, -3.0])["flags"] == []                       # a blank name is padding too


def test_a_named_vertex_with_nan_gives_none_and_a_flag_never_a_number():
    out = lf(["LIQUID", "BCC_A2"], [np.nan, 0.5])
    assert out["f_liquid"] is None and "nan_np_on_named_vertex" in out["flags"]
    inf = lf(["LIQUID", "BCC_A2"], [np.inf, 0.5])
    assert inf["f_liquid"] is None and "nan_np_on_named_vertex" in inf["flags"]


def test_amounts_that_do_not_sum_to_one_give_none_and_a_flag():
    out = lf(["LIQUID", "BCC_A2"], [0.3, 0.5])
    assert out["f_liquid"] is None and out["flags"] == ["np_sum_not_one"] and out["np_sum"] == pytest.approx(0.8)
    assert lf(["LIQUID"], [1.0002])["f_liquid"] is None
    assert lf(["LIQUID"], [1.00009])["f_liquid"] == pytest.approx(1.00009)       # inside the tolerance of 1e-4


def test_a_negative_amount_gives_none_and_a_flag_but_a_tiny_one_does_not():
    out = lf(["LIQUID", "BCC_A2", "FCC_A1"], [0.5, 0.6, -0.1])
    assert out["f_liquid"] is None and "negative_np" in out["flags"]
    assert lf(["LIQUID", "BCC_A2", "FCC_A1"], [0.5, 0.5 + 1e-9, -1e-9])["flags"] == []


@pytest.mark.parametrize("name", ["LIQUID", "liquid", "Liquid", "LiQuId"])
def test_the_liquid_name_is_case_insensitive_and_exact(name):
    assert lf([name, "BCC_A2"], [0.25, 0.75])["f_liquid"] == pytest.approx(0.25)


@pytest.mark.parametrize("name", ["LIQUID2", "LIQUID#2", "A_LIQUID", "LIQ", "LIQUID "])
def test_a_name_that_only_contains_liquid_is_not_a_liquid(name):
    out = lf([name, "BCC_A2"], [0.25, 0.75], liquid_names=("LIQUID",))
    assert out["f_liquid"] == 0.0                                                # exact names only; "LIQUID " (a trailing blank) is another name


def test_given_liquid_names_are_matched_case_insensitively_too():
    assert lf(["LIQUID", "BCC_A2"], [0.4, 0.6], liquid_names=("liquid",))["f_liquid"] == pytest.approx(0.4)
    assert lf(["melt", "BCC_A2"], [0.4, 0.6], liquid_names=("MELT",))["f_liquid"] == pytest.approx(0.4)


def test_other_liquid_names_can_be_given():
    assert lf(["MELT", "BCC_A2"], [0.4, 0.6], liquid_names=("MELT", "LIQUID"))["f_liquid"] == pytest.approx(0.4)


def test_the_arrays_of_pycalphad_shape_are_flattened():
    names = np.array(["LIQUID", "BCC_A2", "", ""]).reshape(1, 1, 1, 1, 4)
    amounts = np.array([0.35, 0.65, np.nan, np.nan]).reshape(1, 1, 1, 1, 4)
    out = lf(names, amounts)
    assert out["f_liquid"] == pytest.approx(0.35) and out["flags"] == []
    assert lf(np.array([["LIQUID"], ["BCC_A2"]]), np.array([[0.1], [0.9]]))["f_liquid"] == pytest.approx(0.1)


def test_noise_of_1e_9_on_the_amounts_does_not_flag():
    rng = np.random.RandomState(0)
    amounts = np.array([0.3, 0.5, 0.2]) + rng.uniform(-1e-9, 1e-9, 3)
    out = lf(["LIQUID", "BCC_A2", "FCC_A1"], amounts)
    assert out["flags"] == [] and out["f_liquid"] == pytest.approx(0.3, abs=1e-8)


def test_different_lengths_raise():
    with pytest.raises(ValueError, match="length"):
        lf(["LIQUID", "BCC_A2"], [1.0])


def test_phases_list_only_fractions_above_1e_4_rounded_to_six_decimals_and_sums_same_names():
    out = lf(["A", "B", "A", "C"], [0.5000004, 0.00005, 0.4999996, 0.0000000], tol=1e-3)
    assert out["phases"] == {"A": 1.0}                                            # B and C are below 1e-4; the two A vertices are summed
    assert lf(["A", "B"], [0.9998, 0.0002])["phases"] == {"A": 0.9998, "B": 0.0002}


def test_the_value_is_not_clipped_but_the_printed_field_is_and_it_is_flagged():
    over = lf(["LIQUID", "BCC_A2"], [1.00008, 0.0])
    assert over["f_liquid"] == pytest.approx(1.00008) and "clipped_rounding" in over["flags"]
    assert L.printed_fraction(over["f_liquid"]) == 1.0
    assert L.printed_fraction(-0.0000004) == 0.0 and L.printed_fraction(0.4000004) == 0.4 and L.printed_fraction(None) is None
    inside = lf(["LIQUID", "BCC_A2"], [0.4, 0.6])
    assert "clipped_rounding" not in inside["flags"]


def test_flags_are_a_sorted_list_and_several_can_occur():
    out = lf(["LIQUID", "BCC_A2", "X"], [np.nan, -0.5, 0.2])
    assert out["flags"] == sorted(out["flags"]) and set(out["flags"]) == {"nan_np_on_named_vertex", "negative_np", "np_sum_not_one"}
    assert out["f_liquid"] is None


# ---------------------------------------------------------------------------------------------- 2. a fake engine and a small report
class FakeDB:
    def __init__(self, phases):
        self.phases = {p: 1 for p in phases}


class FakeEng:
    """Stands in for the engine: no pycalphad. ``table[T]`` = (names, amounts) per temperature; ``thr`` = the recomputed threshold."""
    pycalphad_version = "0.11.2"

    def __init__(self, table=None, thr=None, fail_at=(), phase_names=("LIQUID", "BCC_A2", "FE17ND2"), build_error=None):
        self.table = table or {}
        self.thr, self.fail_at, self.phase_names, self.build_error = thr or {}, set(fail_at), phase_names, build_error
        self.built, self.solved = [], []

    def build_db(self, paths):
        if self.build_error:
            raise self.build_error
        self.built.append([p.name for p in paths])
        return FakeDB(self.phase_names)

    def phases_of(self, db, suppress):
        return sorted(p for p in db.phases if p.upper() not in {s.upper() for s in suppress})

    def solve(self, db, elements, x_map, T, phases):
        self.solved.append((tuple(elements), T, tuple(phases)))
        if T in self.fail_at:
            raise RuntimeError("no convergence")
        names, amounts = self.table.get(T, (["BCC_A2", "LIQUID"], [0.7, 0.3]))
        return -1000.0, np.array(names), np.array(amounts, dtype=float)

    def threshold_kJ(self, db, elements, x_map, T, g):
        return self.thr.get(T, STORED[str(T)])


STORED = {"800.0": -9.0929, "1600.0": -8.7874}


def small_report(n=3):
    combos = []
    for k in range(n):
        combos.append({"combo_id": f"c{k}", "files": [f"a{k}.tdb", "b.tdb", "c.tdb"], "merge_priority": [f"a{k}.tdb", "b.tdb", "c.tdb"],
                       "survived": True, "thresholds_kJ": dict(STORED), "suppressed_phases": [], "suppress_absent": []})
    combos.append({"combo_id": "dead", "files": ["x.tdb"], "merge_priority": ["x.tdb"], "survived": False, "thresholds_kJ": {},
                   "failure_stage": "edge_check"})
    return {"system": "B-FE-ND", "elements_priority_order": ["FE", "ND", "B"], "target_composition": {"FE": 0.823582, "ND": 0.117612, "B": 0.058806},
            "pycalphad_version": "0.11.2", "engine_rules_version": "stage5-engine/test", "spec_sha256": "s" * 64, "tdb_collection_sha256": "t" * 64,
            "combinations": combos}


@pytest.fixture()
def tdb_dir(tmp_path):
    folder = tmp_path / "tdb"
    for sub, names in (("one", ["a0.tdb", "a1.tdb", "b.tdb"]), ("two", ["a2.tdb", "c.tdb", "x.tdb"])):
        (folder / sub).mkdir(parents=True)
        for n in names:
            (folder / sub / n).write_text("$ fake\n")
    return folder


def payload_of(report=None, tdb=None, eng=None, **kw):
    return L.evaluate_report(report or small_report(), tdb, report_name="r.json", report_sha256="r" * 64, eng=eng or FakeEng(), **kw)


# ---------------------------------------------------------------------------------------------- 3. the runner
def test_every_survivor_is_evaluated_at_every_temperature_in_report_order_and_the_dead_one_is_not(tdb_dir):
    eng = FakeEng()
    p = payload_of(tdb=tdb_dir, eng=eng)
    assert [c["combo_id"] for c in p["combinations"]] == ["c0", "c1", "c2"] and p["temperatures"] == [800.0, 1600.0]
    assert [list(c["temperatures"]) for c in p["combinations"]] == [["800.0", "1600.0"]] * 3
    assert len(eng.solved) == 6 and all(s[0] == ("FE", "ND", "B") for s in eng.solved)
    point = p["combinations"][0]["temperatures"]["800.0"]
    assert point["f_liquid"] == pytest.approx(0.3) and point["status"] == "ok" and point["flags"] == []
    assert point["threshold_stored_kJ"] == -9.0929 and point["threshold_recomputed_kJ"] == -9.0929 and point["drift_kJ"] == 0.0
    assert point["phases"] == {"BCC_A2": 0.7, "LIQUID": 0.3} and point["np_sum"] == pytest.approx(1.0)
    assert p["drift_ok"] is True and p["max_abs_drift_kJ"] == 0.0 and "partial" not in p


def test_files_are_merged_in_the_stored_merge_priority_order_found_by_exact_name_recursively(tdb_dir):
    eng = FakeEng()
    report = small_report(1)
    report["combinations"][0]["merge_priority"] = ["c.tdb", "a0.tdb", "b.tdb"]            # a stored order different from `files`
    p = payload_of(report, tdb_dir, eng)
    assert eng.built == [["c.tdb", "a0.tdb", "b.tdb"]] and p["combinations"][0]["files"] == ["c.tdb", "a0.tdb", "b.tdb"]


def test_a_missing_file_is_not_evaluated_with_the_reason_never_skipped(tdb_dir):
    report = small_report(1)
    report["combinations"][0]["merge_priority"] = ["a0.tdb", "b.tdb", "nope.tdb"]
    c = payload_of(report, tdb_dir)["combinations"][0]
    assert c["status"] == "not_evaluated" and c["reason"] == "missing TDB file: nope.tdb"
    assert all(t["status"] == "not_evaluated" and t["f_liquid"] is None and t["reason"] == c["reason"] for t in c["temperatures"].values())
    assert set(c["temperatures"]) == {"800.0", "1600.0"}


def test_an_ambiguous_file_name_is_not_evaluated(tdb_dir):
    (tdb_dir / "one" / "c.tdb").write_text("$ copy\n")                                  # c.tdb now exists twice
    c = payload_of(small_report(1), tdb_dir)["combinations"][0]
    assert c["status"] == "not_evaluated" and c["reason"].startswith("ambiguous TDB file: c.tdb found 2 times")


def test_a_merge_failure_is_not_evaluated_with_the_reason(tdb_dir):
    c = payload_of(small_report(1), tdb_dir, FakeEng(build_error=ValueError("bad merge")))["combinations"][0]
    assert c["status"] == "not_evaluated" and c["reason"].startswith("merge failed: ValueError: bad merge")


def test_a_failed_equilibrium_is_failed_direct_with_a_null_never_zero_and_no_fallback(tdb_dir):
    eng = FakeEng(fail_at=[800.0])
    p = payload_of(tdb=tdb_dir, eng=eng)
    bad = p["combinations"][0]["temperatures"]["800.0"]
    assert bad["status"] == "failed_direct" and bad["f_liquid"] is None and bad["f_liquid"] != 0.0 and "no convergence" in bad["reason"]
    assert bad["threshold_recomputed_kJ"] is None and bad["drift_kJ"] is None and bad["phases"] == {}
    assert len(eng.solved) == 6                                                           # one call per point: no leave-one-phase-out retries
    assert p["summary"]["800.0"]["n_evaluated"] == 0 and p["summary"]["800.0"]["n_null"] == 3 and p["summary"]["800.0"]["median"] is None
    assert p["summary"]["1600.0"]["n_evaluated"] == 3


def test_a_nonfinite_g_is_failed_direct(tdb_dir):
    class NanG(FakeEng):
        def solve(self, *a):
            g, names, amounts = super().solve(*a)
            return float("nan"), names, amounts
    p = payload_of(tdb=tdb_dir, eng=NanG())
    assert all(t["status"] == "failed_direct" and t["f_liquid"] is None for c in p["combinations"] for t in c["temperatures"].values())


def test_the_suppressed_phases_of_the_report_are_removed_from_the_phase_list(tdb_dir):
    report = small_report(1)
    report["combinations"][0]["suppressed_phases"] = ["FE17ND2"]
    eng = FakeEng()
    payload_of(report, tdb_dir, eng)
    assert all("FE17ND2" not in s[2] and s[2] == ("BCC_A2", "LIQUID") for s in eng.solved)


def test_a_drift_above_the_tolerance_marks_the_point_and_drift_ok_false_but_keeps_the_fraction(tdb_dir):
    class Eng(FakeEng):
        def threshold_kJ(self, db, elements, x_map, T, g):
            return STORED[str(T)] + (0.0011 if T == 800.0 else 0.0009)
    p = payload_of(tdb=tdb_dir, eng=Eng())
    bad, ok = p["combinations"][0]["temperatures"]["800.0"], p["combinations"][0]["temperatures"]["1600.0"]
    assert "threshold_mismatch" in bad["flags"] and bad["f_liquid"] == pytest.approx(0.3) and bad["drift_kJ"] == pytest.approx(0.0011)
    assert "threshold_mismatch" not in ok["flags"]                                      # 0.0009 is inside DRIFT_TOL_KJ = 0.001
    assert p["drift_ok"] is False and p["max_abs_drift_kJ"] == pytest.approx(0.0011) and L.DRIFT_TOL_KJ == 0.001


def test_an_unexpected_liquid_like_phase_name_is_flagged_not_counted_and_listed(tdb_dir):
    eng = FakeEng(phase_names=("LIQUID", "LIQUID2", "BCC_A2"), table={800.0: (["LIQUID2", "BCC_A2"], [0.4, 0.6])})
    p = payload_of(small_report(1), tdb_dir, eng)
    c = p["combinations"][0]
    assert c["liquid_name_unexpected"] == ["LIQUID2"] and "liquid_name_unexpected" in c["flags"]
    assert c["temperatures"]["800.0"]["f_liquid"] == 0.0                                  # LIQUID2 is not counted as liquid
    assert p["drift_ok"] is True and p["combos_with_liquid_name_unexpected"] == ["c0"]
    assert payload_of(small_report(1), tdb_dir)["combos_with_liquid_name_unexpected"] == []


def test_limit_and_combo_mark_the_record_partial(tdb_dir):
    assert payload_of(tdb=tdb_dir, limit=2)["partial"] is True and len(payload_of(tdb=tdb_dir, limit=2)["combinations"]) == 2
    only = payload_of(tdb=tdb_dir, combos=["c1"])
    assert only["partial"] is True and [c["combo_id"] for c in only["combinations"]] == ["c1"]
    assert "partial" not in payload_of(tdb=tdb_dir)


# ---------------------------------------------------------------------------------------------- 4. the record
def test_the_hash_recomputes_from_the_stored_payload_and_is_the_canonical_text_hash(tdb_dir):
    record = L.make_record(payload_of(tdb=tdb_dir))
    assert L.verify_record(record) and len(record["payload_sha256"]) == 64
    stored = json.loads(json.dumps(record))                                               # through a file
    assert F.payload_sha256(F.canonicalize(stored["payload"])) == stored["payload_sha256"] and L.verify_record(stored)
    assert hashlib.sha256(F.canonicalize(stored["payload"]).encode("utf-8")).hexdigest() == stored["payload_sha256"]
    stored["payload"]["drift_ok"] = False
    assert not L.verify_record(stored)


def test_the_same_input_gives_the_same_hash_and_meta_does_not_enter_it(tdb_dir):
    a = L.make_record(payload_of(tdb=tdb_dir), host="h1", generated_utc="2026-01-01T00:00:00+00:00")
    b = L.make_record(payload_of(tdb=tdb_dir), host="h2", generated_utc="2027-05-05T00:00:00+00:00")
    assert a["payload_sha256"] == b["payload_sha256"] and a["payload"] == b["payload"] and a["meta"] != b["meta"]
    assert set(a) == {"payload", "payload_sha256", "meta"} and set(a["meta"]) == {"generated_utc", "host"}
    assert L.make_record(payload_of(tdb=tdb_dir, limit=1))["payload_sha256"] != a["payload_sha256"]


def test_no_timestamp_host_or_absolute_path_is_inside_the_payload(tdb_dir, tmp_path):
    text = F.canonicalize(payload_of(tdb=tdb_dir))
    assert not re.search(r"\d{4}-\d{2}-\d{2}", text) and not re.search(r"\d{2}:\d{2}", text)
    assert str(tmp_path) not in text and str(tdb_dir) not in text and "/tmp" not in text and "/home" not in text
    import socket
    assert socket.gethostname() not in text
    keys = set()

    def walk(o):
        if isinstance(o, dict):
            keys.update(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads(text))
    assert not {k.lower() for k in keys} & {"timestamp", "generated_utc", "timestamp_utc", "host", "hostname", "created_at", "path", "tdb_dir"}


def test_the_payload_holds_the_listed_fields(tdb_dir):
    p = payload_of(tdb=tdb_dir)
    assert {"tool", "tool_version", "report_file", "report_sha256", "spec_sha256", "tdb_collection_sha256", "tdb_collection_check", "pycalphad_version",
            "engine_rules_version", "target_composition", "temperatures", "liquid_names", "drift_tol_kJ", "drift_ok", "max_abs_drift_kJ",
            "combinations", "summary"} <= set(p)
    assert p["tool"] == "liquid_fraction" and p["report_file"] == "r.json" and p["report_sha256"] == "r" * 64
    assert p["tdb_collection_check"] == "not_checked" and p["spec_sha256"] == "s" * 64 and p["tdb_collection_sha256"] == "t" * 64
    assert p["pycalphad_version"] == {"running": "0.11.2", "report": "0.11.2", "differs": False}
    other = payload_of(tdb=tdb_dir, eng=type("E", (FakeEng,), {"pycalphad_version": "0.12.0"})())
    assert other["pycalphad_version"]["differs"] is True
    assert p["liquid_names"] == ["LIQUID"] and p["engine_rules_version"] == "stage5-engine/test"
    entry = p["combinations"][0]
    assert set(entry) >= {"combo_id", "files", "temperatures", "status", "flags"}
    assert set(entry["temperatures"]["800.0"]) >= {"f_liquid", "status", "threshold_recomputed_kJ", "threshold_stored_kJ", "drift_kJ", "phases", "np_sum", "flags"}


def test_values_are_rounded_to_six_decimals(tdb_dir):
    eng = FakeEng(table={800.0: (["LIQUID", "BCC_A2"], [1 / 3, 2 / 3])})
    assert payload_of(small_report(1), tdb_dir, eng)["combinations"][0]["temperatures"]["800.0"]["f_liquid"] == 0.333333


def test_summary_statistics_on_a_hand_made_set():
    values = [0.0, 0.0, 0.004, 0.005, 0.006, 0.5, 1.0, None, None]
    entries = [{"temperatures": {"1300.0": {"f_liquid": f}}} for f in values]
    s = L.summarize(entries, ["1300.0"])["1300.0"]
    assert s == {"n_evaluated": 7, "n_null": 2, "median": 0.005, "min": 0.0, "max": 1.0, "n_liquid_gt_0": 5, "n_liquid_gt_0_005": 3}


def test_a_null_is_never_counted_as_zero_in_the_summary():
    entries = [{"temperatures": {"T": {"f_liquid": f}}} for f in (None, None, 0.8)]
    s = L.summarize(entries, ["T"])["T"]
    assert s["median"] == 0.8 and s["min"] == 0.8 and s["n_evaluated"] == 1 and s["n_null"] == 2 and s["n_liquid_gt_0"] == 1
    none = L.summarize([{"temperatures": {"T": {"f_liquid": None}}}], ["T"])["T"]
    assert none["median"] is None and none["min"] is None and none["max"] is None and none["n_evaluated"] == 0 and none["n_null"] == 1


def test_the_median_is_numpy_median_like_the_engines_summarize_thresholds():
    vals = [0.1, 0.2, 0.4, 0.9]
    entries = [{"temperatures": {"T": {"f_liquid": f}}} for f in vals]
    assert L.summarize(entries, ["T"])["T"]["median"] == round(float(np.median(vals)), 6) == 0.3        # mean of the two middle values
    src = (STAGE5 / "liquid_fraction.py").read_text(encoding="utf-8")
    assert "np.median" in src and "statistics.median" not in src


# ---------------------------------------------------------------------------------------------- 5. the published Nd-Fe-B comparison
def published_payload(shift=0.0, drop=()):
    summary = {}
    for t, (median, lo, hi) in PUBLISHED.items():
        s = {"n_evaluated": 78, "n_null": 0, "median": median, "min": lo if lo is not None else 0.0, "max": hi if hi is not None else 0.0}
        summary[t] = s
    summary["1300.0"]["n_liquid_gt_0_005"] = PUBLISHED_N_LIQUID_1300
    summary["1100.0"] = {"n_evaluated": 78, "n_null": 0, "median": 0.01, "min": 0.0, "max": 0.2, "n_liquid_gt_0": 40, "n_liquid_gt_0_005": 35}
    summary["1200.0"] = {"n_evaluated": 78, "n_null": 0, "median": 0.09, "min": 0.0, "max": 0.3, "n_liquid_gt_0": 70, "n_liquid_gt_0_005": 66}
    for t in drop:
        del summary[t]
    if shift:
        summary["1375.0"]["median"] = round(summary["1375.0"]["median"] + shift, 6)
    return {"summary": summary}


def test_the_module_pins_the_same_published_numbers_as_this_file():
    for t, (median, lo, hi) in PUBLISHED.items():
        pub = L.PUBLISHED_NDFEB[t]
        assert pub["median"] == median and pub.get("min") == lo and pub.get("max") == hi
    assert L.PUBLISHED_NDFEB["1300.0"]["n_liquid_gt_0_005"] == PUBLISHED_N_LIQUID_1300 and L.PUBLISHED_NDFEB["1300.0"]["n_evaluated"] == 78
    assert set(L.PUBLISHED_NDFEB) == set(PUBLISHED) and L.PUBLISHED_TOL == TOL and set(L.PUBLISHED_NOT_PUBLISHED) == {"1100.0", "1200.0"}


def test_a_record_equal_to_the_published_numbers_passes_and_1100_1200_are_new_not_compared():
    out = L.compare_with_published_ndfeb(published_payload())
    assert out["all_match"] is True
    assert all(out["temperatures"][t]["status"] == "match" for t in PUBLISHED)
    assert out["temperatures"]["1100.0"]["status"] == "new_not_compared" and out["temperatures"]["1200.0"]["status"] == "new_not_compared"
    assert out["temperatures"]["1100.0"]["record"]["median"] == 0.01                    # shown, not compared


def test_a_difference_within_the_rounding_of_three_decimals_still_matches():
    p = published_payload()
    p["summary"]["1450.0"]["median"] = 0.672 + 0.0014
    p["summary"]["1300.0"]["max"] = 0.346 - 0.0014
    assert L.compare_with_published_ndfeb(p)["all_match"] is True


def test_a_record_0_01_off_fails_and_says_which_number():
    out = L.compare_with_published_ndfeb(published_payload(shift=0.01))
    assert out["all_match"] is False and out["temperatures"]["1375.0"]["status"] == "mismatch"
    row = out["temperatures"]["1375.0"]["compared"]["median"]
    assert row["ok"] is False and row["published"] == 0.454 and row["difference"] == pytest.approx(0.01)
    assert out["temperatures"]["1600.0"]["status"] == "match"                           # the others are reported as they are


def test_a_difference_of_0_005_is_a_mismatch_the_tolerance_is_only_the_rounding():
    p = published_payload()
    p["summary"]["1450.0"]["median"] = 0.672 + 0.005
    out = L.compare_with_published_ndfeb(p)
    assert out["all_match"] is False and out["temperatures"]["1450.0"]["status"] == "mismatch"
    q = published_payload()
    q["summary"]["1450.0"]["median"] = 0.672 + 0.0016
    assert L.compare_with_published_ndfeb(q)["all_match"] is False                       # just above 0.0015


def test_the_count_of_combinations_with_liquid_at_1300_must_match_exactly_enough():
    p = published_payload()
    p["summary"]["1300.0"]["n_liquid_gt_0_005"] = 73
    out = L.compare_with_published_ndfeb(p)
    assert out["all_match"] is False and out["temperatures"]["1300.0"]["compared"]["n_liquid_gt_0_005"]["ok"] is False


def test_a_missing_temperature_or_a_missing_number_is_not_a_match():
    assert L.compare_with_published_ndfeb(published_payload(drop=["1450.0"]))["temperatures"]["1450.0"]["status"] == "missing"
    assert L.compare_with_published_ndfeb(published_payload(drop=["1450.0"]))["all_match"] is False
    p = published_payload()
    p["summary"]["1000.0"]["median"] = None
    assert L.compare_with_published_ndfeb(p)["temperatures"]["1000.0"]["status"] == "mismatch"


# ---------------------------------------------------------------------------------------------- 6. the command line (fake engine)
def run_cli(argv, tmp_path, eng=None, capsys=None):
    code = L.main(argv, eng=eng or FakeEng())
    return code, capsys.readouterr() if capsys else None


def write_report(tmp_path, report=None):
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report or small_report()), encoding="utf-8")
    return path


def test_without_out_only_the_summary_is_printed_and_nothing_is_written(tmp_path, tdb_dir, capsys):
    report = write_report(tmp_path)
    code, out = run_cli([str(report), "--tdb-dir", str(tdb_dir)], tmp_path, capsys=capsys)
    assert code == 0 and "drift_ok=True" in out.out and "record written" not in out.out
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ["report.json"]


def test_with_out_a_record_is_written_with_a_valid_hash_and_the_report_hash(tmp_path, tdb_dir, capsys):
    report = write_report(tmp_path)
    target = tmp_path / "rec.json"
    code, out = run_cli([str(report), "--tdb-dir", str(tdb_dir), "--out", str(target)], tmp_path, capsys=capsys)
    record = json.loads(target.read_text(encoding="utf-8"))
    assert code == 0 and L.verify_record(record) and record["payload"]["report_sha256"] == hashlib.sha256(report.read_bytes()).hexdigest()
    assert record["payload"]["report_file"] == "report.json" and str(tmp_path) not in json.dumps(record["payload"])
    assert record["payload_sha256"] in out.out


def test_the_limit_flag_marks_the_written_record_partial(tmp_path, tdb_dir, capsys):
    report, target = write_report(tmp_path), tmp_path / "rec.json"
    code, _ = run_cli([str(report), "--tdb-dir", str(tdb_dir), "--limit", "1", "--out", str(target)], tmp_path, capsys=capsys)
    record = json.loads(target.read_text(encoding="utf-8"))
    assert code == 0 and record["payload"]["partial"] is True and len(record["payload"]["combinations"]) == 1 and L.verify_record(record)
    code, _ = run_cli([str(report), "--tdb-dir", str(tdb_dir), "--combo", "c2", "--combo", "c0", "--out", str(target)], tmp_path, capsys=capsys)
    record = json.loads(target.read_text(encoding="utf-8"))
    assert record["payload"]["partial"] is True and [c["combo_id"] for c in record["payload"]["combinations"]] == ["c0", "c2"]


def test_exit_codes(tmp_path, tdb_dir, capsys):
    report = write_report(tmp_path)
    args = [str(report), "--tdb-dir", str(tdb_dir)]
    assert run_cli(args, tmp_path, capsys=capsys)[0] == 0
    assert run_cli(args, tmp_path, FakeEng(fail_at=[800.0]), capsys)[0] == 3                  # a temperature not evaluated
    class Drift(FakeEng):
        def threshold_kJ(self, db, elements, x_map, T, g):
            return STORED[str(T)] + 0.01
    assert run_cli(args, tmp_path, Drift(), capsys)[0] == 1                                    # drift not ok
    class Both(Drift):
        def solve(self, db, elements, x_map, T, phases):
            if T == 800.0:
                raise RuntimeError("x")
            return super().solve(db, elements, x_map, T, phases)
    assert run_cli(args, tmp_path, Both(), capsys)[0] == 1                                     # a mismatch is never hidden by incompleteness
    bad = small_report(1)
    bad["combinations"][0]["merge_priority"] = ["zzz.tdb"]
    assert run_cli([str(write_report(tmp_path, bad)), "--tdb-dir", str(tdb_dir)], tmp_path, capsys=capsys)[0] == 3   # a combination not evaluated


def test_usage_errors_exit_2_and_unreadable_inputs_exit_4(tmp_path, tdb_dir, capsys, monkeypatch):
    report = write_report(tmp_path)
    monkeypatch.delenv("SGTE_BINARY_DIR", raising=False)
    with pytest.raises(SystemExit) as no_dir:
        L.main([str(report)], eng=FakeEng())                                                   # neither --tdb-dir nor the environment variable
    assert no_dir.value.code == 2
    with pytest.raises(SystemExit) as no_report:
        L.main([], eng=FakeEng())
    assert no_report.value.code == 2
    with pytest.raises(SystemExit) as bad_flag:
        L.main([str(report), "--tdb-dir", str(tdb_dir), "--workers", "0"], eng=FakeEng())
    assert bad_flag.value.code == 2
    assert L.main([str(tmp_path / "missing.json"), "--tdb-dir", str(tdb_dir)], eng=FakeEng()) == 4
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    assert L.main([str(tmp_path / "broken.json"), "--tdb-dir", str(tdb_dir)], eng=FakeEng()) == 4
    assert L.main([str(report), "--tdb-dir", str(tmp_path / "no_such_dir")], eng=FakeEng()) == 4
    (tmp_path / "nokeys.json").write_text("{}", encoding="utf-8")
    assert L.main([str(tmp_path / "nokeys.json"), "--tdb-dir", str(tdb_dir)], eng=FakeEng()) == 4
    monkeypatch.setenv("SGTE_BINARY_DIR", str(tdb_dir))
    assert L.main([str(report)], eng=FakeEng()) == 0                                           # the environment variable is the default


# ---------------------------------------------------------------------------------------------- 7. the frozen reports
@pytest.mark.parametrize("path, n_survivors", [(NDFEB_REPORT, 78), (LAFESI_REPORT, None)])
def test_the_frozen_reports_have_the_keys_the_tool_reads(path, n_survivors):
    report = json.loads(path.read_text(encoding="utf-8"))
    survivors = [c for c in report["combinations"] if c["survived"]]
    assert n_survivors is None or len(survivors) == n_survivors
    assert len(report["elements_priority_order"]) == 3 and set(report["target_composition"]) == set(report["elements_priority_order"])
    temps = sorted(survivors[0]["thresholds_kJ"], key=float)
    assert [float(t) for t in temps] == [800.0, 1000.0, 1100.0, 1200.0, 1300.0, 1375.0, 1450.0, 1600.0]
    assert all(c["merge_priority"] and set(c["thresholds_kJ"]) == set(temps) for c in survivors)
    assert math.isclose(sum(report["target_composition"].values()), 1.0, abs_tol=1e-5)
    assert all(not c.get("suppressed_phases") for c in report["combinations"])                # "empty today"


def test_the_runner_on_the_real_ndfeb_report_with_empty_stand_in_files(tmp_path):
    report = json.loads(NDFEB_REPORT.read_text(encoding="utf-8"))
    folder = tmp_path / "tdb"
    folder.mkdir()
    for c in report["combinations"]:
        for name in c["files"]:
            (folder / name).write_text("$ stand-in\n")

    class Echo(FakeEng):
        def threshold_kJ(self, db, elements, x_map, T, g):
            return self.current[str(T)]
        def solve(self, db, elements, x_map, T, phases):
            return super().solve(db, elements, x_map, T, phases)
    eng = Echo()
    survivors = [c for c in report["combinations"] if c["survived"]]
    seq = iter(survivors)
    orig = eng.build_db

    def build(paths):
        eng.current = next(seq)["thresholds_kJ"]
        return orig(paths)
    eng.build_db = build
    p = L.evaluate_report(report, folder, report_name=NDFEB_REPORT.name, report_sha256="x", eng=eng)
    assert len(p["combinations"]) == 78 and p["temperatures"] == [800.0, 1000.0, 1100.0, 1200.0, 1300.0, 1375.0, 1450.0, 1600.0]
    assert p["drift_ok"] is True and p["target_composition"] == report["target_composition"] and p["spec_sha256"] == report["spec_sha256"]
    assert p["summary"]["800.0"]["n_evaluated"] == 78


# ---------------------------------------------------------------------------------------------- 8. the engine, where pycalphad exists
def test_the_imports_are_the_engines_own_objects_not_copies():
    pytest.importorskip("pycalphad")
    import general_ensemble as G
    from tdb_merge import merge_databases
    eng = L._engine()
    assert eng.ser_function is G.ser_function and eng.g_ser_at is G.g_ser_at and eng.merge_databases is merge_databases
    assert eng.merge_databases is G.merge_databases and L.canonicalize is F.canonicalize and L.payload_sha256 is F.payload_sha256
    assert eng.engine_rules_version == G.ENGINE_RULES_VERSION
    src = (STAGE5 / "liquid_fraction.py").read_text(encoding="utf-8")
    assert "def ser_function" not in src and "def g_ser_at" not in src and "def merge_databases" not in src and "def canonicalize" not in src
    assert ".sel(" not in re.sub(r'""".*?"""', "", src, flags=re.S).replace("(never `.sel(Phase=...)`", "")


def test_a_real_tiny_equilibrium_has_no_liquid_and_matches_the_engines_own_call(tmp_path):
    pytest.importorskip("pycalphad")
    import general_ensemble as G
    from test_pure_element_bound import TDB_OK, write                                       # the repository's synthetic Fe-Ni database
    from pycalphad import variables as v
    path = write(tmp_path, "fe_ni.tdb", TDB_OK)
    eng = L._engine()
    db = eng.build_db([path])
    phases = eng.phases_of(db, [])
    x_map = {"FE": 0.5, "NI": 0.5}
    g, names, amounts = eng.solve(db, ["FE", "NI"], x_map, 800.0, phases)
    assert names.ndim == 1 and amounts.ndim == 1 and names.shape == amounts.shape                 # flat arrays, read from eq.Phase and eq.NP
    res = lf(names, amounts)
    assert res["f_liquid"] == 0.0 and res["flags"] == [] and res["np_sum"] == pytest.approx(1.0) and "BCC_A2" in res["phases"]
    ps, g_engine = G._eq_point(db, ["FE", "NI", "VA"], phases, {v.X("FE"): 0.5, v.T: 800.0, v.P: 101325, v.N: 1})
    assert g == pytest.approx(g_engine) and "BCC_A2" in ps
    thr = eng.threshold_kJ(db, ["FE", "NI"], x_map, 800.0, g)
    ser = {el: G.ser_function(db, el) for el in ("FE", "NI")}
    assert thr == pytest.approx((g - G.g_ser_at(db, ser, 800.0, x_map)) / 1000.0)
    with pytest.raises(Exception):
        eng.solve(db, ["FE", "NI"], x_map, 800.0, [])                                              # a failing call raises: the runner turns it into failed_direct


def test_the_tool_runs_end_to_end_on_a_tiny_report_with_the_real_engine(tmp_path):
    pytest.importorskip("pycalphad")
    from test_pure_element_bound import TDB_OK, write
    folder = tmp_path / "tdb"
    folder.mkdir()
    write(folder, "fe_ni.tdb", TDB_OK)
    report = {"elements_priority_order": ["FE", "NI"], "target_composition": {"FE": 0.5, "NI": 0.5}, "pycalphad_version": "x",
              "combinations": [{"combo_id": "only", "files": ["fe_ni.tdb"], "merge_priority": ["fe_ni.tdb"], "survived": True,
                                "thresholds_kJ": {"800.0": 0.0}, "suppressed_phases": [], "suppress_absent": []}]}
    p = L.evaluate_report(report, folder, report_name="tiny.json", report_sha256="x")
    point = p["combinations"][0]["temperatures"]["800.0"]
    assert point["status"] == "ok" and point["f_liquid"] == 0.0 and point["np_sum"] == pytest.approx(1.0)
    assert point["threshold_recomputed_kJ"] is not None and "threshold_mismatch" in point["flags"] and p["drift_ok"] is False   # stored 0.0 is not the real value
    assert L.verify_record(L.make_record(p))


# ---------------------------------------------------------------------------------------------- Step C2b: the labelled fallback (off by default)
from types import SimpleNamespace                              # noqa: E402


class ScriptedEng(FakeEng):
    """``script(phases)`` -> (G, names, amounts) or raises; records every phase list it is called with."""

    def __init__(self, script, **kw):
        super().__init__(**kw)
        self.script, self.calls, self.thr_g = script, [], []

    def solve(self, db, elements, x_map, T, phases):
        self.calls.append((T, tuple(phases)))
        return self.script(tuple(phases), T)

    def threshold_kJ(self, db, elements, x_map, T, g):
        self.thr_g.append(g)
        return STORED[str(T)]


FULL = ("BCC_A2", "FE17ND2", "LIQUID")                       # the sorted phase list of FakeDB(("LIQUID", "BCC_A2", "FE17ND2"))


def fb_script(failing=(FULL,), g_by_drop=None, liquid_by_drop=None):
    """Fails for the phase lists in ``failing``; otherwise G = g_by_drop[the dropped phase] and the liquid amount liquid_by_drop[dropped]."""
    g_by_drop = g_by_drop or {"BCC_A2": -5000.0, "FE17ND2": -7000.0, "LIQUID": -3000.0}
    liquid_by_drop = liquid_by_drop or {"BCC_A2": 0.3, "FE17ND2": 0.4, "LIQUID": 0.0}

    def script(phases, T):
        if phases in failing:
            raise ValueError("Order (BCC_4SL) and disordered (A2_BCC) model must have the same interstitial to sublattice ratios")
        dropped = next(p for p in FULL if p not in phases)
        liq = liquid_by_drop[dropped]
        return g_by_drop[dropped], np.array(["LIQUID", "OTHER", ""]), np.array([liq, 1.0 - liq, np.nan])
    return script


def one_point(tdb_dir, eng, allow=True, T="800.0"):
    p = payload_of(small_report(1), tdb_dir, eng, allow_fallback=allow)
    return p, p["combinations"][0]["temperatures"][T]


def test_the_lowest_g_wins_and_the_fraction_comes_from_that_equilibrium(tdb_dir):
    eng = ScriptedEng(fb_script())
    p, pt = one_point(tdb_dir, eng)
    assert pt["status"] == "fallback" and pt["dropped_phase"] == "FE17ND2" and pt["n_fallback_candidates_ok"] == 3
    assert pt["f_liquid"] == pytest.approx(0.4)                                          # the winner's liquid amount, not another candidate's
    assert "fallback_used" in pt["flags"] and pt["phases"] == {"LIQUID": 0.4, "OTHER": 0.6}
    assert eng.thr_g.count(-7000.0) >= 1 and set(eng.thr_g) == {-7000.0}                # the threshold is recomputed from the WINNING G


def test_a_tie_goes_to_the_first_phase_in_sorted_order(tdb_dir):
    eng = ScriptedEng(fb_script(g_by_drop={"BCC_A2": -5000.0, "FE17ND2": -7000.0, "LIQUID": -7000.0}))
    _, pt = one_point(tdb_dir, eng)
    assert pt["dropped_phase"] == "FE17ND2"                                              # FE17ND2 comes before LIQUID
    eng = ScriptedEng(fb_script(g_by_drop={"BCC_A2": -7000.0, "FE17ND2": -7000.0, "LIQUID": -7000.0}))
    assert one_point(tdb_dir, eng)[1]["dropped_phase"] == "BCC_A2"


def test_the_candidates_are_the_sorted_list_minus_one_phase_each_in_sorted_order(tdb_dir):
    eng = ScriptedEng(fb_script(), phase_names=("LIQUID", "FE17ND2", "BCC_A2"))
    one_point(tdb_dir, eng)
    first = [c for c in eng.calls if c[0] == 800.0]
    assert first == [(800.0, FULL), (800.0, ("FE17ND2", "LIQUID")), (800.0, ("BCC_A2", "LIQUID")), (800.0, ("BCC_A2", "FE17ND2"))]


def test_when_every_candidate_fails_too_the_point_stays_failed_direct_with_reason_fallback_failed_and_a_null(tdb_dir):
    def always_fail(phases, T):
        raise RuntimeError("no")
    eng = ScriptedEng(always_fail)
    p, pt = one_point(tdb_dir, eng)
    assert pt["status"] == "failed_direct" and pt["reason"] == "fallback_failed" and pt["f_liquid"] is None and pt["f_liquid"] != 0.0
    assert "dropped_phase" not in pt and len(eng.calls) == 2 * 4                         # per temperature: one direct call and three candidates
    assert p["summary"]["800.0"]["n_evaluated"] == 0 and p["summary"]["800.0"]["n_fallback"] == 0


def test_a_direct_success_never_triggers_the_fallback_even_when_it_is_allowed(tdb_dir):
    eng = ScriptedEng(lambda phases, T: (-9000.0, np.array(["LIQUID", "BCC_A2"]), np.array([0.2, 0.8])))
    p, pt = one_point(tdb_dir, eng, allow=True)
    assert pt["status"] == "ok" and "dropped_phase" not in pt and "fallback_used" not in pt["flags"]
    assert len(eng.calls) == 2 and p["dropped_phases"] == {} and p["combos_with_fallback"] == []


def test_a_nonfinite_direct_g_triggers_the_fallback_and_a_nonfinite_candidate_is_skipped(tdb_dir):
    def script(phases, T):
        dropped = [p for p in FULL if p not in phases]
        if not dropped:
            return float("nan"), np.array(["LIQUID"]), np.array([1.0])
        g = {"BCC_A2": float("inf"), "FE17ND2": -4000.0, "LIQUID": -2000.0}[dropped[0]]
        return g, np.array(["LIQUID", "X"]), np.array([0.1, 0.9])
    _, pt = one_point(tdb_dir, ScriptedEng(script))
    assert pt["status"] == "fallback" and pt["dropped_phase"] == "FE17ND2" and pt["n_fallback_candidates_ok"] == 2


def test_without_the_flag_a_failed_point_is_failed_direct_with_the_direct_error_and_no_second_call(tdb_dir):
    eng = ScriptedEng(fb_script())
    p, pt = one_point(tdb_dir, eng, allow=False)
    assert pt["status"] == "failed_direct" and pt["f_liquid"] is None and "BCC_4SL" in pt["reason"] and pt["reason"].startswith("ValueError: Order")
    assert len(eng.calls) == 2 and "dropped_phase" not in pt                              # one direct call per temperature, nothing else
    assert p["allow_fallback"] is False and "dropped_phases" not in p and "combos_with_fallback" not in p
    assert all("n_fallback" not in s for s in p["summary"].values())


def test_the_flag_defaults_to_off_everywhere():
    import inspect
    assert inspect.signature(L.evaluate_report).parameters["allow_fallback"].default is False
    assert inspect.signature(L.solve_point).parameters["allow_fallback"].default is False


def test_the_point_entry_of_a_fallback_carries_status_dropped_phase_flag_and_the_drift_is_checked_on_the_fallback_g(tdb_dir):
    class Drift(ScriptedEng):
        def threshold_kJ(self, db, elements, x_map, T, g):
            self.thr_g.append(g)
            return STORED[str(T)] + (0.0011 if g == -7000.0 else 0.0)
    p, pt = one_point(tdb_dir, Drift(fb_script()))
    assert "threshold_mismatch" in pt["flags"] and "fallback_used" in pt["flags"] and p["drift_ok"] is False and pt["drift_kJ"] == pytest.approx(0.0011)


def test_summary_n_fallback_dropped_phases_and_combos_with_fallback(tdb_dir):
    def script(phases, T):
        if T == 800.0 and phases == FULL:
            raise ValueError("x")
        if phases == FULL:
            return -9000.0, np.array(["LIQUID", "BCC_A2"]), np.array([0.2, 0.8])
        dropped = next(q for q in FULL if q not in phases)
        return {"BCC_A2": -1.0, "FE17ND2": -2.0, "LIQUID": -3.0}[dropped], np.array(["LIQUID", "X"]), np.array([0.5, 0.5])
    p = payload_of(small_report(3), tdb_dir, ScriptedEng(script), allow_fallback=True)
    assert p["summary"]["800.0"]["n_fallback"] == 3 and p["summary"]["1600.0"]["n_fallback"] == 0
    assert p["dropped_phases"] == {"LIQUID": 3} and p["combos_with_fallback"] == ["c0", "c1", "c2"]
    assert p["summary"]["800.0"]["n_evaluated"] == 3                                      # a fallback point counts as evaluated
    assert L.exit_code(p) == 0                                                            # drift ok, nothing not evaluated


def test_allow_fallback_is_in_the_payload_and_changes_the_hash_and_the_version_is_1_1(tdb_dir):
    off = L.make_record(payload_of(tdb=tdb_dir), host="h", generated_utc="u")
    on = L.make_record(payload_of(tdb=tdb_dir, allow_fallback=True), host="h", generated_utc="u")
    assert off["payload"]["allow_fallback"] is False and on["payload"]["allow_fallback"] is True
    assert off["payload_sha256"] != on["payload_sha256"] and L.TOOL_VERSION == "1.1" and off["payload"]["tool_version"] == "1.1"
    assert L.verify_record(on) and L.verify_record(off)


def test_default_off_results_are_those_of_pr_84_on_a_clean_run(tdb_dir):
    p = payload_of(tdb=tdb_dir)
    point = p["combinations"][0]["temperatures"]["800.0"]
    assert set(point) == {"f_liquid", "status", "threshold_recomputed_kJ", "threshold_stored_kJ", "drift_kJ", "phases", "np_sum", "flags"}
    assert set(p["summary"]["800.0"]) == {"n_evaluated", "n_null", "median", "min", "max", "n_liquid_gt_0", "n_liquid_gt_0_005"}
    on = payload_of(tdb=tdb_dir, allow_fallback=True)
    assert on["combinations"] == p["combinations"]                                       # no failure: the flag changes no point


def test_the_cli_flag_the_summary_line_and_the_exit_codes(tmp_path, tdb_dir, capsys):
    report = write_report(tmp_path)
    folder = tdb_dir
    args = [str(report), "--tdb-dir", str(folder)]
    assert L.main(args, eng=ScriptedEng(fb_script())) == 3 and "fallback used" not in capsys.readouterr().out
    target = tmp_path / "rec.json"
    code = L.main([*args, "--allow-fallback", "--out", str(target)], eng=ScriptedEng(fb_script()))
    out = capsys.readouterr().out
    record = json.loads(target.read_text(encoding="utf-8"))
    assert code == 0 and "fallback used at 6 point(s)" in out and "FE17ND2 (6)" in out and "only if drift_ok" in out
    assert record["payload"]["allow_fallback"] is True and L.verify_record(record)

    class Drift(ScriptedEng):
        def threshold_kJ(self, db, elements, x_map, T, g):
            return STORED[str(T)] + 0.01
    assert L.main([*args, "--allow-fallback"], eng=Drift(fb_script())) == 1               # drift not ok is still 1


def test_the_fallback_equals_the_engines_solve_with_fallback_on_one_shared_fake_equilibrium(monkeypatch):
    pytest.importorskip("pycalphad")
    import pycalphad
    import general_ensemble as G
    full = ("A", "B", "C", "D")
    calls = []

    def fake_equilibrium(db, comps, phases, cond, calc_opts=None):
        calls.append(tuple(phases))
        if tuple(phases) == full or tuple(phases) == ("A", "C", "D"):                   # fails for the full list and when B is dropped
            raise ValueError("fake failure")
        dropped = next(p for p in full if p not in phases)
        g = {"A": -3000.0, "C": -5000.0, "D": -5000.0}[dropped]                         # C and D tie: the first in sorted order must win
        names = list(phases) + [""] * (4 - len(phases))
        nps = [0.6, 0.4] + [0.0] * (len(phases) - 2) + [np.nan] * (4 - len(phases))
        shape = (1, 1, 1, 1, 4)
        return SimpleNamespace(GM=SimpleNamespace(values=np.array(g).reshape(1, 1, 1, 1)),
                               Phase=SimpleNamespace(values=np.array(names).reshape(shape)), NP=SimpleNamespace(values=np.array(nps).reshape(shape)))
    monkeypatch.setattr(G, "equilibrium", fake_equilibrium)
    monkeypatch.setattr(pycalphad, "equilibrium", fake_equilibrium)
    db = SimpleNamespace(phases={p: 1 for p in full}, elements={"FE", "NI", "VA"})
    from pycalphad import variables as v
    cond = {v.X("FE"): 0.5, v.T: 800.0, v.P: 101325, v.N: 1}
    phase_set, g_engine, status = G.solve_with_fallback(db, ["FE", "NI", "VA"], cond, phases=list(full))
    engine_calls = list(calls)
    calls.clear()
    mine = L.solve_point(L._engine(), db, ["FE", "NI"], {"FE": 0.5, "NI": 0.5}, 800.0, list(full), allow_fallback=True)
    assert status == "fallback" and mine["status"] == "fallback"
    assert mine["g"] == g_engine == -5000.0 and mine["dropped_phase"] == "C"
    assert tuple(sorted(n for n, f in zip(mine["names"], mine["amounts"]) if n and f > 1e-4)) == phase_set == ("A", "B")
    assert calls == engine_calls == [full, ("B", "C", "D"), ("A", "C", "D"), ("A", "B", "D"), ("A", "B", "C")]    # the same calls in the same order
    assert mine["n_fallback_candidates_ok"] == 3


# ---------------------------------------------------------------------------------------------- Step C2c: composition override and the stored-band check
ELS = ["FE", "SI", "LA"]
BAND_VALUES = [-35.826952, -34.413102, -38.596131, -38.018985, -31.992554, -30.317384, -36.865758, -33.076774, -31.236108, -31.053933,
               -39.149558, -39.609452, -38.301696, -31.218575, -39.016532, -35.788924]       # 16 combinations; rounding first changes the p05 by 1e-4
PROTO = {"FE": 9, "SI": 4, "LA": 1}


def stored_band(values, composition=None, n=None, material="mp-1-GGA", T=800.0):
    """A stored `threshold_composition` block built independently of the module: round each value to 4 decimals FIRST, then numpy."""
    r = np.round(np.asarray(values, dtype=float), 4)
    block = {"composition": composition or {"FE": 0.642857, "SI": 0.285714, "LA": 0.071429}, "median_kJ": round(float(np.median(r)), 4),
             "p05_kJ": round(float(np.percentile(r, 5)), 4), "p95_kJ": round(float(np.percentile(r, 95)), 4), "n": n or len(values), "n_in": 16}
    return {"material_id": material, "T_K": T, "match_type": "nearest_prototype", "threshold_composition": block}


class OverrideEng(FakeEng):
    """Fake engine for override runs: thresholds are handed out one per solved point in call order; x_map of every call is recorded."""
    min_x_floor = 1e-6

    def __init__(self, thresholds, **kw):
        super().__init__(**kw)
        self.thresholds, self.x_maps, self.i = list(thresholds), [], 0

    def solve(self, db, elements, x_map, T, phases):
        self.x_maps.append(dict(x_map))
        return super().solve(db, elements, x_map, T, phases)

    def threshold_kJ(self, db, elements, x_map, T, g):
        v = self.thresholds[self.i]
        self.i += 1
        return v


def many_report(n=16, temps=("800.0",)):
    combos = [{"combo_id": f"c{k}", "files": [f"a{k}.tdb", "b.tdb", "c.tdb"], "merge_priority": [f"a{k}.tdb", "b.tdb", "c.tdb"], "survived": True,
               "thresholds_kJ": {t: -9.0 for t in temps}, "suppressed_phases": [], "suppress_absent": []} for k in range(n)]
    return {"system": "FE-SI-LA", "elements_priority_order": ELS, "target_composition": {"FE": 0.821, "SI": 0.108, "LA": 0.071},
            "pycalphad_version": "0.11.2", "engine_rules_version": "stage5-engine/test", "spec_sha256": "s" * 64, "tdb_collection_sha256": "t" * 64,
            "combinations": combos}


@pytest.fixture()
def many_tdb(tmp_path):
    folder = tmp_path / "many_tdb"
    folder.mkdir()
    for name in ["b.tdb", "c.tdb"] + [f"a{k}.tdb" for k in range(16)]:
        (folder / name).write_text("$ fake\n")
    return folder


def override_payload(many_tdb, values=BAND_VALUES, screen_rows=None, composition=PROTO, report=None, **kw):
    band = None if screen_rows is None else {"screen": {"comparison": screen_rows}, "name": "screen.json", "sha256": "d" * 64, "material_id": "mp-1-GGA"}
    eng = OverrideEng(values * 1 if len(values) else [])
    return L.evaluate_report(report or many_report(), many_tdb, report_name="r.json", report_sha256="r" * 64, eng=eng, composition=composition,
                             band_check=band, **kw), eng


# ---- parsing and normalisation
def test_stoichiometry_and_fractions_give_the_same_normalised_composition():
    eng = OverrideEng([])
    a = L.normalize_composition(L.parse_composition_args(["FE=9", "SI=4", "LA=1"], ELS), ELS, eng)
    b = L.normalize_composition(L.parse_composition_args(["FE=0.642857142857", "SI=0.285714285714", "LA=0.071428571429"], ELS), ELS, eng)
    assert a == pytest.approx({"FE": 9 / 14, "SI": 4 / 14, "LA": 1 / 14}, abs=1e-15) and a == pytest.approx(b, abs=1e-9)
    assert sum(a.values()) == pytest.approx(1.0, abs=1e-15)


def test_a_zero_is_floored_at_min_x_floor_and_the_rest_renormalised():
    eng = OverrideEng([])
    out = L.normalize_composition({"FE": 1.0, "SI": 0.0, "LA": 1.0}, ELS, eng)
    assert out["SI"] == pytest.approx(1e-6 / (2 + 1e-6), abs=1e-18) and sum(out.values()) == pytest.approx(1.0, abs=1e-15)
    assert L.normalize_composition({"FE": 1, "SI": 1, "LA": 1e-9}, ELS, eng)["LA"] == pytest.approx(1e-6 / (2 + 1e-6))      # a value below the floor too


def test_names_are_case_insensitive_and_order_does_not_matter():
    assert L.parse_composition_args(["la=1", "Fe=9", "SI=4"], ELS) == {"LA": 1.0, "FE": 9.0, "SI": 4.0}


@pytest.mark.parametrize("tokens, why", [(["FE=9", "SI=4"], "missing element"), (["FE=9", "SI=4", "LA=1", "B=2"], "not an element"),
                                         (["FE=9", "SI=4", "LA=1", "FE=2"], "twice"), (["FE=-1", "SI=4", "LA=1"], "negative"),
                                         (["FE=abc", "SI=4", "LA=1"], "not a number"), (["FE=nan", "SI=4", "LA=1"], "finite"),
                                         (["FE=inf", "SI=4", "LA=1"], "finite"), (["FE", "SI=4", "LA=1"], "EL=VALUE"),
                                         (["=3", "SI=4", "LA=1"], "EL=VALUE"), (["FE=0", "SI=0", "LA=0"], "positive"), ([], "missing")])
def test_a_wrong_composition_argument_is_an_error_with_a_reason(tokens, why):
    with pytest.raises(ValueError, match=why):
        L.parse_composition_args(tokens, ELS)


def test_the_normalisation_equals_the_engines_rethreshold_at_composition_arithmetic(monkeypatch, tmp_path):
    pytest.importorskip("pycalphad")
    import general_ensemble as G
    eng = L._engine()
    assert eng.min_x_floor is G.MIN_X_FLOOR and G.MIN_X_FLOOR == 1e-6
    seen = []
    monkeypatch.setattr(G, "audit_binary_candidates", lambda elements, root: ({}, []))
    monkeypatch.setattr(G, "_init_worker", lambda refs, elements, x_map, temps, suppress, tmpdir: seen.append(dict(x_map)))
    report = {"elements_priority_order": ELS, "threshold_distribution": {"800.0": {}}, "combinations": []}
    for values in ({"FE": 9, "SI": 4, "LA": 1}, {"FE": 1.0, "SI": 0.0, "LA": 1.0}, {"FE": 0.5, "SI": 1e-9, "LA": 0.25}, {"FE": 3, "LA": 1}):
        seen.clear()
        G.rethreshold_at_composition(report, values, tdb_dir=tmp_path)
        full = {e: values.get(e, 0.0) for e in ELS}
        mine = L.normalize_composition(full, ELS, eng)
        assert seen[0].keys() == mine.keys() and all(seen[0][k] == mine[k] for k in mine)          # identical, not only close


# ---- the override payload
def test_the_override_keys_exist_only_in_override_mode_and_the_drift_fields_are_null(many_tdb):
    p, eng = override_payload(many_tdb)
    assert p["composition_mode"] == "override" and p["drift_check"] == "not_applicable_composition_override"
    assert p["drift_ok"] is None and p["max_abs_drift_kJ"] is None
    assert p["evaluation_composition"] == {"FE": 0.642857143, "SI": 0.285714286, "LA": 0.071428571}                # nine decimals
    assert p["report_target_composition"] == {"FE": 0.821, "SI": 0.108, "LA": 0.071} and p["target_composition"] == p["report_target_composition"]
    point = p["combinations"][0]["temperatures"]["800.0"]
    assert point["threshold_stored_kJ"] is None and point["drift_kJ"] is None and point["threshold_recomputed_kJ"] == BAND_VALUES[0]
    assert "no_stored_threshold" not in point["flags"] and "threshold_mismatch" not in point["flags"]
    assert all(m == pytest.approx({"FE": 9 / 14, "SI": 4 / 14, "LA": 1 / 14}) for m in eng.x_maps)      # the override replaces the target in the calls
    assert "band_check" not in p and "band_check_ok" not in p and "tool_version" in p and p["tool_version"] == "1.1"
    assert L.verify_record(L.make_record(p))


def test_a_default_run_has_none_of_the_override_keys(tdb_dir):
    p = payload_of(tdb=tdb_dir)
    assert not {"composition_mode", "evaluation_composition", "report_target_composition", "drift_check", "band_check", "band_check_ok"} & set(p)
    assert p["drift_ok"] is True and isinstance(p["max_abs_drift_kJ"], float)
    point = p["combinations"][0]["temperatures"]["800.0"]
    assert point["threshold_stored_kJ"] == -9.0929 and point["drift_kJ"] == 0.0


def test_the_override_without_the_flag_for_a_band_check_has_no_band_keys_and_exit_code_is_not_one(many_tdb):
    p, _ = override_payload(many_tdb)
    assert L.exit_code(p) == 0 and "band_check_ok" not in p                              # drift_ok null is not "not ok"


def test_the_band_check_needs_a_composition_override(many_tdb):
    with pytest.raises(ValueError, match="override"):
        L.evaluate_report(many_report(), many_tdb, eng=OverrideEng([]), composition=None,
                          band_check={"screen": {"comparison": []}, "name": "s", "sha256": "x", "material_id": "m"})


# ---- the band check
def test_a_band_equal_to_the_stored_block_is_ok(many_tdb):
    p, _ = override_payload(many_tdb, screen_rows=[stored_band(BAND_VALUES)])
    bc = p["band_check"]
    assert p["band_check_ok"] is True and bc["material_id"] == "mp-1-GGA" and bc["screen_file"] == "screen.json" and bc["screen_sha256"] == "d" * 64
    t = bc["temperatures"]["800.0"]
    assert t["ok"] is True and t["n_stored"] == 16 and t["n_used"] == 16 and t["composition_ok"] is True and t["band_ok"] is True
    assert set(t["stored"]) == set(t["recomputed"]) == set(t["difference"]) == {"median_kJ", "p05_kJ", "p95_kJ"}
    assert L.exit_code(p) == 0


def test_the_per_combination_values_are_rounded_to_four_decimals_before_the_percentile(many_tdb):
    p, _ = override_payload(many_tdb, screen_rows=[stored_band(BAND_VALUES)])
    t = p["band_check"]["temperatures"]["800.0"]
    assert t["recomputed"]["p05_kJ"] == -39.2646 and t["difference"]["p05_kJ"] == 0.0         # without the rounding it would be -39.2645
    naive = round(float(np.percentile(np.asarray(BAND_VALUES), 5)), 4)
    assert naive == -39.2645 and t["recomputed"]["p05_kJ"] != naive


@pytest.mark.parametrize("key, shift", [("median_kJ", 0.01), ("p05_kJ", -0.01), ("p95_kJ", 0.01)])
def test_a_stored_value_0_01_off_fails_and_exits_1(many_tdb, key, shift):
    row = stored_band(BAND_VALUES)
    row["threshold_composition"][key] += shift
    p, _ = override_payload(many_tdb, screen_rows=[row])
    t = p["band_check"]["temperatures"]["800.0"]
    assert p["band_check_ok"] is False and t["ok"] is False and t["band_ok"] is False and abs(t["difference"][key]) == pytest.approx(0.01)
    assert L.exit_code(p) == 1


def test_a_difference_inside_the_tolerance_is_ok():
    row = stored_band(BAND_VALUES)
    row["threshold_composition"]["median_kJ"] += 0.0009
    entries = [{"_thr4": {"800.0": round(v, 4)}} for v in BAND_VALUES]
    ok = L.compute_band_check(entries, ["800.0"], {"comparison": [row]}, "mp-1-GGA", {"FE": 0.642857, "SI": 0.285714, "LA": 0.071429})
    assert ok["band_check_ok"] is True
    row["threshold_composition"]["median_kJ"] += 0.0003                                       # 0.0012 in total
    assert L.compute_band_check(entries, ["800.0"], {"comparison": [row]}, "mp-1-GGA", {"FE": 0.642857, "SI": 0.285714, "LA": 0.071429})["band_check_ok"] is False


def test_a_wrong_n_fails(many_tdb):
    p, _ = override_payload(many_tdb, screen_rows=[stored_band(BAND_VALUES, n=17)])
    t = p["band_check"]["temperatures"]["800.0"]
    assert p["band_check_ok"] is False and t["ok"] is False and t["band_ok"] is True and t["n_stored"] == 17 and t["n_used"] == 16


def test_fewer_combinations_evaluated_than_stored_fails():
    entries = [{"_thr4": {"800.0": round(v, 4)}} for v in BAND_VALUES[:15]]
    out = L.compute_band_check(entries, ["800.0"], {"comparison": [stored_band(BAND_VALUES[:15], n=16)]}, "mp-1-GGA", {"FE": 0.642857, "SI": 0.285714, "LA": 0.071429})
    assert out["band_check_ok"] is False and out["band_check"]["temperatures"]["800.0"]["n_used"] == 15


def test_a_wrong_stored_composition_fails_and_one_inside_1e_6_passes(many_tdb):
    wrong = stored_band(BAND_VALUES, composition={"FE": 0.821, "SI": 0.108, "LA": 0.071})
    p, _ = override_payload(many_tdb, screen_rows=[wrong])
    t = p["band_check"]["temperatures"]["800.0"]
    assert p["band_check_ok"] is False and t["composition_ok"] is False and t["band_ok"] is True
    near = stored_band(BAND_VALUES, composition={"FE": 0.6428575, "SI": 0.2857135, "LA": 0.0714285})        # within 1e-6 of the evaluation composition
    assert override_payload(many_tdb, screen_rows=[near])[0]["band_check_ok"] is True
    elements = stored_band(BAND_VALUES, composition={"FE": 0.642857, "SI": 0.285714, "B": 0.071429})
    assert override_payload(many_tdb, screen_rows=[elements])[0]["band_check_ok"] is False


def test_a_temperature_missing_from_the_screen_file_fails_and_so_does_one_missing_from_the_recomputation(many_tdb):
    report = many_report(temps=("800.0", "1000.0"))
    values = [v for v in BAND_VALUES for _ in (0, 1)]                                          # thresholds are handed out per solved point: T1, T2 of combo 0, then combo 1 ...
    p, _ = override_payload(many_tdb, values=values, screen_rows=[stored_band(BAND_VALUES, T=800.0)], report=report)
    t = p["band_check"]["temperatures"]
    assert p["band_check_ok"] is False and t["800.0"]["ok"] is True and t["1000.0"]["ok"] is False and "missing from the screen file" in t["1000.0"]["reason"]
    p, _ = override_payload(many_tdb, screen_rows=[stored_band(BAND_VALUES, T=800.0), stored_band(BAND_VALUES, T=1000.0)])
    assert p["band_check_ok"] is False and "not recomputed" in p["band_check"]["temperatures"]["1000.0"]["reason"]


def test_other_materials_and_missing_blocks_do_not_count(many_tdb):
    other = stored_band(BAND_VALUES, material="mp-2-GGA")
    p, _ = override_payload(many_tdb, screen_rows=[other])
    assert p["band_check_ok"] is False and "missing from the screen file" in p["band_check"]["temperatures"]["800.0"]["reason"]
    empty = {"material_id": "mp-1-GGA", "T_K": 800.0, "threshold_composition": None}
    p, _ = override_payload(many_tdb, screen_rows=[empty])
    assert p["band_check_ok"] is False and "no stored threshold_composition" in p["band_check"]["temperatures"]["800.0"]["reason"]


def test_a_failed_point_lowers_n_used_and_the_check_fails_honestly(many_tdb):
    report = many_report()
    eng = OverrideEng(BAND_VALUES[:15], fail_at=[])
    calls = {"n": 0}
    orig = eng.solve

    def solve(db, elements, x_map, T, phases):
        calls["n"] += 1
        if calls["n"] == 16:
            raise RuntimeError("boom")
        return orig(db, elements, x_map, T, phases)
    eng.solve = solve
    p = L.evaluate_report(report, many_tdb, eng=eng, composition=PROTO, band_check={"screen": {"comparison": [stored_band(BAND_VALUES)]}, "name": "s",
                                                                                   "sha256": "x", "material_id": "mp-1-GGA"})
    assert p["band_check_ok"] is False and p["band_check"]["temperatures"]["800.0"]["n_used"] == 15
    assert L.exit_code(p) == 1                                                            # 1 beats 3 (an incomplete run)


# ---- the command line
def write_json(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def cli(tmp_path, many_tdb, extra, eng=None, report=None):
    report_path = write_json(tmp_path, "rep.json", report or many_report())
    return L.main([str(report_path), "--tdb-dir", str(many_tdb), *extra], eng=eng or OverrideEng(BAND_VALUES))


def test_the_cli_override_runs_prints_the_composition_and_writes_a_valid_record(tmp_path, many_tdb, capsys):
    target = tmp_path / "rec.json"
    code = cli(tmp_path, many_tdb, ["--composition", "FE=9", "SI=4", "LA=1", "--out", str(target)])
    out = capsys.readouterr().out
    record = json.loads(target.read_text(encoding="utf-8"))
    assert code == 0 and "composition override: FE 0.642857" in out and "drift check not applicable" in out
    assert record["payload"]["composition_mode"] == "override" and L.verify_record(record)


def test_the_cli_band_check_ok_and_failing_exit_codes_and_the_printed_lines(tmp_path, many_tdb, capsys):
    good = write_json(tmp_path, "good.json", {"comparison": [stored_band(BAND_VALUES)]})
    bad_row = stored_band(BAND_VALUES)
    bad_row["threshold_composition"]["median_kJ"] += 0.5
    bad = write_json(tmp_path, "bad.json", {"comparison": [bad_row]})
    args = ["--composition", "FE=9", "SI=4", "LA=1", "--material-id", "mp-1-GGA"]
    assert cli(tmp_path, many_tdb, [*args, "--check-band", str(good)]) == 0
    assert "band_check_ok=True" in capsys.readouterr().out
    assert cli(tmp_path, many_tdb, [*args, "--check-band", str(bad)]) == 1
    out = capsys.readouterr().out
    assert "band_check_ok=False" in out and "not ok at 800.0" in out
    target = tmp_path / "rec.json"
    cli(tmp_path, many_tdb, [*args, "--check-band", str(good), "--out", str(target)])
    record = json.loads(target.read_text(encoding="utf-8"))
    assert record["payload"]["band_check"]["screen_sha256"] == hashlib.sha256(good.read_bytes()).hexdigest() and L.verify_record(record)


def test_the_cli_prints_the_number_of_combinations_with_a_fallback_point_in_override_mode(tmp_path, many_tdb, capsys):
    class Fb(OverrideEng):
        def solve(self, db, elements, x_map, T, phases):
            if len(phases) == 3:
                raise ValueError("direct failure")
            return super().solve(db, elements, x_map, T, phases)
    code = cli(tmp_path, many_tdb, ["--composition", "FE=9", "SI=4", "LA=1", "--allow-fallback"], eng=Fb(BAND_VALUES))
    assert code == 0 and "combinations with at least one fallback point: 16" in capsys.readouterr().out


@pytest.mark.parametrize("extra", [["--check-band", "x.json", "--material-id", "m"],                        # band check without a composition
                                   ["--composition", "FE=9", "SI=4", "LA=1", "--check-band", "x.json"],      # one of the two missing
                                   ["--composition", "FE=9", "SI=4", "LA=1", "--material-id", "m"],
                                   ["--composition", "FE=9", "SI=4"],                                        # a missing element
                                   ["--composition", "FE=9", "SI=4", "LA=-1"], ["--composition", "FE=9", "SI=4", "LA=x"],
                                   ["--composition", "FE=9", "SI=4", "LA=1", "B=2"], ["--composition"]])
def test_the_cli_usage_errors_exit_2(tmp_path, many_tdb, extra):
    with pytest.raises(SystemExit) as stop:
        cli(tmp_path, many_tdb, extra)
    assert stop.value.code == 2


def test_an_unreadable_screen_file_exits_4(tmp_path, many_tdb):
    args = ["--composition", "FE=9", "SI=4", "LA=1", "--material-id", "m"]
    assert cli(tmp_path, many_tdb, [*args, "--check-band", str(tmp_path / "missing.json")]) == 4
    (tmp_path / "broken.json").write_text("{nope", encoding="utf-8")
    assert cli(tmp_path, many_tdb, [*args, "--check-band", str(tmp_path / "broken.json")]) == 4
    write_json(tmp_path, "nokey.json", {"windows": []})
    assert cli(tmp_path, many_tdb, [*args, "--check-band", str(tmp_path / "nokey.json")]) == 4


def test_the_default_cli_run_is_unchanged_by_the_new_options(tmp_path, tdb_dir, capsys):
    report = write_json(tmp_path, "r.json", small_report())
    target = tmp_path / "d.json"
    assert L.main([str(report), "--tdb-dir", str(tdb_dir), "--out", str(target)], eng=FakeEng()) == 0
    keys = set(json.loads(target.read_text(encoding="utf-8"))["payload"])
    assert not {"composition_mode", "evaluation_composition", "report_target_composition", "drift_check", "band_check", "band_check_ok",
                "dropped_phases", "combos_with_fallback"} & keys


# ---- against the real frozen screen file (layout only; no TDB needed)
def test_the_frozen_screen_file_has_the_stored_band_layout_the_check_reads():
    screen = json.loads((STAGE5 / "results" / "screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json").read_text(encoding="utf-8"))
    rows = [r for r in screen["comparison"] if r["material_id"] == "mp-662529-GGA"]
    assert sorted(r["T_K"] for r in rows) == [800.0, 1000.0, 1100.0, 1200.0, 1300.0, 1375.0, 1450.0, 1600.0]
    first = next(r for r in rows if r["T_K"] == 800.0)["threshold_composition"]
    assert (first["p05_kJ"], first["median_kJ"], first["p95_kJ"], first["n"]) == (-35.0577, -33.1337, -31.2098, 16)
    assert first["composition"] == {"FE": 0.642857, "SI": 0.285714, "LA": 0.071429}
    report = json.loads(LAFESI_REPORT.read_text(encoding="utf-8"))
    values = L.parse_composition_args(["FE=9", "SI=4", "LA=1"], report["elements_priority_order"])
    ev = L.normalize_composition(values, report["elements_priority_order"], OverrideEng([]))
    assert all(abs(ev[k] - first["composition"][k]) <= L.COMPOSITION_TOL for k in ev)           # the acceptance composition matches the stored one
