#!/usr/bin/env python3
"""stage_five/liquid_fraction.py

Liquid-fraction record (Step C2). A diagnostic tool, not a result and not a verdict.

No frozen report stores liquid fractions: the `assemblages` field of every survivor lists phase NAMES only. Contract v2.1 Phase 2 needs
f_L (rule f_L <= 0.50) and the display could dim liquid-dominated temperatures. This tool recomputes the equilibrium of every
SURVIVING combination of a frozen ensemble report at the report's target composition and temperatures, reads the phase amounts, and
writes the liquid fraction as a hashed JSON record.

    python stage_five/liquid_fraction.py REPORT.json --tdb-dir DIR [--workers N] [--limit N] [--combo ID ...] --out PATH

Per combination (survived == true): every file of `files` is found by exact name under --tdb-dir (recursive; missing or ambiguous: the
combination is `not_evaluated` with that reason, never skipped); the files are merged in the stored `merge_priority` order exactly as the
engine does it (`merge_databases`, written to a temporary TDB and read back); at each temperature of the report's `thresholds_kJ` keys
`pycalphad.equilibrium` is called as in the engine's `_eq_point` / `_threshold_block` (components `elements + [VA]` filtered by the
database, all phases of the merged database sorted minus the suppressed ones, P = 101325, N = 1, `calc_opts={"pdens": 500}`) and WITHOUT the
leave-one-phase-out fallback: a failed call or a non-finite G is `failed_direct` with `f_liquid = null`, never 0.0. Phases and amounts are
read from `eq.Phase` and `eq.NP` as flat arrays (never `.sel(Phase=...)`, which fails silently). The threshold
(G_eq - sum x_i GHSER_i) / 1000 is recomputed with the engine's `ser_function` and `g_ser_at` and compared with the stored one
(tolerance DRIFT_TOL_KJ); a larger difference marks that point `threshold_mismatch` and `drift_ok` becomes false (the fraction is still
recorded).

The record is `{"payload": {...}, "payload_sha256": ..., "meta": {...}}`; the hash is the sha256 of the canonical JSON TEXT of `payload`
(`funnel_freeze.canonicalize`, imported); no timestamp, host or path is inside `payload`. A record written with --limit or --combo carries
`"partial": true`. `tdb_collection_check` is always "not_checked": the engine computes `tdb_collection_sha256` inline in
`run_binary_ensemble`, there is no function to import and none is copied here.

The leave-one-phase-out fallback of the engine is OFF by default (`--allow-fallback` switches it on). With it, a point whose direct call fails
is retried as the engine's `solve_with_fallback` does (every phase of the sorted list dropped in turn, lowest finite G wins, the first in
sorted order on a tie); the fraction then comes from that winning equilibrium, the threshold is recomputed from its G, and the point is
labelled `status: "fallback"` with the `dropped_phase`. A fraction with status `fallback` belongs to an equilibrium in which one phase was
removed, so it is NOT a statement about the full database. The engine's function returns only the phase set and G, not the amounts, so
its logic is repeated here (the engine is not changed; a test compares the two on a shared fake equilibrium).

Composition override (`--composition EL=VALUE ...`, off by default). The same survivors are re-evaluated at ANOTHER composition (a nearest
prototype), as the engine's `rethreshold_at_composition` does: every value is floored at `MIN_X_FLOOR` (imported from the engine) and divided by
the sum. The fractions then belong to the 16 (or 78) survivors of the frozen ensemble re-evaluated at that composition, NOT to a new ensemble
run (the survivors' edge check does not depend on composition). The stored thresholds are at the report's target composition, so the drift
check is not applicable there (`drift_check: "not_applicable_composition_override"`, `drift_ok` null). In its place `--check-band SCREEN.json
--material-id ID` compares the recomputed band (per-combination thresholds rounded to 4 decimals as the engine stores them, then numpy median
and 5th / 95th percentile as `summarize_thresholds`) with the stored `threshold_composition` block of that material at every temperature
(tolerance BAND_TOL_KJ, the number of combinations, and the composition to 1e-6); `band_check_ok` false is exit code 1. `--allow-fallback` is
expected to be needed where the engine's own band used its fallback.

Exit codes: 0 all evaluated and drift ok; 1 drift not ok (also when something is not evaluated: a mismatch is never hidden by
incompleteness); 3 some temperature or combination not evaluated; 2 usage error; 4 the report or the TDB directory unreadable.

`compare_with_published_ndfeb(payload)` compares a record of the 78 Nd-Fe-B survivors with the published numbers. A mismatch is a
FINDING, reported as such; nothing is tuned to hide it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import socket
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT, REPO_ROOT / "stage_five"):         # explicit, so that it also runs under `python -I`
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from funnel_freeze import canonicalize, payload_sha256     # the canonicalizer of the funnel record, imported not copied

TOOL = "liquid_fraction"
TOOL_VERSION = "1.1"
DRIFT_TOL_KJ = 0.001                       # stored thresholds have 4 decimals (rounding error 5e-5)
BAND_TOL_KJ = 0.001                        # stored band values have 4 decimals
COMPOSITION_TOL = 1e-6                     # the stored prototype composition has six decimals
LIQUID_NAMES = ("LIQUID",)
NP_TOL = 1e-4                              # |sum NP - 1| above this: the amounts are not a normalised equilibrium
NEGATIVE_NP = -1e-8
MIN_LISTED = 1e-4                          # phases below this fraction are not listed
GT_SMALL = 0.005                           # the A4 definition of "has liquid"
DECIMALS = 6

# Published Nd-Fe-B values over the 78 survivors (stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json): the medians of the liquid fraction
# per temperature with their ranges, and the number of combinations with f_liquid > 0.005 at 1300 K. Sources: the protocol paper
# table of the Contract and the A4 note of 16 Nov 2026. The test file pins the same numbers independently. 1100 K and 1200 K were
# never published. Three published decimals: the tolerance of the comparison is PUBLISHED_TOL.
PUBLISHED_NDFEB = {
    "800.0": {"median": 0.0},
    "1000.0": {"median": 0.0, "min": 0.0, "max": 0.074},
    "1300.0": {"median": 0.183, "min": 0.0, "max": 0.346, "n_liquid_gt_0_005": 74, "n_evaluated": 78},
    "1375.0": {"median": 0.454, "min": 0.411, "max": 0.481},
    "1450.0": {"median": 0.672, "min": 0.505, "max": 0.736},
    "1600.0": {"median": 1.0, "min": 0.774, "max": 1.0},
}
PUBLISHED_NOT_PUBLISHED = ("1100.0", "1200.0")
PUBLISHED_TOL = 0.0015


# ------------------------------------------------------------------------------------------------ the pure helper
def liquid_fraction(phase_names, np_values, liquid_names=LIQUID_NAMES, tol=NP_TOL) -> dict:
    """The liquid fraction of one equilibrium from its flat phase names and amounts.

    Keys: ``f_liquid`` (float or None), ``np_sum``, ``flags`` (sorted list), ``phases`` (name -> summed fraction, only above 1e-4, rounded
    to 6 decimals, empty names never listed). A vertex with an EMPTY name is padding and ignored whatever its amount is; a named vertex with a
    non-finite amount gives ``nan_np_on_named_vertex`` and None; amounts not summing to 1 within ``tol`` give ``np_sum_not_one`` and None; an
    amount below -1e-8 gives ``negative_np`` and None. ``f_liquid`` is the SUM over all named vertices whose name (case-insensitive, exact) is in
    ``liquid_names`` (two liquid vertices of a miscibility gap are added); no liquid vertex gives exactly 0.0. The value is not clipped; if
    it is a hair outside [0, 1] after rounding to 6 decimals the flag ``clipped_rounding`` says that the record's printed field is clipped.
    """
    names = np.asarray(phase_names).reshape(-1)
    amounts = np.asarray(np_values, dtype=float).reshape(-1)
    if names.shape != amounts.shape:
        raise ValueError(f"phase names and amounts differ in length: {names.shape[0]} and {amounts.shape[0]}")
    liquids = {str(n).upper() for n in liquid_names}
    flags, named, summed = set(), [], {}
    for name, amount in zip(names, amounts):
        name = str(name)
        if not name.strip():                       # padding vertex: ignored, whatever its NP is
            continue
        named.append((name, float(amount)))
        if not math.isfinite(float(amount)):
            flags.add("nan_np_on_named_vertex")
    finite = [(n, a) for n, a in named if math.isfinite(a)]
    np_sum = math.fsum(a for _, a in finite)
    if abs(np_sum - 1.0) > tol:
        flags.add("np_sum_not_one")
    if any(a < NEGATIVE_NP for _, a in finite):
        flags.add("negative_np")
    for name, amount in finite:
        summed[name] = summed.get(name, 0.0) + amount
    phases = {n: round(a, DECIMALS) for n, a in sorted(summed.items()) if a > MIN_LISTED}
    blocked = flags & {"nan_np_on_named_vertex", "np_sum_not_one", "negative_np"}
    f_liquid = None
    if not blocked:
        f_liquid = math.fsum(a for n, a in finite if n.upper() in liquids)
        if not 0.0 <= round(f_liquid, DECIMALS) <= 1.0:
            flags.add("clipped_rounding")
    return {"f_liquid": f_liquid, "np_sum": np_sum, "flags": sorted(flags), "phases": phases}


def printed_fraction(f_liquid):
    """The value written to the record: rounded to 6 decimals and, if a hair outside [0, 1], clipped (the helper has flagged it)."""
    if f_liquid is None:
        return None
    return min(1.0, max(0.0, round(float(f_liquid), DECIMALS)))


# ------------------------------------------------------------------------------------------------ the engine (imported lazily)
_ENGINE = None


def _engine():
    """The engine's own objects, imported on first use (pycalphad is needed only to compute, not to read a record).
    ``ser_function``, ``g_ser_at`` and ``merge_databases`` are the engine's objects, not copies (a test checks identity)."""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE
    import pycalphad
    from pycalphad import Database, variables as v
    import general_ensemble as G                           # stage_five; adds stage_three to sys.path
    from tdb_merge import merge_databases                  # the repository's merge (stage_three)

    def build_db(paths):
        """Merge in the given (stored merge_priority) order, write to a temporary TDB, read back: as `_evaluate_combo` does."""
        with tempfile.TemporaryDirectory(prefix="liquid_fraction_") as tmp:
            tmp_tdb = Path(tmp) / "merged.tdb"
            merged = merge_databases(list(paths), report=lambda msg: None)
            merged.to_file(str(tmp_tdb), fmt="tdb", if_exists="overwrite", if_incompatible="ignore")
            return Database(str(tmp_tdb))

    def phases_of(db, suppress):
        suppress = {s.upper() for s in suppress}
        return [ph for ph in sorted(db.phases.keys()) if ph.upper() not in suppress]

    def solve(db, elements, x_map, T, phases):
        """The engine's direct call (no fallback): (G in J/mol-atom, flat phase names, flat amounts); raises if it fails."""
        comps = [e for e in elements + ["VA"] if e in db.elements]
        cond = {v.X(el): x_map[el] for el in elements[:-1]}      # the first two elements of a ternary, as in `_threshold_block`
        cond.update({v.T: float(T), v.P: 101325, v.N: 1})
        eq = pycalphad.equilibrium(db, comps, phases, cond, calc_opts={"pdens": 500})      # looked up at call time (a test can patch it)
        g = float(eq.GM.values.squeeze())
        return g, np.asarray(eq.Phase.values).reshape(-1), np.asarray(eq.NP.values, dtype=float).reshape(-1)

    def threshold_kJ(db, elements, x_map, T, g):
        ser_names = {el: G.ser_function(db, el) for el in elements}
        return (g - G.g_ser_at(db, ser_names, T, x_map)) / 1000.0

    _ENGINE = SimpleNamespace(
        pycalphad_version=pycalphad.__version__, engine_rules_version=G.ENGINE_RULES_VERSION, min_x_floor=G.MIN_X_FLOOR,
        ser_function=G.ser_function, g_ser_at=G.g_ser_at, merge_databases=merge_databases, canonicalize=canonicalize,
        build_db=build_db, phases_of=phases_of, solve=solve, threshold_kJ=threshold_kJ)
    return _ENGINE


