"""Tests of replay_c3_phase1b.py (Phase 1b replay with stored liquid fractions).

Run (repository root):  python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase1b/tests/test_phase1b.py
Read-only: nothing here writes into the repository (reports go to pytest's tmp_path).
"""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PHASE1B = HERE.parent
REPO = PHASE1B.parents[2]
SCRIPT = PHASE1B / "replay_c3_phase1b.py"
spec = importlib.util.spec_from_file_location("replay_c3_phase1b", SCRIPT)
P = importlib.util.module_from_spec(spec)
sys.modules["replay_c3_phase1b"] = P
spec.loader.exec_module(P)
R1 = P.R1
C, REF_HASH = P.load_frozen()
J = R1.load(R1.SCREEN)
S = R1.load(R1.SISSO)
E = R1.load(R1.ENSEMBLE)
REC = {k: P.load_record(k) for k in P.RECORDS}
SCREEN_COMP = next(r for r in J["comparison"] if r["material_id"] == "mp-662529-GGA" and r["T_K"] == 800.0)["threshold_composition"]["composition"]
FL_PROTO = {t: v["median"] for t, v in P.fl_table(C, REC["proto"][0]).items()}
FL_ND = {t: v["median"] for t, v in P.fl_table(C, REC["nd"][0]).items()}
FL_TARGET = {t: v["median"] for t, v in P.fl_table(C, REC["target"][0]).items()}


def report_text():
    reg, la, na = P.regression(C, J, S, E)
    inputs_ok = P.check_inputs()
    rec_ok = {k: P.check_record(k, REC[k][0], SCREEN_COMP) for k in REC}
    return "\n".join(P.build_report(C, REF_HASH, inputs_ok, REC, rec_ok, J, S, E, reg, la, na)) + "\n"


# ---------------------------------------------------------------------------------------------------- input hashes
def test_every_input_hash_matches():
    assert all(ok for ok, _ in P.check_inputs().values())


def test_frozen_module_hash_is_the_expected_one():
    assert REF_HASH == "8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae"


def test_wrong_input_hash_stops_and_writes_nothing(monkeypatch, tmp_path):
    bad = dict(R1.EXPECTED)
    bad[R1.ENSEMBLE] = "0" * 64
    monkeypatch.setattr(R1, "EXPECTED", bad)
    out = tmp_path / "r.md"
    assert P.main(["--out", str(out)]) == 1
    assert not out.exists()
    assert P.check_inputs()[R1.ENSEMBLE][0] is False


def test_frozen_module_manifest_mismatch_stops(monkeypatch, tmp_path):
    man = tmp_path / "M.sha256"
    man.write_text("0" * 64 + "  stage5_contract_v2_1_ref.py\n")
    monkeypatch.setattr(R1, "MANIFEST", str(man.relative_to(tmp_path)))
    monkeypatch.setattr(P, "REPO", tmp_path)
    with pytest.raises(RuntimeError):
        P.load_frozen()


# ---------------------------------------------------------------------------------------------------- records
@pytest.mark.parametrize("key", ["nd", "proto", "target"])
def test_records_are_usable_and_hashes_match(key):
    record, file_sha = REC[key]
    assert P.check_record(key, record, SCREEN_COMP) == []
    assert record["payload_sha256"] == P.RECORDS[key][1]
    assert len(file_sha) == 64 and file_sha == P.sha256_file(REPO / "stage_five" / "records" / P.RECORDS[key][0])


def test_wrong_payload_hash_is_refused():
    rec = copy.deepcopy(REC["proto"][0])
    rec["payload_sha256"] = "0" * 64
    probs = P.check_record("proto", rec, SCREEN_COMP)
    assert any("does not recompute" in p for p in probs) and any("is not the expected" in p for p in probs)


def test_edited_payload_is_refused_by_verify_record():
    rec = copy.deepcopy(REC["proto"][0])
    rec["payload"]["summary"]["800.0"]["median"] = 0.25
    assert any("does not recompute" in p for p in P.check_record("proto", rec, SCREEN_COMP))


def _rehash(rec):
    import funnel_freeze
    rec["payload_sha256"] = funnel_freeze.payload_sha256(funnel_freeze.canonicalize(rec["payload"]))
    return rec


def test_expected_hash_of_the_scope_is_not_replaced_by_the_stored_one():
    rec = copy.deepcopy(REC["nd"][0])
    rec["payload"]["note_extra"] = 1                                 # self-consistent record with a NEW hash
    probs = P.check_record("nd", _rehash(rec), None)
    assert any("is not the expected" in p for p in probs) and not any("does not recompute" in p for p in probs)


