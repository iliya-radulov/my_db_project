#!/usr/bin/env python3
"""Phase 1, T3: read-only replay of two stored cases through the frozen reference implementation.

  python -I -B stage_five/contract_v2/replay/replay_c3.py [--out stage_five/contract_v2/replay/C3_replay_report.md]

* Inputs are stored files only; each is SHA-256-checked before use. A missing or changed input stops that part
  (the report says which); nothing is ever regenerated. No network, no database, no keys; nothing is computed
  that the reference module does not compute (the module is imported by path, its logic is not copied).
* The only thing written is the report. It has no timestamp, so a second run gives the same bytes.
* Expected hashes: the two named in the brief (prefix/suffix checked) and the PRE record of the guard
  (runs/PRE_4c7ef77_frozen_files.sha256, taken at the freeze commit before any other file of this branch existed).
"""
import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
FOLDER = REPO / "stage_five" / "contract_v2"
REF = "stage_five/contract_v2/stage5_contract_v2_1_ref.py"
MANIFEST = "stage_five/contract_v2/CONTRACT_V2_1_FREEZE.sha256"
SCREEN = "stage_five/results/screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json"
ENSEMBLE = "stage_five/results/ensemble_B-Fe-Nd_Nd2Fe14B.json"
SISSO = "stage_five/ndfeb_sisso.json"
COMBINED = "stage_five/ndfeb_combined.json"
EXPECTED = {
    SCREEN: "96399c210b637749e6b272b550fa4fc6d91f02022e7ec4eab8f18ad9a4a227c8",
    ENSEMBLE: "b338d08881a9a829e4ae594a77f1f4ec4bc60ec8704b7bc92914cb3dded2dabf",
    SISSO: "b063d6515f60b49225c14db3b7729449e99b3937a90f2c510fbb068259f2652b",
    COMBINED: "3cf59896c07c0adb1334333a567c8f1e040f4418c6b1e854854a14496a75bf30",
}
BRIEF = {SCREEN: ("96399c21", "a227c8"), ENSEMBLE: ("b338d088", "dabf")}   # as quoted in the brief
CONTRACT_PARAM_HASH = "30b590ba100109678ad3012836607b83d937aedf52b7a6fb6c9fe150c6ec0a7c"   # contract section 2
GRID = ["800.0", "1000.0", "1100.0", "1200.0", "1300.0", "1375.0", "1450.0", "1600.0"]
DOCUMENTED_SOLID_K = 1375.0          # 25 Nov liquid-spread note, as documented in the brief; not stored in any input file
V11_TO_V21 = {"stable_across_band": "stable_outside_band", "borderline_within_band": "borderline_within_band"}
ASSUMED = "assumed from the 25 Nov liquid-spread note, not stored"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify(rel, want):
    p = REPO / rel
    if not p.is_file():
        return False, "MISSING"
    got = sha256(p)
    return got == want, got


def load(rel):
    with open(REPO / rel, encoding="utf-8") as f:
        return json.load(f)


def f4(x):
    return "n/a" if x is None else f"{x:.4f}"


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def slope_j(c, points):
    """OLS slope of (g - p50) against T, in J mol^-1 atom^-1 K^-1, from the reference module's own ols_slope."""
    s = c.ols_slope([p.T_K for p in points], [p.g_cand - p.p50 for p in points])
    return None if s is None else 1000.0 * s


def per_t_rows(res, points, v11=None):
    by_t = {p.T_K: p for p in points}
    rows = []
    for r in res["per_T"]:
        p = by_t[r.T_K]
        row = [f"{r.T_K:.0f}", f4(p.g_cand), f4(p.p05), f4(p.p50), f4(p.p95), f"{r.d_band:+.4f}", r.verdict.value, r.confidence]
        if v11 is not None:
            lab = v11[r.T_K]
            row += [lab, "yes" if V11_TO_V21.get(lab) == r.verdict.value else "no"]
        rows.append(row)
    return rows


