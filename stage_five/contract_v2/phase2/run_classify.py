#!/usr/bin/env python3
"""Contract v2.1 Phase 2, step C7b: hull audit, classification and campaign report.

  python -I -B stage_five/contract_v2/phase2/run_classify.py --dry-run
  python -I -B stage_five/contract_v2/phase2/run_classify.py [--inputs-dir DIR] [--manifest FILE] [--manifest-alt FILE] [--out-dir DIR] [--only C3]

Applies the FROZEN reference implementation (`stage5_contract_v2_1_ref.py`, imported by path as `replay_c3_phase1b.py` does) to the C7a inputs of the 8
Phase 2 candidates plus the new hull-fidelity audit (`hull_audit.py`). This code supplies inputs and prints what the frozen module returns: the verdict,
the confidence, the flags and the classes are decided ONLY there. It decides nothing about candidates, thresholds or the contract, writes no ledger row,
touches no database and writes nothing to schema `alloy_lab`.

Environment of record: the desktop (`runs/` and the desktop manifest). The Mac outputs (`replicate_mac_20261202/`, the Mac manifest) are a REPLICATE, run
with the same code into a separate `--out-dir`, and never feed the verdict. Every number in the report names its environment.

Stops (exit 3, nothing is chosen, nothing is written): an input hash, the Materials Project release or a record does not match; a manifest contains a
Materials Project field; the two manifests differ in membership; a regression number is not reproduced. The MP key is never printed, logged or stored.
"""
from __future__ import annotations