def _problems_with_rehash(key, mutate, comp=SCREEN_COMP):
    rec = copy.deepcopy(REC[key][0])
    mutate(rec["payload"])
    probs = P.check_record(key, _rehash(rec), comp)
    return [p for p in probs if "is not the expected" not in p]       # the new hash differs from the scope's by construction


def test_partial_record_is_refused():
    assert any("partial" in p for p in _problems_with_rehash("proto", lambda p: p.__setitem__("partial", True)))


def test_null_median_is_refused():
    def mut(p):
        p["summary"]["1450.0"]["median"] = None
    assert any("null" in p for p in _problems_with_rehash("proto", mut))


def test_missing_temperature_is_refused():
    assert any("not the grid" in p for p in _problems_with_rehash("nd", lambda p: p["summary"].pop("1600.0")))


def test_prototype_record_must_be_override_with_band_check_ok():
    assert any("composition_mode" in p for p in _problems_with_rehash("proto", lambda p: p.__setitem__("composition_mode", "report")))
    assert any("band_check_ok" in p for p in _problems_with_rehash("proto", lambda p: p.__setitem__("band_check_ok", False)))


def test_prototype_evaluation_composition_must_equal_stored_one():
    def mut(p):
        k = next(iter(p["evaluation_composition"]))
        p["evaluation_composition"][k] += 1e-4
    assert any("evaluation_composition" in p for p in _problems_with_rehash("proto", mut))
    assert P.check_record("proto", REC["proto"][0], None)              # no stored composition: refused, not skipped


def test_evaluation_composition_tolerance_is_1e6():
    def within(p):
        k = next(iter(p["evaluation_composition"]))
        p["evaluation_composition"][k] += 5e-7
    assert _problems_with_rehash("proto", within) == []


def test_refused_record_blocks_its_case_in_the_report(monkeypatch, tmp_path):
    bad = copy.deepcopy(REC["proto"][0])
    bad["payload"]["partial"] = True
    monkeypatch.setitem(REC, "proto", (bad, REC["proto"][1]))
    reg, la, na = P.regression(C, J, S, E)
    rec_ok = {k: P.check_record(k, REC[k][0], SCREEN_COMP) for k in REC}
    text = "\n".join(P.build_report(C, REF_HASH, P.check_inputs(), REC, rec_ok, J, S, E, reg, la, na))
    assert "REFUSED" in text and "STOPPED" in text
    assert "d_band at 800 K = " not in text.split("## 3.")[0].split("## 2.")[1]


def test_main_exit_code_is_1_for_a_refused_record(monkeypatch, tmp_path):
    real = P.load_record

    def tampered(key, rec_dir=None):
        rec, sha = real(key, rec_dir)
        if key == "nd":
            rec = copy.deepcopy(rec)
            rec["payload"]["partial"] = True
        return rec, sha
    monkeypatch.setattr(P, "load_record", tampered)
    assert P.main(["--out", str(tmp_path / "r.md")]) == 1


# ---------------------------------------------------------------------------------------------------- f_L extraction
def test_fl_is_the_median_of_the_matching_record():
    p = REC["proto"][0]["payload"]
    for t in P.GRID:
        assert FL_PROTO[t] == float(p["summary"][t]["median"])
    assert FL_PROTO["1600.0"] == 0.908367 and FL_PROTO["800.0"] == 0.0


def test_fl_is_not_the_mean_and_not_the_max():
    """At 1450 K the prototype median is 0.0 while one combination has 0.354736: a mean or a max would differ."""
    t = P.fl_table(C, REC["proto"][0])["1450.0"]
    assert t["median"] == 0.0 and t["max"] == 0.354736
    pts = P.lafe_points(C, P.lafe_inputs(J)[0], FL_PROTO)
    assert [p.liquid_frac_med for p in pts][-2] == 0.0


def test_fl_table_counts_and_extremes():
    t = P.fl_table(C, REC["nd"][0])
    assert t["1375.0"]["n_le"] == 78 and t["1375.0"]["max"] == 0.480347 and t["1450.0"]["n_le"] == 0 and t["1450.0"]["min"] == 0.504902


def test_target_record_is_not_used_for_lafe9si4():
    """The target-composition record would put 1600 K inside the mask (median 0.136912); the prototype record does not."""
    assert FL_TARGET["1600.0"] < 0.5 < FL_PROTO["1600.0"]
    run = P.classify_lafe(C, J, FL_PROTO)
    assert [p.T_K for p in run["solid"]][-1] == 1450.0
    assert P.classify_lafe(C, J, FL_TARGET)["solid"][-1].T_K == 1600.0     # what the wrong record would give


