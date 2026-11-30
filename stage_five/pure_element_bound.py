#!/usr/bin/env python3
"""stage_five/pure_element_bound.py

Pure-element bound check for ANY TDB or merged set of TDBs (Step A, item 3). A diagnostic, not a result.

    No calculated equilibrium may lie above the mechanical mixture of the pure elements in their SER
    reference states:  G_eq(x, T) <= sum_i x_i * GHSER_i(T).

It is the check that found the +84.7 kJ defect of the La-Fe-Si merge (the merged database had lost the
pure-element end-member parameters, the solution phases stood about 70 kJ too high). Apply it every time a
database is merged or transcribed.

    python stage_five/pure_element_bound.py a.tdb [b.tdb ...] --elements FE LA SI [--temps 800 1000 1300]
                                            [--tol 0.05] [--out report.json]

Several files are merged with the repository's merge (tdb_merge.merge_databases, first file wins, written to a
temporary file and read back, as the ensemble engine does it); no merge code is added here. The three helpers
ser_function, g_ser_at and solve_with_fallback are IMPORTED from general_ensemble.py, not copied.

Three parts, reported separately, at every temperature:
  A  corners: each pure element at x_i = 1 - 1e-4, the others share 1e-4 (finds missing end-members);
  B  grid: binary mid-points of every pair, and the interior grid x_i >= 0.1 in steps of 0.1 (36 points for a ternary);
  C  optional: compositions passed in by the caller.
Per point: excess = (G_eq - sum_i x_i GHSER_i) / 1000 in kJ/mol-atom and the equilibrium phase names.
  PASS (excess <= tol) | FAIL (excess > tol, strictly) | NOT_EVALUATED (no GHSER symbol for an element, element
  not in the database, solver failure or exception, non-finite value; with the reason).
A point that could not be evaluated is never counted as a pass. Overall: FAIL if any FAIL, else NOT_EVALUATED if
any, else PASS. The status uses the unrounded excess; the report rounds to 6 decimals.

Honest limits: the tolerance 0.05 kJ/mol-atom is the engine's BOUND_TOL_KJ, an engineering default, not a finding
(the raw largest excess is always printed). NECESSARY, NOT SUFFICIENT: a PASS says nothing lies above the pure-
element mixture, not that the database is faithful. A database that legitimately lacks the GHSER end-members gives
FAIL or NOT_EVALUATED as a flag to read, not as a verdict on the science. A defect hidden by another phase that still
carries a correct end-member is not seen. The output enters no ledger, class, margin or verdict, and nothing is written
unless a path is given with --out.

Exit codes: 0 PASS, 1 FAIL, 3 NOT_EVALUATED, 2 usage error (argparse), 4 a file could not be read or merged.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT, REPO_ROOT / "stage_five"):      # explicit, so that it also runs under `python -I`
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from pycalphad import Database, variables as v

from general_ensemble import g_ser_at, ser_function, solve_with_fallback   # imported, not copied (stop if this fails)
from tdb_merge import merge_databases                                      # the repository's merge (stage_three)

DEFAULT_TOL_KJ = 0.05                       # = general_ensemble.BOUND_TOL_KJ (checked by a test); engineering default
DEFAULT_TEMPS = (800.0, 1000.0, 1300.0)
CORNER_EPS = 1e-4
GRID_STEP = 0.1
PRESSURE_PA = 101325
NOTE = "necessary, not sufficient: a PASS does not prove the database is faithful"
PASS, FAIL, NOT_EVALUATED = "PASS", "FAIL", "NOT_EVALUATED"
PARTS = ("A", "B", "C")
LISTED_FAILS = 10


# ------------------------------------------------------------------------------------------ points
def _canon_elements(elements) -> list[str]:
    els = [str(e).upper() for e in elements]
    if len(els) < 2 or len(set(els)) != len(els):
        raise ValueError(f"need at least two distinct elements, got {list(elements)}")
    return els


def corner_points(elements, eps: float = CORNER_EPS) -> list[dict]:
    """Part A: element i at 1 - eps, the other elements share eps."""
    n = len(elements)
    out = []
    for el in elements:
        x = {e: eps / (n - 1) for e in elements}
        x[el] = 1.0 - eps
        out.append(x)
    return out


def midpoint_points(elements) -> list[dict]:
    """Part B: the binary mid-point of every pair of elements (the others absent)."""
    out = []
    for a, b in itertools.combinations(elements, 2):
        x = {e: 0.0 for e in elements}
        x[a] = x[b] = 0.5
        out.append(x)
    return out


def grid_points(elements, step: float = GRID_STEP) -> list[dict]:
    """Part B: interior grid, every x_i >= step, multiples of step, sum 1 (36 points for three elements)."""
    m = round(1.0 / step)
    n = len(elements)
    out = []
    for cuts in itertools.combinations(range(1, m), n - 1):
        edges = (0,) + cuts + (m,)
        out.append({e: (edges[i + 1] - edges[i]) / m for i, e in enumerate(elements)})
    return out


def _key(x: dict, elements) -> tuple:
    return tuple(round(x[e], 12) for e in elements)


def _caller_composition(comp, elements) -> dict:
    x = {str(k).upper(): float(val) for k, val in dict(comp).items()}
    unknown = sorted(set(x) - set(elements))
    if unknown or any(not math.isfinite(val) or val < 0 for val in x.values()):
        raise ValueError(f"composition {comp!r}: unknown element(s) {unknown} or a negative or non-finite fraction")
    if abs(sum(x.values()) - 1.0) > 1e-6:
        raise ValueError(f"composition {comp!r}: fractions must sum to 1 (sum = {sum(x.values())})")
    return {e: x.get(e, 0.0) for e in elements}


def build_points(elements, compositions=None) -> list[tuple[str, str, dict]]:
    """[(part, kind, composition)] in a fixed order; a composition already listed in an earlier part is not repeated."""
    pts, seen = [], {"A": set(), "B": set(), "C": set()}

    def add(part, kind, x):                    # a repeat inside one part (the 0.5 point of a binary) is listed once
        k = _key(x, elements)
        if k not in seen[part] and (part != "B" or k not in seen["A"]):
            seen[part].add(k)
            pts.append((part, kind, x))

    for x in corner_points(elements):
        add("A", "corner", x)
    for x in midpoint_points(elements):
        add("B", "binary mid-point", x)
    for x in grid_points(elements):
        add("B", "grid", x)
    for comp in compositions or ():            # always evaluated, even if it equals a grid point
        add("C", "caller", _caller_composition(comp, elements))
    return pts


# ------------------------------------------------------------------------------------------ one point
def _evaluate_point(db, elements, ser_names, x, T, tol_kj) -> dict:
    rec = {"composition": {e: round(x[e], 6) for e in elements}, "T_K": float(T), "status": None,
           "excess_kJ": None, "phases": None, "reason": None}

    def not_evaluated(reason):
        rec["status"], rec["reason"] = NOT_EVALUATED, reason
        return rec

    active = [e for e in elements if x[e] > 0.0]
    absent = [e for e in active if e not in db.elements]
    if absent:
        return not_evaluated(f"element {', '.join(absent)} is not in the database")
    lacking = [e for e in elements if x[e] > 1e-12 and ser_names.get(e) is None]
    if lacking:
        return not_evaluated(f"no GHSER symbol for {', '.join(lacking)}")
    comps = active + (["VA"] if "VA" in db.elements else [])
    cond = {v.X(e): x[e] for e in active[:-1]}
    cond.update({v.T: float(T), v.P: PRESSURE_PA, v.N: 1})
    try:
        phases, g_eq, status = solve_with_fallback(db, comps, cond)
        if g_eq is None or not math.isfinite(g_eq):
            return not_evaluated(f"solver failure (status={status})" if g_eq is None else "non-finite equilibrium energy")
        excess = (g_eq - g_ser_at(db, ser_names, T, x)) / 1000.0
    except Exception as exc:                                    # a failing point is reported, never counted as a pass
        return not_evaluated(f"{type(exc).__name__}: {exc}"[:200])
    if not math.isfinite(excess):
        return not_evaluated("non-finite excess")
    rec["excess_kJ"] = round(excess, 6)
    rec["phases"] = list(phases) if phases else []
    rec["status"] = FAIL if excess > tol_kj else PASS
    return rec


# ------------------------------------------------------------------------------------------ the check
def check_pure_element_bound(db, elements, temperatures, compositions=None, tol_kj: float = DEFAULT_TOL_KJ) -> dict:
    """Run parts A, B and (if `compositions` is given) C on a pycalphad Database. Returns a dict with the settings,
    every point (part, kind, composition, T, status, excess, phases, reason) and the summary. Never writes anything."""
    elements = _canon_elements(elements)
    temps = [float(t) for t in temperatures]
    ser_names = {}
    for el in elements:
        try:
            ser_names[el] = ser_function(db, el)
        except KeyError:
            ser_names[el] = None
    points = []
    for part, kind, x in build_points(elements, compositions):
        for T in temps:
            rec = _evaluate_point(db, elements, ser_names, x, T, tol_kj)
            points.append({"part": part, "kind": kind, **rec})

    def counts(subset):
        return {s: sum(p["status"] == s for p in subset) for s in (PASS, FAIL, NOT_EVALUATED)} | {"points": len(subset)}

    evaluated = [p for p in points if p["excess_kJ"] is not None]
    worst = max(evaluated, key=lambda p: p["excess_kJ"]) if evaluated else None     # first of equal values
    total = counts(points)
    overall = FAIL if total[FAIL] else (NOT_EVALUATED if total[NOT_EVALUATED] else PASS)
    return {
        "tool": "pure_element_bound",
        "note": NOTE,
        "settings": {
            "elements": elements, "temperatures_K": temps, "tol_kJ_per_mol_atom": tol_kj,
            "fail_rule": "excess > tol (strictly)", "corner": f"x_i = 1 - {CORNER_EPS:g}, the others share {CORNER_EPS:g}",
            "grid_step": GRID_STEP, "pressure_Pa": PRESSURE_PA,
            "excess": "(G_eq - sum_i x_i GHSER_i) / 1000, kJ/mol-atom",
            "ser_functions": ser_names, "database_elements": sorted(db.elements), "database_phases": sorted(db.phases),
            "n_caller_compositions": len(list(compositions or ())),
        },
        "points": points,
        "summary": {
            "counts": {"A": counts([p for p in points if p["part"] == "A"]), "B": counts([p for p in points if p["part"] == "B"]),
                       "C": counts([p for p in points if p["part"] == "C"]), "total": total},
            "largest_excess": None if worst is None else {k: worst[k] for k in ("excess_kJ", "composition", "T_K", "part", "phases")},
            "overall_status": overall,
        },
    }


# ------------------------------------------------------------------------------------------ report
def _comp(x: dict) -> str:
    return " ".join(f"{e} {val:g}" for e, val in x.items() if val > 0)


def format_report(result: dict) -> str:
    s, summ = result["settings"], result["summary"]
    lines = ["pure-element bound check (diagnostic; not a result, enters no ledger, class, margin or verdict)"]
    if "inputs" in result:
        lines.append("inputs (in merge order, the first file wins on conflicting parameters): "
                     + "; ".join(f"{i['file']} sha256 {i['sha256'][:16]}..." for i in result["inputs"]))
        if result.get("merge_conflicts") is not None:
            lines.append(f"merge conflicts reported by tdb_merge: {len(result['merge_conflicts'])}")
    lines += [
        f"settings: elements {' '.join(s['elements'])}; T {' '.join(f'{t:g}' for t in s['temperatures_K'])} K; "
        f"tolerance {s['tol_kJ_per_mol_atom']:g} kJ/mol-atom (FAIL if excess > tolerance); corners {s['corner']}; "
        f"grid step {s['grid_step']:g}; P {s['pressure_Pa']} Pa",
        "excess = " + s["excess"],
        "GHSER symbols: " + ", ".join(f"{e} {n if n else 'MISSING'}" for e, n in s["ser_functions"].items()),
    ]
    for part, title in (("A", "corners"), ("B", "grid"), ("C", "caller compositions")):
        c = summ["counts"][part]
        lines.append(f"part {part} ({title}): {c['points']} points, {c[PASS]} PASS, {c[FAIL]} FAIL, {c[NOT_EVALUATED]} NOT_EVALUATED")
    t = summ["counts"]["total"]
    lines.append(f"total: {t['points']} points, {t[PASS]} PASS, {t[FAIL]} FAIL, {t[NOT_EVALUATED]} NOT_EVALUATED")
    w = summ["largest_excess"]
    lines.append("largest excess: none (no point could be evaluated)" if w is None else
                 f"largest excess: {w['excess_kJ']:+.6f} kJ/mol-atom at [{_comp(w['composition'])}], T = {w['T_K']:g} K "
                 f"(part {w['part']}; phases {'+'.join(w['phases']) if w['phases'] else '-'})")
    fails = sorted((p for p in result["points"] if p["status"] == FAIL), key=lambda p: -p["excess_kJ"])
    for p in fails[:LISTED_FAILS]:
        lines.append(f"  FAIL part {p['part']} [{_comp(p['composition'])}] T = {p['T_K']:g} K: {p['excess_kJ']:+.6f} kJ "
                     f"({'+'.join(p['phases'])})")
    if len(fails) > LISTED_FAILS:
        lines.append(f"  ... and {len(fails) - LISTED_FAILS} more FAIL points (all are in the JSON report)")
    reasons: dict[str, int] = {}
    for p in result["points"]:
        if p["status"] == NOT_EVALUATED:
            reasons[p["reason"]] = reasons.get(p["reason"], 0) + 1
    for reason, n in sorted(reasons.items()):
        lines.append(f"  NOT_EVALUATED x{n}: {reason}")
    lines += [f"overall: {summ['overall_status']}", NOTE]
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------ CLI
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_database(paths):
    """(Database, merge conflicts). One file is read as it is; several are merged like the ensemble engine does:
    merge_databases, written to a temporary file (outside the repository) and read back."""
    paths = [Path(p) for p in paths]
    if len(paths) == 1:
        return Database(str(paths[0])), None
    conflicts: list[str] = []
    merged = merge_databases(paths, report=lambda msg: conflicts.append(msg.strip()))
    with tempfile.TemporaryDirectory(prefix="pure_element_bound_") as tmp:
        tmp_tdb = Path(tmp) / "merged.tdb"
        merged.to_file(str(tmp_tdb), fmt="tdb", if_exists="overwrite", if_incompatible="ignore")
        return Database(str(tmp_tdb)), [c for c in conflicts if not c.startswith("merged ")][:20]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path, help="TDB file(s); several are merged in this order (first wins)")
    ap.add_argument("--elements", nargs="+", required=True, help="elements to check, e.g. FE LA SI")
    ap.add_argument("--temps", nargs="+", type=float, default=list(DEFAULT_TEMPS), help="temperatures in K")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL_KJ, help="tolerance in kJ/mol-atom (default 0.05)")
    ap.add_argument("--out", type=Path, help="write the full JSON report here (default: terminal only)")
    a = ap.parse_args(argv)
    try:
        inputs = [{"file": p.name, "sha256": _sha256(p)} for p in a.files]
        db, conflicts = load_database(a.files)
        result = check_pure_element_bound(db, a.elements, a.temps, None, a.tol)
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    result = {"inputs": inputs, "merge_conflicts": conflicts, **result}
    sys.stdout.write(format_report(result))
    if a.out is not None:
        a.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return {PASS: 0, FAIL: 1, NOT_EVALUATED: 3}[result["summary"]["overall_status"]]


if __name__ == "__main__":
    sys.exit(main())
