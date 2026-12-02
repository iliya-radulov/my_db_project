#!/usr/bin/env python3
"""Contract v2.1 Phase 2, step C7a: the per-candidate INPUTS runner (no classification, no verdict, no flag, no class).

  python -I -B stage_five/contract_v2/phase2/run_inputs.py --dry-run [--only C3] [--workers N]
  python -I -B stage_five/contract_v2/phase2/run_inputs.py [--only C3] [--resume] [--workers N] [--tdb-dir DIR]

For the 8 frozen Phase 2 candidates (`PHASE2_CANDIDATES_20261202.json`) it produces the inputs the frozen contract needs: the CALPHAD ensemble
report (Gate 3), the hashed liquid-fraction record and the SISSO screen of the Materials Project entry named in the JSON. It runs on the author's
desktop (TDB folder and Materials Project key are local); this repository's tests use synthetic fixtures and mocks only.

* Everything about a candidate (order, stoichiometry, grid, MP id, MP release) is read from the JSON and from nothing else. Every fixed input is
  hash-checked first; any mismatch stops the run before anything is written. Before any equilibrium the TDB files the engine would load for each
  candidate are hashed against `INVENTORY_20261202.json`; the Materials Project release is compared with the JSON before the first write.
* The engine, liquid-fraction and screening code is IMPORTED (`general_ensemble`, `liquid_fraction`, `screen_ternary`, `dft_sisso_predictor`):
  nothing is copied and no existing file is edited. The screen builder is given the already computed (and hash-checked) ensemble report instead of
  recomputing it (see `screen_for`).
* C2 is never recomputed: its stored frozen report, liquid-fraction record and `ndfeb_sisso.json` are hash-checked and referenced.
* A failing gate or an empty ensemble is a RESULT and is never rerun with other settings; a software fault may be fixed and the candidate rerun
  (`--resume`). One failing candidate does not stop the others. The MP key is never printed, logged or stored.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STAGE5 = REPO / "stage_five"
for _p in (REPO, STAGE5):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

CANDIDATES_JSON = "PHASE2_CANDIDATES_20261202.json"
CANDIDATES_MD = "PHASE2_CANDIDATES_20261202.md"
EXPECTED_CANDIDATES = {CANDIDATES_JSON: "a37cf448ee39b8726bccc1d2811f4219720e70f193f6a4c9fb8a6305e17f29a2",
                       CANDIDATES_MD: "4fe0e291fa0670eaf5cba03b872fc5175ac5aee5c37b717fc8149085f820c9bc"}
FREEZE_PHASE2 = "PHASE2_CANDIDATES_FREEZE.sha256"
INVENTORY_JSON = "INVENTORY_20261202.json"
FREEZE_V21 = "CONTRACT_V2_1_FREEZE.sha256"
# C2 is reused, not recomputed (the same files and hashes as Phase 1b)
C2_RECORD_FILE = "stage_five/records/liquid_fraction_B-Fe-Nd_Nd2Fe14B.json"
C2_RECORD_FILE_SHA = "6aa4023c60a25ad0ed28e08cc006e3c45f5000fcaa6d62c3a74cbd421f68ce6d"
C2_RECORD_PAYLOAD_SHA = "6b7d036759fc7b9601617cf7b2a1b51c697599ca43ca5048f28272677f5239a7"
C2_SISSO_FILE = "stage_five/ndfeb_sisso.json"
C2_SISSO_SHA = "b063d6515f60b49225c14db3b7729449e99b3937a90f2c510fbb068259f2652b"
MAX_COMBINATIONS = 3000          # the scope's stop list
MAX_HOURS = 12.0
DEFAULT_SEC_PER_COMBINATION = 6.0  # ASSUMPTION for the dry-run estimate only (no timing exists in the repository); set --sec-per-combination
TARGET_DELTA_X = 5e-4            # contract: scope "target" = exact match with delta_x <= 5e-4
EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_STOP, EXIT_LIMITS = 0, 1, 2, 3, 4


class Stop(Exception):
    """A gate that stops the whole run before anything is written."""


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scrub(text, key) -> str:
    """`text` with the key removed (an API error could echo it) and cut to 300 characters."""
    text = str(text)
    if key:
        text = text.replace(str(key), "<key removed>")
    return text[:300]


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n"


# ------------------------------------------------------------------------------------------------ configuration (paths and expected hashes)
class Cfg:
    """Where the fixed inputs are. `Cfg.default()` is the repository; tests build one over synthetic files."""

    def __init__(self, repo: Path, phase2: Path, out_root: Path, expected=None, tdb_dir=None, c2_expected=None):
        self.repo, self.phase2, self.out_root = Path(repo), Path(phase2), Path(out_root)
        self.expected = dict(EXPECTED_CANDIDATES if expected is None else expected)
        self.tdb_dir = tdb_dir
        self.c2_expected = c2_expected if c2_expected is not None else {"record_file_sha": C2_RECORD_FILE_SHA, "record_payload_sha": C2_RECORD_PAYLOAD_SHA,
                                                                        "sisso_sha": C2_SISSO_SHA}

    @classmethod
    def default(cls, tdb_dir=None):
        return cls(REPO, HERE, HERE / "runs", tdb_dir=tdb_dir)


def load_candidates(cfg: Cfg) -> dict:
    return json.loads((cfg.phase2 / CANDIDATES_JSON).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ the dependencies (injectable)
class Deps:
    """The engine, the liquid-fraction module, the screen builder, the MP release check and the key resolver. `real()` imports them lazily; tests
    pass fakes. Nothing here is a copy of project logic."""

    def __init__(self, engine=None, liquid=None, screen=None, mp_release=None, key=None, display=None, engine_error=None):
        self.engine, self.liquid, self.screen, self.mp_release, self.key, self.display, self.engine_error = engine, liquid, screen, mp_release, key, display, engine_error

    @classmethod
    def real(cls):
        d = cls()
        try:
            d.engine = importlib.import_module("general_ensemble")                # imports pycalphad
            d.liquid = importlib.import_module("liquid_fraction")
        except Exception as exc:
            d.engine_error = f"{type(exc).__name__}: {exc}"
        try:
            d.screen = importlib.import_module("screen_ternary")
            d.display = importlib.import_module("display_flags")
            predictor = importlib.import_module("dft_sisso_predictor")
            d.key = predictor._resolve_mp_api_key                                # the project's own key lookup; the value is never printed
        except Exception as exc:
            d.engine_error = d.engine_error or f"{type(exc).__name__}: {exc}"
        d.mp_release = _real_mp_release
        return d


def _real_mp_release(key):
    """``(release, client_version)`` from the Materials Project client (the only direct client use of this module; the screening itself goes
    through the existing screening path)."""
    from mp_api.client import MPRester
    with MPRester(key) as mpr:
        getter = getattr(mpr, "get_database_version", None)
        release = str(getter()) if callable(getter) else None
    try:
        version = importlib.metadata.version("mp-api")
    except Exception:
        version = None
    return release, version


# ------------------------------------------------------------------------------------------------ gate 1: the fixed inputs
def check_inputs(cfg: Cfg, deps: Deps) -> list[str]:
    """Hash-check every fixed input; returns the problems (empty = all inputs are as frozen). Nothing is written."""
    problems = []

    def need(path: Path, want: str, label: str):
        if not path.is_file():
            problems.append(f"{label}: missing ({path.name})")
        elif sha256_file(path) != want:
            problems.append(f"{label}: sha256 {sha256_file(path)} differs from the frozen {want}")

    for name, want in cfg.expected.items():
        need(cfg.phase2 / name, want, f"candidate file {name}")
    freeze = cfg.phase2 / FREEZE_PHASE2
    if freeze.is_file():
        listed = {ln.split()[1]: ln.split()[0] for ln in freeze.read_text().splitlines() if len(ln.split()) == 2}
        for name in cfg.expected:
            if name in listed and (cfg.phase2 / name).is_file() and sha256_file(cfg.phase2 / name) != listed[name]:
                problems.append(f"{name}: differs from {FREEZE_PHASE2}")
    else:
        problems.append(f"{FREEZE_PHASE2}: missing")
    try:
        cand = load_candidates(cfg)
    except Exception as exc:
        problems.append(f"candidate JSON unreadable: {type(exc).__name__}")
        return problems
    for name, want in (cand.get("pins") or {}).items():
        need(cfg.phase2 / name, want, f"pinned file {name}")
    v21 = cfg.repo / "stage_five" / "contract_v2" / FREEZE_V21
    if v21.is_file():
        for ln in v21.read_text().splitlines():
            if len(ln.split()) == 2:
                need(cfg.repo / "stage_five" / "contract_v2" / ln.split()[1], ln.split()[0], f"frozen contract file {ln.split()[1]}")
    else:
        problems.append(f"{FREEZE_V21}: missing")
    c2 = next((c for c in cand.get("candidates", []) if c.get("comp_mode") == "stored_report_reused_not_rerun"), None)
    if c2 is not None:
        sr = c2["stored_report"]
        need(cfg.repo / sr["file"], sr["file_sha256"], "C2 stored ensemble report")
        need(cfg.repo / C2_RECORD_FILE, cfg.c2_expected["record_file_sha"], "C2 liquid-fraction record file")
        need(cfg.repo / C2_SISSO_FILE, cfg.c2_expected["sisso_sha"], "C2 ndfeb_sisso.json")
        rec = cfg.repo / C2_RECORD_FILE
        if rec.is_file():
            try:
                r = json.loads(rec.read_text(encoding="utf-8"))
                if r.get("payload_sha256") != cfg.c2_expected["record_payload_sha"]:
                    problems.append("C2 liquid-fraction record: payload_sha256 is not the frozen one")
                if deps.liquid is not None and not deps.liquid.verify_record(r):
                    problems.append("C2 liquid-fraction record: verify_record is false")
            except Exception as exc:
                problems.append(f"C2 liquid-fraction record unreadable: {type(exc).__name__}")
    if deps.engine is not None:
        want = (cand.get("spec_rule") or {}).get("engine_rules_version")
        if getattr(deps.engine, "ENGINE_RULES_VERSION", None) != want:
            problems.append(f"engine rules version {getattr(deps.engine, 'ENGINE_RULES_VERSION', None)!r} is not the frozen {want!r}")
        temps = [float(t) for t in (cand.get("spec_rule") or {}).get("temperatures_K", [])]
        if [float(t) for t in getattr(deps.engine, "DEFAULT_TEMPS", [])] != temps:
            problems.append("the engine's DEFAULT_TEMPS differ from the grid of the candidate file")
        for c in cand.get("candidates", []):
            if [float(t) for t in c.get("temperature_grid_K", [])] != temps:
                problems.append(f"{c.get('id')}: temperature grid differs from spec_rule")
    return problems


# ------------------------------------------------------------------------------------------------ gate 2: the TDB files against the inventory
def fractions_of(c: dict) -> list[float]:
    return [float(c["stoichiometry"][e]) for e in c["elements_priority_order"]]


def formula_of(c: dict) -> str:
    return "".join(f"{e.title()}{c['stoichiometry'][e]}" for e in c["elements_priority_order"])


def audit_candidate(c: dict, tdb_dir, deps: Deps):
    """The engine's audit for the candidate's own ternary, in the JSON's merge-priority order: ``(valid_by_pair, n_combinations)`` (no equilibrium)."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        valid, _ = deps.engine.audit_binary_candidates([e.upper() for e in c["elements_priority_order"]], Path(tdb_dir))
    n = 1
    for files in valid.values():
        n *= len(files)
    return valid, n