# ------------------------------------------------------------------------------------------------ the composition override
def parse_composition_args(tokens, elements) -> dict:
    """``["FE=9", "SI=4", "LA=1"]`` -> {"FE": 9.0, "SI": 4.0, "LA": 1.0}. Every element of ``elements`` (the report's
    `elements_priority_order`) must be given exactly once; values are fractions or stoichiometry, finite and not negative (a zero is floored
    later, as in the engine). Raises ``ValueError`` with the reason."""
    elements = [e.upper() for e in elements]
    out = {}
    for token in tokens:
        name, sep, value = str(token).partition("=")
        name = name.strip().upper()
        if not sep or not name:
            raise ValueError(f"{token!r} is not EL=VALUE")
        if name not in elements:
            raise ValueError(f"{name} is not an element of this report ({', '.join(elements)})")
        if name in out:
            raise ValueError(f"{name} is given twice")
        try:
            number = float(value)
        except ValueError:
            raise ValueError(f"the value of {name} is not a number: {value!r}") from None
        if not math.isfinite(number) or number < 0:
            raise ValueError(f"the value of {name} must be finite and not negative: {value!r}")
        out[name] = number
    missing = [e for e in elements if e not in out]
    if missing:
        raise ValueError(f"missing element(s): {', '.join(missing)} (every element of {', '.join(elements)} must be given)")
    if not any(v > 0 for v in out.values()):
        raise ValueError("at least one value must be positive")
    return out


