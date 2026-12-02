"""Tests of run_inputs.py (Phase 2, step C7a): synthetic fixtures and mocks only.

No real TDB, no Materials Project key, no network, no equilibrium. The fixture "world" is a miniature repository in a temp folder (candidate file,
inventory, pins, stored C2 files, fake TDB files) plus fake engine / liquid-fraction / screen-builder objects that record how they are called.
Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/tests/test_run_inputs.py
"""
import copy
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
PHASE2 = HERE.parent
REPO = PHASE2.parents[2]
MODULE = PHASE2 / "run_inputs.py"
spec = importlib.util.spec_from_file_location("phase2_run_inputs", MODULE)
R = importlib.util.module_from_spec(spec)
sys.modules["phase2_run_inputs"] = R
spec.loader.exec_module(R)

KEY = "mp-SECRETKEY-0123456789abcdefABCDEF"
GRID = [800.0, 1000.0]


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ the world
class World:
    """A miniature repository: phase2 folder with the candidate JSON (3 candidates: C1 normal, C2 reused, C3 empty ensemble), md, freeze, inventory,
    pins, the frozen v2.1 files, the stored C2 files, and TDB files; plus fake engine / liquid / screen / MP objects that record their calls."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "repo"
        self.phase2 = self.root / "stage_five" / "contract_v2" / "phase2"
        self.v21 = self.root / "stage_five" / "contract_v2"
        self.tdb = tmp_path / "tdb"
        self.calls = SimpleNamespace(ensemble=[], liquid=[], screen=[], mp=[], audit=[])
        self.survivors = {"C1": 3, "C3": 0}
        self.fail_ensemble = set()
        self.fail_liquid = set()
        self.fail_screen = set()
        self.mp_release = ("2026.09.28", "0.46.4")
        self.have_key = True
        self.systems = {"Fe-La-Si": ["FE-LA", "FE-SI", "LA-SI"], "Mn-Ni-Sn": ["MN-NI", "MN-SN", "NI-SN"]}
        self._build()

    def w(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def _build(self):
        # TDB files and the inventory (per system: accepted files with sha256)
        cov = {}
        self.files = {}
        for system, labels in self.systems.items():
            cov[system] = {"error": None, "pairs": {}}
            for label in labels:
                name = f"{label.replace('-', '').title()}-12Aaa.tdb"
                p = self.w(self.tdb / name, f"tdb text {system} {label}")
                self.files.setdefault(system, {})[label] = [p]
                cov[system]["pairs"][label] = {"files": [{"file": name, "sha256": sha(p.read_bytes())}], "lineages": ["Aaa12"]}
        self.inventory = {"tdb": {"coverage": cov}}
        self.w(self.phase2 / R.INVENTORY_JSON, json.dumps(self.inventory))
        # stored C2 files
        self.w(self.root / "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json", '{"stored": "report"}')
        payload = {"summary": {}}
        rec = {"payload": payload, "payload_sha256": sha("payload"), "meta": {}}
        self.w(self.root / R.C2_RECORD_FILE, json.dumps(rec))
        self.w(self.root / R.C2_SISSO_FILE, '{"sisso": 1}')
        # frozen v2.1 files and their freeze list
        lines = []
        for n in ("Stage5_Contract_v2_1.md", "stage5_contract_v2_1_ref.py", "test_contract_v2_1.py"):
            p = self.w(self.v21 / n, f"frozen {n}")
            lines.append(f"{sha(p.read_bytes())}  {n}")
        self.w(self.v21 / R.FREEZE_V21, "\n".join(lines) + "\n")
        # pinned phase2 files
        pins = {}
        for n in ("INVENTORY_20261202.md", "BINARY_MANIFEST_20261202.md", "BINARY_MANIFEST_20261202.json"):
            pins[n] = sha(self.w(self.phase2 / n, f"pinned {n}").read_bytes())
        pins[R.INVENTORY_JSON] = sha((self.phase2 / R.INVENTORY_JSON).read_bytes())
        cands = [self.cand("C1", "Fe-La-Si", ["FE", "SI", "LA"], {"LA": 1, "FE": 9, "SI": 4}, "mp-1", "LaFe9Si4"),
                 dict(self.cand("C2", "B-Fe-Nd", ["FE", "ND", "B"], {"ND": 2, "FE": 14, "B": 1}, "mp-2", "Nd2Fe14B"), comp_mode="stored_report_reused_not_rerun",
                      stored_report={"file": "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json",
                                     "file_sha256": sha((self.root / "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json").read_bytes()), "spec_sha256": "316cc2db" + "0" * 56}),
                 self.cand("C3", "Mn-Ni-Sn", ["NI", "MN", "SN"], {"NI": 2, "MN": 1, "SN": 1}, "mp-3", "MnNi2Sn")]
        self.cand_json = {"file": "PHASE2_CANDIDATES_20261202", "mp_release": "2026.09.28", "mp_client": "mp_api 0.46.4", "thermo_types": ["GGA_GGA+U"], "pins": pins,
                          "candidates": cands,
                          "spec_rule": {"engine_rules_version": "rules-vX", "temperatures_K": GRID}}
        self.write_candidates()
        rec = self.root / R.C2_RECORD_FILE
        self.c2_expected = {"record_file_sha": sha(rec.read_bytes()), "record_payload_sha": sha("payload"), "sisso_sha": sha((self.root / R.C2_SISSO_FILE).read_bytes())}
        self.screen_mp_ids = {c["id"]: c["mp_id"] for c in cands}

    def cand(self, cid, system, order, stoich, mp_id, formula):
        return {"id": cid, "system": system, "formula": formula, "mp_id": mp_id, "sg": "Fm-3m", "atoms": 4, "e_hull": 0.01, "route": "equilibrium_anneal",
                "temperature_grid_K": GRID, "elements_priority_order": order, "stoichiometry": stoich, "comp_mode": "from_stoichiometry"}

    def write_candidates(self):
        j = self.w(self.phase2 / R.CANDIDATES_JSON, json.dumps(self.cand_json, indent=1))
        m = self.w(self.phase2 / R.CANDIDATES_MD, "candidate md")
        self.expected = {R.CANDIDATES_JSON: sha(j.read_bytes()), R.CANDIDATES_MD: sha(m.read_bytes())}
        self.w(self.phase2 / R.FREEZE_PHASE2, "\n".join(f"{v}  {k}" for k, v in self.expected.items()) + "\n")

    def cfg(self):
        return R.Cfg(self.root, self.phase2, self.phase2 / "runs", expected=self.expected, tdb_dir=self.tdb, c2_expected=self.c2_expected)

    # ---- fakes
    def deps(self):
        w = self

        def audit(elements, tdb_dir):
            w.calls.audit.append(list(elements))
            system = "-".join(sorted(e.title() for e in elements))
            return {label: list(files) for label, files in w.files[system].items()}, []

        def run_binary_ensemble(**kw):
            w.calls.ensemble.append(kw)
            cid = next(c["id"] for c in w.cand_json["candidates"] if [e.upper() for e in c["elements_priority_order"]] == [e.upper() for e in kw["elements"]])
            if cid in w.fail_ensemble:
                raise RuntimeError(f"ensemble crashed for {cid} using key {KEY}")
            n = w.survivors.get(cid, 2)
            return {"elements_priority_order": [e.upper() for e in kw["elements"]], "spec_sha256": engine.compute_spec_sha256(kw["elements"], kw["fractions"], kw["temperatures"]),
                    "target_composition": {"X": 1.0}, "gates": {"gate_passed": n > 0, "G1_survival": {"survived": n, "total": 4}, "G2_lineage_coverage": {"pass": n > 0}},
                    "combinations": [{"combo_id": f"k{i}", "survived": i < n, "thresholds_kJ": {"800.0": -1.0}} for i in range(4)]}

        engine = SimpleNamespace(ENGINE_RULES_VERSION="rules-vX", DEFAULT_TEMPS=list(GRID), audit_binary_candidates=audit, run_binary_ensemble=run_binary_ensemble,
                                 compute_spec_sha256=lambda els, fr, temps=None, *a: sha(json.dumps([[e.upper() for e in els], list(fr), list(temps or GRID)])),
                                 pycalphad=SimpleNamespace(__version__="0.11.2"))

        def evaluate_report(report, tdb_dir, **kw):
            w.calls.liquid.append(kw)
            cid = next(c["id"] for c in w.cand_json["candidates"] if [e.upper() for e in c["elements_priority_order"]] == report["elements_priority_order"])
            if cid in w.fail_liquid:
                raise RuntimeError(f"liquid crashed {KEY}")
            return {"partial": False, "combos_with_fallback": ["k0"], "dropped_phases": {"BCC_4SL": 8}, "drift_ok": True, "report_sha256": kw["report_sha256"]}

        liquid = SimpleNamespace(evaluate_report=evaluate_report, make_record=lambda p: {"payload": p, "payload_sha256": sha(json.dumps(p, sort_keys=True)), "meta": {}},
                                 exit_code=lambda p: 0, verify_record=lambda r: True)

        def screen_ternary(**kw):
            w.calls.screen.append(kw)
            formula = kw["formula"]
            cid = next(c["id"] for c in w.cand_json["candidates"] if R.formula_of(c) == formula)
            if cid in w.fail_screen:
                raise RuntimeError(f"MP failed with {KEY}")
            parts = re.findall(r"([A-Z][a-z]?)(\d+)", formula)                      # the builder's rule: descending amount, ties alphabetical
            order = [e.upper() for e, n in sorted(parts, key=lambda p: (-int(p[1]), p[0]))]
            ens = screen.run_binary_ensemble(elements=order, fractions=[1.0, 1.0, 1.0], temperatures=kw["temperatures"])
            mp = w.screen_mp_ids[cid]
            cands = [{"material_id": f"{mp}-GGA", "match_type": "exact_match", "delta_x": 0.0, "delta_x_euclid": 0.0, "e_above_hull_0K_eV_atom": 0.01, "spacegroup": "Fm-3m"},
                     {"material_id": "mp-999-GGA", "match_type": "exact_match", "delta_x": 0.0, "e_above_hull_0K_eV_atom": 0.2, "spacegroup": "P1"}]
            rows = [{"material_id": c["material_id"], "T_K": T, "dGf_sisso_kJ": -1.5 - T / 1000, "dGf_sisso_ser_kJ": -2.5, "threshold_p05_kJ": -3.0, "threshold_median_kJ": -2.0,
                     "threshold_p95_kJ": -1.0, "verdict": "x"} for c in cands for T in kw["temperatures"]]
            return {"input_formula": formula, "ensemble": ens, "sisso": {"match_type": "exact_match", "candidates": cands}, "comparison": rows, "windows": {}}

        screen = SimpleNamespace(run_binary_ensemble=lambda **kw: (_ for _ in ()).throw(AssertionError("the real ensemble function must be replaced")),
                                 screen_ternary=screen_ternary)
        display = SimpleNamespace(mp_base_id=lambda eid: re.match(r"^([A-Za-z]+-\d+)", str(eid)).group(1))

        def mp_release(key):
            w.calls.mp.append(key)
            if w.mp_release is None:
                raise RuntimeError(f"cannot connect with {key}")
            return w.mp_release

        def key():
            if not w.have_key:
                raise RuntimeError("MP_API_KEY not found")
            return KEY

        return R.Deps(engine=engine, liquid=liquid, screen=screen, mp_release=mp_release, key=key, display=display)

    def run(self, *argv):
        return R.main(list(argv), cfg=self.cfg(), deps=self.deps())

    def files_written(self):
        out = self.phase2 / "runs"
        return sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()) if out.exists() else []

    def prov(self, cid):
        return json.loads((self.phase2 / "runs" / cid / f"inputs_{cid}.json").read_text())


@pytest.fixture()
def world(tmp_path):
    return World(tmp_path)


def run_ok(world, *argv):
    return world.run("--tdb-dir", str(world.tdb), *argv)


# ------------------------------------------------------------------------------------------------ gate 1: every fixed input altered once
def altered(world, path, text="altered"):
    Path(path).write_text(text, encoding="utf-8")


GATE_CASES = {
    "candidate_json": lambda w: altered(w, w.phase2 / R.CANDIDATES_JSON, (w.phase2 / R.CANDIDATES_JSON).read_text() + " "),
    "candidate_md": lambda w: altered(w, w.phase2 / R.CANDIDATES_MD),
    "freeze_missing": lambda w: (w.phase2 / R.FREEZE_PHASE2).unlink(),
    "pinned_inventory_md": lambda w: altered(w, w.phase2 / "INVENTORY_20261202.md"),
    "pinned_inventory_json": lambda w: altered(w, w.phase2 / R.INVENTORY_JSON, json.dumps({"tdb": {"coverage": {}}})),
    "pinned_manifest_md": lambda w: altered(w, w.phase2 / "BINARY_MANIFEST_20261202.md"),
    "pinned_manifest_json": lambda w: altered(w, w.phase2 / "BINARY_MANIFEST_20261202.json"),
    "frozen_contract_file": lambda w: altered(w, w.v21 / "stage5_contract_v2_1_ref.py"),
    "c2_stored_report": lambda w: altered(w, w.root / "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json"),
    "c2_record_file": lambda w: altered(w, w.root / R.C2_RECORD_FILE, json.dumps({"payload": {}, "payload_sha256": "x"})),
    "c2_sisso": lambda w: altered(w, w.root / R.C2_SISSO_FILE),
}


@pytest.mark.parametrize("name", sorted(GATE_CASES))
def test_each_fixed_input_altered_once_stops_the_run_before_anything_is_written(world, name, capsys):
    GATE_CASES[name](world)
    assert run_ok(world) == R.EXIT_STOP
    assert world.files_written() == [] and "STOP: input gate" in capsys.readouterr().err
    assert world.calls.ensemble == [] and world.calls.mp == []                                # nothing ran, MP not even asked


def test_the_engine_rules_version_and_the_grid_are_gated(world, capsys):
    deps = world.deps()
    deps.engine.ENGINE_RULES_VERSION = "other"
    assert R.main(["--tdb-dir", str(world.tdb)], cfg=world.cfg(), deps=deps) == R.EXIT_STOP and "engine rules version" in capsys.readouterr().err
    deps = world.deps()
    deps.engine.DEFAULT_TEMPS = [800.0]
    assert R.main(["--tdb-dir", str(world.tdb)], cfg=world.cfg(), deps=deps) == R.EXIT_STOP and "DEFAULT_TEMPS" in capsys.readouterr().err
    assert world.files_written() == []


def test_the_candidate_file_alone_decides_a_changed_grid_in_the_json_is_caught(world, capsys):
    world.cand_json["candidates"][0]["temperature_grid_K"] = [800.0]
    world.write_candidates()
    assert run_ok(world) == R.EXIT_STOP and "temperature grid differs" in capsys.readouterr().err


def test_a_missing_input_file_is_a_gate_failure_not_a_crash(world, capsys):
    (world.phase2 / R.CANDIDATES_MD).unlink()
    assert run_ok(world) == R.EXIT_STOP and "missing" in capsys.readouterr().err


def test_an_unimportable_engine_stops(world, capsys):
    deps = world.deps()
    deps.engine, deps.engine_error = None, "ModuleNotFoundError: pycalphad"
    assert R.main([], cfg=world.cfg(), deps=deps) == R.EXIT_STOP and "not importable" in capsys.readouterr().err


# ------------------------------------------------------------------------------------------------ gate 2: TDB files against the inventory
def test_a_tdb_file_that_differs_from_the_inventory_stops_before_any_equilibrium(world, capsys):
    p = world.files["Fe-La-Si"]["FE-SI"][0]
    p.write_text("changed tdb text", encoding="utf-8")
    assert run_ok(world) == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "TDB gate" in err and "sha256 differs from the inventory" in err and world.calls.ensemble == [] and world.files_written() == []


def test_a_different_accepted_file_list_stops(world, capsys):
    extra = world.w(world.tdb / "FeSi-99Zzz.tdb", "another file")
    world.files["Fe-La-Si"]["FE-SI"].append(extra)
    assert run_ok(world) == R.EXIT_STOP and "the inventory lists" in capsys.readouterr().err and world.calls.ensemble == []


def test_the_tdb_gate_covers_every_selected_candidate_not_only_the_first(world, capsys):
    world.files["Mn-Ni-Sn"]["NI-SN"][0].write_text("changed", encoding="utf-8")
    assert run_ok(world) == R.EXIT_STOP and "C3" in capsys.readouterr().err and world.calls.ensemble == []
    capsys.readouterr()
    assert run_ok(world, "--only", "C1") == R.EXIT_OK                                         # C3 is not selected: its files are not the issue


def test_the_audit_uses_the_json_order(world):
    assert run_ok(world) == R.EXIT_OK
    assert ["FE", "SI", "LA"] in world.calls.audit and ["NI", "MN", "SN"] in world.calls.audit


# ------------------------------------------------------------------------------------------------ the MP release gate
def test_an_mp_release_mismatch_stops_before_any_write(world, capsys):
    world.mp_release = ("2026.10.15", "0.46.4")
    assert run_ok(world) == R.EXIT_STOP
    err = capsys.readouterr().err
    assert "release mismatch" in err and "2026.10.15" in err and "2026.09.28" in err and "the author decides" in err
    assert world.files_written() == [] and world.calls.ensemble == []


def test_the_release_is_compared_before_the_first_equilibrium(world):
    world.mp_release = ("other", "0.46.4")
    run_ok(world)
    assert world.calls.mp == [KEY] and world.calls.ensemble == []


def test_a_release_that_cannot_be_read_and_a_missing_key_stop(world, capsys):
    world.mp_release = None
    assert run_ok(world) == R.EXIT_STOP and "could not be read" in capsys.readouterr().err
    assert KEY not in capsys.readouterr().err and world.files_written() == []
    world.mp_release, world.have_key = ("2026.09.28", "0.46.4"), False
    assert run_ok(world) == R.EXIT_STOP and "no Materials Project key" in capsys.readouterr().err and world.files_written() == []


def test_a_different_client_version_is_recorded_not_a_stop(world, capsys):
    world.mp_release = ("2026.09.28", "0.50.0")
    assert run_ok(world, "--only", "C1") == R.EXIT_OK
    assert "differs from the candidate file" in capsys.readouterr().out and world.prov("C1")["versions"]["mp_client_version"] == "0.50.0"


# ------------------------------------------------------------------------------------------------ a normal candidate
def test_a_candidate_produces_ensemble_liquid_record_screen_and_provenance(world):
    assert run_ok(world, "--only", "C1") == R.EXIT_OK
    assert world.files_written() == ["C1/ensemble_C1.json", "C1/inputs_C1.json", "C1/liquid_fraction_C1.json", "C1/screen_C1.json"]
    p = world.prov("C1")
    assert p["outcome"] == "complete" and p["scope"] == "target" and p["candidate"] == "C1" and p["mp_id"] == "mp-1"
    assert p["counts"]["combinations"] == 4 and p["counts"]["survivors"] == 3 and p["counts"]["fallback_combinations"] == 1
    for name, key in (("ensemble_C1.json", "ensemble_report"), ("liquid_fraction_C1.json", "liquid_record_file"), ("screen_C1.json", "screen_file")):
        assert p["hashes"][key] == sha((world.phase2 / "runs/C1" / name).read_bytes())
    assert p["versions"] == {"engine_rules_version": "rules-vX", "pycalphad": "0.11.2", "mp_release": "2026.09.28", "mp_client_version": "0.46.4"}
    assert p["engine_gates"]["gate_passed"] is True and p["runtime_s"] is not None
    assert not ({"verdict", "flags", "class", "classification"} & set(p))                     # no verdict, no flag, no class


def test_the_engine_is_called_with_the_order_stoichiometry_and_grid_of_the_json(world):
    run_ok(world, "--only", "C1")
    kw = world.calls.ensemble[0]
    assert kw["elements"] == ["FE", "SI", "LA"] and kw["fractions"] == [9.0, 4.0, 1.0] and kw["temperatures"] == GRID and kw["workers"] == 4
    assert world.prov("C1")["spec_sha256"] == world.deps().engine.compute_spec_sha256(["FE", "SI", "LA"], [9.0, 4.0, 1.0], GRID)


def test_the_order_of_the_json_is_not_ignored(world):
    world.cand_json["candidates"][0]["elements_priority_order"] = ["LA", "FE", "SI"]
    world.write_candidates()
    run_ok(world, "--only", "C1")
    assert world.calls.ensemble[0]["elements"] == ["LA", "FE", "SI"] and world.calls.ensemble[0]["fractions"] == [1.0, 9.0, 4.0]
    p = world.prov("C1")
    assert p["steps"]["screen"]["status"] == "failed" and "order" in p["error"]                  # the screen builder would derive another order: refused, reported


def test_the_liquid_fraction_step_uses_the_fallback_and_the_report_hash(world):
    run_ok(world, "--only", "C1")
    kw = world.calls.liquid[0]
    assert kw["allow_fallback"] is True and kw["report_name"] == "ensemble_C1.json" and kw["report_sha256"] == world.prov("C1")["hashes"]["ensemble_report"]


def test_the_screen_builder_gets_the_computed_report_and_does_not_recompute_it(world):
    deps = world.deps()
    original = deps.screen.run_binary_ensemble
    assert R.main(["--tdb-dir", str(world.tdb), "--only", "C1"], cfg=world.cfg(), deps=deps) == R.EXIT_OK
    assert deps.screen.run_binary_ensemble is original                                       # restored afterwards, also after a failure (below)
    assert len(world.calls.screen) == 1 and len(world.calls.ensemble) == 1                    # the ensemble function ran once, not twice
    kw = world.calls.screen[0]
    assert kw["formula"] == "Fe9Si4La1" and kw["prototype_filter"] is None and kw["matched_threshold"] is False


def test_the_screen_builder_is_restored_even_when_it_fails(world):
    world.fail_screen.add("C1")
    deps = world.deps()
    original = deps.screen.run_binary_ensemble
    R.main(["--tdb-dir", str(world.tdb), "--only", "C1"], cfg=world.cfg(), deps=deps)
    assert deps.screen.run_binary_ensemble is original


def test_the_named_entry_is_selected_and_the_screen_file_has_the_required_fields(world):
    run_ok(world, "--only", "C1")
    s = json.loads((world.phase2 / "runs/C1/screen_C1.json").read_text())
    assert s["material_id"] == "mp-1-GGA" and s["entry_found"] is True and s["scope"] == "target" and s["delta_x"] == 0.0 and s["mp_release"] == "2026.09.28"
    assert s["e_above_hull_eV_atom"] == 0.01 and s["spacegroup"] == "Fm-3m" and s["atoms_in_candidate_file"] == 4
    assert [r["T_K"] for r in s["per_temperature"]] == GRID and all(r["material_id"] == "mp-1-GGA" for r in s["rows"])      # the other entry at the composition is not stored
    assert s["per_temperature"][0] == {"T_K": 800.0, "dGf_sisso_kJ": -2.3, "dGf_sisso_ser_kJ": -2.5, "threshold_p05_kJ": -3.0, "threshold_median_kJ": -2.0, "threshold_p95_kJ": -1.0}
    assert s["consistency_with_candidate_file"] == {"spacegroup_match": True, "e_hull_abs_diff": 0.0}


def test_a_named_entry_that_is_not_in_the_screen_is_a_result_with_scope_none(world):
    world.cand_json["candidates"][0]["mp_id"] = "mp-424242"
    world.write_candidates()
    run_ok(world, "--only", "C1")
    p = world.prov("C1")
    assert p["steps"]["screen"]["status"] == "mp_entry_not_found" and p["scope"] == "none" and p["outcome"] == "complete"


# ------------------------------------------------------------------------------------------------ C2 is never recomputed
def test_c2_is_referenced_by_hash_and_never_recomputed(world):
    assert run_ok(world, "--only", "C2") == R.EXIT_OK
    assert world.calls.ensemble == [] and world.calls.liquid == [] and world.calls.screen == []
    p = world.prov("C2")
    assert p["outcome"] == "reused_stored" and p["stored"]["stored_spec_sha256"].startswith("316cc2db") and p["spec_sha256"]
    assert p["hashes"]["stored_ensemble_report"] == sha((world.root / "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json").read_bytes())
    assert world.files_written() == ["C2/inputs_C2.json"]
    run_ok(world)
    assert not any(c["elements"][0] == "FE" and c["elements"][1] == "ND" for c in world.calls.ensemble)


def test_c2_is_not_part_of_the_tdb_gate(world):
    assert "B-Fe-Nd" not in world.inventory["tdb"]["coverage"]
    assert run_ok(world, "--only", "C2") == R.EXIT_OK


# ------------------------------------------------------------------------------------------------ empty ensemble, failures, isolation
def test_an_empty_ensemble_is_a_result_and_the_next_candidate_still_runs(world):
    assert run_ok(world) == R.EXIT_OK
    p = world.prov("C3")
    assert p["outcome"] == "no_survivors" and p["counts"]["survivors"] == 0 and p["steps"]["liquid_fraction"]["status"] == "skipped"
    assert p["steps"]["screen"]["status"] == "skipped" and "C3/liquid_fraction_C3.json" not in world.files_written() and "C3/screen_C3.json" not in world.files_written()
    assert world.prov("C1")["outcome"] == "complete"


def test_an_empty_ensemble_is_never_rerun_with_other_settings(world):
    run_ok(world)
    n = len(world.calls.ensemble)
    assert run_ok(world, "--resume") == R.EXIT_OK
    assert len(world.calls.ensemble) == n                                                      # C1 and C3 both skipped on resume
    run_ok(world, "--only", "C3")                                                              # without --resume the existing result is not overwritten
    assert len(world.calls.ensemble) == n


def test_one_failing_candidate_does_not_stop_the_others(world, capsys):
    world.fail_ensemble.add("C1")
    rc = run_ok(world)
    out = capsys.readouterr().out
    assert rc == R.EXIT_FAILED and world.prov("C1")["outcome"] == "failed" and "ensemble crashed" in world.prov("C1")["error"]
    assert world.prov("C3")["outcome"] == "no_survivors" and world.prov("C2")["outcome"] == "reused_stored"
    assert "C1: failed" in out and "Summary:" in out and "C3: no_survivors" in out


def test_a_failing_liquid_step_does_not_lose_the_ensemble_or_stop_the_screen(world):
    world.fail_liquid.add("C1")
    assert run_ok(world, "--only", "C1") == R.EXIT_FAILED
    p = world.prov("C1")
    assert p["outcome"] == "failed" and p["steps"]["liquid_fraction"]["status"] == "failed" and p["steps"]["screen"]["status"] == "ok"
    assert "C1/ensemble_C1.json" in world.files_written() and "C1/screen_C1.json" in world.files_written() and "C1/liquid_fraction_C1.json" not in world.files_written()


def test_a_failing_screen_is_recorded_per_step(world):
    world.fail_screen.add("C1")
    assert run_ok(world, "--only", "C1") == R.EXIT_FAILED
    p = world.prov("C1")
    assert p["steps"]["screen"]["status"] == "failed" and p["steps"]["liquid_fraction"]["status"] == "ok" and "MP failed" in p["error"]


def test_a_spec_hash_that_differs_from_the_engines_report_is_a_failure(world):
    deps = world.deps()
    real = deps.engine.run_binary_ensemble
    deps.engine.run_binary_ensemble = lambda **kw: dict(real(**kw), spec_sha256="0" * 64)
    assert R.main(["--tdb-dir", str(world.tdb), "--only", "C1"], cfg=world.cfg(), deps=deps) == R.EXIT_FAILED
    assert "different spec_sha256" in world.prov("C1")["error"]


# ------------------------------------------------------------------------------------------------ resume
def test_resume_skips_a_finished_candidate_whose_hashes_match(world, capsys):
    run_ok(world, "--only", "C1")
    n = len(world.calls.ensemble)
    assert run_ok(world, "--only", "C1", "--resume") == R.EXIT_OK
    assert len(world.calls.ensemble) == n and "C1: skipped (inputs file present and hashes match)" in capsys.readouterr().out


def test_without_resume_an_existing_result_is_not_overwritten(world, capsys):
    run_ok(world, "--only", "C1")
    before = (world.phase2 / "runs/C1/ensemble_C1.json").read_bytes()
    n = len(world.calls.ensemble)
    run_ok(world, "--only", "C1")
    assert len(world.calls.ensemble) == n and (world.phase2 / "runs/C1/ensemble_C1.json").read_bytes() == before and "use --resume" in capsys.readouterr().out


def test_resume_reruns_a_candidate_whose_file_was_altered_with_the_same_settings(world):
    run_ok(world, "--only", "C1")
    (world.phase2 / "runs/C1/ensemble_C1.json").write_text("{}")
    n = len(world.calls.ensemble)
    run_ok(world, "--only", "C1", "--resume")
    assert len(world.calls.ensemble) == n + 1 and world.calls.ensemble[-1] == world.calls.ensemble[0]


def test_resume_reruns_a_failed_candidate_with_the_same_settings(world):
    world.fail_ensemble.add("C1")
    run_ok(world, "--only", "C1")
    world.fail_ensemble.clear()
    assert run_ok(world, "--only", "C1", "--resume") == R.EXIT_OK
    assert world.prov("C1")["outcome"] == "complete" and world.calls.ensemble[0] == world.calls.ensemble[1]


def test_resume_reruns_when_the_spec_hash_differs(world):
    run_ok(world, "--only", "C1")
    p = world.phase2 / "runs/C1/inputs_C1.json"
    j = json.loads(p.read_text())
    j["spec_sha256"] = "0" * 64
    p.write_text(json.dumps(j))
    n = len(world.calls.ensemble)
    run_ok(world, "--only", "C1", "--resume")
    assert len(world.calls.ensemble) == n + 1


def test_resume_with_an_unreadable_inputs_file_reruns(world):
    run_ok(world, "--only", "C1")
    (world.phase2 / "runs/C1/inputs_C1.json").write_text("not json")
    n = len(world.calls.ensemble)
    run_ok(world, "--only", "C1", "--resume")
    assert len(world.calls.ensemble) == n + 1


# ------------------------------------------------------------------------------------------------ the key
def test_no_key_like_string_reaches_any_output(world, capsys, monkeypatch):
    monkeypatch.setenv("MP_API_KEY", KEY)
    world.fail_ensemble.add("C1")                                                              # its error text echoes the key
    world.fail_screen.add("C3")
    world.survivors["C3"] = 2
    run_ok(world)
    world.fail_ensemble.clear()
    run_ok(world, "--resume")
    cap = capsys.readouterr()
    assert KEY not in cap.out and KEY not in cap.err
    for p in (world.phase2 / "runs").rglob("*"):
        if p.is_file():
            assert KEY not in p.read_text(encoding="utf-8"), p
    assert "<key removed>" in (world.phase2 / "runs/C3/inputs_C3.json").read_text()


def test_the_stop_messages_do_not_contain_the_key(world, capsys):
    world.mp_release = None                                                                    # the fake error echoes the key
    run_ok(world)
    assert KEY not in capsys.readouterr().err


def test_safe_write_refuses_a_text_with_the_key_and_a_path_outside_the_output_root(world, tmp_path):
    cfg = world.cfg()
    with pytest.raises(RuntimeError, match="key"):
        R.safe_write(cfg, cfg.out_root / "C1" / "x.json", f'{{"a": "{KEY}"}}', KEY)
    with pytest.raises(RuntimeError, match="outside"):
        R.safe_write(cfg, tmp_path / "elsewhere.json", "{}", KEY)
    assert R.safe_write(cfg, cfg.out_root / "C1" / "ok.json", "{}", KEY) == sha("{}")


# ------------------------------------------------------------------------------------------------ dry run
def test_the_dry_run_writes_nothing_and_lists_spec_hash_combinations_and_an_estimate(world, capsys):
    assert run_ok(world, "--dry-run") == R.EXIT_OK
    out = capsys.readouterr().out
    assert world.files_written() == [] and world.calls.ensemble == [] and world.calls.mp == [] and world.calls.liquid == []
    spec1 = world.deps().engine.compute_spec_sha256(["FE", "SI", "LA"], [9.0, 4.0, 1.0], GRID)
    assert spec1[:12] in out and "ASSUMPTION" in out and re.search(r"C1\s+Fe-La-Si\s+\w+\s+1\s", out) and "stored report reused" in out and "C3" in out


def test_the_dry_run_stops_on_more_than_3000_combinations_or_over_12_hours(world, capsys):
    deps = world.deps()
    deps.engine.audit_binary_candidates = lambda els, d: ({"A-B": [Path("x")] * 3001, "A-C": [Path("y")], "B-C": [Path("z")]}, [])
    world.files = {k: v for k, v in world.files.items()}
    # the TDB gate would fail for fake paths: serve a gate-free audit by making the inventory agree
    dry = R.dry_run
    cfg = world.cfg()
    real_gate = R.check_tdb
    R.check_tdb = lambda cfg_, cands, deps_, tdb: {c["id"]: ({}, 3001) for c in cands if c["id"] != "C2"}
    try:
        assert dry(cfg, R.select(R.load_candidates(cfg), None), deps, world.tdb, 4, 6.0) == R.EXIT_LIMITS
        assert "STOP: more than 3000 combinations" in capsys.readouterr().out
        R.check_tdb = lambda cfg_, cands, deps_, tdb: {c["id"]: ({}, 100) for c in cands if c["id"] != "C2"}
        assert dry(cfg, R.select(R.load_candidates(cfg), None), deps, world.tdb, 1, 3600.0 * 0.2) == R.EXIT_LIMITS          # 100 x 0.2 h = 20 h
        assert dry(cfg, R.select(R.load_candidates(cfg), None), deps, world.tdb, 4, 6.0) == R.EXIT_OK
    finally:
        R.check_tdb = real_gate


def test_the_dry_run_also_runs_the_gates(world, capsys):
    altered(world, world.phase2 / R.CANDIDATES_MD)
    assert run_ok(world, "--dry-run") == R.EXIT_STOP
    world2 = world
    world2.files["Fe-La-Si"]["FE-SI"][0].write_text("changed")
    (world.phase2 / R.CANDIDATES_MD).write_text("candidate md")
    assert run_ok(world, "--dry-run") == R.EXIT_STOP and "TDB gate" in capsys.readouterr().err


# ------------------------------------------------------------------------------------------------ arguments
def test_unknown_candidate_and_bad_arguments_exit_2(world):
    for argv in (["--only", "C9"], ["--workers", "0"], ["--sec-per-combination", "0"], ["--bogus"]):
        with pytest.raises(SystemExit) as e:
            run_ok(world, *argv)
        assert e.value.code == 2


def test_workers_are_passed_on(world):
    run_ok(world, "--only", "C1", "--workers", "7")
    assert world.calls.ensemble[0]["workers"] == 7 and world.calls.liquid[0]["workers"] == 7


# ------------------------------------------------------------------------------------------------ the repository, read-only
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
    run_ok(world)
    run_ok(world, "--dry-run")
    assert tree_snapshot(REPO) == before and world.files_written()                             # outputs went only under the (temp) output root


def test_the_real_candidate_inputs_pass_the_gate_with_the_real_engine():
    pytest.importorskip("pycalphad")
    pytest.importorskip("pymatgen")                                  # Deps.real() also imports the screen builder
    deps = R.Deps.real()
    assert deps.engine_error is None
    assert R.check_inputs(R.Cfg.default(), deps) == []


def test_the_fixed_hashes_are_those_of_the_scope_and_of_the_repository_files():
    assert R.EXPECTED_CANDIDATES == {"PHASE2_CANDIDATES_20261202.json": "a37cf448ee39b8726bccc1d2811f4219720e70f193f6a4c9fb8a6305e17f29a2",
                                     "PHASE2_CANDIDATES_20261202.md": "4fe0e291fa0670eaf5cba03b872fc5175ac5aee5c37b717fc8149085f820c9bc"}
    for name, want in R.EXPECTED_CANDIDATES.items():
        assert hashlib.sha256((PHASE2 / name).read_bytes()).hexdigest() == want
    assert hashlib.sha256((REPO / R.C2_RECORD_FILE).read_bytes()).hexdigest() == R.C2_RECORD_FILE_SHA
    assert hashlib.sha256((REPO / R.C2_SISSO_FILE).read_bytes()).hexdigest() == R.C2_SISSO_SHA
    assert json.loads((REPO / R.C2_RECORD_FILE).read_text())["payload_sha256"] == R.C2_RECORD_PAYLOAD_SHA


def test_the_real_candidate_file_is_the_only_source_of_candidates(world):
    src = MODULE.read_text(encoding="utf-8").replace("liquid_fraction_B-Fe-Nd_Nd2Fe14B.json", "")        # the one stored C2 file name is a pin, not a candidate
    for bad in ("Nd2Fe14B", "LaFe9Si4", "MnNi2Sn", "mp-662529", "mp-5182", "mp-20440"):
        assert bad not in src, bad
    assert "2026.09.28" not in src                                                              # the MP release comes from the JSON only


def test_the_module_does_not_import_mp_api_and_uses_it_only_in_the_release_check():
    code = ("import importlib.util, sys\n"
            f"spec = importlib.util.spec_from_file_location('ri', {str(MODULE)!r})\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "assert 'mp_api' not in sys.modules, 'mp_api imported at import time'\nprint('clean')\n")
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "clean", r.stderr
    src = MODULE.read_text(encoding="utf-8")
    assert src.count("from mp_api") == 1 and src.index("from mp_api") > src.index("def _real_mp_release") and "MPRester(" in src
    assert "get_entries_in_chemsys" not in src and src.count("MPRester") == 2                       # the entries come only through the screening path


def test_no_database_no_network_no_verdict_code_in_the_module():
    src = MODULE.read_text(encoding="utf-8")
    for bad in ("psycopg2", "sqlite", "alloy_lab", "requests", "urllib", "socket", "classify_candidate", "GateInputs", "TempPoint", "stage5_contract_v2_1_ref"):
        assert bad not in src, bad


def test_no_engine_or_screening_logic_is_copied():
    src = MODULE.read_text(encoding="utf-8")
    for name in ("def audit_binary_candidates", "def run_binary_ensemble", "def compute_spec_sha256", "def evaluate_report", "def screen_ternary",
                 "def predict_sisso_formation_gibbs", "def make_record", "def _resolve_mp_api_key"):
        assert name not in src
    assert "deps.engine.audit_binary_candidates" in src and "deps.liquid.evaluate_report" in src and "st.screen_ternary" in src


def test_the_frozen_files_are_unchanged():
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / "stage_five/contract_v2/CONTRACT_V2_1_FREEZE.sha256").read_text().splitlines() if ln.strip()}
    for name, want in man.items():
        assert hashlib.sha256((REPO / "stage_five/contract_v2" / name).read_bytes()).hexdigest() == want, name


# ---- the REAL screen builder (screen_ternary + dft_sisso_predictor) with synthetic Materials Project entries and a stored ensemble report
def test_the_real_screen_builder_runs_on_the_given_report_with_synthetic_mp_entries(monkeypatch):
    pytest.importorskip("pycalphad")
    pytest.importorskip("pymatgen")
    import dft_sisso_predictor as P
    import display_flags
    import screen_ternary as ST
    from pymatgen.entries.computed_entries import ComputedEntry
    report = json.loads((REPO / "stage_five/results/ensemble_Fe-La-Si_La7.1Fe82.1Si10.8.json").read_text())
    entries = [ComputedEntry("Fe", 0.0, entry_id="mp-13"), ComputedEntry("La", 0.0, entry_id="mp-26"), ComputedEntry("Si", 0.0, entry_id="mp-149"),
               ComputedEntry("La1Fe9Si4", -2.0 * 14, entry_id="mp-662529-GGA"), ComputedEntry("La2Fe18Si8", -1.5 * 28, entry_id="mp-77777-GGA")]
    temps = [800.0, 1000.0]

    def fake_predict(formula, temperatures, **kw):
        return P.sisso_report_from_entries(formula, entries, temperatures, kw.get("include_subsystems", False), None if not kw.get("nearest_prototype", True) else kw["prototype_filter"])

    def fake_attach(pd0, candidates, temperatures):
        for c in candidates.values():
            for T in temperatures:
                c["dGf_sisso_kJ_mol_atom"][str(float(T))] = -40.0 - T / 100.0

    monkeypatch.setattr(ST, "predict_sisso_formation_gibbs", fake_predict)
    monkeypatch.setattr(P, "attach_sisso_energies", fake_attach)
    deps = R.Deps(screen=ST, display=display_flags)
    c = {"id": "C1", "mp_id": "mp-662529", "elements_priority_order": ["FE", "SI", "LA"], "stoichiometry": {"LA": 1, "FE": 9, "SI": 4}, "temperature_grid_K": temps,
         "sg": None, "atoms": 28, "e_hull": None}
    original = ST.run_binary_ensemble
    out = R.screen_for(c, report, deps, "2026.09.28", None, 1, KEY)
    assert ST.run_binary_ensemble is original
    assert out["entry_found"] and out["material_id"] == "mp-662529-GGA" and out["scope"] == "target" and out["delta_x"] == 0.0
    assert [r["T_K"] for r in out["per_temperature"]] == temps and all(r["dGf_sisso_kJ"] == -40.0 - r["T_K"] / 100.0 for r in out["per_temperature"])
    assert all(r["threshold_p05_kJ"] is not None and r["threshold_median_kJ"] is not None for r in out["per_temperature"])
    assert all(r["material_id"] == "mp-662529-GGA" for r in out["rows"])                      # the other entry at the same composition is not stored
    c2 = dict(c, mp_id="mp-31415")
    assert R.screen_for(c2, report, deps, "2026.09.28", None, 1, KEY)["entry_found"] is False
    wrong = dict(c, elements_priority_order=["LA", "FE", "SI"])
    with pytest.raises(RuntimeError, match="order"):
        R.screen_for(wrong, report, deps, "2026.09.28", None, 1, KEY)