def test_point_builder_changes_only_the_liquid_fraction():
    rows, _ = P.lafe_inputs(J)
    a = P.lafe_points(C, rows, {t: 0.0 for t in P.GRID})
    b = P.lafe_points(C, rows, FL_PROTO)
    for x, y in zip(a, b):
        assert (x.T_K, x.p05, x.p50, x.p95, x.g_cand) == (y.T_K, y.p05, y.p50, y.p95, y.g_cand)
    assert [x.liquid_frac_med for x in a] == [0.0] * 8
    assert [y.liquid_frac_med for y in b][-1] == 0.908367


# ---------------------------------------------------------------------------------------------------- mask rule
def test_mask_limit_is_less_or_equal_half():
    assert C.MAX_SOLID_LIQUID_FRAC == 0.50
    rows, _ = P.lafe_inputs(J)
    on = P.lafe_points(C, rows, {**{t: 0.0 for t in P.GRID}, "1600.0": 0.5})
    over = P.lafe_points(C, rows, {**{t: 0.0 for t in P.GRID}, "1600.0": 0.500001})
    assert len(C.solid_points(on)) == 8 and len(C.solid_points(over)) == 7


def test_fl_table_uses_less_or_equal_half_for_counts_and_mask():
    rec = copy.deepcopy(REC["proto"][0])
    for combo in rec["payload"]["combinations"]:
        for tt, pt in combo["temperatures"].items():
            if tt == "800.0":
                pt["f_liquid"] = 0.5
    rec["payload"]["summary"]["800.0"]["median"] = 0.5
    t = P.fl_table(C, rec)["800.0"]
    assert t["n_le"] == 16 and t["masked_in"] is True
    rec["payload"]["summary"]["800.0"]["median"] = 0.500001
    assert P.fl_table(C, rec)["800.0"]["masked_in"] is False
    assert P.fl_table(C, REC["nd"][0])["1375.0"]["masked_in"] and not P.fl_table(C, REC["nd"][0])["1450.0"]["masked_in"]


def test_nd_1375_is_inside_and_1450_outside_the_mask():
    run = P.classify_nd(C, S, E, FL_ND)
    assert [p.T_K for p in run["solid"]] == [800.0, 1000.0, 1100.0, 1200.0, 1300.0, 1375.0]


# ---------------------------------------------------------------------------------------------------- regression and results
def test_regression_reproduces_phase1():
    reg, _, _ = P.regression(C, J, S, E)
    assert [(n, got, want) for n, got, want, ok in reg if not ok] == []
    assert {n: got for n, got, _, _ in reg} == {"LaFe9Si4 d_band at 800 K": -2.624, "LaFe9Si4 OLS slope over the masked points (eight)": 7.569,
                                                "Nd2Fe14B OLS slope, solid-state mask (800-1375 K)": 9.19, "Nd2Fe14B OLS slope, all eight temperatures": 14.5183}


def test_wrong_phase1_number_stops_main(monkeypatch, tmp_path):
    monkeypatch.setattr(P, "PHASE1", {**P.PHASE1, "lafe_slope_8": 7.5})
    out = tmp_path / "r.md"
    assert P.main(["--out", str(out)]) == 1 and not out.exists()


def test_lafe_result_with_stored_fractions():
    run = P.classify_lafe(C, J, FL_PROTO)
    assert round(run["d800"], 4) == -2.6240
    assert len(run["solid"]) == 7 and round(run["slope"], 3) == 5.063
    assert run["res"]["target_verdict"].value == "prototype_indicative_only"
    assert run["res"]["verdict_at_eval_comp"].value == "stable_outside_band" and run["res"]["confidence"] == "low_indicative"
    assert run["res"]["blocking_flags"] == []


def test_section7_expectation_matches_for_the_primary_g():
    run = P.classify_lafe(C, J, FL_PROTO)
    ok, stable, border = P.section7_check(C, run)
    assert ok and stable == [800.0, 1000.0, 1100.0, 1200.0, 1300.0] and border == [1375.0, 1450.0]


def test_section7_check_detects_a_mismatch():
    run = P.classify_lafe(C, J, FL_PROTO, use_ser=True)               # SER sensitivity: 1375 K turns stable
    assert P.section7_check(C, run)[0] is False