def check_tdb(cfg: Cfg, cands: list, deps: Deps, tdb_dir) -> dict:
    """Hash every TDB file the engine would load for each candidate and compare with the inventory (per-file sha256, per system). Raises `Stop` on any
    difference. Returns ``{candidate id: (valid_by_pair, n_combinations)}``."""
    inv = json.loads((cfg.phase2 / INVENTORY_JSON).read_text(encoding="utf-8"))
    out, problems = {}, []
    for c in cands:
        if c.get("comp_mode") == "stored_report_reused_not_rerun":
            continue
        try:
            valid, n = audit_candidate(c, tdb_dir, deps)
        except Exception as exc:
            problems.append(f"{c['id']}: the engine's audit failed: {type(exc).__name__}: {str(exc)[:200]}")
            continue
        cov = (inv.get("tdb") or {}).get("coverage", {}).get(c["system"])
        if not cov or cov.get("error"):
            problems.append(f"{c['id']}: no usable TDB coverage of {c['system']} in the inventory")
            continue
        for label, files in valid.items():
            want = {f["file"]: f["sha256"] for f in (cov["pairs"].get(label) or {}).get("files", [])}
            got = {Path(p).name: sha256_file(p) for p in files}
            if set(got) != set(want):
                problems.append(f"{c['id']} {label}: the engine would load {sorted(got)}, the inventory lists {sorted(want)}")
            for name in sorted(set(got) & set(want)):
                if got[name] != want[name]:
                    problems.append(f"{c['id']} {name}: sha256 differs from the inventory")
        out[c["id"]] = (valid, n)
    if problems:
        raise Stop("TDB gate: " + "; ".join(problems))
    return out