def normalize_composition(values: dict, elements, eng) -> dict:
    """Exactly the arithmetic of `rethreshold_at_composition`: each value ``max(value, MIN_X_FLOOR)``, then divided by the sum.
    ``eng.min_x_floor`` is the engine's ``MIN_X_FLOOR`` (imported, not copied)."""
    raw = {e: max(float(values.get(e, 0.0)), eng.min_x_floor) for e in [str(x).upper() for x in elements]}
    total = sum(raw.values())
    return {e: v / total for e, v in raw.items()}


# ------------------------------------------------------------------------------------------------ one point
def solve_point(eng, db, elements, x_map, T, phases, allow_fallback=False) -> dict:
    """One equilibrium. Direct first (exactly one call). If it raises or G is not finite (the engine's `_eq_point` criterion) and
    ``allow_fallback`` is true, every phase of the sorted list is dropped in turn as in the engine's `solve_with_fallback`: among the calls
    that succeed (finite G) the LOWEST G wins, strict ``<`` so the first in sorted order wins a tie. Returns a dict: ``status`` (``ok`` /
    ``fallback`` / ``failed_direct``), and for a success ``g``, ``names``, ``amounts`` (the arrays of the winning call), for a fallback also
    ``dropped_phase`` and ``n_fallback_candidates_ok``; for a failure ``reason`` (``fallback_failed`` if every candidate failed too)."""
    try:
        g, names, amounts = eng.solve(db, elements, x_map, T, phases)
        if not math.isfinite(g):
            raise ValueError("G is not finite")
        return {"status": "ok", "g": g, "names": names, "amounts": amounts}
    except Exception as err:
        direct_error = f"{type(err).__name__}: {str(err)[:150]}"
    if not allow_fallback:
        return {"status": "failed_direct", "reason": direct_error}
    best, n_ok = None, 0
    for drop in sorted(phases):
        try:
            g, names, amounts = eng.solve(db, elements, x_map, T, [p for p in sorted(phases) if p != drop])
            if not math.isfinite(g):
                continue
        except Exception:
            continue
        n_ok += 1
        if best is None or g < best["g"]:
            best = {"g": g, "names": names, "amounts": amounts, "dropped_phase": drop}
    if best is None:
        return {"status": "failed_direct", "reason": "fallback_failed", "direct_error": direct_error}
    return {"status": "fallback", "n_fallback_candidates_ok": n_ok, **best}


