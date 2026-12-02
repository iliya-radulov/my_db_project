#!/usr/bin/env python3
"""Contract v2.1 Phase 2, step C6: a READ-ONLY inventory of candidate systems for the small Phase 2 campaign.

  python stage_five/contract_v2/phase2/inventory.py [--tdb-dir DIR] [--results-dir DIR] [--system A-B-C ...] [--no-mp]
                                                    [--out FILE.md] [--json FILE.json]

It computes no CALPHAD equilibrium, no SISSO prediction, no ensemble and no verdict, and it chooses NO candidate: it lists what exists
(TDB assessments, stored Stage 5 reports, Materials Project entries, whether the SISSO side imports) and applies four mechanical
eligibility rules. It runs on the author's desktop (the TDB folder and the Materials Project key are local). A key is never printed,
stored or logged: only "present: yes/no" is reported.

* TDB coverage: the engine's own functions (`tdb_lookup.build_index` / `find_binaries`, `general_ensemble.audit_binary_candidates`,
  `general_ensemble.extract_lineage`; imported, nothing copied). The lineage count is "available lineages after audit, upper bound for G2"
  (G2 counts the lineages that SURVIVE the evaluation). The per-file sha256 listing is this script's own, labelled "per-file sha256, NOT
  the engine's collection hash" (the engine computes `tdb_collection_sha256` inline, per ternary, and exposes no function).
* Materials Project: only `MPRester.get_entries_in_chemsys(elements, additional_criteria={"thermo_types": ["GGA_GGA+U"]})`, the call of the
  pipeline, with the pipeline's own helpers (`dft_sisso_predictor.build_candidates`, `_spacegroup`); every distinct element pair is queried
  once and reused. `--no-mp` makes no network call at all.
* Exit code 0 even when parts fail (each failure is printed in its own place); non-zero only for bad arguments.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import importlib.metadata
import io
import json
import os
import re
import subprocess
import sys
from datetime import date
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
STAGE5 = REPO / "stage_five"
for _p in (REPO, STAGE5):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

DEFAULT_POOL = ["Fe-La-Si", "B-Fe-Nd", "Mn-Ni-Sn", "Cr-Fe-Ni", "Al-Fe-Mn", "Mn-Ni-Si", "Co-Ge-Mn", "Ga-Mn-Ni", "In-Mn-Ni", "Fe-P-Si",
                "Ge-Gd-Si", "Co-Mn-Si", "Fe-Mn-P", "Al-Fe-Si"]
E_HULL_LIMIT = 0.025            # eV/atom (rule b)
MIN_LINEAGES = 2                # rule (a): the G_CAL rule needs at least two lineages per edge (engine DEFAULT_MIN_LINEAGES_PER_EDGE)
THERMO_CRITERIA = {"thermo_types": ["GGA_GGA+U"]}      # the criteria of the pipeline's own Materials Project call
KEYCHECK_ID_PREFIX = "mp-662529"
KEYCHECK_SYSTEM = ("Fe", "La", "Si")
NOT_QUERIED = "not queried"
NO_RELEASE = "not available from this client"
RULES = {"a": "available lineages after audit, upper bound for G2 (>= 2 on every edge)",
         "b": f"MP ternary entry with E_hull <= {E_HULL_LIMIT} eV/atom",
         "c": "MP entry (a compound) on each binary edge",
         "d": "dft_sisso_predictor imports"}
ELEMENT_RE = re.compile(r"[A-Z][a-z]?")


# ------------------------------------------------------------------------------------------------ systems
def parse_system(text: str) -> tuple[str, ...]:
    """'Mn-Ni-Sn' -> ('Mn', 'Ni', 'Sn') (sorted, element order is irrelevant). Raises ValueError for anything but three distinct elements."""
    parts = [p.strip() for p in str(text).split("-")]
    els = []
    for p in parts:
        t = p[:1].upper() + p[1:].lower()
        if not ELEMENT_RE.fullmatch(t):
            raise ValueError(f"not an element symbol: {p!r} in {text!r}")
        els.append(t)
    if len(els) != 3 or len(set(els)) != 3:
        raise ValueError(f"a system needs three distinct elements (A-B-C), got {text!r}")
    return tuple(sorted(els))


def system_key(elements) -> str:
    return "-".join(sorted(str(e).title() for e in elements))


def pairs_of(elements) -> list[tuple[str, str]]:
    return [tuple(sorted(p)) for p in combinations(sorted(elements), 2)]


def pair_key(pair) -> str:
    return "-".join(sorted(str(p).title() for p in pair))


def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ dependencies (injectable)
class Deps:
    """The engine and predictor functions and the Materials Project client factory. The defaults import the real ones lazily; tests pass
    fakes. Every failing import is kept as an error text, never raised."""

    def __init__(self, audit=None, extract_lineage=None, build_index=None, find_binaries=None, mp_factory=None, key_resolver=None,
                 predictor=None, engine_error=None):
        self.audit, self.extract_lineage, self.build_index, self.find_binaries = audit, extract_lineage, build_index, find_binaries
        self.mp_factory, self.key_resolver, self.predictor, self.engine_error = mp_factory, key_resolver, predictor, engine_error

    @classmethod
    def real(cls):
        d = cls()
        try:
            ge = importlib.import_module("general_ensemble")                      # imports pycalphad
            d.audit, d.extract_lineage = ge.audit_binary_candidates, ge.extract_lineage
            tl = importlib.import_module("tdb_lookup")
            d.build_index, d.find_binaries = tl.build_index, tl.find_binaries
        except Exception as exc:
            d.engine_error = f"{type(exc).__name__}: {exc}"
        try:
            d.predictor = importlib.import_module("dft_sisso_predictor")
            d.key_resolver = d.predictor._resolve_mp_api_key
        except Exception as exc:
            d.predictor = None
            d.predictor_error = f"{type(exc).__name__}: {exc}"
        d.mp_factory = _real_mp_factory
        return d


def _real_mp_factory(key):
    from mp_api.client import MPRester
    return MPRester(key)


# ------------------------------------------------------------------------------------------------ 1. TDB coverage
def default_tdb_dir() -> Path:
    """As the pipeline finds it: $SGTE_BINARY_DIR, else data/tdb/sgte_binary of the repository."""
    return Path(os.environ.get("SGTE_BINARY_DIR") or (REPO / "data" / "tdb" / "sgte_binary"))


def tdb_coverage(elements, tdb_dir, deps: Deps) -> dict:
    """Per system: the pairs without an assessment (by name), and per pair the files that pass the engine's audit, their lineages (the engine's
    `extract_lineage`) and per-file sha256. Never raises: an error of the engine (fewer than 3 pairs, parse problems) is returned as ``error``."""
    out = {"system": system_key(elements), "pairs": {}, "missing_pairs": [], "error": None, "n_lineages_min": None}
    if deps.engine_error or deps.audit is None:
        out["error"] = f"engine not importable: {deps.engine_error}"
        return out
    up = [e.upper() for e in elements]
    try:
        with contextlib.redirect_stdout(io.StringIO()):                         # the engine's lookup prints warnings
            index = deps.build_index(Path(tdb_dir))
            found = deps.find_binaries(up, index)
        out["missing_pairs"] = [pair_key(p) for p in pairs_of(elements) if frozenset(e.upper() for e in p) not in found]
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            valid, audit_log = deps.audit(up, Path(tdb_dir))
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out
    excluded = {}
    for rec in audit_log or []:
        if rec.get("status") == "excluded":
            excluded.setdefault(rec.get("pair"), []).append(f"{rec.get('file')}: {rec.get('reason')}")
    for label in sorted(valid):
        files = [Path(p) for p in valid[label]]
        out["pairs"][label] = {
            "files": [{"file": p.name, "sha256": sha256_file(p) if p.is_file() else None} for p in files],
            "lineages": sorted({deps.extract_lineage(p.stem) for p in files}),
            "excluded": sorted(excluded.get(label, [])),
        }
    out["n_lineages_min"] = min((len(v["lineages"]) for v in out["pairs"].values()), default=0) if len(out["pairs"]) == 3 else 0
    return out


def git_tracked_tdb(tdb_dir) -> dict:
    """Which *.tdb files under `tdb_dir` are tracked by git (informational: the licence decision is pending). Never raises."""
    try:
        r = subprocess.run(["git", "-C", str(REPO), "ls-files", "--", str(Path(tdb_dir).resolve())], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return {"error": r.stderr.strip()[:200] or f"git exit {r.returncode}", "tracked": []}
        return {"error": None, "tracked": sorted(l for l in r.stdout.splitlines() if l.lower().endswith(".tdb"))}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "tracked": []}


# ------------------------------------------------------------------------------------------------ 2. stored reports
def read_report(path) -> dict:
    """The facts of one stored `ensemble_*.json` / `screen_*.json` (nothing recomputed). Never raises."""
    path = Path(path)
    row = {"file": path.name, "sha256": None, "kind": "screen" if path.name.startswith("screen_") else "ensemble", "system": None,
           "target_composition": None, "spec_sha256": None, "n_combinations": None, "n_survivors": None, "g1_pass": None, "g2_pass": None,
           "gate_passed": None, "error": None}
    try:
        row["sha256"] = sha256_file(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        rep = data["ensemble"] if row["kind"] == "screen" and isinstance(data.get("ensemble"), dict) else data
        gates = rep.get("gates") or {}
        row.update(system=rep.get("system"), target_composition=rep.get("target_composition"), spec_sha256=rep.get("spec_sha256"),
                   n_combinations=len(rep["combinations"]) if isinstance(rep.get("combinations"), list) else None,
                   n_survivors=(gates.get("G1_survival") or {}).get("survived"), g1_pass=(gates.get("G1_survival") or {}).get("pass"),
                   g2_pass=(gates.get("G2_lineage_coverage") or {}).get("pass"), gate_passed=gates.get("gate_passed"))
        if row["system"]:
            row["system_key"] = system_key(str(row["system"]).replace("_", "-").split("-"))
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
    return row


def read_reports(results_dirs) -> list[dict]:
    rows = []
    for d in results_dirs:
        d = Path(d)
        files = sorted(set(d.glob("ensemble_*.json")) | set(d.glob("screen_*.json"))) if d.is_dir() else []
        rows += [read_report(p) for p in files]
    return rows


def report_status(rows, elements) -> str | None:
    """'report exists (...)' for a system with stored reports (which result), else None."""
    key = system_key(elements)
    mine = [r for r in rows if r.get("system_key") == key]
    if not mine:
        return None
    return "report exists (" + "; ".join(f"{r['file']}: " + ("gate passed" if r["gate_passed"] is True else "gate FAILED" if r["gate_passed"] is False else
                                                           "gate result not stored") for r in mine) + ")"


# ------------------------------------------------------------------------------------------------ 3. Materials Project
def mp_key_present(deps: Deps) -> bool:
    """True if a key can be resolved (by the project's own resolver, or $MP_API_KEY). The value is never returned."""
    try:
        if deps.key_resolver is not None:
            return bool(deps.key_resolver())
    except Exception:
        return False
    return bool(os.environ.get("MP_API_KEY", "").strip())


def client_info(mpr) -> dict:
    """Client name, version and the release string (only if the installed client has it, else NO_RELEASE)."""
    try:
        ver = importlib.metadata.version("mp-api")
    except Exception:
        ver = "unknown"
    release = NO_RELEASE
    getter = getattr(mpr, "get_database_version", None)
    if callable(getter):
        try:
            release = str(getter())
        except Exception:
            release = NO_RELEASE
    return {"client": "mp_api.client.MPRester", "version": ver, "release": release}


def ordering_of(entry) -> str:
    data = getattr(entry, "data", None) or {}
    for k in ("magnetic_ordering", "ordering"):
        if data.get(k) not in (None, ""):
            return str(data[k])
    return "not returned"


def ternary_summary(entries, elements, deps: Deps) -> dict:
    """From the entries of one chemical system (as the pipeline gets them): the number of ternary entries, the minimum ternary E_hull and the
    entries at or below E_HULL_LIMIT. E_hull and the space group come from the project's own helpers (`build_candidates` on the 0 K phase
    diagram of the same entries, `_spacegroup`)."""
    pred = deps.predictor
    if pred is None:
        raise RuntimeError("dft_sisso_predictor is not importable: the project's E_hull helper is unavailable")
    from pymatgen.analysis.phase_diagram import PhaseDiagram
    from pymatgen.core import Composition
    ternary = [e for e in entries if len(e.composition.elements) == 3]
    out = {"n_entries": len(entries), "n_ternary": len(ternary), "min_e_hull": None, "n_hull_ok": 0, "hull_ok": []}
    if not ternary:
        return out
    pd0 = PhaseDiagram(entries)
    target = Composition({e: 1 for e in elements})                        # no exact match is wanted: every ternary entry is listed
    cands = pred.build_candidates(entries, target, pd0, None, include_subsystems=True)
    by_id = {str(e.entry_id): e for e in ternary}
    rows = []
    for eid, c in cands.items():
        e = by_id.get(eid)
        if e is None or c.get("e_above_hull_0K_eV_atom") is None:
            continue
        try:
            n_atoms = len(e.structure)
        except Exception:
            n_atoms = None
        rows.append({"material_id": eid, "formula": c["formula"], "spacegroup": pred._spacegroup(e), "e_hull": c["e_above_hull_0K_eV_atom"],
                     "n_atoms_cell": n_atoms, "magnetic_ordering": ordering_of(e)})
    rows.sort(key=lambda r: (r["e_hull"], r["material_id"]))
    out["min_e_hull"] = rows[0]["e_hull"] if rows else None
    out["hull_ok"] = [r for r in rows if r["e_hull"] <= E_HULL_LIMIT]
    out["n_hull_ok"] = len(out["hull_ok"])
    return out


def edge_summary(entries, pair) -> dict:
    """Entries of one binary chemical system: all entries and the compounds (both elements present; the elemental entries always exist)."""
    want = {p.title() for p in pair}
    comps = [e for e in entries if {str(el) for el in e.composition.elements} == want]
    return {"n_entries": len(entries), "n_compounds": len(comps)}


def query_mp(systems, deps: Deps, no_mp: bool) -> dict:
    """The MP part for every system. Each distinct pair and each ternary system is queried ONCE (`n_calls` counts the calls); failures are
    stored per pair or per system and never stop the rest. With ``no_mp`` nothing is called."""
    res = {"queried": not no_mp, "key_present": None, "client": None, "keycheck": None, "systems": {}, "edges": {}, "calls": [], "error": None}
    if no_mp:
        res["key_present"] = mp_key_present(deps)
        return res
    res["key_present"] = mp_key_present(deps)
    try:
        key = deps.key_resolver() if deps.key_resolver is not None else os.environ.get("MP_API_KEY", "")
        mpr = deps.mp_factory(key)
    except Exception as exc:
        res["error"] = f"cannot create the Materials Project client: {type(exc).__name__}: {_scrub(exc, locals().get('key'))}"
        return res
    res["client"] = client_info(mpr)
    cache = {}

    def fetch(elements):
        k = tuple(sorted(elements))
        if k not in cache:
            res["calls"].append("-".join(k))
            try:
                cache[k] = ("ok", list(mpr.get_entries_in_chemsys(list(k), additional_criteria=THERMO_CRITERIA)))
            except Exception as exc:
                cache[k] = ("error", f"{type(exc).__name__}: {_scrub(exc, key)}")
        return cache[k]

    seen_pairs = []
    for els in systems:
        for pair in pairs_of(els):
            if pair in seen_pairs:
                continue
            seen_pairs.append(pair)
            st, val = fetch(pair)
            res["edges"][pair_key(pair)] = edge_summary(val, pair) if st == "ok" else {"error": val}
    for els in systems:
        st, val = fetch(els)
        if st != "ok":
            res["systems"][system_key(els)] = {"error": val}
            continue
        try:
            res["systems"][system_key(els)] = ternary_summary(val, els, deps)
        except Exception as exc:
            res["systems"][system_key(els)] = {"error": f"{type(exc).__name__}: {_scrub(exc, key)}"}
    st, val = fetch(KEYCHECK_SYSTEM)
    if st == "ok":
        ids = sorted(str(e.entry_id) for e in val if str(e.entry_id).startswith(KEYCHECK_ID_PREFIX))
        res["keycheck"] = {"system": "-".join(KEYCHECK_SYSTEM), "found": bool(ids), "entry_ids": ids}
    else:
        res["keycheck"] = {"system": "-".join(KEYCHECK_SYSTEM), "found": False, "error": val}
    try:
        mpr.__exit__(None, None, None)
    except Exception:
        pass
    return res


def _scrub(exc, key) -> str:
    """An exception text with the key value removed (an API error could echo it)."""
    text = str(exc)
    if key:
        text = text.replace(str(key), "<key removed>")
    return text[:300]


# ------------------------------------------------------------------------------------------------ 4. SISSO side
def sisso_side(deps: Deps) -> dict:
    out = {"predictor_imports": deps.predictor is not None, "predictor_error": getattr(deps, "predictor_error", None), "pymatgen": None,
           "gibbs_entry_imports": None, "prototype_filter_imports": None, "hook_imports": None, "errors": {}}
    try:
        out["pymatgen"] = importlib.metadata.version("pymatgen")
    except Exception as exc:
        out["errors"]["pymatgen"] = f"{type(exc).__name__}"
    for name, key in (("pymatgen.entries.computed_entries", "gibbs_entry_imports"), ("prototype_match", "prototype_filter_imports"),
                      ("desktop_screening_hook", "hook_imports")):
        try:
            mod = importlib.import_module(name)
            out[key] = hasattr(mod, "GibbsComputedStructureEntry") if key == "gibbs_entry_imports" else True
        except Exception as exc:
            out[key] = False
            out["errors"][key] = f"{type(exc).__name__}: {exc}"[:200]
    return out


# ------------------------------------------------------------------------------------------------ 5. eligibility
def eligibility(cov: dict, mp: dict | None, edges: dict | None, sisso: dict, report: str | None, elements) -> dict:
    """Apply rules (a) to (d) mechanically, in this order; the first failing rule is named. A rule that cannot be evaluated because the MP part
    was not queried or failed makes the status NOT DECIDED (named), never NOT ELIGIBLE. No ranking, no choice."""
    rules = {}
    # (a)
    if cov.get("error"):
        rules["a"] = (False, f"engine error: {cov['error']}")
    else:
        lin = {k: len(v["lineages"]) for k, v in cov["pairs"].items()}
        bad = {k: n for k, n in lin.items() if n < MIN_LINEAGES}
        missing = cov.get("missing_pairs") or []
        ok = len(lin) == 3 and not bad and not missing
        why = ", ".join([f"no assessment: {', '.join(missing)}"] if missing else []) + (", " if missing and bad else "") + \
            ", ".join(f"{k}: {n} lineage{'s' if n != 1 else ''}" for k, n in sorted(bad.items()))
        rules["a"] = (ok, why or "; ".join(f"{k}: {n}" for k, n in sorted(lin.items())))
    # (b), (c)
    if mp is None or not mp.get("queried"):
        rules["b"] = rules["c"] = (None, NOT_QUERIED)
    else:
        s = mp["systems"].get(system_key(elements), {})
        if s.get("error") or not s:
            rules["b"] = (None, f"MP query failed: {s.get('error', 'no result')}")
        else:
            rules["b"] = (s["n_hull_ok"] >= 1, f"{s['n_hull_ok']} ternary entries <= {E_HULL_LIMIT} (min E_hull {s['min_e_hull']})")
        bad_edges, errs = [], []
        for p in pairs_of(elements):
            e = (edges or {}).get(pair_key(p), {})
            if e.get("error") or not e:
                errs.append(f"{pair_key(p)}: {e.get('error', 'no result')}")
            elif e["n_compounds"] < 1:
                bad_edges.append(pair_key(p))
        if bad_edges:
            rules["c"] = (False, "no MP compound on edge " + ", ".join(bad_edges))
        elif errs:
            rules["c"] = (None, "MP query failed: " + "; ".join(errs))
        else:
            rules["c"] = (True, "every edge has an MP compound")
    # (d)
    rules["d"] = (bool(sisso.get("predictor_imports")), "imports" if sisso.get("predictor_imports") else f"does not import: {sisso.get('predictor_error')}")
    first_fail = next((k for k in "abcd" if rules[k][0] is False), None)
    undecided = next((k for k in "abcd" if rules[k][0] is None), None)
    if first_fail and (undecided is None or first_fail < undecided):
        status, rule = "NOT ELIGIBLE", first_fail
    elif undecided:
        status, rule = "NOT DECIDED", undecided
    elif first_fail:
        status, rule = "NOT ELIGIBLE", first_fail
    else:
        status, rule = "ELIGIBLE", None
    return {"system": system_key(elements), "rules": {k: {"pass": v[0], "detail": v[1]} for k, v in rules.items()}, "status": status,
            "failing_rule": rule, "report": report}


# ------------------------------------------------------------------------------------------------ the whole inventory
def build_inventory(systems, tdb_dir, results_dirs, no_mp, deps: Deps, today=None) -> dict:
    cov = {system_key(e): tdb_coverage(e, tdb_dir, deps) for e in systems}
    reports = read_reports(results_dirs)
    mp = query_mp(systems, deps, no_mp)
    sisso = sisso_side(deps)
    table = [eligibility(cov[system_key(e)], mp, mp["edges"], sisso, report_status(reports, e), e) for e in systems]
    return {"meta": {"date": today or date.today().isoformat(), "tdb_dir": str(tdb_dir), "systems": [system_key(e) for e in systems],
                     "rule_text": RULES, "e_hull_limit_eV_atom": E_HULL_LIMIT, "no_mp": bool(no_mp)},
            "tdb": {"coverage": cov, "git": git_tracked_tdb(tdb_dir)}, "reports": reports, "mp": mp, "sisso": sisso, "eligibility": table}


# ------------------------------------------------------------------------------------------------ markdown
def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows]
    return out