# ------------------------------------------------------------------------------------------------ one candidate
def spec_sha(c: dict, deps: Deps, cand_file: dict) -> str:
    return deps.engine.compute_spec_sha256([e.upper() for e in c["elements_priority_order"]], fractions_of(c), [float(t) for t in c["temperature_grid_K"]])


def safe_write(cfg: Cfg, path: Path, text: str, key) -> str:
    """Write `text` (never with the key in it, never outside the output root); returns the file's sha256."""
    path = Path(path)
    root = cfg.out_root.resolve()
    if root not in path.resolve().parents:
        raise RuntimeError(f"refusing to write outside {root}: {path}")
    if key and str(key) in text:
        raise RuntimeError("refusing to write: the text contains the Materials Project key")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def survivors_of(report: dict) -> int:
    return sum(1 for c in report.get("combinations", []) if c.get("survived"))


def screen_for(c: dict, report: dict, deps: Deps, mp_release: str, tdb_dir, workers: int, key) -> dict:
    """The SISSO screen of the entry named in the JSON, by the existing screen builder (`screen_ternary.screen_ternary`), given the ensemble report
    that was already computed and hash-checked: the builder's own call of the ensemble function is answered with that report (and refuses a different
    merge-priority order), so nothing is computed twice and nothing is copied. Exact matches only (no nearest-prototype fallback)."""
    st = deps.screen
    order = [e.upper() for e in c["elements_priority_order"]]
    calls = []

    def given_report(**kw):
        calls.append(kw)
        if [e.upper() for e in kw["elements"]] != order:
            raise RuntimeError(f"the screen builder derives the order {kw['elements']} from the formula, the candidate file says {order}")
        return report

    original = st.run_binary_ensemble
    st.run_binary_ensemble = given_report
    try:
        bundle = st.screen_ternary(formula=formula_of(c), temperatures=[float(t) for t in c["temperature_grid_K"]], tdb_dir=tdb_dir, workers=workers,
                                   prototype_filter=None, matched_threshold=False)
    finally:
        st.run_binary_ensemble = original
    if len(calls) != 1:
        raise RuntimeError(f"the screen builder called the ensemble function {len(calls)} times (expected exactly once)")
    sisso = bundle["sisso"]
    if sisso.get("match_type") == "sisso_unavailable":
        raise RuntimeError(f"Materials Project / SISSO step failed: {scrub(sisso.get('error'), key)}")
    base = deps.display.mp_base_id
    cand = next((x for x in sisso.get("candidates", []) if base(x.get("material_id")) == c["mp_id"]), None)
    out = {"candidate": c["id"], "mp_id": c["mp_id"], "input_formula": formula_of(c), "mp_release": mp_release, "temperatures_K": [float(t) for t in c["temperature_grid_K"]],
           "match_type_of_report": sisso.get("match_type"), "entry_found": cand is not None, "scope": "none", "material_id": None, "delta_x": None,
           "delta_x_euclid": None, "e_above_hull_eV_atom": None, "spacegroup": None, "atoms_in_candidate_file": c.get("atoms"), "rows": [], "per_temperature": []}
    if cand is None:
        return out
    rows = sorted((r for r in bundle["comparison"] if r.get("material_id") == cand["material_id"]), key=lambda r: float(r["T_K"]))
    dx = cand.get("delta_x")
    scope = "target" if cand.get("match_type") == "exact_match" and dx is not None and float(dx) <= TARGET_DELTA_X else \
        "prototype_only" if cand.get("match_type") == "nearest_prototype" else "none"
    out.update(material_id=cand["material_id"], scope=scope, delta_x=dx, delta_x_euclid=cand.get("delta_x_euclid"),
               e_above_hull_eV_atom=cand.get("e_above_hull_0K_eV_atom"), spacegroup=cand.get("spacegroup"), rows=rows,
               per_temperature=[{"T_K": r["T_K"], "dGf_sisso_kJ": r.get("dGf_sisso_kJ"), "dGf_sisso_ser_kJ": r.get("dGf_sisso_ser_kJ"),
                                 "threshold_p05_kJ": r.get("threshold_p05_kJ"), "threshold_median_kJ": r.get("threshold_median_kJ"),
                                 "threshold_p95_kJ": r.get("threshold_p95_kJ")} for r in rows])
    hull = out["e_above_hull_eV_atom"]
    out["consistency_with_candidate_file"] = {"spacegroup_match": out["spacegroup"] == c.get("sg"),
                                              "e_hull_abs_diff": None if hull is None or c.get("e_hull") is None else round(abs(float(hull) - float(c["e_hull"])), 6)}
    return out