# ------------------------------------------------------------------------------------------------ one combination
def index_tdb_files(tdb_dir) -> dict:
    """File name -> sorted list of paths, recursive under ``tdb_dir`` (exact names; a name found twice is ambiguous)."""
    index = {}
    for path in sorted(Path(tdb_dir).rglob("*")):
        if path.is_file():
            index.setdefault(path.name, []).append(path)
    return index


def _r6(x):
    return None if x is None else round(float(x), DECIMALS)


def evaluate_combo(combo: dict, ctx: dict, eng) -> dict:
    """One surviving combination: the per-temperature entries of the record (see the module docstring)."""
    entry = {"combo_id": combo["combo_id"], "files": list(combo.get("merge_priority") or combo["files"]), "temperatures": {},
             "flags": [], "liquid_name_unexpected": []}
    temps = ctx["temperatures"]

    def not_evaluated(reason):
        entry["status"], entry["reason"] = "not_evaluated", reason
        entry["temperatures"] = {t: {"f_liquid": None, "status": "not_evaluated", "reason": reason, "threshold_recomputed_kJ": None,
                                     "threshold_stored_kJ": None if ctx.get("override") else (combo.get("thresholds_kJ") or {}).get(t),
                                     "drift_kJ": None, "phases": {},
                                     "np_sum": None, "flags": []} for t in temps}
        return entry

    paths = []
    for name in entry["files"]:
        found = ctx["tdb_index"].get(name, [])
        if not found:
            return not_evaluated(f"missing TDB file: {name}")
        if len(found) > 1:
            return not_evaluated(f"ambiguous TDB file: {name} found {len(found)} times")
        paths.append(found[0])
    try:
        db = eng.build_db(paths)
    except Exception as err:
        return not_evaluated(f"merge failed: {type(err).__name__}: {str(err)[:150]}")
    phases = eng.phases_of(db, ctx["suppress"])
    liq_like = sorted(ph for ph in db.phases if "LIQ" in ph.upper())
    unexpected = [ph for ph in liq_like if ph.upper() not in {n.upper() for n in ctx["liquid_names"]}]
    entry["liquid_name_unexpected"] = unexpected
    if unexpected:
        entry["flags"].append("liquid_name_unexpected")
    entry["status"] = "evaluated"
    for t in temps:
        T = float(t)
        stored = None if ctx.get("override") else (combo.get("thresholds_kJ") or {}).get(t)     # the stored thresholds are at the target composition
        point = {"f_liquid": None, "status": "ok", "threshold_recomputed_kJ": None, "threshold_stored_kJ": stored, "drift_kJ": None,
                 "phases": {}, "np_sum": None, "flags": []}
        sol = solve_point(eng, db, ctx["elements"], ctx["x_map"], T, phases, ctx.get("allow_fallback", False))
        if sol["status"] == "failed_direct":           # an honest null with a status, never 0.0
            point.update(status="failed_direct", reason=sol["reason"])
            entry["temperatures"][t] = point
            continue
        g = sol["g"]
        res = liquid_fraction(sol["names"], sol["amounts"], ctx["liquid_names"])
        point.update(f_liquid=printed_fraction(res["f_liquid"]), np_sum=_r6(res["np_sum"]), phases=res["phases"], flags=list(res["flags"]))
        if sol["status"] == "fallback":                # labelled: the fraction belongs to an equilibrium with one phase removed
            point.update(status="fallback", dropped_phase=sol["dropped_phase"], n_fallback_candidates_ok=sol["n_fallback_candidates_ok"])
            point["flags"] = sorted(set(point["flags"]) | {"fallback_used"})
        thr = eng.threshold_kJ(db, ctx["elements"], ctx["x_map"], T, g)         # from the G of the equilibrium the fraction comes from
        point["threshold_recomputed_kJ"] = _r6(thr)
        if ctx.get("override"):
            entry.setdefault("_thr4", {})[t] = round(thr, 4)       # as `_threshold_block` stores it; used by the band check, not recorded
        elif stored is not None:
            point["drift_kJ"] = _r6(thr - float(stored))
            if abs(thr - float(stored)) > DRIFT_TOL_KJ:
                point["flags"] = sorted(set(point["flags"]) | {"threshold_mismatch"})
        else:
            point["flags"] = sorted(set(point["flags"]) | {"no_stored_threshold"})
        entry["temperatures"][t] = point
    return entry