# --------------------------------------------------------------------------------------------- LaFe9Si4
def case_lafe9si4(c, ok):
    L = ["## 1. LaFe9Si4 (mp-662529) for La7.1Fe82.1Si10.8, route `equilibrium_anneal`", ""]
    if not ok[SCREEN][0]:
        return L + [f"**STOPPED: input `{SCREEN}` is missing or its SHA-256 differs ({ok[SCREEN][1]}). Nothing was computed for this case.**", ""]
    J = load(SCREEN)
    rows = sorted((r for r in J["comparison"] if r["material_id"] == "mp-662529-GGA"), key=lambda r: r["T_K"])
    gates = J["ensemble"]["gates"]
    cand = next(x for x in J["sisso"]["candidates"] if x["material_id"] == "mp-662529-GGA")
    scope = "target" if cand["matches_target_composition"] else "prototype_only"
    points = [c.TempPoint(r["T_K"], r["threshold_composition"]["p05_kJ"], r["threshold_composition"]["median_kJ"],
                          r["threshold_composition"]["p95_kJ"], 0.0, r["dGf_sisso_kJ"]) for r in rows]
    g_in = c.GateInputs(bool(gates["G1_survival"]["pass"]), bool(gates["G2_lineage_coverage"]["pass"]), scope, True, None, None, ())
    res = c.classify_candidate(points, g_in, "equilibrium_anneal")
    v11 = {r["T_K"]: r["threshold_composition"]["verdict"] for r in rows}
    assemblages = sorted({r["competing_assemblage"] for r in rows})
    d800 = next(r.d_band for r in res["per_T"] if r.T_K == 800.0)
    L += ["### Inputs: stored vs assumed", ""]
    L += table(["input", "value", "origin"], [
        ["g (per temperature)", "`comparison[].dGf_sisso_kJ` of mp-662529-GGA (raw value, the one the v1.1 prototype margin uses)", "stored"],
        ["p05 / p50 / p95", "`comparison[].threshold_composition` (band re-evaluated at the prototype composition; n = 16 of 20 combinations)", "stored"],
        ["G1 / G2 pass flags", f"{gates['G1_survival']['pass']} / {gates['G2_lineage_coverage']['pass']} (`ensemble.gates`)", "stored"],
        ["scope", f"`{scope}` (`matches_target_composition` = {cand['matches_target_composition']}, match_type `{cand['match_type']}`)", "derived from stored fields"],
        ["liquid fraction f_L", "0.0 at all eight temperatures: **not stored as a number**; the stored competing assemblage at the prototype composition is "
                                + ", ".join(f"`{a}`" for a in assemblages) + " (no LIQUID at any temperature)", "assumed (consistent with the stored phase names, not proven)"],
        ["g_comp_dft", "None (does not exist anywhere in the project)", "absent"],
        ["max_binary_hull_err_kj, polymorph_spread_kj, missing binaries", "None, None, () (G_DFT audit not run)", "absent"],
    ])
    L += ["", "### Result (exactly what the reference code returns)", ""]
    L += [f"- **d_band at 800 K = {d800:+.4f} kJ/mol-atom** (g = {f4(points[0].g_cand)}, p05 = {f4(points[0].p05)}; g - p05 = {points[0].g_cand - points[0].p05:+.4f}). "
          f"Expected -2.62: **{'match' if round(d800, 2) == -2.62 else 'NO MATCH'}** (rounded to two decimals).",
          f"- `target_verdict` = `{res['target_verdict'].value}`; `verdict_at_eval_comp` (class at the prototype composition) = `{res.get('verdict_at_eval_comp').value}`; "
          f"`confidence` = `{res['confidence']}`",
          f"- flags = {res['flags']}; blocking_flags = {res['blocking_flags']}; shadow = {res['shadow']}",
          f"- best T = {res['best_T_K']:.0f} K, best d_band = {res['best_d_band_kj']} kJ",
          f"- OLS slope of (g - p50) over the eight points (information; the flag fires above 8.0 in magnitude): **{slope_j(c, c.solid_points(points)):+.3f} J mol^-1 atom^-1 K^-1**",
          "", "Per-temperature verdicts (v2.1 label from the code; the v1.1 label is the stored `threshold_composition.verdict`, mapped by section 4 of the contract):", ""]
    L += table(["T (K)", "g", "p05", "p50", "p95", "d_band", "verdict v2.1", "confidence", "v1.1 stored", "same class"], per_t_rows(res, points, v11))
    stable = [r.T_K for r in res["per_T"] if r.verdict == c.Verdict.STABLE_OUTSIDE_BAND]
    L += ["", f"Contract section 7 expectation: stable to 1300 K, borderline from 1375 K, `low_indicative`. Code: `stable_outside_band` at {', '.join(f'{t:.0f}' for t in stable)} K; "
          f"the remaining points are `borderline_within_band`.", ""]
    return L