def run_candidate(cfg: Cfg, c: dict, deps: Deps, ctx: dict) -> dict:
    """Run one candidate; never raises. Returns the provenance dict that was written to `inputs_<id>.json`."""
    t0 = time.time()
    key, tdb_dir = ctx["key"], ctx["tdb_dir"]
    cid = c["id"]
    folder = cfg.out_root / cid
    prov = {"candidate": cid, "system": c["system"], "formula": c["formula"], "mp_id": c["mp_id"], "route": c.get("route"),
            "elements_priority_order": c["elements_priority_order"], "stoichiometry": c["stoichiometry"], "temperature_grid_K": c["temperature_grid_K"],
            "outcome": "failed", "steps": {}, "hashes": {"candidate_file": sha256_file(cfg.phase2 / CANDIDATES_JSON)},
            "versions": {"engine_rules_version": getattr(deps.engine, "ENGINE_RULES_VERSION", None), "pycalphad": getattr(getattr(deps.engine, "pycalphad", None), "__version__", None),
                         "mp_release": ctx.get("mp_release"), "mp_client_version": ctx.get("mp_client_version")},
            "counts": {}, "scope": None, "error": None, "runtime_s": None}
    try:
        prov["spec_sha256"] = spec_sha(c, deps, {})
        if c.get("comp_mode") == "stored_report_reused_not_rerun":
            sr = c["stored_report"]
            prov.update(outcome="reused_stored", hashes={**prov["hashes"], "stored_ensemble_report": sr["file_sha256"],
                                                          "stored_liquid_record_file": cfg.c2_expected["record_file_sha"],
                                                          "stored_liquid_record_payload": cfg.c2_expected["record_payload_sha"], "ndfeb_sisso": cfg.c2_expected["sisso_sha"]},
                        stored={"report": sr["file"], "record": C2_RECORD_FILE, "sisso": C2_SISSO_FILE, "stored_spec_sha256": sr["spec_sha256"],
                                "note": "hash-checked and referenced; nothing is recomputed"})
            prov["steps"]["reuse"] = {"status": "ok"}
        else:
            t1 = time.time()
            report = deps.engine.run_binary_ensemble(elements=[e.upper() for e in c["elements_priority_order"]], fractions=fractions_of(c),
                                                     temperatures=[float(t) for t in c["temperature_grid_K"]], tdb_dir=tdb_dir, workers=ctx["workers"])
            rep_sha = safe_write(cfg, folder / f"ensemble_{cid}.json", dumps(report), key)
            n_surv = survivors_of(report)
            prov["hashes"]["ensemble_report"] = rep_sha
            if report.get("spec_sha256") != prov["spec_sha256"]:
                raise RuntimeError("the engine's report carries a different spec_sha256 than compute_spec_sha256 of the candidate file")
            prov["counts"] = {"combinations": len(report.get("combinations", [])), "survivors": n_surv}
            prov["engine_gates"] = report.get("gates")
            prov["steps"]["ensemble"] = {"status": "ok", "runtime_s": round(time.time() - t1, 1)}
            if n_surv == 0:
                prov["outcome"] = "no_survivors"
                prov["steps"]["liquid_fraction"] = {"status": "skipped", "reason": "no survivors"}
                prov["steps"]["screen"] = {"status": "skipped", "reason": "no survivors"}
            else:
                ok = True
                try:
                    t2 = time.time()
                    payload = deps.liquid.evaluate_report(report, tdb_dir, report_name=f"ensemble_{cid}.json", report_sha256=rep_sha, workers=ctx["workers"],
                                                          allow_fallback=True)
                    record = deps.liquid.make_record(payload)
                    prov["hashes"]["liquid_record_file"] = safe_write(cfg, folder / f"liquid_fraction_{cid}.json", dumps(record), key)
                    prov["hashes"]["liquid_record_payload"] = record["payload_sha256"]
                    prov["counts"].update(fallback_combinations=len(payload.get("combos_with_fallback") or []), dropped_phases=payload.get("dropped_phases"),
                                          liquid_partial=bool(payload.get("partial")), liquid_drift_ok=payload.get("drift_ok"))
                    prov["steps"]["liquid_fraction"] = {"status": "ok", "runtime_s": round(time.time() - t2, 1), "exit_code": deps.liquid.exit_code(payload)}
                except Exception as exc:
                    ok = False
                    prov["steps"]["liquid_fraction"] = {"status": "failed", "error": scrub(f"{type(exc).__name__}: {exc}", key)}
                try:
                    t3 = time.time()
                    screen = screen_for(c, report, deps, ctx.get("mp_release"), tdb_dir, ctx["workers"], key)
                    prov["hashes"]["screen_file"] = safe_write(cfg, folder / f"screen_{cid}.json", dumps(screen), key)
                    prov["scope"] = screen["scope"]
                    prov["steps"]["screen"] = {"status": "ok" if screen["entry_found"] else "mp_entry_not_found", "runtime_s": round(time.time() - t3, 1)}
                except Exception as exc:
                    ok = False
                    prov["steps"]["screen"] = {"status": "failed", "error": scrub(f"{type(exc).__name__}: {exc}", key)}
                prov["outcome"] = "complete" if ok else "failed"
                if not ok:
                    prov["error"] = "; ".join(f"{k}: {v.get('error')}" for k, v in prov["steps"].items() if v.get("status") == "failed")
    except Exception as exc:
        prov["outcome"] = "failed"
        prov["error"] = scrub(f"{type(exc).__name__}: {exc}", key)
    prov["runtime_s"] = round(time.time() - t0, 1)
    try:
        safe_write(cfg, folder / f"inputs_{cid}.json", dumps(prov), key)
    except Exception as exc:
        prov["outcome"], prov["error"] = "failed", scrub(f"provenance not written: {exc}", key)
    return prov