def _pool_worker(args):
    combo, ctx = args
    return evaluate_combo(combo, ctx, _engine())


# ------------------------------------------------------------------------------------------------ the record
def summarize(entries: list, temps: list, with_fallback: bool = False) -> dict:
    """Per temperature over the combinations with ``f_liquid`` not null (a null is never counted as 0). The median is
    ``numpy.median``, the call of the engine's ``summarize_thresholds``."""
    out = {}
    for t in temps:
        vals = [e["temperatures"][t]["f_liquid"] for e in entries if e["temperatures"][t]["f_liquid"] is not None]
        n_null = len(entries) - len(vals)
        block = {"n_evaluated": len(vals), "n_null": n_null, "median": None, "min": None, "max": None,
                 "n_liquid_gt_0": sum(x > 0 for x in vals), "n_liquid_gt_0_005": sum(x > GT_SMALL for x in vals)}
        if vals:
            arr = np.asarray(vals, dtype=float)
            block.update(median=_r6(np.median(arr)), min=_r6(arr.min()), max=_r6(arr.max()))
        if with_fallback:
            block["n_fallback"] = sum(e["temperatures"][t].get("status") == "fallback" for e in entries)
        out[t] = block
    return out


def build_payload(report: dict, report_name: str, report_sha256: str, entries: list, temps: list, *, running_pycalphad, running_engine=None,
                  partial=False, liquid_names=LIQUID_NAMES, allow_fallback=False, evaluation_composition=None, band_check=None) -> dict:
    """The payload that is canonicalised and hashed (plain types only; no timestamp, host or path). ``evaluation_composition`` (the normalised
    override) switches on the override keys; ``band_check`` (the dict of `compute_band_check`) adds the stored-band check. Without them the
    payload has exactly the keys of the earlier versions."""
    drifts = [abs(p["drift_kJ"]) for e in entries for p in e["temperatures"].values() if p.get("drift_kJ") is not None]
    drift_ok = not any("threshold_mismatch" in p["flags"] for e in entries for p in e["temperatures"].values())
    payload = {
        "tool": TOOL, "tool_version": TOOL_VERSION, "allow_fallback": bool(allow_fallback),
        "report_file": report_name, "report_sha256": report_sha256,
        "spec_sha256": report.get("spec_sha256"), "tdb_collection_sha256": report.get("tdb_collection_sha256"),
        "tdb_collection_check": "not_checked",
        "pycalphad_version": {"running": running_pycalphad, "report": report.get("pycalphad_version"),
                              "differs": running_pycalphad != report.get("pycalphad_version")},
        "engine_rules_version": report.get("engine_rules_version"),
        "target_composition": report.get("target_composition"),
        "temperatures": [float(t) for t in temps],
        "liquid_names": list(liquid_names), "drift_tol_kJ": DRIFT_TOL_KJ,
        "drift_ok": drift_ok, "max_abs_drift_kJ": _r6(max(drifts)) if drifts else None,
        "combinations": [{"combo_id": e["combo_id"], "files": e["files"], "status": e.get("status"),
                          **({"reason": e["reason"]} if e.get("reason") else {}),
                          "flags": sorted(e["flags"]), "liquid_name_unexpected": sorted(e["liquid_name_unexpected"]),
                          "temperatures": e["temperatures"]} for e in entries],
        "summary": summarize(entries, temps, with_fallback=allow_fallback),
        "combos_with_liquid_name_unexpected": [e["combo_id"] for e in entries if e["liquid_name_unexpected"]],
    }
    if allow_fallback:
        points = [p for e in entries for p in e["temperatures"].values() if p.get("status") == "fallback"]
        dropped = {}
        for p in points:
            dropped[p["dropped_phase"]] = dropped.get(p["dropped_phase"], 0) + 1
        payload["dropped_phases"] = dict(sorted(dropped.items()))
        payload["combos_with_fallback"] = [e["combo_id"] for e in entries if any(p.get("status") == "fallback" for p in e["temperatures"].values())]
    if evaluation_composition is not None:
        payload["composition_mode"] = "override"
        payload["evaluation_composition"] = {e: round(float(v), 9) for e, v in evaluation_composition.items()}
        payload["report_target_composition"] = report.get("target_composition")
        payload["drift_check"] = "not_applicable_composition_override"        # the stored thresholds are at the target composition
        payload["drift_ok"] = None
        payload["max_abs_drift_kJ"] = None
        if band_check is not None:
            payload["band_check"] = band_check["band_check"]
            payload["band_check_ok"] = band_check["band_check_ok"]
    if partial:
        payload["partial"] = True
    return payload