# --------------------------------------------------------------------------------------------- Nd2Fe14B
def liquid_presence(ens):
    surv = [x for x in ens["combinations"] if x["survived"]]
    return len(surv), {t: sum("LIQUID" in x["assemblages"][t] for x in surv) for t in GRID}


def case_nd2fe14b(c, ok):
    L = ["## 2. Nd2Fe14B (mp-5182), route `equilibrium_anneal`", ""]
    need = [SISSO, COMBINED, ENSEMBLE]
    bad = [f"`{r}` ({ok[r][1]})" for r in need if not ok[r][0]]
    if bad:
        return L + ["**STOPPED: missing or changed input: " + ", ".join(bad) + ". Nothing was computed for this case.**", ""]
    S, C, E = load(SISSO), load(COMBINED), load(ENSEMBLE)
    cand = next(x for x in S["candidates"] if x["material_id"] == "mp-5182-GGA")
    g = cand["dGf_sisso_kJ_mol_atom"]
    sources = [("A", "`ndfeb_combined.json` (`ensemble`, timestamp " + C["ensemble"]["timestamp_utc"][:10] + ")", C["ensemble"]),
               ("B", "frozen report `ensemble_B-Fe-Nd_Nd2Fe14B.json` (timestamp " + E["timestamp_utc"][:10] + ")", E)]
    L += ["### Inputs: stored vs assumed", ""]
    L += table(["input", "value", "origin"], [
        ["g (per temperature)", "`ndfeb_sisso.json`, candidate mp-5182-GGA, `dGf_sisso_kJ_mol_atom` (identical to the `sisso` block of `ndfeb_combined.json`: "
                                f"{S == C['sisso']})", "stored"],
        ["p05 / p50 / p95", "`threshold_distribution` of **two** stored ensembles, kept apart: A = `ndfeb_combined.json` (the file that holds the stored margins +5.79 / +17.93), "
                            "B = the frozen report", "stored"],
        ["G1 / G2 pass flags", " ; ".join(f"{k}: {s['gates']['G1_survival']['pass']} / {s['gates']['G2_lineage_coverage']['pass']}" for k, _, s in sources), "stored"],
        ["scope", "`target` (the stored candidate has the target composition)", "assumed from the stored composition_fractions"],
        ["liquid fraction f_L", "**not stored as a number in either file.** Used instead: the documented 800-1375 K set, i.e. f_L set to 0.0 for T <= 1375 K and 1.0 for 1450 and 1600 K, "
                                f"labelled \"{ASSUMED}\"", "assumed, not stored"],
        ["g_comp_dft, hull audit, polymorph spread, missing binaries", "None, None, None, ()", "absent"],
    ])
    L += ["", "Stored phase lists (presence of LIQUID among the stored competing assemblages of the surviving combinations; **a phase list is not a fraction and was not used for the mask**):", ""]
    pres = {k: liquid_presence(s) for k, _, s in sources}
    L += table(["T (K)"] + [f"{k}: surviving combos with LIQUID (of {pres[k][0]})" for k, _, _ in sources],
               [[t[:-2]] + [pres[k][1][t] for k, _, _ in sources] for t in GRID])
    # 'all eight' and the masked set
    results = {}
    for k, label, ens in sources:
        td = ens["threshold_distribution"]
        allpts = [c.TempPoint(float(t), td[t]["p05_kJ"], td[t]["median_kJ"], td[t]["p95_kJ"], 0.0 if float(t) <= DOCUMENTED_SOLID_K else 1.0, g[t]) for t in GRID]
        gates = ens["gates"]
        g_in = c.GateInputs(bool(gates["G1_survival"]["pass"]), bool(gates["G2_lineage_coverage"]["pass"]), "target", True, None, None, ())
        res = c.classify_candidate(allpts, g_in, "equilibrium_anneal")
        results[k] = (allpts, res)
    L += ["", "### (a) OLS slope of (g - p50) over all eight grid temperatures (a check of the inputs; expected +14.92)", ""]
    rows_a = []
    for k, label, _ in sources:
        s = slope_j(c, results[k][0])
        rows_a.append([k, label, f"{s:+.4f}", "match" if round(s, 2) == 14.92 else "NO MATCH"])
    L += table(["source", "p50 from", "slope (J mol^-1 atom^-1 K^-1)", "equals +14.92 (2 decimals)"], rows_a)
    L += ["", "### (b) Solid-state mask (f_L <= 0.50): 800-1375 K, " + ASSUMED, ""]
    rows_b = []
    for k, label, _ in sources:
        allpts, res = results[k]
        sol = c.solid_points(allpts)
        s = slope_j(c, sol)
        rows_b.append([k, f"{sol[0].T_K:.0f}-{sol[-1].T_K:.0f} K ({len(sol)} points)", f"{s:+.4f}", f"{abs(s):.4f} > {c.TAU_SLOPE_DRIFT_J}: {abs(s) > c.TAU_SLOPE_DRIFT_J}",
                       "yes" if "slope_drift_anomaly" in res["flags"] else "no"])
    L += table(["source", "mask", "slope (J mol^-1 atom^-1 K^-1)", "|slope| > tau_slope", "`slope_drift_anomaly` raised by the code"], rows_b)
    L += ["", "### What `classify_candidate` returns on the masked points (route `equilibrium_anneal`)", ""]
    for k, label, _ in sources:
        allpts, res = results[k]
        sh = res["shadow"]
        L += [f"**Source {k}, {label}**", "",
              f"- `target_verdict` = `{res['target_verdict'].value}`; `confidence` = `{res['confidence']}`; blocking_flags = {res['blocking_flags']}",
              f"- flags = {res['flags']}",
              "- shadow verdict (diagnostic only, not a result): " + ("none (not blocked)" if sh is None else
                  f"`{sh['verdict'].value}`, confidence `{sh['confidence']}`, verdict_at_eval_comp `{sh['verdict_at_eval_comp'].value}`"),
              f"- best T = {res['best_T_K']:.0f} K, best d_band = {res['best_d_band_kj']} kJ", ""]
        L += table(["T (K)", "g", "p05", "p50", "p95", "d_band", "verdict v2.1 (per point)", "confidence"], per_t_rows(res, allpts))
        L += [""]
    L += ["The contract does not expect a particular outcome for this case (it set tau_slope, section 7); the numbers above are reported as returned.", ""]
    return L


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=FOLDER / "replay" / "C3_replay_report.md")
    a = ap.parse_args(argv)

    # the reference module itself: checked against the manifest before it is imported
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / MANIFEST).read_text(encoding="utf-8").splitlines() if ln.strip()}
    ref_ok, ref_hash = verify(REF, man.get("stage5_contract_v2_1_ref.py", ""))
    if not ref_ok:
        print(f"STOP: {REF} is missing or differs from the manifest ({ref_hash}); nothing was run", file=sys.stderr)
        return 1
    spec = importlib.util.spec_from_file_location("stage5_contract_v2_1_ref", REPO / REF)
    c = importlib.util.module_from_spec(spec)
    sys.modules["stage5_contract_v2_1_ref"] = c
    spec.loader.exec_module(c)

    ok = {rel: verify(rel, want) for rel, want in EXPECTED.items()}
    L = ["# C3 replay report (Phase 1, T3)", "",
         "Generated by `replay/replay_c3.py`; read-only replay of **stored** values through the frozen reference implementation (imported by path). "
         "No new science: no Materials Project call, no SISSO or CALPHAD run, no network. Contract v2.1 is a screening design, not a validated predictor (contract section 0); "
         "numbers below are replay outputs, not findings. Units: kJ mol^-1 atom^-1 for energies, J mol^-1 atom^-1 K^-1 for slopes.", "",
         "## 0. Provenance and input checks", ""]
    L += table(["file", "SHA-256 (full)", "check"], [
        [f"`{REF}`", ref_hash, f"matches `{MANIFEST}`"]] + [
        [f"`{rel}`", ok[rel][1], ("matches the PRE record" + ("; prefix/suffix as quoted in the brief: "
         + ("yes" if ok[rel][1].startswith(BRIEF[rel][0]) and ok[rel][1].endswith(BRIEF[rel][1]) else "NO") if rel in BRIEF else "")) if ok[rel][0] else "**MISMATCH or MISSING; part stopped**"]
        for rel in EXPECTED])
    ph = c.parameter_table_sha256()
    L += ["", f"Parameter-table hash computed by the module: `{ph}` ({'equals' if ph == CONTRACT_PARAM_HASH else 'DIFFERS FROM'} the value printed in contract section 2). "
          f"Contract version string of the module: `{c.CONTRACT_VERSION}`.", ""]
    L += case_lafe9si4(c, ok)
    L += case_nd2fe14b(c, ok)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"report written: {a.out}")
    return 0 if all(v[0] for v in ok.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
