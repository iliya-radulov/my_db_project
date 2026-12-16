#!/usr/bin/env python3
"""Edge-check diagnosis for C1 (La-Fe-Si): a per-point record of the Fe-Si edge check, for the 16 combinations
that contain one of the four Fe-Si files FeSi-12Ohn, FeSi-14Yua, FeSi-17Cui, FeSi-23Wit.

  python -I edge_diag.py --tdb-dir DIR --ensemble PATH_TO_ensemble_C1.json --out-dir NEW_DIR --label desktop|mac_replicate

It diagnoses; it changes no frozen verdict or result. The engine is IMPORTED (`general_ensemble`:
compute_binary_references, solve_with_fallback, merge_databases, EDGE_TEMPS, EDGE_XS, EDGE_TOL_J, MAX_UNVERIFIED, ENGINE_RULES_VERSION),
nothing is copied. It reads no network, no key, no database, and writes only under NEW_DIR (refused if it exists).
Run it on real TDB files only on the author's machines; the tests use synthetic data without pycalphad.

Per-point classes, fixed before any run (dG = G_merged - G_reference of the first Fe-Si file in `files`, J/mol-atom as the engine defines it):
  match       same phase set and |dG| <= EDGE_TOL_J
  label_only  phase sets differ and |dG| <= EDGE_TOL_J
  energy      |dG| > EDGE_TOL_J (whatever the phase sets)
  unverified  the reference G or the merged G is missing
The engine's own count is n_mis = label_only + energy, plus n_unv = unverified.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
STAGE5 = REPO / "stage_five"
for _p in (REPO, STAGE5):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

FESI_FILES = ("FeSi-12Ohn.tdb", "FeSi-14Yua.tdb", "FeSi-17Cui.tdb", "FeSi-23Wit.tdb")
EXPECTED_COMBINATIONS = 16          # 4 Fe-Si files x 4 Fe-La / La-Si pairings
LABELS = ("desktop", "mac_replicate")
CLASSES = ("match", "label_only", "energy", "unverified")
UNIT = "J/mol-atom (pycalphad GM at N = 1), the unit EDGE_TOL_J is written in"
_REASON = re.compile(r"^(?P<edge>\S+) \((?P<file>[^)]+)\): (?P<mis>\d+) mismatches, (?P<unv>\d+) unverified$")


# ---- pure functions (no pycalphad) ----------------------------------------------------------------------------

def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def classify_point(ref_phases, ref_g, merged_phases, merged_g, tol):
    """Returns (class, dG). dG = merged - reference, None when either G is missing."""
    if ref_g is None or merged_g is None:
        return "unverified", None
    dg = merged_g - ref_g
    if abs(dg) > tol:
        return "energy", dg
    same = tuple(sorted(ref_phases or ())) == tuple(sorted(merged_phases or ()))
    return ("match" if same else "label_only"), dg


def classify_points(ref_points, merged_points, tol):
    """One record per point, in order. The two lists must hold the same (T, x) sequence."""
    if len(ref_points) != len(merged_points):
        raise ValueError(f"{len(ref_points)} reference points but {len(merged_points)} merged points")
    out = []
    for r, m in zip(ref_points, merged_points):
        if (r["T"], r["x"]) != (m["T"], m["x"]):
            raise ValueError(f"point mismatch: reference (T={r['T']}, x={r['x']}) vs merged (T={m['T']}, x={m['x']})")
        cls, dg = classify_point(r["phases"], r["G"], m["phases"], m["G"], tol)
        out.append({
            "T": m["T"], "x": m["x"], "class": cls, "dG": dg,
            "ref_phases": r["phases"], "ref_G": r["G"], "ref_status": r["status"],
            "phases": m["phases"], "G": m["G"], "status": m["status"],
        })
    return out


def count_classes(records) -> dict:
    counts = {c: 0 for c in CLASSES}
    for r in records:
        counts[r["class"]] += 1
    counts["n_mis"] = counts["label_only"] + counts["energy"]   # the engine's own number
    counts["n_unv"] = counts["unverified"]
    counts["n_points"] = len(records)
    return counts


def parse_committed(combo: dict, fesi_name: str) -> dict:
    """What the committed ensemble file says about this combination (read only)."""
    out = {"survived": combo.get("survived"), "failure_stage": combo.get("failure_stage"),
           "failure_reason": combo.get("failure_reason"), "n_mis": None, "n_unv": None, "reason_file": None}
    m = _REASON.match(combo.get("failure_reason") or "")
    if combo.get("failure_stage") == "edge_check" and m:
        out.update(n_mis=int(m["mis"]), n_unv=int(m["unv"]), reason_file=m["file"])
    elif combo.get("survived") is True:
        out.update(n_mis=0)   # a survivor passed the edge check of every file: no mismatch (n_unv is not stored)
    return out


def reproduction_check(committed: dict, counts: dict, fesi_name: str, max_unverified: int) -> dict:
    """Does the recomputed n_mis / n_unv reproduce the committed ensemble file on the same machine? Never hides a difference."""
    stage = committed["failure_stage"]
    if stage == "edge_check" and committed["reason_file"] == fesi_name:
        ok = counts["n_mis"] == committed["n_mis"] and counts["n_unv"] == committed["n_unv"]
        return {"reproduces": ok, "expected": f"{committed['n_mis']} mismatches, {committed['n_unv']} unverified",
                "found": f"{counts['n_mis']} mismatches, {counts['n_unv']} unverified"}
    if stage == "merge" or (stage is not None and stage not in ("edge_check", "threshold")):
        return {"reproduces": None, "expected": f"not comparable (committed failure stage: {stage})", "found": None}
    # survived, a later failure stage, or a failure on another file: the Fe-Si edge check passed in the committed run
    ok = counts["n_mis"] == 0 and counts["n_unv"] <= max_unverified
    return {"reproduces": ok, "expected": f"0 mismatches, at most {max_unverified} unverified (the Fe-Si edge check passed)",
            "found": f"{counts['n_mis']} mismatches, {counts['n_unv']} unverified"}


def select_combinations(ensemble: dict):
    """The combinations that contain one of the four Fe-Si files, sorted by combo_id, each with its (first) Fe-Si file."""
    chosen = []
    for c in ensemble.get("combinations", []):
        fesi = next((f for f in c.get("files", []) if f in FESI_FILES), None)
        if fesi is not None:
            chosen.append((c, fesi))
    chosen.sort(key=lambda t: t[0]["combo_id"])
    return chosen


def locate_files(tdb_dir: Path, names) -> dict:
    """name -> unique path under tdb_dir. Raises LookupError if a name is missing or not unique."""
    found: dict[str, list[Path]] = {n: [] for n in names}
    for root, _dirs, files in os.walk(tdb_dir):
        for f in files:
            if f in found:
                found[f].append(Path(root) / f)
    paths = {}
    for n in sorted(names):
        if len(found[n]) != 1:
            raise LookupError(f"{n}: {'not found' if not found[n] else f'{len(found[n])} files with this name'} under the TDB folder")
        paths[n] = found[n][0]
    return paths


def non_match_points(records):
    return [r for r in records if r["class"] != "match"]


def _fmt(v, nd=6):
    return "-" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def render_md(out: dict) -> str:
    env = out["environment"]
    L = [f"# Fe-Si edge check, per-point record ({out['label']})", "",
         "Diagnosis only; nothing here changes a frozen verdict or result. Classes: match / label_only (phase sets differ, |dG| <= tol) / "
         f"energy (|dG| > tol) / unverified (a G is missing). tol = EDGE_TOL_J = {out['engine']['EDGE_TOL_J']} {out['engine']['unit']}. "
         "dG = merged - reference of the combination's Fe-Si file.", "",
         f"Python {env['python'].split()[0]}, pycalphad {env['pycalphad']}, numpy {env['numpy']}, scipy {env['scipy']}, symengine {env['symengine']}, "
         f"{env['platform']} ({env['machine']}); engine rules {env['ENGINE_RULES_VERSION']}; spec_sha256 {env['spec_sha256']}.", ""]
    if out["n_combinations"] != out["expected_combinations"]:
        L += [f"**WARNING: {out['n_combinations']} combinations found, {out['expected_combinations']} expected.**", ""]
    L += ["| Combination | Engine count (committed file) | match | label_only | energy | unverified |", "|---|---|---|---|---|---|"]
    for c in out["combinations"]:
        com = c["committed"]
        eng = "survived" if com["survived"] else (f"{com['n_mis']} mismatches" if com["n_mis"] is not None else f"failed at {com['failure_stage']}")
        if c["merge_error"]:
            L.append(f"| {c['combo_id']} | {eng} | merge error: {c['merge_error']} | | | |")
        else:
            k = c["counts"]
            L.append(f"| {c['combo_id']} | {eng} | {k['match']} | {k['label_only']} | {k['energy']} | {k['unverified']} |")
    rs = out["reproduction_summary"]
    L += ["", "## Reproduction check (recomputed n_mis / n_unv against the committed ensemble file, same machine)", "",
          f"Reproduces: {rs['reproduces']} of {rs['n_combinations']}; does not reproduce: {rs['differs']}; not comparable: {rs['not_comparable']}."]
    for c in out["combinations"]:
        r = c["reproduction"]
        if r and r["reproduces"] is not True:
            L.append(f"- {c['combo_id']}: {'DIFFERS' if r['reproduces'] is False else 'not comparable'}; committed: {r['expected']}; here: {r['found']}")
    L += ["", "## Non-match points", ""]
    any_row = False
    for c in out["combinations"]:
        for p in c["non_match_points"]:
            if not any_row:
                L += ["| Combination | T (K) | x(Si) | class | reference phases | merged phases | reference G | merged G | dG |", "|---|---|---|---|---|---|---|---|---|"]
                any_row = True
            L.append(f"| {c['combo_id']} | {p['T']:g} | {p['x']:g} | {p['class']} | {'+'.join(p['ref_phases'] or []) or '-'} | "
                     f"{'+'.join(p['phases'] or []) or '-'} | {_fmt(p['ref_G'], 3)} | {_fmt(p['G'], 3)} | {_fmt(p['dG'], 6)} |")
    if not any_row:
        L.append("None: every point of every combination is a match.")
    t = out["totals"]
    L += ["", f"Totals over {t['n_points']} points: match {t['match']}, label_only {t['label_only']}, energy {t['energy']}, unverified {t['unverified']}.", ""]
    return "\n".join(L)


# ---- the engine part (needs pycalphad; run on the author's machines) ----------------------------------------------

def _versions() -> dict:
    out = {}
    for mod in ("numpy", "scipy", "pycalphad", "symengine"):
        try:
            out[mod] = __import__(mod).__version__
        except Exception as exc:  # noqa: BLE001
            out[mod] = f"unavailable ({type(exc).__name__})"
    return out


def load_engine():
    import importlib
    return importlib.import_module("general_ensemble")     # imports pycalphad; its own sys.path setup finds stage_three


def reference_points(ge, paths):
    """name -> {"edge": [a, b], "points": [...]}: the engine's own function, called once per file (single file, no merge)."""
    out = {}
    for n in sorted(paths):
        r = ge.compute_binary_references([paths[n]])[n]
        out[n] = {"edge": list(r["edge"]),
                  "points": [dict(q, phases=list(q["phases"]) if q["phases"] is not None else None) for q in r["points"]]}
    return out