def compute_band_check(entries: list, temps: list, screen: dict, material_id: str, evaluation_composition: dict, *, screen_name="screen.json",
                       screen_sha256="") -> dict:
    """The stored-band check: the band recomputed from the per-combination thresholds (rounded to 4 decimals first, as the engine stores them;
    then numpy median and 5th / 95th percentile, as `summarize_thresholds`) against the stored ``threshold_composition`` block of
    ``material_id`` in the rows of ``screen["comparison"]``, at every temperature (those of the recomputation and those of the screen file for
    this material: one missing on either side fails). Per temperature: the three stored and recomputed values, the differences, ``n_stored`` and
    ``n_used`` (combinations that evaluated), whether the stored composition equals the evaluation composition to 1e-6, and ``ok``.
    ``band_check_ok`` is true only if at least one temperature was checked and every one is ok."""
    rows = {}
    for r in screen.get("comparison", []):
        if r.get("material_id") == material_id and r.get("T_K") is not None:
            rows.setdefault(str(float(r["T_K"])), r)
    all_temps = sorted(set(temps) | set(rows), key=float)
    out = {}
    for t in all_temps:
        entry = {"ok": False}
        row, block = rows.get(t), (rows.get(t) or {}).get("threshold_composition")
        vals = [e["_thr4"][t] for e in entries if t in e.get("_thr4", {})] if t in temps else None
        if row is None:
            entry["reason"] = "temperature missing from the screen file"
        elif not block:
            entry["reason"] = "no stored threshold_composition block for this material at this temperature"
        elif vals is None:
            entry["reason"] = "temperature not recomputed"
        elif not vals:
            entry["reason"] = "no combination evaluated at this temperature"
            entry["n_stored"], entry["n_used"] = block.get("n"), 0
        else:
            arr = np.asarray(vals, dtype=float)
            recomputed = {"median_kJ": round(float(np.median(arr)), 4), "p05_kJ": round(float(np.percentile(arr, 5)), 4),
                          "p95_kJ": round(float(np.percentile(arr, 95)), 4)}
            stored = {k: block.get(k) for k in recomputed}
            diff = {k: (None if stored[k] is None else round(recomputed[k] - float(stored[k]), 6)) for k in recomputed}
            comp_stored = {str(k).upper(): float(v) for k, v in (block.get("composition") or {}).items()}
            comp_ok = set(comp_stored) == set(evaluation_composition) and all(
                abs(comp_stored[k] - evaluation_composition[k]) <= COMPOSITION_TOL for k in comp_stored)
            band_ok = all(d is not None and abs(d) <= BAND_TOL_KJ for d in diff.values())
            entry.update(stored=stored, recomputed=recomputed, difference=diff, n_stored=block.get("n"), n_used=len(vals),
                         composition_ok=bool(comp_ok), band_ok=bool(band_ok))
            entry["ok"] = bool(band_ok and comp_ok and block.get("n") == len(vals))
        out[t] = entry
    return {"band_check": {"screen_file": screen_name, "screen_sha256": screen_sha256, "material_id": material_id, "tolerance_kJ": BAND_TOL_KJ,
                           "composition_tolerance": COMPOSITION_TOL, "temperatures": out},
            "band_check_ok": bool(out) and all(v["ok"] for v in out.values())}


def make_record(payload: dict, *, host=None, generated_utc=None) -> dict:
    """``{"payload", "payload_sha256", "meta"}``: the hash is over the canonical JSON text of the payload only."""
    return {"payload": payload, "payload_sha256": payload_sha256(canonicalize(payload)),
            "meta": {"generated_utc": generated_utc or datetime.now(timezone.utc).isoformat(), "host": host or socket.gethostname()}}


def verify_record(record: dict) -> bool:
    return payload_sha256(canonicalize(record["payload"])) == record["payload_sha256"]