# ------------------------------------------------------------------------------------------------ resume
def can_skip(cfg: Cfg, c: dict, deps: Deps) -> tuple[bool, str]:
    """``--resume``: skip a candidate whose `inputs_<id>.json` exists with a RESULT outcome (complete, no_survivors, reused_stored), the same spec
    hash, and files whose hashes match the recorded ones. A failed (software fault) or altered candidate is run again with the same settings."""
    path = cfg.out_root / c["id"] / f"inputs_{c['id']}.json"
    if not path.is_file():
        return False, "no inputs file"
    try:
        prov = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return False, "inputs file unreadable"
    if prov.get("outcome") not in ("complete", "no_survivors", "reused_stored"):
        return False, f"previous outcome {prov.get('outcome')!r}"
    if prov.get("spec_sha256") != spec_sha(c, deps, {}):
        return False, "spec hash differs"
    folder = path.parent
    for key, name in (("ensemble_report", f"ensemble_{c['id']}.json"), ("liquid_record_file", f"liquid_fraction_{c['id']}.json"), ("screen_file", f"screen_{c['id']}.json")):
        want = prov.get("hashes", {}).get(key)
        if want and (not (folder / name).is_file() or sha256_file(folder / name) != want):
            return False, f"{name} missing or its hash differs"
    return True, "inputs file present and hashes match"