def test_ser_sensitivity_uses_the_ser_column_and_the_same_band():
    raw, ser = P.classify_lafe(C, J, FL_PROTO), P.classify_lafe(C, J, FL_PROTO, use_ser=True)
    assert [p.g_cand for p in raw["points"]] != [p.g_cand for p in ser["points"]]
    assert [(p.p05, p.p50, p.p95) for p in raw["points"]] == [(p.p05, p.p50, p.p95) for p in ser["points"]]
    rows, _ = P.lafe_inputs(J)
    assert [p.g_cand for p in ser["points"]] == [r["dGf_sisso_ser_kJ"] for r in rows]
    assert [p.g_cand for p in raw["points"]] == [r["dGf_sisso_kJ"] for r in rows]
    assert round(ser["d800"], 4) == -3.8878


def test_nd_source_b_result():
    run = P.classify_nd(C, S, E, FL_ND)
    assert round(run["slope_masked"], 4) == 9.19 and round(run["slope_all"], 4) == 14.5183
    assert run["res"]["target_verdict"].value == "dft_unreliable" and run["res"]["blocking_flags"] == ["slope_drift_anomaly"]


def test_nd_uses_only_the_78_survivor_report():
    src = SCRIPT.read_text(encoding="utf-8")
    assert "ndfeb_combined" not in src.replace("ndfeb_combined.json` is not used", "").replace("`ndfeb_combined.json`", "")
    assert R1.ENSEMBLE.endswith("ensemble_B-Fe-Nd_Nd2Fe14B.json")


# ---------------------------------------------------------------------------------------------------- the report
def test_report_has_the_required_parts():
    t = report_text()
    for s in ("screening design, not a validated predictor", "contract v2.1 (Phase 1 frozen, hash manifest) + Phase 1b addendum",
              "## 0b. Regression", "## 4. Provenance note", "**no new flag is created**", "without** the ordered four-sublattice phase",
              "BCC_4SL", "64 of 128 points have status `fallback`", "8 of 16 combinations", "Sensitivity (labelled, NOT the primary result)",
              "**MATCH**", "limit 8.0", "**not** used for LaFe9Si4", "combinations <= 0.50"):
        assert s in t, s


def test_report_prints_both_g_axes_with_the_raw_one_first():
    t = report_text()
    assert t.index("g = raw `dGf_sisso_kJ` (primary)") < t.index("g = SER-corrected `dGf_sisso_ser_kJ`")


def test_fallback_counts_are_read_from_the_records():
    fx = P.fallback_facts(REC["proto"][0])
    assert (fx["n_fallback"], fx["n_points"], fx["n_combinations"], len(fx["combos_with_fallback"]), fx["dropped_phases"]) == (64, 128, 16, 8, {"BCC_4SL": 64})
    fx = P.fallback_facts(REC["nd"][0])
    assert (fx["n_fallback"], fx["n_points"], fx["combos_with_fallback"]) == (0, 624, [])


def test_report_is_deterministic_and_equals_the_committed_one():
    assert report_text() == report_text()
    committed = (PHASE1B / "C3_phase1b_report.md").read_text(encoding="utf-8")
    assert report_text() == committed


def test_report_says_what_moved_against_phase1():
    t = report_text()
    row = [ln for ln in t.splitlines() if ln.startswith("| OLS slope over the masked points")][0]
    assert "+7.569" in row and "+5.063" in row and row.rstrip().endswith("yes |")
    assert [ln for ln in t.splitlines() if ln.startswith("| d_band at 800 K")][0].rstrip().endswith("no |")


# ---------------------------------------------------------------------------------------------------- read-only
def test_main_writes_only_the_requested_file(tmp_path):
    before = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True).stdout
    out = tmp_path / "sub" / "r.md"
    assert P.main(["--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == report_text()
    after = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert before == after


def test_main_without_out_prints(capsys):
    assert P.main([]) == 0
    assert capsys.readouterr().out == report_text()


def test_script_has_a_single_write_and_no_network_or_engine_imports():
    src = SCRIPT.read_text(encoding="utf-8")
    assert src.count(".write_text(") == 1 and "open(" not in src
    for bad in ("requests", "urllib", "socket", "pycalphad", "psycopg2", "mp_api", "subprocess"):
        assert f"import {bad}" not in src, bad


def test_no_logic_is_copied_from_the_frozen_module():
    src = SCRIPT.read_text(encoding="utf-8")
    for name in ("def classify_candidate", "def solid_points", "def ols_slope", "def verify_record", "def slope_j"):
        assert name not in src
    assert "C.classify_candidate" in src or "c.classify_candidate" in src


def test_frozen_files_are_unchanged():
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / R1.MANIFEST).read_text().splitlines() if ln.strip()}
    for name, want in man.items():
        got = P.sha256_file(REPO / "stage_five" / "contract_v2" / name)
        assert got == want, name
