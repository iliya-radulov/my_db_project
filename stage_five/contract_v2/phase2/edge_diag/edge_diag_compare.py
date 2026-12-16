#!/usr/bin/env python3
"""Compare two outputs of edge_diag.py (desktop and Mac replicate). Pure JSON: no pycalphad, no engine, no TDB, no network.

  python -I edge_diag_compare.py --desktop edge_diag_desktop.json --mac edge_diag_mac_replicate.json --out-dir NEW_DIR

Writes NEW_DIR/edge_diag_comparison.md and .json (refused if NEW_DIR exists).
 (a) the TDB hashes agree or not; if not, that is written first and the comparison stops (exit 3);
 (b) per Fe-Si reference file the 30 reference points on both machines: every point where the phase sets differ or |dG| > EDGE_TOL_J
     (the engine's own tolerance, read from the files; a smaller G difference is floating-point noise level, it is not listed but the
     largest |dG| over all points is reported);
 (c) per combination the point-by-point class on both machines and the points where the class differs;
 (d) totals.
The interpretation rule below was fixed before any run. It is printed as text; the conditions it names are evaluated mechanically
(counts and yes/no) and no verdict is given. It covers C1's Fe-Si edge only and says nothing about C5 or the other candidates. The Mac
output is a replicate and cannot change any verdict.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CLASSES = ("match", "label_only", "energy", "unverified")
RULE_TEXT = [
    "All Mac non-match points are label_only and none is energy: the tie explanation is supported for the C1 Fe-Si edge.",
    "Any Mac energy point that is match on the desktop: not a tie; report the size of dG.",
    "Mixed: report both counts; no single cause is claimed.",
    "Reference points differ between machines: the difference starts before the merge; say so.",
]


def _ps(p):
    return tuple(sorted(p)) if p is not None else None


def compare_tdb_hashes(a: dict, b: dict) -> dict:
    """a, b: the "tdb_files" blocks. Returns the verdict on the hashes."""
    rows, same = [], True
    for name in sorted(set(a) | set(b)):
        ha = (a.get(name) or {}).get("sha256")
        hb = (b.get(name) or {}).get("sha256")
        status = "same" if ha == hb and ha is not None else ("only_desktop" if hb is None else "only_mac" if ha is None else "differ")
        same &= status == "same"
        rows.append({"file": name, "desktop_sha256": ha, "mac_sha256": hb, "status": status})
    return {"agree": same, "files": rows}


def compare_references(a: dict, b: dict, tol: float) -> dict:
    """Per Fe-Si file: the points where the phase sets differ or |dG| > tol (the engine's EDGE_TOL_J), and the largest |dG| over all points."""
    out = {}
    for name in sorted(set(a) | set(b)):
        ra, rb = a.get(name), b.get(name)
        if ra is None or rb is None:
            out[name] = {"only_in": "desktop" if rb is None else "mac_replicate", "n_points": 0, "differences": []}
            continue
        diffs, max_abs = [], 0.0
        pa, pb = ra["points"], rb["points"]
        if [(q["T"], q["x"]) for q in pa] != [(q["T"], q["x"]) for q in pb]:
            out[name] = {"error": "the two files list different (T, x) points", "n_points": len(pa), "differences": []}
            continue
        for qa, qb in zip(pa, pb):
            dg = None if qa["G"] is None or qb["G"] is None else qb["G"] - qa["G"]
            if dg is not None:
                max_abs = max(max_abs, abs(dg))
            if _ps(qa["phases"]) != _ps(qb["phases"]) or (qa["G"] is None) != (qb["G"] is None) or (dg is not None and abs(dg) > tol):
                diffs.append({"T": qa["T"], "x": qa["x"], "desktop_phases": qa["phases"], "mac_phases": qb["phases"],
                              "desktop_G": qa["G"], "mac_G": qb["G"], "dG_mac_minus_desktop": dg,
                              "desktop_status": qa["status"], "mac_status": qb["status"]})
        out[name] = {"n_points": len(pa), "differences": diffs, "max_abs_dG_all_points": max_abs}
    return out


def compare_combinations(a: list, b: list) -> dict:
    ia, ib = {c["combo_id"]: c for c in a}, {c["combo_id"]: c for c in b}
    rows, class_diffs = [], []
    for cid in sorted(set(ia) | set(ib)):
        ca, cb = ia.get(cid), ib.get(cid)
        if ca is None or cb is None:
            rows.append({"combo_id": cid, "only_in": "desktop" if cb is None else "mac_replicate"})
            continue
        row = {"combo_id": cid, "desktop_counts": ca["counts"], "mac_counts": cb["counts"],
               "desktop_merge_error": ca["merge_error"], "mac_merge_error": cb["merge_error"], "differing_points": []}
        pa = {(p["T"], p["x"]): p for p in ca["points"]}
        pb = {(p["T"], p["x"]): p for p in cb["points"]}
        for key in sorted(set(pa) | set(pb)):
            qa, qb = pa.get(key), pb.get(key)
            if qa is None or qb is None or qa["class"] != qb["class"]:
                d = {"combo_id": cid, "T": key[0], "x": key[1],
                     "desktop_class": qa and qa["class"], "mac_class": qb and qb["class"],
                     "desktop_dG": qa and qa["dG"], "mac_dG": qb and qb["dG"],
                     "desktop_phases": qa and qa["phases"], "mac_phases": qb and qb["phases"],
                     "reference_phases_desktop": qa and qa["ref_phases"], "reference_phases_mac": qb and qb["ref_phases"]}
                row["differing_points"].append(d)
                class_diffs.append(d)
        rows.append(row)
    return {"combinations": rows, "class_differences": class_diffs}


def totals(combos: list) -> dict:
    t = {c: 0 for c in CLASSES}
    t["n_points"] = 0
    t["combinations_with_mismatch"] = 0
    for c in combos:
        k = c["counts"]
        if not k:
            continue
        for c_ in CLASSES:
            t[c_] += k[c_]
        t["n_points"] += k["n_points"]
        t["combinations_with_mismatch"] += 1 if k["n_mis"] > 0 else 0
    return t


def evaluate_conditions(desktop_combos, mac_combos, n_reference_differences) -> dict:
    """The four conditions of the interpretation rule, evaluated mechanically on the Mac points. No verdict."""
    dk = {c["combo_id"]: {(p["T"], p["x"]): p for p in c["points"]} for c in desktop_combos}
    mac_non_match = {c: 0 for c in CLASSES if c != "match"}
    energy_match_on_desktop = []
    for c in mac_combos:
        for p in c["points"]:
            if p["class"] == "match":
                continue
            mac_non_match[p["class"]] += 1
            d = dk.get(c["combo_id"], {}).get((p["T"], p["x"]))
            if p["class"] == "energy" and d is not None and d["class"] == "match":
                energy_match_on_desktop.append({"combo_id": c["combo_id"], "T": p["T"], "x": p["x"], "mac_dG": p["dG"], "desktop_dG": d["dG"],
                                                "mac_phases": p["phases"], "desktop_phases": d["phases"]})
    total = sum(mac_non_match.values())
    return {
        "mac_non_match_points": total, "mac_label_only": mac_non_match["label_only"], "mac_energy": mac_non_match["energy"],
        "mac_unverified": mac_non_match["unverified"],
        "all_mac_non_match_are_label_only_and_none_energy": total > 0 and mac_non_match["label_only"] == total,
        "mac_energy_points_that_are_match_on_desktop": energy_match_on_desktop,
        "mixed_label_only_and_energy": mac_non_match["label_only"] > 0 and mac_non_match["energy"] > 0,
        "reference_points_differ_between_machines": n_reference_differences > 0,
        "n_reference_point_differences": n_reference_differences,
    }


def compare(desktop: dict, mac: dict) -> dict:
    """The whole comparison from two parsed edge_diag outputs. Stops after (a) if the TDB hashes do not agree."""
    out = {"tool": "edge_diag_compare.py", "desktop_label": desktop.get("label"), "mac_label": mac.get("label"),
           "interpretation_rule": RULE_TEXT, "scope": "C1 Fe-Si edge only; says nothing about C5 or the other candidates; the Mac output is a replicate"}
    out["tdb_hashes"] = compare_tdb_hashes(desktop["tdb_files"], mac["tdb_files"])
    if not out["tdb_hashes"]["agree"]:
        out["stopped"] = "TDB hashes differ: the two runs did not use the same files; nothing further is compared"
        return out
    tol = desktop["engine"]["EDGE_TOL_J"]
    out["edge_tol_J"] = tol
    out["warnings"] = [] if mac["engine"]["EDGE_TOL_J"] == tol else [f"EDGE_TOL_J differs: desktop {tol}, Mac {mac['engine']['EDGE_TOL_J']}; the desktop value is used"]
    out["references"] = compare_references(desktop["references"], mac["references"], tol)
    n_ref = sum(len(v.get("differences", [])) for v in out["references"].values()) + sum(1 for v in out["references"].values() if "error" in v or "only_in" in v)
    cmp_ = compare_combinations(desktop["combinations"], mac["combinations"])
    out["combinations"] = cmp_["combinations"]
    out["class_differences"] = cmp_["class_differences"]
    out["totals"] = {"desktop": totals(desktop["combinations"]), "mac_replicate": totals(mac["combinations"]),
                     "n_points_where_class_differs": len(cmp_["class_differences"])}
    out["conditions"] = evaluate_conditions(desktop["combinations"], mac["combinations"], n_ref)
    return out


def _g(v):
    return "-" if v is None else f"{v:.6g}"


def render_md(c: dict) -> str:
    L = ["# Fe-Si edge check: desktop vs Mac replicate", "", f"Scope: {c['scope']}.", ""]
    h = c["tdb_hashes"]
    L += ["## (a) TDB hashes", ""]
    if not h["agree"]:
        L += ["**The TDB hashes do NOT agree. The two runs did not use the same files; the comparison stops here.**", "",
              "| File | desktop sha256 | Mac sha256 | status |", "|---|---|---|---|"]
        L += [f"| {r['file']} | {r['desktop_sha256']} | {r['mac_sha256']} | {r['status']} |" for r in h["files"] if r["status"] != "same"]
        return "\n".join(L) + "\n"
    L += [f"The TDB hashes agree for all {len(h['files'])} files.", "", "## (b) Fe-Si reference points (single file, no merge)", ""]
    L += [f"**Warning: {w}**" for w in c["warnings"]]
    for name, r in c["references"].items():
        if "error" in r or "only_in" in r:
            L.append(f"- {name}: {r.get('error') or 'present only in ' + r['only_in']}")
            continue
        L.append(f"- {name}: {r['n_points']} points, {len(r['differences'])} differ (phase set differs or |dG| > {c['edge_tol_J']:g}); "
                 f"largest |dG| over all points {_g(r['max_abs_dG_all_points'])} J/mol-atom.")
        for d in r["differences"]:
            L.append(f"  - T {d['T']:g} K, x(Si) {d['x']:g}: desktop {'+'.join(d['desktop_phases'] or []) or '-'} / G {_g(d['desktop_G'])} ({d['desktop_status']}); "
                     f"Mac {'+'.join(d['mac_phases'] or []) or '-'} / G {_g(d['mac_G'])} ({d['mac_status']}); dG (Mac - desktop) {_g(d['dG_mac_minus_desktop'])}")
    L += ["", "## (c) Per combination (counts: match / label_only / energy / unverified)", "",
          "| Combination | desktop | Mac | points where the class differs |", "|---|---|---|---|"]
    for r in c["combinations"]:
        if "only_in" in r:
            L.append(f"| {r['combo_id']} | only in {r['only_in']} | | |")
            continue
        fmt = lambda k, err: err if err else "{match} / {label_only} / {energy} / {unverified}".format(**k)  # noqa: E731
        L.append(f"| {r['combo_id']} | {fmt(r['desktop_counts'], r['desktop_merge_error'] and 'merge error')} | "
                 f"{fmt(r['mac_counts'], r['mac_merge_error'] and 'merge error')} | {len(r['differing_points'])} |")
    L += ["", "Points where the class differs:", ""]
    if c["class_differences"]:
        L += ["| Combination | T (K) | x(Si) | desktop | Mac | desktop dG | Mac dG | desktop phases | Mac phases |", "|---|---|---|---|---|---|---|---|---|"]
        for d in c["class_differences"]:
            L.append(f"| {d['combo_id']} | {d['T']:g} | {d['x']:g} | {d['desktop_class']} | {d['mac_class']} | {_g(d['desktop_dG'])} | {_g(d['mac_dG'])} | "
                     f"{'+'.join(d['desktop_phases'] or []) or '-'} | {'+'.join(d['mac_phases'] or []) or '-'} |")
    else:
        L.append("None.")
    t = c["totals"]
    L += ["", "## (d) Totals", "", "| | match | label_only | energy | unverified | points | combinations with a mismatch |", "|---|---|---|---|---|---|---|"]
    for k, lab in (("desktop", "desktop"), ("mac_replicate", "Mac replicate")):
        x = t[k]
        L.append(f"| {lab} | {x['match']} | {x['label_only']} | {x['energy']} | {x['unverified']} | {x['n_points']} | {x['combinations_with_mismatch']} |")
    L += ["", f"Points where the class differs between the machines: {t['n_points_where_class_differs']}.", "",
          "## Interpretation rule (fixed before any run; printed as text, not as a verdict)", ""]
    L += [f"- {r}" for r in c["interpretation_rule"]]
    k = c["conditions"]
    yn = lambda b: "yes" if b else "no"  # noqa: E731
    L += ["", "Conditions evaluated on these files (counts and yes/no only):", "",
          f"- Mac non-match points: {k['mac_non_match_points']} (label_only {k['mac_label_only']}, energy {k['mac_energy']}, unverified {k['mac_unverified']}).",
          f"- All Mac non-match points are label_only and none is energy: {yn(k['all_mac_non_match_are_label_only_and_none_energy'])}.",
          f"- Mac energy points that are match on the desktop: {len(k['mac_energy_points_that_are_match_on_desktop'])}."]
    for e in k["mac_energy_points_that_are_match_on_desktop"]:
        L.append(f"  - {e['combo_id']}, T {e['T']:g} K, x(Si) {e['x']:g}: Mac dG {_g(e['mac_dG'])} J/mol-atom (desktop dG {_g(e['desktop_dG'])}).")
    L += [f"- Mixed (both label_only and energy among the Mac non-match points): {yn(k['mixed_label_only_and_energy'])}.",
          f"- Reference points differ between machines: {yn(k['reference_points_differ_between_machines'])} ({k['n_reference_point_differences']} points).", ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compare two edge_diag outputs (pure JSON).")
    ap.add_argument("--desktop", required=True, help="edge_diag_desktop.json")
    ap.add_argument("--mac", required=True, help="edge_diag_mac_replicate.json")
    ap.add_argument("--out-dir", required=True, help="a NEW folder (refused if it exists)")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    if out_dir.exists():
        print(f"REFUSED: {out_dir.name} already exists; choose a new --out-dir (nothing is overwritten)", file=sys.stderr)
        return 2
    try:
        desktop = json.loads(Path(args.desktop).read_text(encoding="utf-8"))
        mac = json.loads(Path(args.mac).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot read an input: {exc}", file=sys.stderr)
        return 2
    if (desktop.get("label"), mac.get("label")) != ("desktop", "mac_replicate"):
        print(f"ERROR: expected labels desktop and mac_replicate, got {desktop.get('label')!r} and {mac.get('label')!r}", file=sys.stderr)
        return 2
    try:
        result = compare(desktop, mac)
    except (KeyError, TypeError) as exc:
        print(f"ERROR: an input is not an edge_diag output ({type(exc).__name__}: {exc})", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True)
    (out_dir / "edge_diag_comparison.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (out_dir / "edge_diag_comparison.md").write_text(render_md(result), encoding="utf-8")
    if "stopped" in result:
        print(f"STOPPED: {result['stopped']}", file=sys.stderr)
        return 3
    print(f"done: {out_dir.name}/edge_diag_comparison.json and .md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