# ------------------------------------------------------------------------------------------------ CLI
def select(cand: dict, only):
    cands = cand["candidates"]
    if only:
        ids = {c["id"] for c in cands}
        unknown = [o for o in only if o not in ids]
        if unknown:
            raise ValueError(f"unknown candidate id(s) {unknown}; known: {sorted(ids)}")
        cands = [c for c in cands if c["id"] in only]
    return cands


def dry_run(cfg, cands, deps, tdb_dir, workers, sec_per_combo) -> int:
    audits = check_tdb(cfg, cands, deps, tdb_dir)
    rc = EXIT_OK
    print(f"{'id':<4} {'system':<9} {'spec_sha256':<14} {'combinations':>12}  estimate (ASSUMPTION {sec_per_combo:g} s per combination, {workers} worker(s))")
    for c in cands:
        spec = spec_sha(c, deps, {})
        if c["id"] not in audits:
            print(f"{c['id']:<4} {c['system']:<9} {spec[:12]:<14} {'reused':>12}  stored report reused (stored spec {c['stored_report']['spec_sha256'][:12]}), nothing to run")
            continue
        n = audits[c["id"]][1]
        hours = n * sec_per_combo / max(workers, 1) / 3600.0
        warn = ""
        if n > MAX_COMBINATIONS or hours > MAX_HOURS:
            rc = EXIT_LIMITS
            warn = f"  *** STOP: more than {MAX_COMBINATIONS} combinations or above {MAX_HOURS:g} h: report to the author ***"
        print(f"{c['id']:<4} {c['system']:<9} {spec[:12]:<14} {n:>12}  {hours:.2f} h ensemble{warn}")
    return rc


