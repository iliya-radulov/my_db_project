#!/usr/bin/env python3
"""Contract v2.1 Phase 2, step C6b: binary-compound manifest for the hull-fidelity audit (read-only, no Materials Project).

  python stage_five/contract_v2/phase2/binary_manifest.py [--tdb-dir DIR] [--system A-B-C ...] [--pair A-B ...] [--out FILE.md] [--json FILE.json]

For each campaign system and each of its three edges it lists the intermediate binary phases that the accepted SGTE-type assessments agree
are stable at 300 K (lineage consensus). The unit is (campaign system, pair): `audit_binary_candidates` of the engine is run once on each
ternary system and the consensus of an edge is built from THAT system's accepted lineages (the engine's audit can accept different files of
one pair in different ternaries, because its GHSER consistency filter votes over the files of the whole ternary).

ANTI-CIRCULARITY GUARD: no Materials Project data, import or call of any kind is used (no client library, no hull energy, no entry list); whether an
established compound is in a DFT database, and its E_hull, are evaluated only later, during the Phase 2 run (contract G_DFT).

Rules (fixed before any run, never tuned): T = 300 K, P = 101325 Pa, x(second element of the pair label) = 0.005 ... 0.995 (199 points), all
phases of the file active, pycalphad `equilibrium` with the engine's pdens of 500; a phase is STABLE at a grid point if its phase fraction
is > 1e-3; its composition range = min and max of its own x over the points where it is stable; a phase is a TERMINAL SOLUTION (excluded) if
its range reaches x <= 0.02 or x >= 0.98; everything else is an INTERMEDIATE phase. Intermediate phases of different files are the SAME
compound if their x_center (median over the stable points) differ by <= 0.02 (single linkage on the sorted x_center); a lineage supports a
cluster if at least one of its files has a member in it (several files of one lineage count once); a cluster is in the MANIFEST if k / n >= 0.5
(k supporting lineages, n accepted lineages of the edge; a file that fails to evaluate counts in n and supports nothing). The pycalphad call
is written in this module (`evaluate_file`); the engine's audit and lineage functions are imported, never copied.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import statistics
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STAGE5 = REPO / "stage_five"
for _p in (REPO, STAGE5):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

CAMPAIGN_SYSTEMS = ["Fe-La-Si", "B-Fe-Nd", "Mn-Ni-Sn", "Al-Fe-Mn", "Mn-Ni-Si", "Fe-P-Si", "Fe-Mn-P", "Al-Fe-Si"]
TEMPERATURE_K = 300.0
PRESSURE_PA = 101325.0
GRID_N = 199
GRID_STEP = 0.005
FRACTION_STABLE = 1e-3          # a phase is stable at a grid point if its phase fraction is > this
TERMINAL_LOW, TERMINAL_HIGH = 0.02, 0.98
CLUSTER_TOL = 0.02              # x_center values differing by <= this are the same compound
MIN_SUPPORT = 0.5               # k / n >= this: in the manifest
PDENS = 500                     # the engine's calc_opts pdens
LABEL = ("CALPHAD 300 K lineage-consensus proxy for experimentally established low-temperature binary compounds; extrapolated assessments can show "
         "phases that are not observed; independent of Materials Project; the presence of these compounds in a DFT database and their E_hull are "
         "NOT evaluated here")


def grid() -> list[float]:
    return [round(GRID_STEP * i, 3) for i in range(1, GRID_N + 1)]


# ------------------------------------------------------------------------------------------------ systems and pairs
def parse_system(text: str) -> tuple[str, ...]:
    import re
    els = []
    for p in str(text).split("-"):
        t = p.strip()[:1].upper() + p.strip()[1:].lower()
        if not re.fullmatch(r"[A-Z][a-z]?", t):
            raise ValueError(f"not an element symbol: {p!r} in {text!r}")
        els.append(t)
    if len(els) != 3 or len(set(els)) != 3:
        raise ValueError(f"a system needs three distinct elements (A-B-C), got {text!r}")
    return tuple(sorted(els))


def parse_pair(text: str) -> str:
    import re
    els = [p.strip()[:1].upper() + p.strip()[1:].lower() for p in str(text).split("-")]
    if len(els) != 2 or els[0] == els[1] or not all(re.fullmatch(r"[A-Z][a-z]?", e) for e in els):
        raise ValueError(f"a pair needs two distinct elements (A-B), got {text!r}")
    return "-".join(sorted(e.upper() for e in els))


def system_key(elements) -> str:
    return "-".join(sorted(str(e).title() for e in elements))


def edges_of(elements) -> list[str]:
    e = sorted(str(x).upper() for x in elements)
    return [f"{e[i]}-{e[j]}" for i in range(3) for j in range(i + 1, 3)]


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ pure rules
def _r(x: float) -> float:
    return round(float(x), 9)


def is_terminal(x_min: float, x_max: float) -> bool:
    """A phase whose own composition range reaches x <= 0.02 or x >= 0.98 is a terminal solution (pure elements and their solutions)."""
    return _r(x_min) <= TERMINAL_LOW or _r(x_max) >= TERMINAL_HIGH


def classify_phases(points: dict) -> tuple[list[dict], list[str]]:
    """``points``: phase name -> the x values of that phase at the grid points where it is stable. Returns ``(intermediates, terminals)``; an
    intermediate is ``{"phase", "x_min", "x_max", "x_center" (median), "n_points"}``, sorted by x_center and name."""
    inter, term = [], []
    for name in sorted(points):
        xs = [float(x) for x in points[name]]
        if not xs:
            continue
        lo, hi = min(xs), max(xs)
        if is_terminal(lo, hi):
            term.append(name)
        else:
            inter.append({"phase": name, "x_min": lo, "x_max": hi, "x_center": float(statistics.median(xs)), "n_points": len(xs)})
    inter.sort(key=lambda d: (d["x_center"], d["phase"]))
    return inter, term


def cluster_members(members: list[dict]) -> list[list[dict]]:
    """Single-linkage clustering on x_center, deterministic: members are sorted by (x_center, lineage, file, phase) and a new cluster starts
    where the gap to the previous member is > CLUSTER_TOL (a gap of exactly 0.02 joins)."""
    ordered = sorted(members, key=lambda m: (m["x_center"], m["lineage"], m["file"], m["phase"]))
    clusters = []
    for m in ordered:
        if clusters and _r(m["x_center"] - clusters[-1][-1]["x_center"]) <= CLUSTER_TOL:
            clusters[-1].append(m)
        else:
            clusters.append([m])
    return clusters


def supports(k: int, n: int) -> bool:
    """k / n >= 0.5 without floating point (exactly 0.5 is IN)."""
    return n > 0 and 2 * k >= n


def consensus(file_results: list[dict]) -> dict:
    """The manifest of one edge from the evaluated accepted files (each ``{"file", "sha256", "lineage", "error", "intermediates"}``).
    n = number of distinct lineages among ALL accepted files (a failing file counts, supports nothing)."""
    lineages = sorted({f["lineage"] for f in file_results})
    n = len(lineages)
    members = []
    for f in file_results:
        if f.get("error"):
            continue
        for ph in f["intermediates"]:
            members.append({**ph, "lineage": f["lineage"], "file": f["file"]})
    manifest, rest = [], []
    for cl in cluster_members(members):
        lins = sorted({m["lineage"] for m in cl})
        k = len(lins)
        by_lineage = {}
        for m in cl:
            by_lineage.setdefault(m["lineage"], set()).add(m["phase"])
        entry = {"x_center": float(statistics.median(m["x_center"] for m in cl)), "x_min": min(m["x_min"] for m in cl),
                 "x_max": max(m["x_max"] for m in cl), "phase_names_by_lineage": {l: sorted(v) for l, v in sorted(by_lineage.items())},
                 "k": k, "n": n, "files": sorted({m["file"] for m in cl})}
        (manifest if supports(k, n) else rest).append(entry)
    return {"n_lineages": n, "lineages": lineages, "manifest": manifest, "not_in_manifest": rest,
            "failed_files": [{"file": f["file"], "lineage": f["lineage"], "error": f["error"]} for f in file_results if f.get("error")]}


# ------------------------------------------------------------------------------------------------ the pycalphad evaluation
def evaluate_file(path, pair_label: str) -> dict:
    """The 300 K result of one accepted file: loads it with `Database(str(path))` and makes ONE pycalphad `equilibrium` call over the 199-point
    grid of x(second element of the pair label), all phases active, T = 300 K, P = 101325 Pa, N = 1, calc_opts pdens = 500. Never raises: an error
    is returned in ``error`` (the file then counts in n and supports nothing)."""
    path = Path(path)
    out = {"file": path.name, "sha256": sha256_file(path), "pair": pair_label, "error": None, "intermediates": [], "terminals": []}
    try:
        import numpy as np
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from pycalphad import Database, equilibrium, variables as v
            first, second = pair_label.split("-")
            db = Database(str(path))
            comps = [c for c in (first, second, "VA") if c in db.elements]
            if first not in comps or second not in comps:
                raise ValueError(f"the file does not contain both elements of {pair_label}")
            xs = grid()
            eq = equilibrium(db, comps, sorted(db.phases), {v.N: 1, v.P: PRESSURE_PA, v.T: TEMPERATURE_K, v.X(second): xs},
                             calc_opts={"pdens": PDENS})
            phases = np.asarray(eq.Phase.values)[0, 0, 0]               # (grid, vertex)
            frac = np.asarray(eq.NP.values)[0, 0, 0]
            comp_names = [str(c) for c in eq.component.values]
            xsec = np.asarray(eq.X.values)[0, 0, 0][:, :, comp_names.index(second)]
        points = {}
        for i in range(phases.shape[0]):
            for k in range(phases.shape[1]):
                name = str(phases[i, k])
                if name and np.isfinite(frac[i, k]) and frac[i, k] > FRACTION_STABLE and np.isfinite(xsec[i, k]):
                    points.setdefault(name, []).append(float(xsec[i, k]))
        out["intermediates"], out["terminals"] = classify_phases(points)
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
        out["intermediates"], out["terminals"] = [], []
    return out


class Evaluator:
    """Evaluates each distinct file ONCE (cache key: the file's sha256; a file's 300 K result is the same in every system)."""

    def __init__(self, evaluate=evaluate_file):
        self.evaluate, self.cache, self.n_evaluations = evaluate, {}, 0

    def __call__(self, path, pair_label):
        sha = sha256_file(path)
        if sha not in self.cache:
            self.cache[sha] = self.evaluate(path, pair_label)
            self.n_evaluations += 1
        return self.cache[sha]


# ------------------------------------------------------------------------------------------------ engine (imported)
class Engine:
    def __init__(self, audit=None, extract_lineage=None, error=None):
        self.audit, self.extract_lineage, self.error = audit, extract_lineage, error

    @classmethod
    def real(cls):
        try:
            ge = importlib.import_module("general_ensemble")            # imports pycalphad
            return cls(ge.audit_binary_candidates, ge.extract_lineage)
        except Exception as exc:
            return cls(error=f"{type(exc).__name__}: {exc}")


def default_tdb_dir() -> Path:
    import os
    return Path(os.environ.get("SGTE_BINARY_DIR") or (REPO / "data" / "tdb" / "sgte_binary"))


# ------------------------------------------------------------------------------------------------ one system
def build_system(elements, tdb_dir, engine: Engine, evaluator, only_pairs=None) -> dict:
    """The manifest of every edge of one ternary system, from the accepted lineages of THIS system's own audit. Never raises."""
    out = {"system": system_key(elements), "audit_error": None, "edges": {}}
    if engine.error or engine.audit is None:
        out["audit_error"] = f"engine not importable: {engine.error}"
        return out
    try:
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            valid, audit_log = engine.audit([e.upper() for e in elements], Path(tdb_dir))
    except Exception as exc:
        out["audit_error"] = f"{type(exc).__name__}: {exc}"
        return out
    for label in sorted(valid):
        if only_pairs and label not in only_pairs:
            continue
        files = []
        for p in valid[label]:
            p = Path(p)
            res = dict(evaluator(p, label))
            res["lineage"] = engine.extract_lineage(p.stem)
            files.append(res)
        edge = consensus(files)
        edge["accepted_files"] = [{"file": f["file"], "sha256": f["sha256"], "lineage": f["lineage"]} for f in files]
        edge["excluded_by_audit"] = sorted(f"{r.get('file')}: {r.get('reason')}" for r in audit_log if r.get("status") == "excluded" and r.get("pair") == label)
        out["edges"][label] = edge
    return out