def merged_points(ge, combo_paths, ref, tmpdir, combo_id):
    """Merge exactly as `_evaluate_combo` does (merge, write a temporary TDB, reload) and evaluate the reference's 30 points."""
    tmp_tdb = Path(tmpdir) / f"merged_{combo_id}.tdb"
    try:
        conflicts = []
        db_m = ge.merge_databases(combo_paths, report=lambda msg: conflicts.append(msg.strip()))
        db_m.to_file(str(tmp_tdb), fmt="tdb", if_exists="overwrite", if_incompatible="ignore")
        db = ge.Database(str(tmp_tdb))
    finally:
        tmp_tdb.unlink(missing_ok=True)
    a, b = ref["edge"]
    pts = []
    for q in ref["points"]:
        ps, g, st = ge.solve_with_fallback(db, [a, b, "VA"], {ge.v.X(b): q["x"], ge.v.T: q["T"], ge.v.P: 101325, ge.v.N: 1})
        pts.append({"T": q["T"], "x": q["x"], "phases": list(ps) if ps is not None else None, "G": g, "status": st})
    return pts


def run(args) -> int:
    out_dir = Path(args.out_dir)
    if out_dir.exists():
        print(f"REFUSED: {out_dir.name} already exists; choose a new --out-dir (nothing is overwritten)", file=sys.stderr)
        return 2
    try:
        ensemble_bytes = Path(args.ensemble).read_bytes()
        ensemble = json.loads(ensemble_bytes.decode("utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot read the ensemble file: {exc}", file=sys.stderr)
        return 2
    chosen = select_combinations(ensemble)
    if not chosen:
        print("ERROR: no combination contains one of the four Fe-Si files", file=sys.stderr)
        return 2
    names = sorted({f for c, _ in chosen for f in c["files"]} | set(FESI_FILES))
    try:
        paths = locate_files(Path(args.tdb_dir), names)
    except LookupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    try:
        ge = load_engine()
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: the engine cannot be imported (needs pycalphad): {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    tol, max_unv = ge.EDGE_TOL_J, ge.MAX_UNVERIFIED
    env = {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version, **_versions(),
           "ENGINE_RULES_VERSION": ge.ENGINE_RULES_VERSION, "spec_sha256": ensemble.get("spec_sha256")}
    tdb = {n: {"sha256": sha256_file(p), "path_relative_to_tdb_dir": str(p.relative_to(Path(args.tdb_dir)))} for n, p in paths.items()}
    refs = reference_points(ge, {n: paths[n] for n in FESI_FILES})

    combos_out = []
    with tempfile.TemporaryDirectory(prefix="edge_diag_") as tmpdir:
        for c, fesi in chosen:
            rec = {"combo_id": c["combo_id"], "files": list(c["files"]), "fesi_file": fesi,
                   "committed": parse_committed(c, fesi), "merge_error": None, "counts": None,
                   "reproduction": None, "points": [], "non_match_points": []}
            try:
                mp = merged_points(ge, [paths[f] for f in c["files"]], refs[fesi], tmpdir, c["combo_id"])
                rec["points"] = classify_points(refs[fesi]["points"], mp, tol)
                rec["counts"] = count_classes(rec["points"])
                rec["non_match_points"] = non_match_points(rec["points"])
                rec["reproduction"] = reproduction_check(rec["committed"], rec["counts"], fesi, max_unv)
            except Exception as exc:  # noqa: BLE001  a failing merge is recorded, never hidden
                rec["merge_error"] = f"{type(exc).__name__}: {exc}"[:250]
            combos_out.append(rec)
            print(f"{c['combo_id']}: " + (rec["merge_error"] or
                  "match {match} label_only {label_only} energy {energy} unverified {unverified}".format(**rec["counts"])))

    totals = {k: sum((c["counts"] or {}).get(k, 0) for c in combos_out) for k in (*CLASSES, "n_points")}
    repro = [c["reproduction"]["reproduces"] if c["reproduction"] else None for c in combos_out]
    out = {
        "tool": "edge_diag.py", "label": args.label,
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "Diagnosis only; changes no frozen verdict or result.",
        "environment": env,
        "engine": {"EDGE_TEMPS": list(ge.EDGE_TEMPS), "EDGE_XS": list(ge.EDGE_XS), "EDGE_TOL_J": tol, "MAX_UNVERIFIED": max_unv, "unit": UNIT},
        "ensemble": {"file_name": Path(args.ensemble).name, "sha256": hashlib.sha256(ensemble_bytes).hexdigest(),
                     "system": ensemble.get("system"), "spec_sha256": ensemble.get("spec_sha256"),
                     "engine_rules_version": ensemble.get("engine_rules_version"), "pycalphad_version": ensemble.get("pycalphad_version"),
                     "tdb_collection_sha256": ensemble.get("tdb_collection_sha256"), "timestamp_utc": ensemble.get("timestamp_utc")},
        "tdb_files": tdb, "fesi_files": list(FESI_FILES), "references": refs,
        "expected_combinations": EXPECTED_COMBINATIONS, "n_combinations": len(combos_out),
        "combinations": combos_out, "totals": totals,
        "reproduction_summary": {"n_combinations": len(combos_out), "reproduces": sum(1 for r in repro if r is True),
                                 "differs": sum(1 for r in repro if r is False), "not_comparable": sum(1 for r in repro if r is None)},
    }
    out_dir.mkdir(parents=True)
    (out_dir / f"edge_diag_{args.label}.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    (out_dir / f"edge_diag_{args.label}.md").write_text(render_md(out), encoding="utf-8")
    print(f"done: {out_dir.name}/edge_diag_{args.label}.json and .md")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Per-point record of the Fe-Si edge check for the C1 combinations (diagnosis only).")
    ap.add_argument("--tdb-dir", required=True, help="the TDB folder of the C1 run (environment variable SGTE_BINARY_DIR); files are found by name")
    ap.add_argument("--ensemble", required=True, help="ensemble_C1.json (this machine's committed file)")
    ap.add_argument("--out-dir", required=True, help="a NEW folder (refused if it exists)")
    ap.add_argument("--label", required=True, choices=LABELS)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