def summary(results) -> int:
    print("\nSummary:")
    bad = 0
    for cid, prov in results:
        extra = f" ({prov['error']})" if prov.get("error") else ""
        steps = ", ".join(f"{k} {v.get('status')}" for k, v in prov.get("steps", {}).items())
        print(f"  {cid}: {prov['outcome']}{extra}" + (f" [{steps}]" if steps else ""))
        bad += prov["outcome"] == "failed"
    return EXIT_FAILED if bad else EXIT_OK


def main(argv=None, cfg: Cfg | None = None, deps: Deps | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="hash-check everything, list spec hash, combinations and a runtime estimate; write nothing")
    ap.add_argument("--only", action="append", default=None, metavar="ID", help="run only this candidate (repeatable)")
    ap.add_argument("--resume", action="store_true", help="skip candidates whose inputs file exists with matching hashes; rerun failed ones")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tdb-dir", type=Path, default=None, help="TDB folder (default: $SGTE_BINARY_DIR, else data/tdb/sgte_binary)")
    ap.add_argument("--sec-per-combination", type=float, default=DEFAULT_SEC_PER_COMBINATION, help="dry-run estimate assumption (seconds per combination)")
    a = ap.parse_args(argv)
    if a.workers < 1 or a.sec_per_combination <= 0:
        ap.error("--workers must be at least 1 and --sec-per-combination positive")
    cfg = cfg or Cfg.default()
    deps = deps or Deps.real()
    tdb_dir = a.tdb_dir or cfg.tdb_dir or Path(os.environ.get("SGTE_BINARY_DIR") or (REPO / "data" / "tdb" / "sgte_binary"))
    key = None
    try:
        if deps.engine_error or deps.engine is None:
            raise Stop(f"the engine is not importable: {deps.engine_error}")
        problems = check_inputs(cfg, deps)
        if problems:
            raise Stop("input gate: " + "; ".join(problems))
        cand = load_candidates(cfg)
        try:
            cands = select(cand, a.only)
        except ValueError as exc:
            ap.error(str(exc))
        if a.dry_run:
            return dry_run(cfg, cands, deps, tdb_dir, a.workers, a.sec_per_combination)
        check_tdb(cfg, cands, deps, tdb_dir)
        try:
            key = deps.key()
        except Exception as exc:
            raise Stop(f"no Materials Project key available ({type(exc).__name__}); nothing was written")
        try:
            release, client_version = deps.mp_release(key)
        except Exception as exc:
            raise Stop(f"the Materials Project release could not be read: {scrub(exc, key)}; nothing was written")
        if release != cand["mp_release"]:
            raise Stop(f"Materials Project release mismatch: the client returns {release!r}, the candidate file says {cand['mp_release']!r} "
                       "(a deviation: the author decides); nothing was written")
        if client_version is not None and f"mp_api {client_version}" != cand.get("mp_client"):
            print(f"note: mp_api version {client_version} differs from the candidate file ({cand.get('mp_client')}); recorded, not a stop")
        ctx = {"key": key, "tdb_dir": tdb_dir, "workers": a.workers, "mp_release": release, "mp_client_version": client_version}
    except Stop as exc:
        print(f"STOP: {scrub(exc, key)}", file=sys.stderr)
        return EXIT_STOP
    results = []
    for c in cands:
        existing = (cfg.out_root / c["id"] / f"inputs_{c['id']}.json").is_file()
        if existing:
            skip, why = can_skip(cfg, c, deps) if a.resume else (True, "inputs file exists (use --resume to skip finished candidates and rerun failed ones)")
            if skip:
                print(f"{c['id']}: skipped ({why})")
                results.append((c["id"], {"outcome": "skipped", "steps": {}}))
                continue
        print(f"{c['id']}: running ...", flush=True)
        prov = run_candidate(cfg, c, deps, ctx)
        print(f"{c['id']}: {prov['outcome']} in {prov['runtime_s']} s", flush=True)
        results.append((c["id"], prov))
    return summary(results)


if __name__ == "__main__":
    sys.exit(main())
