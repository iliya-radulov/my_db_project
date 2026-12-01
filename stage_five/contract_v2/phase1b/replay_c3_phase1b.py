#!/usr/bin/env python3
"""Contract v2.1 Phase 1b: the C3 replay with STORED liquid fractions (read-only).

  python -I -B stage_five/contract_v2/phase1b/replay_c3_phase1b.py [--out stage_five/contract_v2/phase1b/C3_phase1b_report.md]

Phase 1 (`replay/replay_c3.py`) used an ASSUMED liquid fraction because none was stored. Since Step C2 three hashed records exist in
`stage_five/records/`. This script repeats the replay with the stored fractions and with nothing else changed: the TempPoints are built as
Phase 1 builds them, `classify_candidate` of the frozen module is called, and what it returns is printed. It is NOT the campaign of the
contract (no candidate list, no other route). Nothing is computed: no network, no Materials Project, no SISSO, no CALPHAD, no database.

* Every input is hash-checked first; a mismatch stops that part and the report says so. The three records are checked twice (file sha256
  printed, `payload_sha256` recomputed with `liquid_fraction.verify_record`) and refused if partial or if a median is null.
* The frozen module is imported by path (never edited, never copied); the Phase 1 helpers are imported from `replay/replay_c3.py` (frozen);
  `verify_record` comes from `liquid_fraction.py`. No logic is copied.
* A regression runs the SAME code path with the Phase 1 ASSUMED fractions and requires the Phase 1 numbers, so that any difference in the
  new numbers can only come from the fractions. If the frozen module does not reproduce them the script stops (exit 1) and writes nothing.
* The only thing written is the report (no timestamp: a second run gives the same bytes).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
FOLDER = REPO / "stage_five" / "contract_v2"
PHASE1B = FOLDER / "phase1b"
for _p in (REPO / "stage_five",):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


R1 = _load("replay_c3", FOLDER / "replay" / "replay_c3.py")            # the frozen Phase 1 helpers (verify, load, table, slope, per-T rows)
import liquid_fraction as LF                                           # noqa: E402  verify_record (imported, not copied)

REC_DIR = "stage_five/records/"
RECORDS = {
    "nd": ("liquid_fraction_B-Fe-Nd_Nd2Fe14B.json", "6b7d036759fc7b9601617cf7b2a1b51c697599ca43ca5048f28272677f5239a7", "Nd2Fe14B"),
    "proto": ("liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json", "07a6625f3b550ed2be576518089661a7df008004b56b6aea7cb820c19f5d7d76", "LaFe9Si4"),
    "target": ("liquid_fraction_Fe-La-Si_La7.1Fe82.1Si10.8.json", "c59a74c88d568c18c2ab19151d34a3b073ea2cdde12cbb033650ed8f04661c40", "listed only"),
}
INPUTS = [R1.SCREEN, R1.ENSEMBLE, R1.SISSO]
GRID = R1.GRID
COMPOSITION_TOL = 1e-6
# Phase 1 numbers the regression must reproduce under the ASSUMED fractions (stage_five/contract_v2/replay/C3_replay_report.md)
PHASE1 = {"lafe_d800": -2.6240, "lafe_slope_8": 7.569, "nd_slope_masked": 9.1900, "nd_slope_all8": 14.5183}


# --------------------------------------------------------------------------------------------- the frozen module and the inputs
def load_frozen():
    """The frozen reference module, checked against the manifest and imported by path (as `replay_c3.py` does). ``(module, hash)``."""
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / R1.MANIFEST).read_text(encoding="utf-8").splitlines() if ln.strip()}
    ok, got = R1.verify(R1.REF, man.get("stage5_contract_v2_1_ref.py", ""))
    if not ok:
        raise RuntimeError(f"{R1.REF} is missing or differs from the manifest ({got})")
    return _load("stage5_contract_v2_1_ref", REPO / R1.REF), got


def check_inputs():
    return {rel: R1.verify(rel, R1.EXPECTED[rel]) for rel in INPUTS}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_record(key, rec_dir=None):
    """``(record, file_sha256)`` of one of the three records."""
    path = (rec_dir or REPO / "stage_five" / "records") / RECORDS[key][0]
    return json.loads(path.read_text(encoding="utf-8")), sha256_file(path)


def check_record(key, record, screen_composition=None):
    """The list of problems of a record (empty = usable): the payload hash must recompute and equal the one named in the scope; the record must
    not be partial; all eight temperatures must have a median that is not null; the prototype record must be an override record whose band
    check passed and whose evaluation composition equals the stored composition of the screen file to 1e-6."""
    problems = []
    p = record.get("payload", {})
    if not LF.verify_record(record):
        problems.append("payload_sha256 does not recompute from the payload")
    if record.get("payload_sha256") != RECORDS[key][1]:
        problems.append(f"payload_sha256 {record.get('payload_sha256')} is not the expected {RECORDS[key][1]}")
    if p.get("partial"):
        problems.append("the record is partial")
    summary = p.get("summary", {})
    if sorted(summary, key=float) != sorted(GRID, key=float):
        problems.append(f"the temperatures are {sorted(summary, key=float)}, not the grid {GRID}")
    for t in GRID:
        if summary.get(t, {}).get("median") is None:
            problems.append(f"the liquid-fraction median at {t} K is null")
    if key == "proto":
        if p.get("composition_mode") != "override":
            problems.append(f"composition_mode is {p.get('composition_mode')!r}, not 'override'")
        if p.get("band_check_ok") is not True:
            problems.append(f"band_check_ok is {p.get('band_check_ok')!r}, not true")
        ev = p.get("evaluation_composition") or {}
        if screen_composition is None:
            problems.append("no stored composition to compare the evaluation composition with")
        elif set(ev) != set(screen_composition) or any(abs(ev[k] - screen_composition[k]) > COMPOSITION_TOL for k in screen_composition):
            problems.append(f"evaluation_composition {ev} differs from the stored composition {screen_composition} by more than {COMPOSITION_TOL}")
    return problems


def fl_table(c, record):
    """Per temperature: the liquid fraction used (``median`` of the matching record, contract section 6), min, max, the number of combinations
    at or below the frozen mask limit and the number evaluated."""
    p = record["payload"]
    out = {}
    for t in GRID:
        s = p["summary"][t]
        vals = [pt["f_liquid"] for combo in p["combinations"] for tt, pt in combo["temperatures"].items() if tt == t and pt["f_liquid"] is not None]
        out[t] = {"median": float(s["median"]), "min": float(s["min"]), "max": float(s["max"]), "n_evaluated": int(s["n_evaluated"]),
                  "n_le": sum(v <= c.MAX_SOLID_LIQUID_FRAC for v in vals), "masked_in": float(s["median"]) <= c.MAX_SOLID_LIQUID_FRAC}
    return out


def fallback_facts(record):
    """What the record itself says about the fallback (read from it, never copied from a scope)."""
    p = record["payload"]
    pts = [pt for combo in p["combinations"] for pt in combo["temperatures"].values()]
    return {"allow_fallback": p.get("allow_fallback"), "dropped_phases": p.get("dropped_phases", {}), "combos_with_fallback": p.get("combos_with_fallback", []),
            "n_points": len(pts), "n_fallback": sum(pt.get("status") == "fallback" for pt in pts), "n_combinations": len(p["combinations"])}


# --------------------------------------------------------------------------------------------- the two cases
def lafe_inputs(J):
    rows = sorted((r for r in J["comparison"] if r["material_id"] == "mp-662529-GGA"), key=lambda r: r["T_K"])
    cand = next(x for x in J["sisso"]["candidates"] if x["material_id"] == "mp-662529-GGA")
    return rows, cand


def lafe_points(c, rows, fl, use_ser=False):
    """The TempPoints of Phase 1 (`case_lafe9si4`), with the liquid fraction taken from ``fl`` (T string -> value) and, for the sensitivity,
    g taken from `dGf_sisso_ser_kJ` instead of `dGf_sisso_kJ`."""
    key = "dGf_sisso_ser_kJ" if use_ser else "dGf_sisso_kJ"
    return [c.TempPoint(r["T_K"], r["threshold_composition"]["p05_kJ"], r["threshold_composition"]["median_kJ"], r["threshold_composition"]["p95_kJ"],
                        float(fl[str(float(r["T_K"]))]), r[key]) for r in rows]


def classify_lafe(c, J, fl, use_ser=False):
    rows, cand = lafe_inputs(J)
    gates = J["ensemble"]["gates"]
    scope = "target" if cand["matches_target_composition"] else "prototype_only"
    points = lafe_points(c, rows, fl, use_ser)
    g_in = c.GateInputs(bool(gates["G1_survival"]["pass"]), bool(gates["G2_lineage_coverage"]["pass"]), scope, True, None, None, ())
    res = c.classify_candidate(points, g_in, "equilibrium_anneal")
    return {"rows": rows, "points": points, "res": res, "solid": c.solid_points(points),
            "slope": R1.slope_j(c, c.solid_points(points)), "d800": next(r.d_band for r in res["per_T"] if r.T_K == 800.0),
            "v11": {r["T_K"]: r["threshold_composition"]["verdict"] for r in rows}}


def nd_inputs(S, E):
    cand = next(x for x in S["candidates"] if x["material_id"] == "mp-5182-GGA")
    return cand["dGf_sisso_kJ_mol_atom"], E


def classify_nd(c, S, E, fl):
    g, ens = nd_inputs(S, E)
    td = ens["threshold_distribution"]
    pts = [c.TempPoint(float(t), td[t]["p05_kJ"], td[t]["median_kJ"], td[t]["p95_kJ"], float(fl[t]), g[t]) for t in GRID]
    gates = ens["gates"]
    g_in = c.GateInputs(bool(gates["G1_survival"]["pass"]), bool(gates["G2_lineage_coverage"]["pass"]), "target", True, None, None, ())
    res = c.classify_candidate(pts, g_in, "equilibrium_anneal")
    sol = c.solid_points(pts)
    return {"points": pts, "res": res, "solid": sol, "slope_all": R1.slope_j(c, pts), "slope_masked": R1.slope_j(c, sol)}


def assumed_fl_lafe():
    return {t: 0.0 for t in GRID}                                          # Phase 1: 0.0 at all eight temperatures


def assumed_fl_nd():
    return {t: (0.0 if float(t) <= R1.DOCUMENTED_SOLID_K else 1.0) for t in GRID}      # Phase 1: the documented 800-1375 K set


def regression(c, J, S, E):
    """The same code path with the Phase 1 ASSUMED fractions; every Phase 1 number must be reproduced. ``[(name, got, want, ok)]``."""
    lafe = classify_lafe(c, J, assumed_fl_lafe())
    nd = classify_nd(c, S, E, assumed_fl_nd())
    rows = [("LaFe9Si4 d_band at 800 K", round(lafe["d800"], 4), PHASE1["lafe_d800"]),
            ("LaFe9Si4 OLS slope over the masked points (eight)", round(lafe["slope"], 3), PHASE1["lafe_slope_8"]),
            ("Nd2Fe14B OLS slope, solid-state mask (800-1375 K)", round(nd["slope_masked"], 4), PHASE1["nd_slope_masked"]),
            ("Nd2Fe14B OLS slope, all eight temperatures", round(nd["slope_all"], 4), PHASE1["nd_slope_all8"])]
    return [(n, got, want, got == want) for n, got, want in rows], lafe, nd


# --------------------------------------------------------------------------------------------- the report
def verdicts(res):
    return {r.T_K: r.verdict.value for r in res["per_T"]}


def section7_check(c, new):
    """Contract section 7 for LaFe9Si4: the class at the prototype is stable up to 1300 K and borderline from 1375 K, `low_indicative`."""
    per = {r.T_K: r.verdict.value for r in new["res"]["per_T"]}
    stable = [t for t, v in per.items() if v == c.Verdict.STABLE_OUTSIDE_BAND.value]
    border = [t for t, v in per.items() if v == c.Verdict.BORDERLINE_WITHIN_BAND.value]
    ok = (all(per[t] == c.Verdict.STABLE_OUTSIDE_BAND.value for t in per if t <= 1300.0)
          and all(per[t] == c.Verdict.BORDERLINE_WITHIN_BAND.value for t in per if t >= 1375.0)
          and new["res"]["confidence"] == "low_indicative")
    return ok, stable, border


def build_report(c, ref_hash, inputs_ok, rec, rec_ok, J, S, E, reg, lafe_assumed, nd_assumed):
    f4, table = R1.f4, R1.table
    L = ["# C3 replay report, Phase 1b (stored liquid fractions)", "",
         "Generated by `phase1b/replay_c3_phase1b.py`; read-only replay of **stored** values through the frozen reference implementation (imported by path). "
         "No new science: no Materials Project call, no SISSO or CALPHAD run, no database, no network. **Contract v2.1 is a screening design, not a validated predictor "
         "(contract section 0)**; numbers below are replay outputs, not findings. This is Phase 1b, not the campaign: it defines no candidates. Units: kJ mol^-1 atom^-1 "
         "for energies, J mol^-1 atom^-1 K^-1 for slopes. Results are labelled: *contract v2.1 (Phase 1 frozen, hash manifest) + Phase 1b addendum*.", "",
         "## 0. Provenance and input checks", ""]
    L += table(["file", "SHA-256 (full)", "check"], [[f"`{R1.REF}`", ref_hash, f"matches `{R1.MANIFEST}`"]] + [
        [f"`{rel}`", inputs_ok[rel][1], "matches the expected hash" if inputs_ok[rel][0] else "**MISMATCH or MISSING; part stopped**"] for rel in INPUTS])
    L += ["", "Records (`stage_five/records/`), each checked twice: the file sha256 is printed, and `payload_sha256` is recomputed from the payload with "
          "`liquid_fraction.verify_record`.", ""]
    rrows = []
    for key in ("nd", "proto", "target"):
        name, want, use = RECORDS[key]
        if key not in rec:
            rrows.append([f"`{name}`", "-", want, "-", "-", "**MISSING**"])
            continue
        record, fsha = rec[key]
        probs = rec_ok[key]
        rrows.append([f"`{name}`", fsha, want, str(LF.verify_record(record)), use, "usable" if not probs else "**REFUSED: " + "; ".join(probs) + "**"])
    L += table(["record", "file sha256", "payload sha256 (expected)", "verify_record", "used for", "check"], rrows)
    L += ["", "Also checked for every record used: not partial, no null median at any of the eight temperatures; for the prototype record `composition_mode` = "
          "`override`, `band_check_ok` = true and `evaluation_composition` equal to the stored composition of the screen file to 1e-6. The target-composition "
          "La-Fe-Si record is only hash-checked and listed; it is **not** used for LaFe9Si4.", ""]
    ph = c.parameter_table_sha256()
    L += [f"Parameter-table hash computed by the module: `{ph}` ({'equals' if ph == R1.CONTRACT_PARAM_HASH else 'DIFFERS FROM'} the value printed in contract section 2). "
          f"Contract version string of the module: `{c.CONTRACT_VERSION}`.", ""]
    L += ["## 0b. Regression: the same code path with the Phase 1 ASSUMED fractions", ""]
    L += table(["number", "this code path", "Phase 1", "reproduced"], [[n, f"{got:+.4f}" if abs(got) > 0 else "0", f"{want:+.4f}", "yes" if ok else "**NO**"] for n, got, want, ok in reg])
    L += ["", "Every Phase 1 number is reproduced with the assumed fractions, so any difference below can only come from the stored fractions.", ""]

    # ----------------------------------------------------------------- f_L definition and tables
    L += ["## 1. The liquid fraction used", "",
          "`liquid_frac_med` of a TempPoint = `summary[T][\"median\"]` of the matching record: the median over the surviving combinations of the liquid fraction of the "
          "competing equilibrium at that temperature (contract section 6: f_L = median CALPHAD liquid fraction). The grid is 800, 1000, 1100, 1200, 1300, 1375, 1450, 1600 K. "
          f"The mask keeps points with f_L <= {c.MAX_SOLID_LIQUID_FRAC} (the frozen limit, `solid_points`). min, max and the number of combinations at or below the limit are "
          "printed so that the reader sees whether the mask would change with the minimum or the maximum instead of the median.", ""]
    tables = {}
    for key, title in (("proto", "LaFe9Si4: record at the PROTOTYPE composition"), ("nd", "Nd2Fe14B: record of the 78 survivors")):
        if key not in rec or rec_ok[key]:
            L += [f"**{title}: not usable (see section 0); nothing computed.**", ""]
            continue
        tables[key] = fl_table(c, rec[key][0])
        L += [f"**{title}** (`{RECORDS[key][0]}`)", ""]
        L += table(["T (K)", "f_L median (used)", "min", "max", "combinations <= 0.50", "of", "masked in"],
                   [[t[:-2], f"{v['median']:.6f}", f"{v['min']:.6f}", f"{v['max']:.6f}", v["n_le"], v["n_evaluated"],
                     "yes" if v["masked_in"] else "no"] for t, v in tables[key].items()])
        L += [""]

    # ----------------------------------------------------------------- LaFe9Si4
    L += ["## 2. LaFe9Si4 (mp-662529) for La7.1Fe82.1Si10.8, route `equilibrium_anneal`", ""]
    if "proto" not in tables or not inputs_ok[R1.SCREEN][0]:
        L += ["**STOPPED: the screen file or the prototype record is missing, changed or refused. Nothing was computed for this case.**", ""]
    else:
        fl = {t: v["median"] for t, v in tables["proto"].items()}
        raw = classify_lafe(c, J, fl, use_ser=False)
        rows, cand = lafe_inputs(J)
        ser_ok = all(r.get("dGf_sisso_ser_kJ") is not None for r in rows)
        ser = classify_lafe(c, J, fl, use_ser=True) if ser_ok else None
        L += ["### Inputs: stored vs assumed", ""]
        L += table(["input", "value", "origin"], [
            ["g (per temperature), PRIMARY", "`comparison[].dGf_sisso_kJ` of mp-662529-GGA (raw value; continuity with v1.1 and the contract benchmark d_band = -2.62)", "stored"],
            ["g, SENSITIVITY", "`comparison[].dGf_sisso_ser_kJ` (SER-corrected), reported next to the primary result and labelled", "stored" if ser_ok else "**missing: sensitivity not run**"],
            ["p05 / p50 / p95", "`comparison[].threshold_composition` (band re-evaluated at the prototype composition), unchanged", "stored"],
            ["liquid fraction f_L", "`summary[T][\"median\"]` of the prototype record (table above)", "**stored** (Phase 1: assumed 0.0)"],
            ["scope, G1 / G2", f"`{'target' if cand['matches_target_composition'] else 'prototype_only'}`; {J['ensemble']['gates']['G1_survival']['pass']} / {J['ensemble']['gates']['G2_lineage_coverage']['pass']}", "stored / derived"],
            ["g_comp_dft, hull audit, polymorph spread, missing binaries", "None, None, None, ()", "absent"]])
        L += [""]

        def result_block(label, run):
            res = run["res"]
            out = [f"### {label}", "",
                   f"- **d_band at 800 K = {run['d800']:+.4f}** (g = {f4(run['points'][0].g_cand)}, p05 = {f4(run['points'][0].p05)})",
                   f"- `target_verdict` = `{res['target_verdict'].value}`; `verdict_at_eval_comp` = `{res.get('verdict_at_eval_comp').value}`; `confidence` = `{res['confidence']}`",
                   f"- flags = {res['flags']}; blocking_flags = {res['blocking_flags']}; shadow = {res['shadow']}",
                   f"- best T = {res['best_T_K']:.0f} K, best d_band = {res['best_d_band_kj']} kJ",
                   f"- solid-state mask (f_L <= {c.MAX_SOLID_LIQUID_FRAC}): {', '.join(f'{p.T_K:.0f}' for p in run['solid'])} K ({len(run['solid'])} points)",
                   f"- OLS slope of (g - p50) over the masked points (the flag fires above {c.TAU_SLOPE_DRIFT_J} in magnitude): **{run['slope']:+.3f}**", ""]
            return out + table(["T (K)", "g", "p05", "p50", "p95", "d_band", "verdict v2.1", "confidence", "v1.1 stored", "same class"],
                               R1.per_t_rows(res, run["points"], run["v11"])) + [""]
        L += result_block("Result with the stored fractions, g = raw `dGf_sisso_kJ` (primary)", raw)
        if ser is not None:
            L += result_block("Sensitivity (labelled, NOT the primary result): g = SER-corrected `dGf_sisso_ser_kJ`", ser)
        L += ["### Compared with Phase 1 (f_L assumed 0.0 at all eight temperatures)", ""]
        a = lafe_assumed
        cmp_rows = [["points in the solid-state mask", len(a["solid"]), len(raw["solid"]), "yes" if len(a["solid"]) != len(raw["solid"]) else "no"],
                    ["d_band at 800 K", f"{a['d800']:+.4f}", f"{raw['d800']:+.4f}", "yes" if round(a["d800"], 4) != round(raw["d800"], 4) else "no"],
                    ["OLS slope over the masked points", f"{a['slope']:+.3f}", f"{raw['slope']:+.3f}", "yes" if round(a["slope"], 3) != round(raw["slope"], 3) else "no"],
                    ["target_verdict", a["res"]["target_verdict"].value, raw["res"]["target_verdict"].value, "yes" if a["res"]["target_verdict"] != raw["res"]["target_verdict"] else "no"],
                    ["verdict_at_eval_comp", a["res"]["verdict_at_eval_comp"].value, raw["res"]["verdict_at_eval_comp"].value,
                     "yes" if a["res"]["verdict_at_eval_comp"] != raw["res"]["verdict_at_eval_comp"] else "no"],
                    ["confidence", a["res"]["confidence"], raw["res"]["confidence"], "yes" if a["res"]["confidence"] != raw["res"]["confidence"] else "no"],
                    ["flags", a["res"]["flags"], raw["res"]["flags"], "yes" if a["res"]["flags"] != raw["res"]["flags"] else "no"],
                    ["per-temperature verdicts", ", ".join(f"{t:.0f}:{v}" for t, v in verdicts(a["res"]).items()),
                     ", ".join(f"{t:.0f}:{v}" for t, v in verdicts(raw["res"]).items()), "yes" if verdicts(a["res"]) != verdicts(raw["res"]) else "no"]]
        if ser is not None:
            cmp_rows += [["SER sensitivity: d_band at 800 K", "-", f"{ser['d800']:+.4f}", "-"], ["SER sensitivity: slope over the masked points", "-", f"{ser['slope']:+.3f}", "-"],
                         ["SER sensitivity: per-temperature verdicts", "-", ", ".join(f"{t:.0f}:{v}" for t, v in verdicts(ser["res"]).items()), "-"]]
        L += table(["quantity", "Phase 1 (assumed)", "Phase 1b (stored)", "moved"], cmp_rows)
        ok7, stable, border = section7_check(c, raw)
        L += ["", f"**Contract section 7 expectation** (class at the prototype stable to 1300 K, borderline from 1375 K, `low_indicative`) against the primary result: code returns "
              f"`stable_outside_band` at {', '.join(f'{t:.0f}' for t in stable)} K, `borderline_within_band` at {', '.join(f'{t:.0f}' for t in border)} K, confidence `{raw['res']['confidence']}`: "
              f"**{'MATCH' if ok7 else 'MISMATCH'}**. " + ("" if ok7 else "A mismatch is a finding, reported as it is; nothing is tuned. ") +
              ("The SER-corrected sensitivity: " + ("match" if section7_check(c, ser)[0] else "mismatch") + "." if ser is not None else ""), ""]

    # ----------------------------------------------------------------- Nd2Fe14B
    L += ["## 3. Nd2Fe14B (mp-5182), route `equilibrium_anneal`, source B only (the frozen 78-survivor report)", ""]
    if "nd" not in tables or not all(inputs_ok[r][0] for r in (R1.ENSEMBLE, R1.SISSO)):
        L += ["**STOPPED: an input or the Nd2Fe14B record is missing, changed or refused. Nothing was computed for this case.**", ""]
    else:
        fl = {t: v["median"] for t, v in tables["nd"].items()}
        new = classify_nd(c, S, E, fl)
        res = new["res"]
        sh = res["shadow"]
        L += ["The older 52-survivor file `ndfeb_combined.json` is not used. Inputs as in Phase 1 (source B): g from `ndfeb_sisso.json`, p05/p50/p95 from the frozen report; "
              "the liquid fraction is now the stored median of the record (Phase 1: f_L set to 0.0 up to 1375 K and 1.0 at 1450 and 1600 K, assumed).", "",
              f"- solid-state mask: {', '.join(f'{p.T_K:.0f}' for p in new['solid'])} K ({len(new['solid'])} points)",
              f"- OLS slope over the masked points: **{new['slope_masked']:+.4f}** (limit {c.TAU_SLOPE_DRIFT_J}); over all eight temperatures (input check): {new['slope_all']:+.4f}; "
              f"Phase 1 masked slope (assumed fractions): {nd_assumed['slope_masked']:+.4f}",
              f"- `target_verdict` = `{res['target_verdict'].value}`; `confidence` = `{res['confidence']}`; blocking_flags = {res['blocking_flags']}; flags = {res['flags']}",
              "- shadow verdict (diagnostic only, not a result): " + ("none (not blocked)" if sh is None else f"`{sh['verdict'].value}`, confidence `{sh['confidence']}`, "
                                                                     f"verdict_at_eval_comp `{sh['verdict_at_eval_comp'].value}`"),
              f"- best T = {res['best_T_K']:.0f} K, best d_band = {res['best_d_band_kj']} kJ",
              f"- same mask and same verdict as Phase 1 (assumed fractions): **{'yes' if [p.T_K for p in new['solid']] == [p.T_K for p in nd_assumed['solid']] and res['target_verdict'] == nd_assumed['res']['target_verdict'] else 'NO'}**", ""]
        L += table(["T (K)", "g", "p05", "p50", "p95", "d_band", "verdict v2.1 (per point)", "confidence"], R1.per_t_rows(res, new["points"]))
        L += [""]

    # ----------------------------------------------------------------- provenance note
    L += ["## 4. Provenance note: the leave-one-phase-out fallback", ""]
    for key, label in (("proto", "La-Fe-Si at the prototype composition (used for LaFe9Si4)"), ("target", "La-Fe-Si at the target composition (listed only)"), ("nd", "Nd-Fe-B")):
        if key not in rec:
            continue
        fx = fallback_facts(rec[key][0])
        L += [f"- {label}: `allow_fallback` = {fx['allow_fallback']}; {fx['n_fallback']} of {fx['n_points']} points have status `fallback` "
              f"({len(fx['combos_with_fallback'])} of {fx['n_combinations']} combinations: {', '.join(f'`{x}`' for x in fx['combos_with_fallback']) or 'none'}); "
              f"`dropped_phases` = {fx['dropped_phases'] or 'none'}."]
    L += ["", "For the combinations that used the fallback, the liquid fractions here and the stored thresholds of those combinations refer to an equilibrium **without** the ordered "
          "four-sublattice phase (the dropped phase named above), not to the full database. The fractions are accepted for this replay with this note; **no new flag is created** "
          "and the frozen flag vocabulary is unchanged.", ""]
    return L


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=None, help="write the report here; without it the report is printed")
    a = ap.parse_args(argv)
    try:
        c, ref_hash = load_frozen()
    except RuntimeError as err:
        print(f"STOP: {err}; nothing was run", file=sys.stderr)
        return 1
    inputs_ok = check_inputs()
    J = S = E = None
    if inputs_ok[R1.SCREEN][0]:
        J = R1.load(R1.SCREEN)
    if inputs_ok[R1.SISSO][0]:
        S = R1.load(R1.SISSO)
    if inputs_ok[R1.ENSEMBLE][0]:
        E = R1.load(R1.ENSEMBLE)
    screen_comp = None
    if J is not None:
        screen_comp = next(r for r in J["comparison"] if r["material_id"] == "mp-662529-GGA" and r["T_K"] == 800.0)["threshold_composition"]["composition"]
    rec, rec_ok = {}, {}
    for key in RECORDS:
        try:
            rec[key] = load_record(key)
        except (OSError, ValueError) as err:
            print(f"STOP: record {RECORDS[key][0]} unreadable: {err}", file=sys.stderr)
            return 1
        rec_ok[key] = check_record(key, rec[key][0], screen_comp)
    if J is None or S is None or E is None:
        print("STOP: an input hash does not match; nothing was written", file=sys.stderr)
        return 1
    reg, lafe_assumed, nd_assumed = regression(c, J, S, E)
    if not all(ok for *_, ok in reg):
        print("STOP: the frozen module does not reproduce the Phase 1 numbers under the assumed fractions: "
              + "; ".join(f"{n}: {g} vs {w}" for n, g, w, ok in reg if not ok), file=sys.stderr)
        return 1
    L = build_report(c, ref_hash, inputs_ok, rec, rec_ok, J, S, E, reg, lafe_assumed, nd_assumed)
    text = "\n".join(L) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
        print(f"report written: {a.out}")
    else:
        print(text, end="")
    return 0 if not any(rec_ok.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