def evaluate_report(report: dict, tdb_dir, *, report_name="report.json", report_sha256="", workers=1, limit=None, combos=None, eng=None,
                    allow_fallback=False, composition=None, band_check=None) -> dict:
    """The payload for the survivors of ``report`` (see the module docstring). ``composition`` (element -> value, every element of the
    report) switches on the override at that composition; ``band_check`` = ``{"screen": dict, "name": str, "sha256": str, "material_id": str}``
    (only with ``composition``) adds the stored-band check."""
    if band_check is not None and composition is None:
        raise ValueError("the stored-band check needs a composition override")
    survivors = [c for c in report["combinations"] if c.get("survived")]
    partial = False
    if combos:
        wanted = set(combos)
        survivors = [c for c in survivors if c["combo_id"] in wanted]
        partial = True
    if limit is not None:
        survivors = survivors[:int(limit)]
        partial = True
    temps = sorted({t for c in survivors or report["combinations"] for t in (c.get("thresholds_kJ") or {})}, key=float)
    elements = [str(e).upper() for e in report["elements_priority_order"]]
    eng = eng or _engine()
    evaluation = normalize_composition(composition, elements, eng) if composition is not None else None
    x_map = evaluation if evaluation is not None else {k.upper(): float(x) for k, x in report["target_composition"].items()}
    ctx = {"elements": elements, "x_map": x_map, "temperatures": temps, "override": evaluation is not None,
           "suppress": sorted({s.upper() for c in survivors for s in (c.get("suppressed_phases") or []) + (c.get("suppress_absent") or [])}),
           "liquid_names": list(LIQUID_NAMES), "tdb_index": index_tdb_files(tdb_dir), "allow_fallback": bool(allow_fallback)}
    if workers and workers > 1 and len(survivors) > 1 and eng is _ENGINE:
        from multiprocessing import Pool
        with Pool(processes=workers) as pool:
            entries = pool.map(_pool_worker, [(c, ctx) for c in survivors])
    else:
        entries = [evaluate_combo(c, ctx, eng) for c in survivors]
    band = None
    if band_check is not None:
        band = compute_band_check(entries, temps, band_check["screen"], band_check["material_id"], {e: round(v, 9) for e, v in evaluation.items()},
                                  screen_name=band_check["name"], screen_sha256=band_check["sha256"])
    return build_payload(report, report_name, report_sha256, entries, temps, running_pycalphad=getattr(eng, "pycalphad_version", None), partial=partial,
                         allow_fallback=allow_fallback, evaluation_composition=evaluation, band_check=band)


# ------------------------------------------------------------------------------------------------ the published Nd-Fe-B check
def compare_with_published_ndfeb(record_payload: dict) -> dict:
    """Compare a record of the 78 Nd-Fe-B survivors with ``PUBLISHED_NDFEB`` (absolute tolerance ``PUBLISHED_TOL``, three published decimals).
    Per temperature: ``match`` / ``mismatch`` (with every compared number) / ``new_not_compared`` (1100 K and 1200 K, never published) /
    ``missing`` (the record has no such temperature). ``all_match`` is True only if every published temperature matches. A mismatch is a
    finding, reported as it is."""
    summary = record_payload.get("summary", {})
    out = {"temperatures": {}, "tolerance": PUBLISHED_TOL}
    for t, wanted in PUBLISHED_NDFEB.items():
        got = summary.get(t)
        if got is None:
            out["temperatures"][t] = {"status": "missing"}
            continue
        rows = {}
        for key, pub in wanted.items():
            value = got.get(key)
            if value is None:
                rows[key] = {"published": pub, "record": None, "ok": False}
            else:
                rows[key] = {"published": pub, "record": value, "difference": round(float(value) - float(pub), 6),
                             "ok": abs(float(value) - float(pub)) <= PUBLISHED_TOL}
        out["temperatures"][t] = {"status": "match" if all(r["ok"] for r in rows.values()) else "mismatch", "compared": rows}
    for t in PUBLISHED_NOT_PUBLISHED:
        out["temperatures"][t] = {"status": "new_not_compared", "record": summary.get(t)}
    out["all_match"] = all(v["status"] == "match" for t, v in out["temperatures"].items() if t in PUBLISHED_NDFEB)
    return out


# ------------------------------------------------------------------------------------------------ command line
def format_summary(payload: dict) -> list:
    lines = [f"{TOOL} {TOOL_VERSION}: {len(payload['combinations'])} combination(s), drift_ok={payload['drift_ok']}, "
             f"max |drift| = {payload['max_abs_drift_kJ']} kJ (tolerance {DRIFT_TOL_KJ})" + (", PARTIAL" if payload.get("partial") else ""),
             f"{'T (K)':>7} | {'n':>4} | {'null':>4} | {'median':>8} | {'min':>8} | {'max':>8} | {'f>0':>4} | {'f>0.005':>7}"]
    for t, s in payload["summary"].items():
        fmt = lambda x: "-" if x is None else f"{x:.6f}"                    # noqa: E731
        lines.append(f"{float(t):>7.0f} | {s['n_evaluated']:>4} | {s['n_null']:>4} | {fmt(s['median']):>8} | {fmt(s['min']):>8} | "
                     f"{fmt(s['max']):>8} | {s['n_liquid_gt_0']:>4} | {s['n_liquid_gt_0_005']:>7}")
    if payload.get("allow_fallback"):
        n = sum(s.get("n_fallback", 0) for s in payload["summary"].values())
        if n:
            dropped = ", ".join(f"{k} ({v})" for k, v in payload["dropped_phases"].items())
            lines.append(f"fallback used at {n} point(s), dropped phase(s): {dropped}; the stored thresholds of these combinations come from "
                         "the same fallback only if drift_ok")
    if payload.get("composition_mode") == "override":
        comp = ", ".join(f"{k} {v:.6f}" for k, v in payload["evaluation_composition"].items())
        lines.append(f"composition override: {comp}; drift check not applicable")
        if payload.get("allow_fallback"):
            lines.append(f"combinations with at least one fallback point: {len(payload.get('combos_with_fallback', []))}")
        if "band_check" in payload:
            bc = payload["band_check"]
            bad = [t for t, v in bc["temperatures"].items() if not v["ok"]]
            lines.append(f"stored-band check ({bc['material_id']} in {bc['screen_file']}): band_check_ok={payload['band_check_ok']}"
                         + (f"; not ok at {', '.join(bad)} K" if bad else ""))
    if payload["combos_with_liquid_name_unexpected"]:
        lines.append("combinations with an unexpected liquid-like phase name: " + ", ".join(payload["combos_with_liquid_name_unexpected"]))
    return lines