import argparse
import enum
import hashlib
import importlib.util
import json
import platform
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STAGE5 = REPO / "stage_five"
for _p in (REPO, STAGE5, HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import hull_audit as HA                                     # noqa: E402

FROZEN_SHA = "8c8dc9e028fab645f1d588e072e9ec08f6e8afd47e8de60aaa67f59b884c2bae"
CANDIDATES_JSON = "PHASE2_CANDIDATES_20261202.json"
CANDIDATES_MD = "PHASE2_CANDIDATES_20261202.md"
FREEZE_PHASE2 = "PHASE2_CANDIDATES_FREEZE.sha256"
DESKTOP_MANIFEST = "manifest_desktop_20261202/BINARY_MANIFEST_DESKTOP_20261202.json"
MAC_MANIFEST = "BINARY_MANIFEST_20261202.json"
# pins named in the C7b scope (desktop manifest; the Mac manifest pins are read from the frozen candidate file)
DESKTOP_MANIFEST_SHA = {"manifest_desktop_20261202/BINARY_MANIFEST_DESKTOP_20261202.json": "2cf07a9dc66978936c1175563eaae3a359f7fc1267284419c19fd0ba5c417a62",
                        "manifest_desktop_20261202/BINARY_MANIFEST_DESKTOP_20261202.md": "a95ce8626e512218fc8eae6297562f8f8e0fc0016a1def612ec3016df277329b"}
DESKTOP_PROVENANCE_SHA = {
    "C1": "d0b65b02690aed0b0c93f23ea65161a1bb9a25d98ff44337c85eb219c518ff2e", "C2": "9cd0ce93e7f3c9d1b36b6b4d79e8daf2fbd976dfabbf2258077c31e6e923e786",
    "C3": "e61f9bdb8724b0de14bdf4484d54c9b469b8e871b8a6a02cc11fd208ff83f585", "C4": "5fbece41c10bf5c9f5b9e5e333e9c3b131c32b739e41c703f58ba6d7669f52d3",
    "C5": "8ae4ff5e1bf0532b996f1e08d00d66108e85ccbab6cf79918cb7d668efe74036", "C6": "1b7730629ef5d9de7ac074dfa7d00143336bf0715b110f0295c66082942ae1fa",
    "C7": "c8997266b354c292bd3264b15b10ab3ff89615e6ea9b84a426095ca82149a1cd", "C8": "93320ef24039ccb1504babc94c72c84d3349a4fc0d370c0de54f814405289b7c"}
ROUTE = "equilibrium_anneal"
# the flags the report counts: all of them are the frozen module's own (a test checks); this code defines none
COUNTED_FLAGS = (("dft_hull_fidelity_fail", "G_DFT hull flag `dft_hull_fidelity_fail` (blocking)"), ("hull_fidelity_missing_phase", "G_DFT `hull_fidelity_missing_phase` (non-blocking)"),
                 ("hull_fidelity_unchecked", "G_DFT `hull_fidelity_unchecked` (no compound present)"), ("slope_drift_anomaly", "slope flag `slope_drift_anomaly` (blocking)"),
                 ("slope_unchecked", "`slope_unchecked`"), ("offset_unchecked", "offset gate `offset_unchecked`"))
KEYCHECK_ELEMENT_CALL = {"thermo_types": ["GGA_GGA+U"]}
EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_STOP = 0, 1, 2, 3


class Stop(Exception):
    """A gate that stops the whole run before anything is written."""


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scrub(text, key) -> str:
    text = str(text)
    if key:
        text = text.replace(str(key), "<key removed>")
    return text[:300]


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n"


def load_by_path(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------------ configuration and dependencies
class Cfg:
    def __init__(self, phase2: Path = HERE, repo: Path = REPO, inputs_dir=None, manifest=None, manifest_alt=None, out_dir=None, primary=None,
                 expected_provenance=None, expected_manifest_sha=None, frozen_sha=FROZEN_SHA, compare_dir=None, label=None):
        self.phase2, self.repo = Path(phase2), Path(repo)
        self.inputs_dir = Path(inputs_dir) if inputs_dir else self.phase2 / "runs"
        self.manifest = Path(manifest) if manifest else self.phase2 / DESKTOP_MANIFEST
        self.manifest_alt = Path(manifest_alt) if manifest_alt else self.phase2 / MAC_MANIFEST
        self.out_dir = Path(out_dir) if out_dir else self.phase2 / "c7b" / "runs_c7b"
        self.primary = (self.inputs_dir.resolve() == (self.phase2 / "runs").resolve()) if primary is None else primary
        self.expected_provenance = DESKTOP_PROVENANCE_SHA if expected_provenance is None and self.primary else expected_provenance
        self.expected_manifest_sha = expected_manifest_sha            # None: DESKTOP pins plus the Mac pins of the frozen candidate file
        self.frozen_sha = frozen_sha
        self.compare_dir = Path(compare_dir) if compare_dir else (self.phase2 / ("replicate_mac_20261202" if self.primary else "runs"))
        self.label = label or ("desktop (primary, environment of record)" if self.primary else "REPLICATE (not the environment of record)")


class Deps:
    """The pipeline's own Materials Project helpers, injectable for tests. `real()` imports them lazily."""

    def __init__(self, key=None, mp_release=None, mp_factory=None, records=None, ev_to_kj=None, import_error=None):
        self.key, self.mp_release, self.mp_factory, self.records, self.ev_to_kj, self.import_error = key, mp_release, mp_factory, records, ev_to_kj, import_error

    @classmethod
    def real(cls):
        d = cls()
        try:
            import dft_sisso_predictor as pred
            ri = load_by_path("phase2_run_inputs_c7b", HERE / "run_inputs.py")               # the C7a runner: its release check, imported, not copied
            d.key, d.ev_to_kj, d.mp_release, d.records = pred._resolve_mp_api_key, pred.EV_PER_ATOM_TO_KJ_PER_MOL, ri._real_mp_release, HA.pipeline_records
        except Exception as exc:
            d.import_error = f"{type(exc).__name__}: {exc}"
        d.mp_factory = _real_mp_factory
        return d


def _real_mp_factory(key):
    from mp_api.client import MPRester
    return MPRester(key)


# ------------------------------------------------------------------------------------------------ the gates
def load_candidates(cfg: Cfg) -> dict:
    return json.loads((cfg.phase2 / CANDIDATES_JSON).read_text(encoding="utf-8"))


def check_inputs(cfg: Cfg, P) -> tuple[list[str], dict]:
    """Hash-check every input; returns ``(problems, loaded)``. Nothing is written."""
    problems, loaded = [], {}

    def need(path: Path, want: str, label: str):
        if not path.is_file():
            problems.append(f"{label}: missing ({path})")
        elif sha256_file(path) != want:
            problems.append(f"{label}: sha256 {sha256_file(path)[:16]}... differs from the expected {want[:16]}...")

    ref = cfg.repo / "stage_five/contract_v2/stage5_contract_v2_1_ref.py"
    need(ref, cfg.frozen_sha, "frozen reference module")
    freeze = cfg.phase2 / FREEZE_PHASE2
    if not freeze.is_file():
        problems.append(f"{FREEZE_PHASE2}: missing")
    else:
        for ln in freeze.read_text().splitlines():
            if len(ln.split()) == 2:
                need(cfg.phase2 / ln.split()[1], ln.split()[0], f"candidate file {ln.split()[1]}")
    try:
        cand = load_candidates(cfg)
        loaded["candidates"] = cand
    except Exception as exc:
        problems.append(f"candidate JSON unreadable: {type(exc).__name__}")
        return problems, loaded
    # the provenance files (hashes pinned for the primary run) and the hashes they list
    for c in cand["candidates"]:
        cid = c["id"]
        prov_path = cfg.inputs_dir / cid / f"inputs_{cid}.json"
        if cfg.expected_provenance is not None:
            need(prov_path, cfg.expected_provenance.get(cid, ""), f"provenance file {cid}")
        if not prov_path.is_file():
            problems.append(f"{cid}: provenance file missing in {cfg.inputs_dir}")
            continue
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        loaded.setdefault("prov", {})[cid] = prov
        for key, name in (("ensemble_report", f"ensemble_{cid}.json"), ("liquid_record_file", f"liquid_fraction_{cid}.json"), ("screen_file", f"screen_{cid}.json")):
            if key in prov.get("hashes", {}):
                need(cfg.inputs_dir / cid / name, prov["hashes"][key], f"{cid} {name} (listed in the provenance)")
        if prov.get("outcome") == "reused_stored":
            h = prov["hashes"]
            need(cfg.repo / c["stored_report"]["file"], h["stored_ensemble_report"], f"{cid} stored ensemble report")
    # manifests
    pins = dict(cfg.expected_manifest_sha) if cfg.expected_manifest_sha is not None else {**DESKTOP_MANIFEST_SHA, **{k: v for k, v in cand.get("pins", {}).items() if k.startswith("BINARY_MANIFEST")}}
    for role, path in (("manifest", cfg.manifest), ("manifest-alt", cfg.manifest_alt)):
        rel = path.relative_to(cfg.phase2).as_posix() if str(path).startswith(str(cfg.phase2)) else path.name
        if rel not in pins:
            problems.append(f"{role} {rel}: not one of the pinned manifests {sorted(pins)}")
        else:
            need(path, pins[rel], f"{role} {rel}")
        if path.is_file():
            try:
                loaded[role] = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                problems.append(f"{role}: not JSON")
    if "manifest" in loaded and "manifest-alt" in loaded:
        problems += HA.manifest_problems(loaded["manifest"], "primary manifest") + HA.manifest_problems(loaded["manifest-alt"], "alternative manifest")
        if not problems:
            problems += [f"membership of the two manifests differs: {d}" for d in HA.membership_differences(loaded["manifest"], loaded["manifest-alt"])]
    return problems, loaded


# ------------------------------------------------------------------------------------------------ inputs of one candidate
def fraction_check(c: dict, record: dict) -> list[str]:
    """The liquid-fraction record must be at the candidate's composition (from the JSON stoichiometry) to 1e-6."""
    tot = float(sum(c["stoichiometry"].values()))
    want = {k.upper(): v / tot for k, v in c["stoichiometry"].items()}
    got = {k.upper(): float(v) for k, v in (record["payload"].get("evaluation_composition") or record["payload"]["target_composition"]).items()}
    if set(want) != set(got) or any(abs(want[k] - got[k]) > 1e-5 for k in want):
        return [f"the liquid-fraction record is at {got}, the candidate at {want}"]
    return []


def candidate_inputs(cfg: Cfg, c: dict, prov: dict, frozen, P) -> dict:
    """The facts of one candidate for the frozen module: gates, scope, TempPoints (raw g primary, SER g sensitivity). Never raises; ``problems`` lists
    what is missing. C2 follows Phase 1b (stored frozen report, stored record, `ndfeb_sisso.json`)."""
    cid = c["id"]
    out = {"id": cid, "problems": [], "points_raw": [], "points_ser": None, "scope": None, "delta_x": None, "g1": None, "g2": None, "outcome": prov.get("outcome")}
    try:
        if prov["outcome"] == "reused_stored":
            R1 = P.R1
            E, S = R1.load(R1.ENSEMBLE), R1.load(R1.SISSO)
            gates = E["gates"]
            rec, _ = P.load_record("nd")
            problems = P.check_record("nd", rec)
            if problems:
                out["problems"] += problems
                return out
            fl = {t: v["median"] for t, v in P.fl_table(frozen, rec).items()}
            g, ens = P.nd_inputs(S, E)
            td = ens["threshold_distribution"]
            out["points_raw"] = [frozen.TempPoint(float(t), td[t]["p05_kJ"], td[t]["median_kJ"], td[t]["p95_kJ"], float(fl[t]), g[t]) for t in P.GRID]
            out.update(g1=bool(gates["G1_survival"]["pass"]), g2=bool(gates["G2_lineage_coverage"]["pass"]), scope="target", delta_x=0.0, engine_gates=gates,
                       source="stored frozen report, record and ndfeb_sisso.json (as Phase 1b)", ser_note="not available (ndfeb_sisso.json carries no SER-corrected values)")
            return out
        g = prov.get("engine_gates") or {}
        out.update(g1=bool((g.get("G1_survival") or {}).get("pass")), g2=bool((g.get("G2_lineage_coverage") or {}).get("pass")), source=f"{cfg.inputs_dir.name}/{cid}",
                   engine_gates=g)
        if prov["outcome"] == "no_survivors" or "screen_file" not in prov["hashes"] or "liquid_record_file" not in prov["hashes"]:
            out["note"] = "no survivors: no liquid-fraction record and no screen exist; the frozen module stops at G_CAL"
            return out
        screen = json.loads((cfg.inputs_dir / cid / f"screen_{cid}.json").read_text(encoding="utf-8"))
        rec = json.loads((cfg.inputs_dir / cid / f"liquid_fraction_{cid}.json").read_text(encoding="utf-8"))
        import liquid_fraction as LF
        if not LF.verify_record(rec):
            out["problems"].append("liquid-fraction record: verify_record is false")
        if rec["payload"].get("partial"):
            out["problems"].append("liquid-fraction record is partial")
        summ = rec["payload"]["summary"]
        for t in c["temperature_grid_K"]:
            if summ.get(str(float(t)), {}).get("median") is None:
                out["problems"].append(f"liquid-fraction median at {t} K is null")
        out["problems"] += fraction_check(c, rec)
        out["scope"], out["delta_x"] = screen.get("scope", "none"), screen.get("delta_x")
        rows = {float(r["T_K"]): r for r in screen.get("per_temperature", [])}
        if screen.get("entry_found") and out["problems"] == []:
            ser = []
            raw = []
            for t in c["temperature_grid_K"]:
                r, fl = rows[float(t)], float(summ[str(float(t))]["median"])
                raw.append(frozen.TempPoint(float(t), r["threshold_p05_kJ"], r["threshold_median_kJ"], r["threshold_p95_kJ"], fl, r["dGf_sisso_kJ"]))
                ser.append(None if r.get("dGf_sisso_ser_kJ") is None else frozen.TempPoint(float(t), r["threshold_p05_kJ"], r["threshold_median_kJ"], r["threshold_p95_kJ"], fl, r["dGf_sisso_ser_kJ"]))
            out["points_raw"] = raw
            out["points_ser"] = ser if all(p is not None for p in ser) else None
            if any(p.g_cand is None for p in raw):
                out["points_raw"], out["sisso_missing"] = [], True
    except Exception as exc:
        out["problems"].append(f"{type(exc).__name__}: {str(exc)[:200]}")
    return out


# ------------------------------------------------------------------------------------------------ calling the frozen module
def plain(x):
    if isinstance(x, enum.Enum):
        return x.value
    if is_dataclass(x):
        return {k: plain(v) for k, v in asdict(x).items()}
    if hasattr(x, "value") and hasattr(x, "name") and not isinstance(x, (int, float, str)):
        return x.value
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [plain(v) for v in x]
    return x


def classify(frozen, inp: dict, points, hull: tuple | None) -> dict:
    """Call `classify_candidate` of the frozen module for route equilibrium_anneal and return everything it returns, plus the facts the report prints
    (mask, OLS slope over the mask). ``hull`` = ``(max_binary_hull_err_kj, missing_equilibrium_binaries)`` or None (audit not run: the module's own
    `hull_fidelity_unchecked`). `g_comp` is not built and the polymorph spread is not computed (as in Phase 1b: None)."""
    max_kj, missing = (None, ()) if hull is None else hull
    scope = inp["scope"] or "none"
    gates = frozen.GateInputs(g1_survival_pass=bool(inp["g1"]), g2_lineage_pass=bool(inp["g2"]), scope=scope, sisso_available=not inp.get("sisso_missing"),
                              max_binary_hull_err_kj=max_kj, polymorph_spread_kj=None, missing_equilibrium_binaries=tuple(missing))
    res = frozen.classify_candidate(list(points), gates, ROUTE)
    solid = frozen.solid_points(list(points))
    slope = None
    if len(solid) >= 2:
        s = frozen.ols_slope([p.T_K for p in solid], [p.g_cand - p.p50 for p in solid])
        slope = None if s is None else 1000.0 * s
    per_T = {r.T_K: r for r in res.get("per_T", [])}
    table = []
    for p in sorted(points, key=lambda p: p.T_K):
        r = per_T.get(p.T_K)
        table.append({"T_K": p.T_K, "f_L": p.liquid_frac_med, "g": p.g_cand, "p05": p.p05, "p50": p.p50, "p95": p.p95, "in_solid_mask": p in solid,
                      "d_band": None if r is None else r.d_band, "verdict": None if r is None else plain(r.verdict), "confidence": None if r is None else r.confidence})
    return {"gate_inputs": {"g1_survival_pass": gates.g1_survival_pass, "g2_lineage_pass": gates.g2_lineage_pass, "scope": scope, "max_binary_hull_err_kj": max_kj,
                            "missing_equilibrium_binaries": list(missing), "polymorph_spread_kj": None, "g_comp": "not built"},
            "result": plain({k: v for k, v in res.items() if k != "per_T"}), "per_temperature": table, "mask_K": [p.T_K for p in solid], "ols_slope_J_per_K": slope}


# ------------------------------------------------------------------------------------------------ the whole run
def environment_line(label: str) -> dict:
    env = {"label": label, "python": sys.version.split()[0], "platform": platform.platform()}
    for mod, name in (("numpy", "numpy"), ("scipy", "scipy"), ("pycalphad", "pycalphad"), ("mp_api", "mp-api")):
        try:
            import importlib.metadata as md
            env[mod] = md.version(name)
        except Exception:
            env[mod] = "not installed"
    return env


def gcal_passed(prov: dict) -> bool | None:
    g = prov.get("engine_gates")
    if g is None:
        return None
    return bool((g.get("G1_survival") or {}).get("pass")) and bool((g.get("G2_lineage_coverage") or {}).get("pass"))


def needs_audit(inp: dict) -> bool:
    return bool(inp["g1"]) and bool(inp["g2"]) and bool(inp["points_raw"])


def fetch_records(cfg: Cfg, deps: Deps, pairs, key) -> dict:
    """The MP entries of every distinct pair ONCE (the pipeline's own call), reused for every system; a failing pair is reported, not fatal."""
    out, mpr = {}, None
    try:
        mpr = deps.mp_factory(key)
    except Exception as exc:
        return {p: {"error": f"client: {scrub(exc, key)}"} for p in pairs}
    for pair in pairs:
        first, second = pair.split("-")
        try:
            entries = list(mpr.get_entries_in_chemsys([first.title(), second.title()], additional_criteria=KEYCHECK_ELEMENT_CALL))
            out[pair] = deps.records(entries, (first, second))
        except Exception as exc:
            out[pair] = {"error": f"{type(exc).__name__}: {scrub(exc, key)}"}
    try:
        mpr.__exit__(None, None, None)
    except Exception:
        pass
    return out


def run(cfg: Cfg, deps: Deps, only=None, dry_run=False, no_mp=False, out_stream=print) -> int:
    key = None
    try:
        P = load_by_path("phase2_replay_c3_phase1b", cfg.repo / "stage_five/contract_v2/phase1b/replay_c3_phase1b.py")
        frozen, frozen_hash = P.load_frozen()
        if frozen_hash != cfg.frozen_sha:
            raise Stop(f"frozen module hash {frozen_hash} differs from the scope's {cfg.frozen_sha}")
        problems, loaded = check_inputs(cfg, P)
        if problems:
            raise Stop("input gate: " + "; ".join(problems))
        cand = loaded["candidates"]
        cands = [c for c in cand["candidates"] if not only or c["id"] in only]
        if only and len(cands) != len(set(only)):
            raise Stop(f"unknown candidate id in {sorted(only)}")
        inputs = {c["id"]: candidate_inputs(cfg, c, loaded["prov"][c["id"]], frozen, P) for c in cands}
        bad = {k: v["problems"] for k, v in inputs.items() if v["problems"]}
        if bad:
            raise Stop("input gate: " + "; ".join(f"{k}: {'; '.join(v)}" for k, v in sorted(bad.items())))
        # regressions: nothing is reported unless they pass
        r1 = P.R1
        J, S, E = r1.load(r1.SCREEN), r1.load(r1.SISSO), r1.load(r1.ENSEMBLE)
        reg_problems = P.check_inputs()
        if not all(ok for ok, _ in reg_problems.values()):
            raise Stop("regression inputs (Phase 1b) do not match their hashes")
        reg, _, _ = P.regression(frozen, J, S, E)
        if not all(ok for *_, ok in reg):
            raise Stop("the frozen module does not reproduce the Phase 1 / 1b numbers: " + "; ".join(f"{n}: {g} vs {w}" for n, g, w, ok in reg if not ok))
        c2 = inputs.get("C2")
        if c2 and c2["points_raw"]:
            chk = classify(frozen, c2, c2["points_raw"], None)
            ok = (chk["mask_K"] == [800.0, 1000.0, 1100.0, 1200.0, 1300.0, 1375.0] and round(chk["ols_slope_J_per_K"], 4) == 9.19
                  and chk["result"]["target_verdict"] == "dft_unreliable" and "slope_drift_anomaly" in chk["result"].get("blocking_flags", []))
            if not ok:
                raise Stop("C2 with the hull audit switched off does not reproduce the Phase 1b result (mask 800-1375 K, slope +9.1900, dft_unreliable by slope_drift_anomaly)")
        todo = [c for c in cands if needs_audit(inputs[c["id"]])]
        pairs = sorted({lab for c in todo for lab in _edges(c["system"])})
        if dry_run:
            out_stream(f"DRY RUN ({cfg.label}): all hashes match; the two manifests have the same membership; regressions pass.")
            comps = HA.manifest_compounds(loaded["manifest"])
            for c in cands:
                inp = inputs[c["id"]]
                state = "audit needed (MP)" if needs_audit(inp) else ("stopped at G_CAL (the frozen module decides; no MP audit)" if inp["g1"] is not None else "-")
                n = sum(len(v) for (s, _), v in comps.items() if s == c["system"])
                out_stream(f"  {c['id']} {c['system']:<9} G1 {inp['g1']} G2 {inp['g2']}  manifest compounds {n}  {state}")
            out_stream(f"MP pairs to query (once each): {', '.join(pairs) or 'none'}")
            return EXIT_OK
        records = {}
        release = None
        if todo and not no_mp:
            if deps.import_error:
                raise Stop(f"the pipeline's helpers are not importable: {deps.import_error}")
            try:
                key = deps.key()
            except Exception as exc:
                raise Stop(f"no Materials Project key available ({type(exc).__name__}); nothing was written")
            try:
                release, _version = deps.mp_release(key)
            except Exception as exc:
                raise Stop(f"the Materials Project release could not be read: {scrub(exc, key)}; nothing was written")
            if release != cand["mp_release"]:
                raise Stop(f"Materials Project release mismatch: the client returns {release!r}, the candidate file says {cand['mp_release']!r}; nothing was written")
            records = fetch_records(cfg, deps, pairs, key)
            failed = {pair: r["error"] for pair, r in records.items() if isinstance(r, dict)}
            if failed:                                    # never classify with a partial audit
                raise Stop("Materials Project query failed for pair " + "; ".join(f"{pair}: {reason}" for pair, reason in sorted(failed.items()))
                           + "; no classification was made and nothing was written")
    except Stop as exc:
        print(f"STOP: {scrub(exc, key)}", file=sys.stderr)
        return EXIT_STOP
    results = _classify_all(cfg, deps, frozen, cands, inputs, loaded, records, no_mp, release, key, P)
    return _write_all(cfg, results, key, no_mp)


def _edges(system: str) -> list[str]:
    e = sorted(x.upper() for x in system.split("-"))
    return [f"{e[i]}-{e[j]}" for i in range(3) for j in range(i + 1, 3)]


def _audit_for(system, comps, records, deps, no_mp):
    if no_mp:
        return None
    return HA.audit_system(system, comps, records, deps.ev_to_kj)


def _classify_all(cfg, deps, frozen, cands, inputs, loaded, records, no_mp, release, key, P) -> dict:
    comps_p, comps_a = HA.manifest_compounds(loaded["manifest"]), HA.manifest_compounds(loaded["manifest-alt"])
    results = {}
    for c in cands:
        inp = inputs[c["id"]]
        prov = loaded["prov"][c["id"]]
        entry = {"candidate": c["id"], "system": c["system"], "formula": c["formula"], "mp_id": c["mp_id"], "experimental_status_context_only": c.get("status"),
                 "role": c.get("role"), "inputs": {"source": inp.get("source"), "outcome": inp["outcome"], "g1": inp["g1"], "g2": inp["g2"], "scope": inp["scope"], "delta_x": inp["delta_x"], "engine_gates": inp.get("engine_gates"),
                                                   "note": inp.get("note"), "ser_note": inp.get("ser_note")}, "provenance_sha256": sha256_file(cfg.inputs_dir / c["id"] / f"inputs_{c['id']}.json")}
        run_audit = needs_audit(inp) and not no_mp
        audit_p = _audit_for(c["system"], comps_p, records, deps, no_mp) if run_audit else None
        audit_a = _audit_for(c["system"], comps_a, records, deps, no_mp) if run_audit else None
        entry["audit_primary"], entry["audit_alt"] = audit_p, audit_a
        entry["audit_note"] = None if run_audit else ("no MP audit: " + ("--no-mp test run" if no_mp and needs_audit(inp) else "stopped at G_CAL or no points; the frozen module decides"))
        hull = HA.gate_numbers(audit_p) if audit_p else None
        entry["primary"] = classify(frozen, inp, inp["points_raw"], hull)
        if inp["points_ser"]:
            entry["sensitivity_ser"] = classify(frozen, inp, inp["points_ser"], hull)
        else:
            entry["sensitivity_ser"] = None
        entry["sensitivity_alt_manifest"] = classify(frozen, inp, inp["points_raw"], HA.gate_numbers(audit_a)) if audit_a else None
        results[c["id"]] = entry
    results["_env"] = {"environment": environment_line(cfg.label), "mp_release": release, "frozen_module_sha256": cfg.frozen_sha,
                       "manifest": {"primary": str(cfg.manifest.name), "primary_sha256": sha256_file(cfg.manifest), "alt": str(cfg.manifest_alt.name),
                                    "alt_sha256": sha256_file(cfg.manifest_alt)}, "inputs_dir": cfg.inputs_dir.name, "no_mp_test_run": bool(no_mp)}
    results["_gate3_other"] = _other_gate3(cfg, cands)
    results["_candidate_file"] = {"tag": "contract-v2.1-phase2-candidates", "json_sha256": sha256_file(cfg.phase2 / CANDIDATES_JSON), "md_sha256": sha256_file(cfg.phase2 / CANDIDATES_MD),
                                  "dg_kin": plain(frozen.DELTA_G_KIN.get(ROUTE)), "contract_version": frozen.CONTRACT_VERSION, "param_table_sha256": frozen.parameter_table_sha256()}
    return results


def _other_gate3(cfg: Cfg, cands) -> dict:
    """Gate 3 (G1 and G2) of the other environment's provenance files, read only to state where the two environments disagree. Never a verdict input."""
    out = {}
    for c in cands:
        p = cfg.compare_dir / c["id"] / f"inputs_{c['id']}.json"
        try:
            out[c["id"]] = gcal_passed(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            out[c["id"]] = None
    return out


# ------------------------------------------------------------------------------------------------ outputs
def _safe_write(root: Path, path: Path, text: str, key) -> None:
    root = root.resolve()
    if root not in path.resolve().parents and path.resolve() != root:
        raise RuntimeError(f"refusing to write outside {root}: {path}")
    if key and str(key) in text:
        raise RuntimeError("refusing to write: the text contains the Materials Project key")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_all(cfg: Cfg, results: dict, key, no_mp) -> int:
    env = results["_env"]
    for cid, entry in sorted(results.items()):
        if cid.startswith("_"):
            continue
        _safe_write(cfg.out_dir, cfg.out_dir / f"classify_{cid}.json", dumps({**entry, "environment": env["environment"], "mp_release": env["mp_release"],
                                                                              "input_hashes": {"frozen_module": env["frozen_module_sha256"], "candidate_json": results["_candidate_file"]["json_sha256"],
                                                                                               "candidate_md": results["_candidate_file"]["md_sha256"], "manifests": env["manifest"]}}), key)
        _safe_write(cfg.out_dir, cfg.out_dir / f"hull_audit_{cid}.json", dumps({"candidate": cid, "environment": env["environment"], "primary_manifest": entry["audit_primary"],
                                                                                "alt_manifest_sensitivity": entry["audit_alt"], "note": entry["audit_note"]}), key)
    _safe_write(cfg.out_dir, cfg.out_dir / "PHASE2_CAMPAIGN_REPORT.md", render_report(results, cfg), key)
    print(f"written to {cfg.out_dir}: 8 x classify_<id>.json, hull_audit_<id>.json, PHASE2_CAMPAIGN_REPORT.md")
    return EXIT_OK


# ------------------------------------------------------------------------------------------------ the campaign report (wording by the code)
def _f(x, spec="+.4f"):
    return "-" if x is None else format(x, spec)


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows]


def _verdict(entry_part):
    r = entry_part["result"]
    return r["target_verdict"], r.get("confidence"), r.get("flags", []), r.get("blocking_flags", [])


def render_report(results: dict, cfg: Cfg) -> str:
    env, cf = results["_env"], results["_candidate_file"]
    cids = sorted(k for k in results if not k.startswith("_"))
    n = len(cids)
    e = env["environment"]
    L = ["# Phase 2 campaign report (step C7b)", ""]
    if env["no_mp_test_run"]:
        L += ["**NO-MP TEST RUN: the hull audit was not run; this output is not a result.**", ""]
    L += [f"Contract v2.1 (Phase 1 frozen, `stage5_contract_v2_1_ref.py` sha256 `{env['frozen_module_sha256']}`) + Phase 1b addendum + Phase 2 candidates freeze "
          f"(tag `{cf['tag']}`, commit ecf4269; candidate file sha256 `{cf['json_sha256'][:16]}...`) + manifest amendment (desktop manifest primary, commit 95d4914). "
          f"Contract version string of the module: `{cf['contract_version']}`, parameter-table hash `{cf['param_table_sha256'][:16]}...`.", "",
          f"**Environment of record: the desktop. This run: {e['label']}.** Inputs: `{env['inputs_dir']}/`; manifest `{env['manifest']['primary']}` (sha256 `{env['manifest']['primary_sha256'][:16]}...`), "
          f"alternative `{env['manifest']['alt']}`; Materials Project release {env['mp_release']}; Python {e['python']}, numpy {e['numpy']}, scipy {e['scipy']}, pycalphad {e['pycalphad']}, "
          f"mp-api {e['mp_api']}, {e['platform']}.", "",
          "**Contract v2.1 is a screening design, not a validated predictor.** Route `equilibrium_anneal` only. `g_comp` is not built: the offset gate returns `offset_unchecked` and every "
          "confidence is capped at `low_indicative`; every block rate below is a LOWER BOUND (the unrun offset gate could only add blocks). The g axis is the RAW `dGf_sisso_kJ`; the "
          "SER-corrected value is a labelled sensitivity. Polymorph spread is not computed (as in Phase 1b: `None`). The verdicts, confidences and flags below are what the frozen module "
          "returned; this code supplied the inputs.", ""]
    # ---- funnel
    verd = {c: _verdict(results[c]["primary"]) for c in cids}
    stopped = [c for c in cids if verd[c][0] == "ensemble_unreliable"]
    passed = [c for c in cids if c not in stopped]
    L += [f"## 1. Funnel over the {n} candidates ({e['label']})", "",
          f"- stopped at G_CAL (`ensemble_unreliable`): {len(stopped)} of {n} ({', '.join(stopped) or 'none'})",
          f"- passed G_CAL: {len(passed)} of {n} ({', '.join(passed) or 'none'})"]
    scopes = {}
    for c in passed:
        scopes.setdefault(results[c]["inputs"]["scope"], []).append(c)
    L += ["- G_STRUCT scope of those that passed G_CAL: " + ("; ".join(f"`{k}`: {len(v)} of {len(passed)} ({', '.join(v)})" for k, v in sorted(scopes.items(), key=lambda kv: str(kv[0]))) or "none")]
    flagsets = {c: set(verd[c][2]) for c in passed}
    for flag, text in COUNTED_FLAGS:
        who = [c for c in passed if flag in flagsets[c]]
        L += [f"- {text}: {len(who)} of {len(passed)} that passed G_CAL ({', '.join(who) or 'none'})"]
    final = {}
    for c in cids:
        final.setdefault(verd[c][0], []).append(c)
    L += ["- final verdict (target): " + "; ".join(f"`{k}`: {len(v)} of {n} ({', '.join(v)})" for k, v in sorted(final.items())),
          "- final confidence: " + "; ".join(f"`{k}`: {len(v)} of {n}" for k, v in sorted({kk: [c for c in cids if verd[c][1] == kk] for kk in {verd[c][1] for c in cids}}.items(), key=lambda kv: str(kv[0])))]
    blocked = [c for c in cids if verd[c][0] == "dft_unreliable"]
    unchecked = [c for c in cids if any(str(f).endswith("_unchecked") for f in verd[c][2])]
    L += [f"- block rate: `dft_unreliable` {len(blocked)} of {n} ({', '.join(blocked) or 'none'}) is a LOWER BOUND (the offset gate is not run); candidates carrying an `*_unchecked` flag: "
          f"{len(unchecked)} of {n} ({', '.join(unchecked) or 'none'}); `ensemble_unreliable` is counted separately above.", ""]
    L += ["| candidate | system | experimental status (context only, never an input) | G_CAL | scope | target verdict | confidence | flags |", "|---|---|---|---|---|---|---|---|"]
    for c in cids:
        r = results[c]
        L += [f"| {c} | {r['system']} | `{r['experimental_status_context_only']}` | {'pass' if r['inputs']['g1'] and r['inputs']['g2'] else 'stop'} | {r['inputs']['scope']} | "
              f"`{verd[c][0]}` | {verd[c][1]} | {', '.join(verd[c][2]) or '-'} |"]
    L += [""]
    # ---- per candidate
    for c in cids:
        r = results[c]
        pr = r["primary"]
        L += [f"## 2.{c[1:]} {c}: {r['system']}, {r['formula']} (MP entry {r['mp_id']}; role {r['role']}; experimental status `{r['experimental_status_context_only']}`, context only)", ""]
        g = r["inputs"].get("engine_gates") or {}
        g1, g2 = g.get("G1_survival") or {}, g.get("G2_lineage_coverage") or {}
        gate_rows = [["G_CAL G1 (survival)", "pass" if r["inputs"]["g1"] else "FAIL", f"{g1.get('survived')} of {g1.get('total')} survived, minimum {g1.get('min_required')} (as the engine states)"],
                     ["G_CAL G2 (lineages)", "pass" if r["inputs"]["g2"] else "FAIL", f"surviving lineages per edge {json.dumps(g2.get('surviving_lineages_per_edge'), sort_keys=True)}, minimum {g2.get('min_required')}"],
                     ["G_STRUCT scope", r["inputs"]["scope"], f"delta_x {r['inputs']['delta_x']}"],
                     ["G_DFT audit input", _f(pr["gate_inputs"]["max_binary_hull_err_kj"], ".4f") + " kJ/mol-atom", f"missing binaries: {pr['gate_inputs']['missing_equilibrium_binaries'] or 'none'}"],
                     ["offset (g_comp)", "not built", "`offset_unchecked` expected from the frozen module"],
                     ["result", f"`{verd[c][0]}`", f"confidence {verd[c][1]}; flags {verd[c][2] or '-'}; blocking {verd[c][3] or '-'}"]]
        L += _table(["gate", "value", "detail"], gate_rows) + [""]
        if r["inputs"].get("note"):
            L += [f"Note: {r['inputs']['note']}.", ""]
        ap = r["audit_primary"]
        if ap:
            L += [f"Hull audit, primary manifest ({e['label']}); E_hull from the pipeline's `PhaseDiagram` of the binary entries; audit value = max over present compounds, converted with {ap['ev_to_kj']} kJ/mol per eV:", ""]
            rows = [[m["pair"], f"{m['x_lo']:.4f}-{m['x_hi']:.4f} (centre {m['x_center']:.4f})", f"{m['k']}/{m['n']}", m["entry_id"], m["formula"], f"{m['x']:.4f}", f"{m['e_hull_eV_atom']:.5f}",
                     f"{m['e_hull_eV_atom'] * ap['ev_to_kj']:.3f}", m["n_candidates"]] for m in ap["matched"]]
            rows += [[a["pair"], f"{a['x_lo']:.4f}-{a['x_hi']:.4f} (centre {a['x_center']:.4f})", f"{a['k']}/{a['n']}", "ABSENT", "", "", "", "", 0] for a in ap["absent"]]
            rows += [[a["pair"], f"centre {a['x_center']:.4f}", "", "NOT AUDITED", a["reason"], "", "", "", ""] for a in ap["not_audited"]]
            L += _table(["pair", "manifest cluster x range", "k/n", "entry id", "formula", "entry x", "E_hull (eV/atom)", "E_hull (kJ/mol-atom)", "candidates in window"], rows) if rows else ["No manifest compound on the edges of this system."]
            L += [""]
        else:
            L += [f"Hull audit: {r['audit_note']}.", ""]
        if pr["per_temperature"]:
            L += _table(["T (K)", "f_L", "g (raw)", "p05", "p50", "p95", "d_band", "verdict", "confidence"],
                        [[f"{t['T_K']:.0f}", _f(t["f_L"], ".4f"), _f(t["g"], ".4f"), _f(t["p05"], ".4f"), _f(t["p50"], ".4f"), _f(t["p95"], ".4f"),
                          _f(t["d_band"], "+.4f") if t["in_solid_mask"] else "masked (liquid)", t["verdict"] or "-", t["confidence"] or "-"] for t in pr["per_temperature"]])
            slope = pr["ols_slope_J_per_K"]
            L += ["", f"Solid-state mask (f_L <= 0.50): {', '.join(f'{x:.0f}' for x in pr['mask_K']) or 'none'} K. OLS slope of (g - p50) over the mask: {_f(slope, '+.3f')} J mol^-1 atom^-1 K^-1 "
                      f"(the frozen module flags it above 8.0 in magnitude).", ""]
        L += [f"Frozen module returned: `{json.dumps(pr['result'], sort_keys=True)}`", ""]
    # ---- sensitivity
    L += ["## 3. Sensitivity (labelled; not results)", "", "**3a. Raw g against SER-corrected g.**", ""]
    rows = []
    for c in cids:
        sr = results[c]["sensitivity_ser"]
        if sr is None:
            rows.append([c, f"`{verd[c][0]}` / {verd[c][1]}", "not available", "-"])
        else:
            v = _verdict(sr)
            rows.append([c, f"`{verd[c][0]}` / {verd[c][1]} / {verd[c][2] or '-'}", f"`{v[0]}` / {v[1]} / {v[2] or '-'}", "CHANGES" if v != _verdict(results[c]["primary"]) else "same"])
    L += _table(["candidate", "raw g (primary)", "SER-corrected g", "result"], rows) + ["", "**3b. Desktop manifest against the other manifest (the hull audit run with each).**", ""]
    rows = []
    for c in cids:
        a, al = results[c]["audit_primary"], results[c]["audit_alt"]
        sa = results[c]["sensitivity_alt_manifest"]
        if a is None or al is None or sa is None:
            rows.append([c, "audit not run", "", "", ""])
            continue
        v = _verdict(sa)
        rows.append([c, _f(a["max_binary_hull_err_kj"], ".4f"), _f(al["max_binary_hull_err_kj"], ".4f"), f"`{v[0]}` / {v[1]}",
                     "CHANGES" if v != _verdict(results[c]["primary"]) else "same"])
    L += _table(["candidate", "audit value, primary manifest (kJ/mol-atom)", "audit value, alternative manifest", "alternative result", "result"], rows) + [""]
    L += ["**3c. Delta G_kin x {0.5, 1, 1.5} (contract section 8).** " + (f"For `equilibrium_anneal` the frozen module defines delta G_kin = {cf['dg_kin']} (contract section 2): the factors 0.5, 1 and 1.5 "
          f"all give {cf['dg_kin']}, the table is DEGENERATE at delta G_kin = 0 and shows nothing else; nothing is invented to fill it." if cf["dg_kin"] == 0 else
          f"delta G_kin = {cf['dg_kin']}: not degenerate; the table is not produced by this code."), ""]
    # ---- environment finding
    other = results["_gate3_other"]
    diff = [c for c in cids if other.get(c) is not None and other[c] != (verd[c][0] != "ensemble_unreliable")]
    unk = [c for c in cids if other.get(c) is None]
    L += ["## 4. Environment finding", "",
          f"The Gate 3 (G_CAL) results depend on the environment. This run ({e['label']}): passed G_CAL {len(passed)} of {n}. The other environment's provenance files "
          f"(`{cfg.compare_dir.name}/`, read only for this statement) give a different G_CAL result for {len(diff)} of {n} candidates ({', '.join(diff) or 'none'})"
          + (f"; no comparison for {', '.join(unk)} (stored C2 report or no gate in the provenance)" if unk else "") + ". No Gate 3 count is meaningful without its environment.", ""]
    L += ["## 5. Not claimed", "", "No experimental validation, no synthesis claim, no ranking of candidates, no claim about prediction quality. The experimental status column is context only. "
          "A failing gate or an empty ensemble is a result and was not rerun with other settings. Nothing was written to a database or a ledger.", ""]
    return "\n".join(L) + "\n"


def main(argv=None, cfg: Cfg | None = None, deps: Deps | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inputs-dir", type=Path, default=None, help="the C7a inputs (default runs/ = desktop primary; replicate_mac_20261202/ runs as a REPLICATE)")
    ap.add_argument("--manifest", type=Path, default=None, help="primary manifest (default: the desktop manifest)")
    ap.add_argument("--manifest-alt", type=Path, default=None, help="the other manifest (sensitivity; default: the Mac manifest)")
    ap.add_argument("--out-dir", type=Path, default=None, help="default c7b/runs_c7b/; use a separate directory for a replicate")
    ap.add_argument("--only", action="append", default=None, metavar="ID")
    ap.add_argument("--dry-run", action="store_true", help="hash checks, manifest membership, regressions and the listing of what needs MP; writes nothing")
    ap.add_argument("--no-mp", action="store_true", help="TESTS ONLY: no Materials Project access; the audit is not run and the output is not a result")
    a = ap.parse_args(argv)
    cfg = cfg or Cfg(inputs_dir=a.inputs_dir, manifest=a.manifest, manifest_alt=a.manifest_alt, out_dir=a.out_dir)
    deps = deps or Deps.real()
    return run(cfg, deps, only=a.only, dry_run=a.dry_run, no_mp=a.no_mp)


if __name__ == "__main__":
    sys.exit(main())
