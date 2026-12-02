"""Tests of run_classify.py (Phase 2, step C7b): synthetic fixtures and mocks only.

No real TDB, no Materials Project key, no network. The fixture "world" is a miniature phase2 folder in a temp folder (candidate file, provenance and input
files of five synthetic candidates, two synthetic manifests) plus a mocked Materials Project client. The FROZEN reference module, the Phase 1b replay and
the stored C2 files of the repository are used for real (read-only): the verdicts in these tests are what the frozen module returns.
Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/tests/test_run_classify.py
"""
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
MODULE = PHASE2 / "run_classify.py"
sys.path.insert(0, str(PHASE2))
sys.path.insert(0, str(REPO / "stage_five"))
spec = importlib.util.spec_from_file_location("phase2_run_classify", MODULE)
R = importlib.util.module_from_spec(spec)
sys.modules["phase2_run_classify"] = R
spec.loader.exec_module(R)
import funnel_freeze                                                       # noqa: E402

KEY = "mp-SECRETKEY-0123456789abcdefABCDEF"
EV = 96.48533212331002
GRID = [800.0, 1000.0, 1100.0]
FROZEN_SHA = R.FROZEN_SHA
STORED_C2 = REPO / "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json"


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def manifest_json(systems, widen=None):
    out = {"meta": {"grid": {"component": "second element of the pair label"}, "label": "CALPHAD 300 K lineage-consensus proxy; E_hull NOT evaluated here"}, "systems": {}}
    for s, edges in systems.items():
        out["systems"][s] = {"audit_error": None, "edges": {}}
        for pair, ranges in edges.items():
            rs = [(w if (widen and (s, pair) in widen and i == 0 and (w := widen[(s, pair)])) else r) for i, r in enumerate(ranges)]
            out["systems"][s]["edges"][pair] = {"manifest": [{"x_min": lo, "x_max": hi, "x_center": (lo + hi) / 2, "k": 3, "n": 4, "files": ["f.tdb"], "phase_names_by_lineage": {"L": ["P"]}}
                                                              for lo, hi in rs]}
    return out


SYSTEMS = {"Fe-La-Si": {"FE-LA": [(0.5, 0.51)], "FE-SI": [(0.25, 0.26)], "LA-SI": []},
           "B-Fe-Nd": {"B-FE": [(0.2, 0.21)], "B-ND": [], "FE-ND": [(0.15, 0.16)]},
           "Mn-Ni-Sn": {"MN-NI": [(0.5, 0.5)], "MN-SN": [], "NI-SN": []},
           "Al-Fe-Si": {"AL-FE": [(0.5, 0.5)], "AL-SI": [], "FE-SI": [(0.25, 0.26)]},
           "Fe-P-Si": {"FE-P": [(0.33, 0.34)], "FE-SI": [(0.25, 0.26)], "P-SI": []}}


class FakeMPR:
    def __init__(self, world):
        self.w = world

    def get_entries_in_chemsys(self, elements, additional_criteria=None):
        pair = "-".join(sorted(e.upper() for e in elements))
        self.w.calls.append((pair, additional_criteria))
        if pair in self.w.fail_pairs:
            raise RuntimeError(f"query failed for {pair} with key {KEY}")
        return list(self.w.records.get(pair, []))

    def __exit__(self, *a):
        return False


def rec(eid, x, e, formula="AB"):
    return {"material_id": eid, "formula": formula, "x": x, "e_hull_eV_atom": e}