def informational(systems_out: dict) -> list[dict]:
    """For each pair that appears in more than one system: do the accepted file lists agree, and do the manifest compounds differ? Changes nothing."""
    by_pair = {}
    for s, so in systems_out.items():
        for label, edge in so["edges"].items():
            by_pair.setdefault(label, {})[s] = edge
    rows = []
    for label in sorted(by_pair):
        if len(by_pair[label]) < 2:
            continue
        lists = {s: sorted(f["file"] for f in e["accepted_files"]) for s, e in by_pair[label].items()}
        comps = {s: sorted(round(m["x_center"], 3) for m in e["manifest"]) for s, e in by_pair[label].items()}
        rows.append({"pair": label, "systems": sorted(by_pair[label]), "lists": lists, "lists_agree": len({tuple(v) for v in lists.values()}) == 1,
                     "manifest_x_centers": comps, "manifest_agrees": len({tuple(v) for v in comps.values()}) == 1})
    return rows


def build_manifest(systems, tdb_dir, engine: Engine, evaluator=None, only_pairs=None, today=None) -> dict:
    t0 = time.time()
    evaluator = evaluator or Evaluator()
    out_systems = {}
    for els in systems:
        out_systems[system_key(els)] = build_system(els, tdb_dir, engine, evaluator, only_pairs)
    try:
        import pycalphad
        pv = pycalphad.__version__
    except Exception:
        pv = None
    return {"meta": {"label": LABEL, "date": today or date.today().isoformat(), "elapsed_s": round(time.time() - t0, 1), "tdb_dir": str(tdb_dir),
                     "pycalphad_version": pv, "temperature_K": TEMPERATURE_K, "pressure_Pa": PRESSURE_PA,
                     "grid": {"component": "second element of the pair label", "first": grid()[0], "last": grid()[-1], "n": GRID_N, "step": GRID_STEP},
                     "thresholds": {"fraction_stable_above": FRACTION_STABLE, "terminal_x_low": TERMINAL_LOW, "terminal_x_high": TERMINAL_HIGH,
                                    "cluster_tol": CLUSTER_TOL, "min_support_k_over_n": MIN_SUPPORT, "pdens": PDENS},
                     "systems": [system_key(e) for e in systems], "n_file_evaluations": evaluator.n_evaluations},
            "systems": out_systems, "informational": informational(out_systems)}