def render(inv: dict) -> str:
    m, L = inv["meta"], []
    L += ["# Phase 2 inventory (step C6): read-only", "", f"Date: {m['date']}", "",
          "Read-only inventory. It computes no CALPHAD equilibrium, no SISSO prediction, no ensemble and no verdict, and it chooses no candidate. "
          "Eligibility is four mechanical rules; the table does not rank. No key is printed or stored.", "",
          f"TDB folder: `{m['tdb_dir']}`. Pool: {', '.join(m['systems'])}.", ""]
    L += ["## 1. TDB coverage", "",
          "Lineages are **available lineages after audit, upper bound for G2** (G2 needs at least 2 lineages SURVIVING the evaluation on every edge). "
          "Files are those that pass the engine's audit (`audit_binary_candidates`).", ""]
    rows = []
    for k, c in inv["tdb"]["coverage"].items():
        if c["error"]:
            rows.append([k, "", "", ", ".join(c["missing_pairs"]) or "none", f"ERROR: {c['error']}"])
            continue
        rows.append([k, ", ".join(f"{p} {len(v['lineages'])} ({', '.join(v['lineages'])})" for p, v in c["pairs"].items()),
                     c["n_lineages_min"], ", ".join(c["missing_pairs"]) or "none",
                     "; ".join(f"{p}: {len(v['excluded'])} excluded" for p, v in c["pairs"].items() if v["excluded"]) or ""])
    L += md_table(["system", "pair: lineages after audit (names)", "min over edges", "pairs with no assessment", "audit exclusions"], rows)
    L += ["", "### Accepted binary files, per-file sha256, NOT the engine's collection hash", ""]
    for k, c in inv["tdb"]["coverage"].items():
        if c["error"]:
            continue
        L += [f"**{k}**", ""]
        for p, v in c["pairs"].items():
            L += [f"- {p}: " + "; ".join(f"`{f['file']}` {f['sha256']}" for f in v["files"])]
        L += [""]
    g = inv["tdb"]["git"]
    L += ["### TDB files tracked by git (informational: licence decision pending)", "",
          (f"git: {g['error']}" if g["error"] else f"{len(g['tracked'])} tracked: " + (", ".join(g["tracked"][:50]) or "none") +
           (" ..." if len(g["tracked"]) > 50 else "")), ""]
    L += ["## 2. Stored Stage 5 (Gate 3, CALPHAD) reports (nothing recomputed)", ""]
    L += md_table(["file", "system", "target composition", "spec_sha256", "combinations", "survivors", "G1", "G2", "gate passed", "file sha256"],
                  [[r["file"], r["system"], json.dumps(r["target_composition"], sort_keys=True) if r["target_composition"] else "", r["spec_sha256"],
                    r["n_combinations"], r["n_survivors"], r["g1_pass"], r["g2_pass"], r["gate_passed"], r["sha256"]] if not r["error"] else
                   [r["file"], f"ERROR: {r['error']}", "", "", "", "", "", "", "", r["sha256"]] for r in inv["reports"]]) if inv["reports"] else ["none found"]
    mp = inv["mp"]
    L += ["", "## 3. Materials Project", "", f"Key present: {'yes' if mp['key_present'] else 'no'} (the value is never printed)."]
    if not mp["queried"]:
        L += [f"MP columns: {NOT_QUERIED} (`--no-mp`).", ""]
    elif mp["error"]:
        L += [f"**{mp['error']}**", ""]
    else:
        c = mp["client"]
        L += [f"Client: {c['client']} {c['version']}; database release: {c['release']}; date: {m['date']}.",
              f"Call: `get_entries_in_chemsys(elements, additional_criteria={json.dumps(THERMO_CRITERIA)})` once per distinct pair and once per system "
              f"({len(mp['calls'])} calls).", ""]
        k = mp["keycheck"]
        L += [f"Key check (the same call on {k['system']}): " + ("entry mp-662529 found: " + ", ".join(k["entry_ids"]) if k["found"] else
                                                             f"mp-662529 not found{' (' + k['error'] + ')' if k.get('error') else ''}"), ""]
        rows = []
        for s in m["systems"]:
            v = mp["systems"].get(s, {})
            e = ", ".join(f"{p}: {mp['edges'].get(p, {}).get('n_compounds', 'ERR')}" for p in (pair_key(q) for q in pairs_of(s.split("-"))))
            rows.append([s, f"ERROR: {v['error']}" if v.get("error") else v.get("n_ternary"), "" if v.get("error") else v.get("min_e_hull"),
                         "" if v.get("error") else v.get("n_hull_ok"), e])
        L += md_table(["system", "ternary entries", f"min ternary E_hull (informative) eV/atom", f"ternary entries <= {E_HULL_LIMIT}",
                       "compounds per binary edge"], rows)
        for s in m["systems"]:
            v = mp["systems"].get(s, {})
            if v.get("hull_ok"):
                L += ["", f"**{s}: ternary entries with E_hull <= {E_HULL_LIMIT} eV/atom**", ""]
                L += md_table(["mp-id", "formula", "space group", "E_hull", "atoms per cell", "magnetic ordering"],
                              [[r["material_id"], r["formula"], r["spacegroup"], r["e_hull"], r["n_atoms_cell"], r["magnetic_ordering"]] for r in v["hull_ok"]])
        errs = [f"{p}: {v['error']}" for p, v in mp["edges"].items() if v.get("error")]
        if errs:
            L += ["", "Edge queries that failed: " + "; ".join(errs)]
        L += [""]
    s = inv["sisso"]
    L += ["## 4. SISSO side (no prediction is run)", "",
          f"- dft_sisso_predictor imports: {'yes' if s['predictor_imports'] else 'no (' + str(s['predictor_error']) + ')'}",
          f"- pymatgen version: {s['pymatgen']}", f"- GibbsComputedStructureEntry imports: {s['gibbs_entry_imports']}",
          f"- prototype filter (prototype_match) imports: {s['prototype_filter_imports']}", f"- stage-five hook (desktop_screening_hook) imports: {s['hook_imports']}"]
    L += [f"- import errors: {s['errors']}" if s["errors"] else "", ""]
    L += ["## 5. Eligibility (mechanical; no ranking, no choice)", "", "Rules, applied in this order, first failing rule named:"]
    L += [f"- ({k}) {v}" for k, v in m["rule_text"].items()]
    L += ["", "NOT DECIDED means a rule could not be evaluated (MP not queried, or its query failed); it is not a negative finding.", ""]
    L += md_table(["system", "(a) lineages after audit, upper bound for G2", "(b) ternary E_hull <= 0.025", "(c) binary edges in MP", "(d) predictor imports",
                   "status", "first failing / undecided rule", "stored report"],
                  [[r["system"]] + [("pass" if r["rules"][k]["pass"] else "FAIL" if r["rules"][k]["pass"] is False else "n/d") + ": " + r["rules"][k]["detail"]
                                    for k in "abcd"] + [r["status"], r["failing_rule"] or "", r["report"] or ""] for r in inv["eligibility"]])
    return "\n".join(l for l in L if l is not None) + "\n"


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None, deps: Deps | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tdb-dir", type=Path, default=None, help="TDB folder (default: $SGTE_BINARY_DIR, else data/tdb/sgte_binary)")
    ap.add_argument("--results-dir", type=Path, action="append", default=None, help="folder of stored reports (repeatable; default stage_five/results)")
    ap.add_argument("--system", action="append", default=None, metavar="A-B-C", help="a system of the pool (repeatable; default: the built-in pool)")
    ap.add_argument("--no-mp", action="store_true", help="make no network call at all; the MP columns say 'not queried'")
    ap.add_argument("--out", type=Path, default=None, help="write the Markdown report here (default: print, write nothing)")
    ap.add_argument("--json", type=Path, default=None, dest="json_out", help="write the JSON report here")
    a = ap.parse_args(argv)
    try:
        systems = []
        for s in (a.system or DEFAULT_POOL):
            els = parse_system(s)
            if els not in systems:
                systems.append(els)
    except ValueError as exc:
        ap.error(str(exc))
    deps = deps or Deps.real()
    inv = build_inventory(systems, a.tdb_dir or default_tdb_dir(), a.results_dir or [STAGE5 / "results"], a.no_mp, deps)
    text = render(inv)
    if a.out is None and a.json_out is None:
        print(text, end="")
    if a.out is not None:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
        print(f"report written: {a.out}")
    if a.json_out is not None:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(json.dumps(inv, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
        print(f"json written: {a.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