def exit_code(payload: dict) -> int:
    not_evaluated = any(c["status"] == "not_evaluated" or p["status"] not in ("ok", "fallback")      # a labelled fallback point counts as evaluated
                        for c in payload["combinations"] for p in c["temperatures"].values())
    if payload["drift_ok"] is False or payload.get("band_check_ok") is False:          # a mismatch is never hidden by an incomplete run
        return 1
    return 3 if not_evaluated else 0


def main(argv=None, eng=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", type=Path, help="a frozen ensemble report (JSON)")
    ap.add_argument("--tdb-dir", type=Path, default=None, help="folder with the TDB files (default: environment SGTE_BINARY_DIR)")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--limit", type=int, default=None, help="only the first N survivors (the record is marked partial)")
    ap.add_argument("--combo", action="append", default=None, metavar="ID", help="only this combination id (repeatable; the record is marked partial)")
    ap.add_argument("--allow-fallback", action="store_true", help="retry a failed point as the engine does (leave-one-phase-out); labelled, off by default")
    ap.add_argument("--composition", nargs="+", default=None, metavar="EL=VALUE",
                    help="evaluate at this composition instead of the report's target (every element, fractions or stoichiometry, e.g. FE=9 SI=4 LA=1)")
    ap.add_argument("--check-band", type=Path, default=None, metavar="SCREEN.json", help="with --composition: compare with the stored band of --material-id")
    ap.add_argument("--material-id", default=None, help="with --check-band: the material id of the screen file's comparison rows")
    ap.add_argument("--out", type=Path, default=None, help="write the record here; without it only the summary is printed")
    args = ap.parse_args(argv)
    if (args.check_band is None) != (args.material_id is None):
        ap.error("--check-band and --material-id are required together")
    if args.check_band is not None and args.composition is None:
        ap.error("--check-band and --material-id are only valid with --composition")
    tdb_dir = args.tdb_dir or (Path(os.environ["SGTE_BINARY_DIR"]) if os.environ.get("SGTE_BINARY_DIR") else None)
    if tdb_dir is None:
        ap.error("--tdb-dir or the environment variable SGTE_BINARY_DIR is required")
    if args.workers < 1 or (args.limit is not None and args.limit < 1):
        ap.error("--workers and --limit must be at least 1")
    try:
        raw = args.report.read_bytes()
        report = json.loads(raw)
        if not Path(tdb_dir).is_dir():
            raise FileNotFoundError(f"TDB directory not found: {tdb_dir}")
        for key in ("combinations", "target_composition", "elements_priority_order"):
            if key not in report:
                raise KeyError(f"the report has no {key!r}")
    except (OSError, ValueError, KeyError) as err:
        print(f"cannot read the report or the TDB directory: {type(err).__name__}: {err}", file=sys.stderr)
        return 4
    override, band = None, None
    if args.composition is not None:
        try:
            override = parse_composition_args(args.composition, report["elements_priority_order"])
        except ValueError as err:
            ap.error(f"--composition: {err}")
    if args.check_band is not None:
        try:
            screen_raw = args.check_band.read_bytes()
            screen = json.loads(screen_raw)
            if not isinstance(screen.get("comparison"), list):
                raise KeyError("the screen file has no 'comparison' list")
        except (OSError, ValueError, KeyError, AttributeError) as err:
            print(f"cannot read the screen file: {type(err).__name__}: {err}", file=sys.stderr)
            return 4
        band = {"screen": screen, "name": args.check_band.name, "sha256": hashlib.sha256(screen_raw).hexdigest(), "material_id": args.material_id}
    payload = evaluate_report(report, tdb_dir, report_name=args.report.name, report_sha256=hashlib.sha256(raw).hexdigest(),
                              workers=args.workers, limit=args.limit, combos=args.combo, eng=eng, allow_fallback=args.allow_fallback,
                              composition=override, band_check=band)
    for line in format_summary(payload):
        print(line)
    if args.out:
        record = make_record(payload)
        args.out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"record written: {args.out} (payload sha256 {record['payload_sha256']})")
    return exit_code(payload)


if __name__ == "__main__":
    sys.exit(main())