# ------------------------------------------------------------------------------------------------ markdown
def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows]


def render(man: dict) -> str:
    m, L = man["meta"], []
    L += ["# Binary-compound manifest (Phase 2, step C6b)", "", f"**{LABEL}**", "", f"Date: {m['date']}", f"Timing: {m['elapsed_s']} s", "",
          f"pycalphad {m['pycalphad_version']}; T = {m['temperature_K']:g} K, P = {m['pressure_Pa']:g} Pa; x of the SECOND element of each pair label on "
          f"{m['grid']['n']} points {m['grid']['first']} ... {m['grid']['last']}; stable = phase fraction > {m['thresholds']['fraction_stable_above']}; "
          f"terminal solution if its range reaches x <= {m['thresholds']['terminal_x_low']} or x >= {m['thresholds']['terminal_x_high']}; same compound if "
          f"x_center differ by <= {m['thresholds']['cluster_tol']}; in the manifest if k/n >= {m['thresholds']['min_support_k_over_n']} (k lineages "
          "supporting, n accepted lineages of that edge in that system). The unit is (campaign system, pair): each system's own audit. "
          f"{m['n_file_evaluations']} distinct files were evaluated (cached by sha256). No Materials Project data is used.", ""]
    for s, so in man["systems"].items():
        L += [f"## {s}", ""]
        if so["audit_error"]:
            L += [f"**audit error (no manifest for this system): {so['audit_error']}**", ""]
            continue
        for label, e in so["edges"].items():
            L += [f"### {s}, edge {label}: {len(e['manifest'])} compound(s) in the manifest (n = {e['n_lineages']} accepted lineages: {', '.join(e['lineages'])})", ""]
            if e["manifest"]:
                L += _table(["x_center", "x range", "phase names by lineage", "k / n", "files"],
                            [[f"{c['x_center']:.4f}", f"{c['x_min']:.4f} - {c['x_max']:.4f}",
                              "; ".join(f"{l}: {', '.join(p)}" for l, p in c["phase_names_by_lineage"].items()), f"{c['k']} / {c['n']}", ", ".join(c["files"])]
                             for c in e["manifest"]])
            else:
                L += ["none"]
            L += [""]
            if e["not_in_manifest"]:
                L += ["Not in manifest (below k/n = 0.5):", ""]
                L += _table(["x_center", "x range", "phase names by lineage", "k / n", "files"],
                            [[f"{c['x_center']:.4f}", f"{c['x_min']:.4f} - {c['x_max']:.4f}",
                              "; ".join(f"{l}: {', '.join(p)}" for l, p in c["phase_names_by_lineage"].items()), f"{c['k']} / {c['n']}", ", ".join(c["files"])]
                             for c in e["not_in_manifest"]])
                L += [""]
            if e["failed_files"]:
                L += ["Files that failed to evaluate (counted in n, support nothing): " + "; ".join(f"{f['file']} ({f['error']})" for f in e["failed_files"]), ""]
            if e["excluded_by_audit"]:
                L += ["Excluded by the engine's audit in this system: " + "; ".join(e["excluded_by_audit"]), ""]
    L += ["## Pairs that appear in more than one system (informational; changes nothing)", ""]
    if man["informational"]:
        L += _table(["pair", "systems", "accepted file lists agree", "manifest compounds agree", "detail"],
                    [[r["pair"], ", ".join(r["systems"]), "yes" if r["lists_agree"] else "NO", "yes" if r["manifest_agrees"] else "NO",
                      "" if r["lists_agree"] and r["manifest_agrees"] else "; ".join(f"{s}: files {', '.join(r['lists'][s])}, x_center {r['manifest_x_centers'][s]}"
                                                                                  for s in r["systems"])] for r in man["informational"]])
    else:
        L += ["none"]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None, engine: Engine | None = None, evaluator=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tdb-dir", type=Path, default=None, help="TDB folder (default: $SGTE_BINARY_DIR, else data/tdb/sgte_binary)")
    ap.add_argument("--system", action="append", default=None, metavar="A-B-C", help="a campaign system (repeatable; default: the 8 systems)")
    ap.add_argument("--pair", action="append", default=None, metavar="A-B", help="restrict to these pairs (repeatable; default: all 3 edges of each system)")
    ap.add_argument("--out", type=Path, default=None, help="write the Markdown report here")
    ap.add_argument("--json", type=Path, default=None, dest="json_out", help="write the JSON report here")
    a = ap.parse_args(argv)
    try:
        only = {parse_pair(p) for p in a.pair} if a.pair else None
        if a.system:
            systems = []
            for s in a.system:
                els = parse_system(s)
                if els not in systems:
                    systems.append(els)
        else:
            systems = [parse_system(s) for s in CAMPAIGN_SYSTEMS]
            if only:
                systems = [e for e in systems if only & set(edges_of(e))]
    except ValueError as exc:
        ap.error(str(exc))
    engine = engine or Engine.real()
    man = build_manifest(systems, a.tdb_dir or default_tdb_dir(), engine, evaluator, only)
    text = render(man)
    if a.out is None and a.json_out is None:
        print(text, end="")
    if a.out is not None:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
        print(f"report written: {a.out}")
    if a.json_out is not None:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(json.dumps(man, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
        print(f"json written: {a.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