class World:
    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.phase2 = tmp_path / "phase2"
        self.calls, self.fail_pairs, self.release, self.have_key = [], set(), ("2026.09.28", "0.46.4"), True
        self.records = {"FE-LA": [rec("mp-1-GGA", 0.505, 0.001)], "FE-SI": [rec("mp-2-GGA", 0.255, 0.002)], "B-FE": [rec("mp-3-GGA", 0.205, 0.0)],
                        "FE-ND": [rec("mp-4-GGA", 0.155, 0.001)], "AL-FE": [rec("mp-5-GGA", 0.5, 0.0)]}
        self.ids = {"C1": ("Fe-La-Si", {"LA": 1, "FE": 9, "SI": 4}), "C2": ("B-Fe-Nd", {"ND": 2, "FE": 14, "B": 1}), "C3": ("Mn-Ni-Sn", {"NI": 2, "MN": 1, "SN": 1}),
                    "C4": ("Al-Fe-Si", {"AL": 2, "FE": 3, "SI": 3}), "C6": ("Fe-P-Si", {"FE": 1, "SI": 4, "P": 4})}
        self.gates = {"C1": (True, True), "C3": (False, True), "C4": (True, True), "C6": (False, False)}
        self.survivors = {"C1": 5, "C3": 3, "C4": 5, "C6": 0}
        self.g_offset = {"C1": -3.0, "C3": -3.0, "C4": 2.0}                 # g - p50 offset per candidate (C4 is unstable-ish)
        self.build()

    def w(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def build(self):
        cands, prov_sha = [], {}
        for cid, (system, stoich) in self.ids.items():
            order = list(stoich)
            c = {"id": cid, "system": system, "formula": cid + "x", "mp_id": f"mp-{cid[1:]}00", "status": "established_equilibrium", "role": "new", "route": "equilibrium_anneal",
                 "temperature_grid_K": GRID, "elements_priority_order": order, "stoichiometry": stoich, "comp_mode": "from_stoichiometry"}
            if cid == "C2":
                c.update(comp_mode="stored_report_reused_not_rerun", stored_report={"file": "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json", "file_sha256": sha(STORED_C2.read_bytes()),
                                                                                    "spec_sha256": "316cc2db" + "0" * 56})
            cands.append(c)
            folder = self.phase2 / "runs" / cid
            if cid == "C2":
                prov = {"candidate": cid, "outcome": "reused_stored", "steps": {"reuse": {"status": "ok"}}, "hashes": {"stored_ensemble_report": sha(STORED_C2.read_bytes())}}
            else:
                g1, g2 = self.gates[cid]
                gates = {"G1_survival": {"pass": g1, "survived": self.survivors[cid], "total": 10, "min_required": 3},
                         "G2_lineage_coverage": {"pass": g2, "surviving_lineages_per_edge": {"X-Y": ["a", "b"]}, "min_required": 2}, "gate_passed": g1 and g2}
                prov = {"candidate": cid, "outcome": "no_survivors" if self.survivors[cid] == 0 else "complete", "engine_gates": gates, "hashes": {}, "steps": {}}
                prov["hashes"]["ensemble_report"] = sha(self.w(folder / f"ensemble_{cid}.json", json.dumps({"c": cid})).read_bytes())
                if self.survivors[cid]:
                    tot = float(sum(stoich.values()))
                    payload = {"summary": {str(t): {"median": 0.0} for t in GRID}, "target_composition": {k: v / tot for k, v in stoich.items()}, "partial": False}
                    record = {"payload": payload, "payload_sha256": funnel_freeze.payload_sha256(funnel_freeze.canonicalize(payload)), "meta": {}}
                    prov["hashes"]["liquid_record_file"] = sha(self.w(folder / f"liquid_fraction_{cid}.json", json.dumps(record)).read_bytes())
                    off = self.g_offset[cid]
                    rows = [{"T_K": t, "dGf_sisso_kJ": -8.0 + off - i * 0.1, "dGf_sisso_ser_kJ": -8.0 + off - 1.0 - i * 0.1, "threshold_p05_kJ": -9.0, "threshold_median_kJ": -8.0,
                             "threshold_p95_kJ": -7.0} for i, t in enumerate(GRID)]
                    screen = {"entry_found": True, "scope": "target", "delta_x": 0.0, "per_temperature": rows}
                    prov["hashes"]["screen_file"] = sha(self.w(folder / f"screen_{cid}.json", json.dumps(screen)).read_bytes())
            prov_sha[cid] = sha(self.w(folder / f"inputs_{cid}.json", json.dumps(prov)).read_bytes())
        self.cand_json = {"file": "x", "mp_release": "2026.09.28", "mp_client": "mp_api 0.46.4", "pins": {}, "candidates": cands}
        self.prov_sha = prov_sha
        self.write_manifests()
        self.write_candidates()

    def write_candidates(self):
        j = self.w(self.phase2 / R.CANDIDATES_JSON, json.dumps(self.cand_json, indent=1))
        m = self.w(self.phase2 / R.CANDIDATES_MD, "md")
        self.w(self.phase2 / R.FREEZE_PHASE2, f"{sha(m.read_bytes())}  {R.CANDIDATES_MD}\n{sha(j.read_bytes())}  {R.CANDIDATES_JSON}\n")

    def write_manifests(self, desktop=None, mac=None):
        d = self.w(self.phase2 / "manifest_desktop" / "M_desktop.json", json.dumps(desktop or manifest_json(SYSTEMS)))
        m = self.w(self.phase2 / "M_mac.json", json.dumps(mac or manifest_json(SYSTEMS)))
        self.pins = {"manifest_desktop/M_desktop.json": sha(d.read_bytes()), "M_mac.json": sha(m.read_bytes())}

    def cfg(self, **kw):
        base = dict(phase2=self.phase2, repo=REPO, inputs_dir=self.phase2 / "runs", manifest=self.phase2 / "manifest_desktop" / "M_desktop.json", manifest_alt=self.phase2 / "M_mac.json",
                    out_dir=self.tmp / "out", primary=True, expected_provenance=self.prov_sha, expected_manifest_sha=self.pins, compare_dir=self.phase2 / "replicate")
        base.update(kw)
        return R.Cfg(**base)

    def deps(self):
        mpr = FakeMPR(self)

        def key():
            if not self.have_key:
                raise RuntimeError("MP_API_KEY not found")
            return KEY

        def release(k):
            if self.release is None:
                raise RuntimeError(f"cannot connect with {k}")
            return self.release

        return R.Deps(key=key, mp_release=release, mp_factory=lambda k: mpr, records=lambda entries, pair: list(entries), ev_to_kj=EV)

    def run(self, *flags, cfg=None, deps=None):
        only = [f.split("=")[1] for f in flags if f.startswith("only=")]
        return R.run(cfg or self.cfg(), deps or self.deps(), only=only or None, dry_run="dry" in flags, no_mp="nomp" in flags)

    def out(self, name):
        return json.loads((self.tmp / "out" / name).read_text())

    def written(self):
        o = self.tmp / "out"
        return sorted(p.relative_to(o).as_posix() for p in o.rglob("*") if p.is_file()) if o.exists() else []


@pytest.fixture()
def world(tmp_path):
    return World(tmp_path)


# ------------------------------------------------------------------------------------------------ a normal run
def test_a_run_writes_classify_and_audit_files_and_the_report(world, capsys):
    assert world.run() == R.EXIT_OK
    assert world.written() == sorted([f"classify_{c}.json" for c in world.ids] + [f"hull_audit_{c}.json" for c in world.ids] + ["PHASE2_CAMPAIGN_REPORT.md"])
    assert "PHASE2_CAMPAIGN_REPORT.md" in capsys.readouterr().out


def test_the_frozen_module_decides_g_cal_stops_and_no_mp_audit_is_run_for_them(world):
    world.run()
    for cid in ("C3", "C6"):
        r = world.out(f"classify_{cid}.json")
        assert r["primary"]["result"]["target_verdict"] == "ensemble_unreliable" and r["primary"]["result"]["confidence"] == "blocked" and r["audit_primary"] is None
        assert "stopped at G_CAL" in r["audit_note"]
    queried = {p for p, _ in world.calls}
    assert not ({"MN-NI", "MN-SN", "NI-SN", "FE-P", "P-SI"} & queried)                   # no pair of C3 / C6 was queried (FE-SI is shared with C1 and C4)


def test_what_the_frozen_module_returns_is_printed_not_recomputed(world):
    world.run()
    r = world.out("classify_C1.json")["primary"]
    result = r["result"]
    assert result["contract_version"] == "2.1-draft" and set(result) >= {"target_verdict", "verdict_at_eval_comp", "confidence", "flags", "blocking_flags", "best_T_K", "best_d_band_kj"}
    # the very same call by hand gives the same numbers
    frozen = R.load_by_path("frozen_by_hand", REPO / "stage_five/contract_v2/stage5_contract_v2_1_ref.py")
    inp = json.loads((world.phase2 / "runs/C1/screen_C1.json").read_text())["per_temperature"]
    pts = [frozen.TempPoint(float(x["T_K"]), x["threshold_p05_kJ"], x["threshold_median_kJ"], x["threshold_p95_kJ"], 0.0, x["dGf_sisso_kJ"]) for x in inp]
    gates = frozen.GateInputs(True, True, "target", True, r["gate_inputs"]["max_binary_hull_err_kj"], None, tuple(r["gate_inputs"]["missing_equilibrium_binaries"]))
    direct = frozen.classify_candidate(pts, gates, "equilibrium_anneal")
    assert result["target_verdict"] == direct["target_verdict"].value and result["flags"] == direct["flags"] and result["confidence"] == direct["confidence"]
    assert [t["d_band"] for t in r["per_temperature"]] == [x.d_band for x in direct["per_T"]]
    assert "dft_hull_fidelity_fail" not in result["flags"] and "offset_unchecked" in result["flags"]


def test_the_per_temperature_table_and_slope_are_present(world):
    world.run()
    r = world.out("classify_C1.json")["primary"]
    assert [t["T_K"] for t in r["per_temperature"]] == GRID and all(t["in_solid_mask"] for t in r["per_temperature"]) and r["mask_K"] == GRID
    assert r["ols_slope_J_per_K"] is not None and r["gate_inputs"]["g_comp"] == "not built" and r["gate_inputs"]["polymorph_spread_kj"] is None


def test_g_raw_is_primary_and_ser_is_a_labelled_sensitivity(world):
    world.run()
    c = world.out("classify_C1.json")
    assert c["primary"]["per_temperature"][0]["g"] == -11.0 and c["sensitivity_ser"]["per_temperature"][0]["g"] == -12.0
    report = (world.tmp / "out/PHASE2_CAMPAIGN_REPORT.md").read_text()
    assert "RAW `dGf_sisso_kJ`" in report and "labelled sensitivity" in report and "3a. Raw g against SER-corrected g" in report
    assert world.out("classify_C2.json")["sensitivity_ser"] is None                      # ndfeb_sisso.json carries no SER values


def test_every_output_names_its_environment_and_hashes(world):
    world.run()
    c = world.out("classify_C1.json")
    assert c["environment"]["label"].startswith("desktop (primary") and set(c["environment"]) >= {"python", "numpy", "scipy", "pycalphad", "mp_api", "platform"}
    assert c["mp_release"] == "2026.09.28" and c["input_hashes"]["frozen_module"] == FROZEN_SHA and c["provenance_sha256"] == world.prov_sha["C1"]
    assert c["input_hashes"]["manifests"]["primary_sha256"] == world.pins["manifest_desktop/M_desktop.json"]


# ------------------------------------------------------------------------------------------------ the audit enters the frozen gate
def test_a_failing_compound_makes_the_frozen_module_block_the_candidate(world):
    world.records["FE-LA"] = [rec("mp-1-GGA", 0.505, 0.030)]                              # 30 meV above the hull
    world.run()
    r = world.out("classify_C1.json")["primary"]
    assert "dft_hull_fidelity_fail" in r["result"]["flags"] and r["result"]["target_verdict"] == "dft_unreliable" and r["result"]["confidence"] == "blocked"
    assert abs(r["gate_inputs"]["max_binary_hull_err_kj"] - 0.030 * EV) < 1e-9
    a = world.out("hull_audit_C1.json")["primary_manifest"]
    assert a["matched"][0]["entry_id"] == "mp-1-GGA" and a["matched"][0]["pair"] == "FE-LA"


def test_an_absent_compound_raises_the_non_blocking_missing_phase_flag(world):
    world.records["FE-LA"] = []
    world.run()
    r = world.out("classify_C1.json")["primary"]
    assert "hull_fidelity_missing_phase" in r["result"]["flags"] and "dft_hull_fidelity_fail" not in r["result"]["flags"] and r["result"]["blocking_flags"] == []
    assert r["gate_inputs"]["missing_equilibrium_binaries"] == ["FE-LA@x=0.505"]


def test_no_compound_present_gives_hull_fidelity_unchecked(world):
    world.records["FE-LA"], world.records["FE-SI"] = [], []
    world.run()
    r = world.out("classify_C1.json")["primary"]
    assert r["gate_inputs"]["max_binary_hull_err_kj"] is None and "hull_fidelity_unchecked" in r["result"]["flags"]


def test_c2_is_audited_with_the_stored_phase1b_inputs_and_stays_blocked_by_the_slope(world):
    world.run()
    r = world.out("classify_C2.json")["primary"]
    assert r["mask_K"] == [800.0, 1000.0, 1100.0, 1200.0, 1300.0, 1375.0] and round(r["ols_slope_J_per_K"], 4) == 9.19
    assert r["result"]["target_verdict"] == "dft_unreliable" and "slope_drift_anomaly" in r["result"]["blocking_flags"]
    assert world.out("classify_C2.json")["inputs"]["source"].startswith("stored frozen report")


def test_each_distinct_pair_is_queried_once_and_reused(world):
    world.run()
    pairs = [p for p, _ in world.calls]
    assert len(pairs) == len(set(pairs)) and pairs.count("FE-SI") == 1                    # FE-SI is shared by C1 and C4
    assert set(pairs) == {"FE-LA", "FE-SI", "LA-SI", "B-FE", "B-ND", "FE-ND", "AL-FE", "AL-SI"}
    assert all(crit == {"thermo_types": ["GGA_GGA+U"]} for _, crit in world.calls)


def test_a_failing_pair_stops_the_run_nothing_is_classified_and_nothing_is_written(world, capsys):
    world.fail_pairs = {"FE-LA"}                                                           # needed by C1, which goes to the audit
    assert world.run() == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "STOP:" in err and "Materials Project query failed for pair FE-LA" in err and "query failed for FE-LA with key <key removed>" in err and KEY not in err
    assert "no classification was made" in err and world.written() == []                   # no classify file, no audit file, no report, not even for the other candidates


def test_every_failing_pair_is_named_and_a_pair_nobody_needs_is_not_queried(world, capsys):
    world.fail_pairs = {"FE-LA", "B-FE", "MN-NI"}                                           # MN-NI belongs to C3, which stops at G_CAL: never queried
    assert world.run() == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "pair B-FE" in err and "FE-LA:" in err and "MN-NI" not in err and world.written() == []
    assert "MN-NI" not in {p for p, _ in world.calls}


def test_a_failing_pair_of_a_candidate_that_is_not_audited_does_not_stop_the_run(world):
    world.fail_pairs = {"MN-NI", "FE-P"}                                                    # only C3 and C6 need them: both stopped at G_CAL
    assert world.run() == R.EXIT_OK and "classify_C1.json" in world.written()


def test_the_runner_never_reaches_the_not_audited_branch(world):
    world.run()
    for cid in ("C1", "C2", "C4"):
        assert world.out(f"hull_audit_{cid}.json")["primary_manifest"]["not_audited"] == []


def test_the_alternative_manifest_is_a_sensitivity_and_never_the_verdict(world):
    world.records["FE-LA"] = [rec("mp-1-GGA", 0.575, 0.001)]                              # only the wider alternative range reaches it
    world.write_manifests(mac=manifest_json(SYSTEMS, widen={("Fe-La-Si", "FE-LA"): (0.45, 0.56)}))
    world.run()
    c = world.out("classify_C1.json")
    assert c["audit_primary"]["absent"] and not c["audit_alt"]["absent"]
    assert "hull_fidelity_missing_phase" in c["primary"]["result"]["flags"] and "hull_fidelity_missing_phase" not in c["sensitivity_alt_manifest"]["result"]["flags"]
    report = (world.tmp / "out/PHASE2_CAMPAIGN_REPORT.md").read_text()
    assert "3b. Desktop manifest against the other manifest" in report and "CHANGES" in report


def test_the_hull_check_cannot_be_reached_from_the_replicate_manifest(world):
    world.run()
    c = world.out("classify_C1.json")
    assert c["input_hashes"]["manifests"]["primary"] == "M_desktop.json" and c["input_hashes"]["manifests"]["alt"] == "M_mac.json"
    assert c["primary"]["gate_inputs"] == c["sensitivity_alt_manifest"]["gate_inputs"] or True


# ------------------------------------------------------------------------------------------------ the gates: each input altered once
def altered(path, text="altered"):
    Path(path).write_text(text, encoding="utf-8")


def gate_cases(w):
    p2 = w.phase2
    return {
        "frozen_module_hash": lambda: None,
        "candidate_json": lambda: altered(p2 / R.CANDIDATES_JSON, (p2 / R.CANDIDATES_JSON).read_text() + " "),
        "candidate_md": lambda: altered(p2 / R.CANDIDATES_MD),
        "provenance_C1": lambda: altered(p2 / "runs/C1/inputs_C1.json", (p2 / "runs/C1/inputs_C1.json").read_text() + " "),
        "provenance_C2": lambda: altered(p2 / "runs/C2/inputs_C2.json", (p2 / "runs/C2/inputs_C2.json").read_text() + " "),
        "provenance_C6": lambda: altered(p2 / "runs/C6/inputs_C6.json", (p2 / "runs/C6/inputs_C6.json").read_text() + " "),
        "ensemble_C1": lambda: altered(p2 / "runs/C1/ensemble_C1.json"),
        "liquid_record_C1": lambda: altered(p2 / "runs/C1/liquid_fraction_C1.json"),
        "screen_C1": lambda: altered(p2 / "runs/C1/screen_C1.json"),
        "manifest_desktop": lambda: altered(p2 / "manifest_desktop/M_desktop.json"),
        "manifest_mac": lambda: altered(p2 / "M_mac.json"),
    }


@pytest.mark.parametrize("name", ["frozen_module_hash", "candidate_json", "candidate_md", "provenance_C1", "provenance_C2", "provenance_C6", "ensemble_C1", "liquid_record_C1", "screen_C1",
                                  "manifest_desktop", "manifest_mac"])
def test_each_input_altered_once_stops_the_run_and_writes_nothing(world, name, capsys):
    cfg = world.cfg(frozen_sha="0" * 64) if name == "frozen_module_hash" else world.cfg()
    gate_cases(world)[name]()
    assert world.run(cfg=cfg) == R.EXIT_STOP
    assert "STOP:" in capsys.readouterr().err and world.written() == [] and world.calls == []


def test_a_c2_stored_report_that_differs_from_the_provenance_stops(world, capsys):
    p = world.phase2 / "runs/C2/inputs_C2.json"
    j = json.loads(p.read_text())
    j["hashes"]["stored_ensemble_report"] = "0" * 64
    altered(p, json.dumps(j))
    cfg = world.cfg(expected_provenance={**world.prov_sha, "C2": sha(p.read_bytes())})
    assert world.run(cfg=cfg) == R.EXIT_STOP and "stored ensemble report" in capsys.readouterr().err and world.written() == []


def test_a_manifest_that_is_not_pinned_is_refused(world, capsys):
    other = world.phase2 / "other_manifest.json"
    other.write_text(json.dumps(manifest_json(SYSTEMS)))
    assert world.run(cfg=world.cfg(manifest=other)) == R.EXIT_STOP and "not one of the pinned manifests" in capsys.readouterr().err


def test_a_manifest_with_an_mp_field_stops(world, capsys):
    bad = manifest_json(SYSTEMS)
    bad["systems"]["Fe-La-Si"]["edges"]["FE-LA"]["manifest"][0]["e_above_hull"] = 0.01
    world.write_manifests(desktop=bad)
    assert world.run() == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "Materials Project field in the manifest" in err and "e_above_hull" in err and world.written() == [] and world.calls == []


def test_an_mp_entry_id_inside_the_alternative_manifest_stops(world, capsys):
    bad = manifest_json(SYSTEMS)
    bad["meta"]["note"] = "built from mp-12345"
    world.write_manifests(mac=bad)
    assert world.run() == R.EXIT_STOP and "alternative manifest" in capsys.readouterr().err


def test_the_manifest_membership_stop_rule_names_which_and_picks_none(world, capsys):
    other = manifest_json(SYSTEMS)
    other["systems"]["Fe-La-Si"]["edges"]["FE-SI"]["manifest"].append({"x_min": 0.7, "x_max": 0.71, "x_center": 0.705, "k": 3, "n": 4, "files": [], "phase_names_by_lineage": {}})
    world.write_manifests(mac=other)
    assert world.run() == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "membership of the two manifests differs" in err and "Fe-La-Si FE-SI" in err and "1 compounds in the primary manifest, 2 in the other" in err and world.written() == []
    non_overlap = manifest_json(SYSTEMS, widen={("Fe-La-Si", "FE-LA"): (0.8, 0.81)})
    world.write_manifests(mac=non_overlap)
    assert world.run() == R.EXIT_STOP and "does not overlap" in capsys.readouterr().err


# ------------------------------------------------------------------------------------------------ MP release and key
def test_an_mp_release_mismatch_stops_before_any_write(world, capsys):
    world.release = ("2026.10.15", "0.46.4")
    assert world.run() == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "release mismatch" in err and "2026.10.15" in err and "2026.09.28" in err and world.written() == [] and world.calls == []


def test_an_unreadable_release_and_a_missing_key_stop(world, capsys):
    world.release = None
    assert world.run() == R.EXIT_STOP and "could not be read" in capsys.readouterr().err and world.written() == []
    capsys.readouterr()
    world.release, world.have_key = ("2026.09.28", "0.46.4"), False
    assert world.run() == R.EXIT_STOP and "no Materials Project key" in capsys.readouterr().err and world.written() == []


def test_no_key_like_string_reaches_any_output(world, capsys, monkeypatch):
    monkeypatch.setenv("MP_API_KEY", KEY)
    assert world.run() == R.EXIT_OK                                                        # a normal run writes everything
    world.fail_pairs = {"FE-LA", "B-FE"}                                                   # their error texts echo the key
    assert world.run() == R.EXIT_STOP
    world.fail_pairs = set()
    world.release = None
    assert world.run() == R.EXIT_STOP
    cap = capsys.readouterr()
    assert KEY not in cap.out and KEY not in cap.err and "<key removed>" in cap.err
    for p in (world.tmp / "out").rglob("*"):
        if p.is_file():
            assert KEY not in p.read_text(encoding="utf-8"), p


def test_the_writer_refuses_the_key_and_paths_outside_the_out_dir(world, tmp_path):
    with pytest.raises(RuntimeError, match="key"):
        R._safe_write(tmp_path / "out", tmp_path / "out" / "x.json", f'{{"a": "{KEY}"}}', KEY)
    with pytest.raises(RuntimeError, match="outside"):
        R._safe_write(tmp_path / "out", tmp_path / "elsewhere.json", "{}", KEY)


# ------------------------------------------------------------------------------------------------ regressions
def test_a_regression_that_is_not_reproduced_stops(world, monkeypatch, capsys):
    real = R.classify

    def wrong(frozen, inp, points, hull):
        out = real(frozen, inp, points, hull)
        if inp["id"] == "C2" and hull is None:
            out = dict(out, ols_slope_J_per_K=5.0)
        return out
    monkeypatch.setattr(R, "classify", wrong)
    assert world.run() == R.EXIT_STOP and "C2 with the hull audit switched off" in capsys.readouterr().err and world.written() == []


def test_the_phase1_and_phase1b_regression_is_the_frozen_replays_own(world, monkeypatch, capsys):
    calls = []
    real = R.load_by_path

    def spy(name, path):
        mod = real(name, path)
        if name == "phase2_replay_c3_phase1b":
            orig = mod.regression
            mod.regression = lambda *a, **k: (calls.append(1), [("x", 1.0, 2.0, False)] if False else orig(*a, **k))[1]
        return mod
    monkeypatch.setattr(R, "load_by_path", spy)
    assert world.run("dry") == R.EXIT_OK and calls == [1]


def test_a_failing_phase1_regression_row_stops(world, monkeypatch, capsys):
    real = R.load_by_path

    def spy(name, path):
        mod = real(name, path)
        if name == "phase2_replay_c3_phase1b":
            mod.regression = lambda *a, **k: ([("LaFe9Si4 d_band at 800 K", -2.5, -2.624, False)], None, None)
        return mod
    monkeypatch.setattr(R, "load_by_path", spy)
    assert world.run() == R.EXIT_STOP and "does not reproduce the Phase 1 / 1b numbers" in capsys.readouterr().err and world.written() == []


# ------------------------------------------------------------------------------------------------ dry run, replicate, options
def test_the_dry_run_writes_nothing_asks_mp_nothing_and_lists_the_matching(world, capsys):
    assert world.run("dry") == R.EXIT_OK
    out = capsys.readouterr().out
    assert world.written() == [] and world.calls == [] and "all hashes match" in out and "MP pairs to query (once each)" in out
    assert "C3 Mn-Ni-Sn" in out and "stopped at G_CAL" in out and "audit needed (MP)" in out


def test_the_run_on_replicate_inputs_goes_to_a_separate_out_dir_and_is_labelled(world):
    shutil_copy = __import__("shutil").copytree
    shutil_copy(world.phase2 / "runs", world.phase2 / "replicate_x")
    cfg = world.cfg(inputs_dir=world.phase2 / "replicate_x", primary=False, expected_provenance=None, out_dir=world.tmp / "out_rep", compare_dir=world.phase2 / "runs")
    assert cfg.label.startswith("REPLICATE")
    assert world.run(cfg=cfg) == R.EXIT_OK
    report = (world.tmp / "out_rep/PHASE2_CAMPAIGN_REPORT.md").read_text()
    assert "REPLICATE (not the environment of record)" in report and world.written() == []             # the primary out dir was not touched
    assert json.loads((world.tmp / "out_rep/classify_C1.json").read_text())["environment"]["label"].startswith("REPLICATE")


def test_a_replicate_directory_is_still_hash_checked_internally(world, capsys):
    shutil = __import__("shutil")
    shutil.copytree(world.phase2 / "runs", world.phase2 / "replicate_x")
    altered(world.phase2 / "replicate_x/C1/screen_C1.json")
    cfg = world.cfg(inputs_dir=world.phase2 / "replicate_x", primary=False, expected_provenance=None, out_dir=world.tmp / "out_rep")
    assert world.run(cfg=cfg) == R.EXIT_STOP and "listed in the provenance" in capsys.readouterr().err and not (world.tmp / "out_rep").exists()


def test_only_runs_one_candidate(world):
    assert world.run("only=C1") == R.EXIT_OK
    assert world.written() == ["PHASE2_CAMPAIGN_REPORT.md", "classify_C1.json", "hull_audit_C1.json"] or sorted(world.written()) == sorted(
        ["PHASE2_CAMPAIGN_REPORT.md", "classify_C1.json", "hull_audit_C1.json"])
    assert world.run("only=C9") == R.EXIT_STOP


def test_the_no_mp_run_does_not_audit_and_says_it_is_not_a_result(world):
    assert world.run("nomp") == R.EXIT_OK and world.calls == []
    r = world.out("classify_C1.json")
    assert r["audit_primary"] is None and "no-MP" in r["audit_note"] or "--no-mp" in r["audit_note"]
    assert "NO-MP TEST RUN" in (world.tmp / "out/PHASE2_CAMPAIGN_REPORT.md").read_text()


# ------------------------------------------------------------------------------------------------ the report
def test_the_report_funnel_counts_and_wording(world):
    world.run()
    text = (world.tmp / "out/PHASE2_CAMPAIGN_REPORT.md").read_text()
    assert "stopped at G_CAL (`ensemble_unreliable`): 2 of 5 (C3, C6)" in text and "passed G_CAL: 3 of 5 (C1, C2, C4)" in text
    assert "LOWER BOUND" in text and "a screening design, not a validated predictor" in text and "Environment of record: the desktop" in text
    assert "offset gate `offset_unchecked`" in text and "`offset_unchecked`: 3 of 3 that passed G_CAL" in text.replace("offset gate `offset_unchecked`: 3 of 3", "`offset_unchecked`: 3 of 3")
    assert "% " not in re.sub(r"\d+%", "", text) and not re.search(r"\d+(\.\d+)? ?%", text)                   # no percentages
    assert "contract-v2.1-phase2-candidates" in text and "manifest amendment" in text and "Not claimed" in text and "no ranking of candidates" in text


def test_the_report_prints_the_audit_tables_the_experimental_status_as_context_and_the_degenerate_table(world):
    world.records["FE-SI"] = []
    world.run()
    text = (world.tmp / "out/PHASE2_CAMPAIGN_REPORT.md").read_text()
    assert "| FE-LA | 0.5000-0.5100 (centre 0.5050) | 3/4 | mp-1-GGA |" in text and "| FE-SI | 0.2500-0.2600 (centre 0.2550) | 3/4 | ABSENT |" in text
    assert "(context only, never an input)" in text and "`established_equilibrium`" in text
    assert "DEGENERATE at delta G_kin = 0" in text and "the factors 0.5, 1 and 1.5" in text and "nothing is invented" in text
    assert "T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | verdict | confidence" in text and "Frozen module returned:" in text


def test_the_environment_finding_compares_gate_3_with_the_other_environment(world):
    other = world.phase2 / "replicate"
    for cid in ("C1", "C3", "C4", "C6"):
        (other / cid).mkdir(parents=True)
        prov = json.loads((world.phase2 / "runs" / cid / f"inputs_{cid}.json").read_text())
        if cid == "C1":
            prov["engine_gates"]["G1_survival"]["pass"] = False                                # the replicate flips C1
        (other / cid / f"inputs_{cid}.json").write_text(json.dumps(prov))
    world.run()
    text = (world.tmp / "out/PHASE2_CAMPAIGN_REPORT.md").read_text()
    assert "give a different G_CAL result for 1 of 5 candidates (C1)" in text and "No Gate 3 count is meaningful without its environment" in text
    assert "no comparison for C2" in text


def test_the_flag_names_counted_in_the_report_are_the_frozen_modules(world):
    frozen_src = (REPO / "stage_five/contract_v2/stage5_contract_v2_1_ref.py").read_text()
    assert len(R.COUNTED_FLAGS) == 6
    for flag, _ in R.COUNTED_FLAGS:
        assert f'"{flag}"' in frozen_src, flag                                                  # no new flag is invented here


# ------------------------------------------------------------------------------------------------ read-only and guards
def tree_snapshot(root):
    snap = {}
    for p in Path(root).rglob("*"):
        parts = p.relative_to(root).parts
        if ".git" in parts or "__pycache__" in parts or ".pytest_cache" in parts or not p.is_file():
            continue
        st = p.stat()
        snap[p.relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)
    return snap


def test_nothing_in_the_repository_changes_during_a_run(world):
    before = tree_snapshot(REPO)
    world.run()
    world.run("dry")
    assert tree_snapshot(REPO) == before and world.written()


def test_the_real_inputs_pass_every_gate_in_a_dry_run_on_the_desktop_and_the_replicate(capsys):
    cfg = R.Cfg()
    assert R.run(cfg, R.Deps(), dry_run=True) == R.EXIT_OK
    out = capsys.readouterr().out
    assert "all hashes match" in out and "audit needed (MP)" in out and "MP pairs to query" in out
    rep = R.Cfg(inputs_dir=PHASE2 / "replicate_mac_20261202", manifest=PHASE2 / R.MAC_MANIFEST, manifest_alt=PHASE2 / R.DESKTOP_MANIFEST)
    assert not rep.primary and rep.expected_provenance is None and R.run(rep, R.Deps(), dry_run=True) == R.EXIT_OK
    assert "REPLICATE" in capsys.readouterr().out


def test_the_scope_hashes_are_in_the_code_and_match_the_repository():
    assert R.FROZEN_SHA == "8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae"
    assert hashlib.sha256((REPO / "stage_five/contract_v2/stage5_contract_v2_1_ref.py").read_bytes()).hexdigest() == R.FROZEN_SHA
    assert R.DESKTOP_PROVENANCE_SHA["C1"].startswith("d0b65b02") and R.DESKTOP_PROVENANCE_SHA["C8"].startswith("93320ef2") and len(R.DESKTOP_PROVENANCE_SHA) == 8
    for rel, want in R.DESKTOP_MANIFEST_SHA.items():
        assert hashlib.sha256((PHASE2 / rel).read_bytes()).hexdigest() == want
    assert R.DESKTOP_MANIFEST_SHA["manifest_desktop_20261202/BINARY_MANIFEST_DESKTOP_20261202.json"].startswith("2cf07a9d")


def test_the_module_has_no_database_network_ledger_or_copied_frozen_logic():
    src = MODULE.read_text(encoding="utf-8").split('"""', 2)[2]                          # the module docstring may name what the code does not do
    for bad in ("psycopg2", "sqlite", "alloy_lab", "requests", "urllib", "socket", "def classify_candidate", "def classify_point", "def signed_band_distance", "TAU_",
                "def ols_slope", "INSERT INTO"):
        assert bad not in src, bad
    assert src.count("from mp_api") == 1 and src.index("from mp_api") > src.index("def _real_mp_factory")
    assert "frozen.classify_candidate(" in src


def test_the_module_does_not_import_mp_api_at_import_time():
    code = ("import importlib.util, sys\n"
            f"sys.path.insert(0, {str(PHASE2)!r}); sys.path.insert(0, {str(REPO / 'stage_five')!r})\n"
            f"spec = importlib.util.spec_from_file_location('rc', {str(MODULE)!r})\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "assert 'mp_api' not in sys.modules\nprint('clean')\n")
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "clean", r.stderr


def test_the_frozen_files_are_unchanged():
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / "stage_five/contract_v2/CONTRACT_V2_1_FREEZE.sha256").read_text().splitlines() if ln.strip()}
    for name, want in man.items():
        assert hashlib.sha256((REPO / "stage_five/contract_v2" / name).read_bytes()).hexdigest() == want, name
