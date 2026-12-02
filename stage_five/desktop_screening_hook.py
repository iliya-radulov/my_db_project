#!/usr/bin/env python3
"""
stage_five/desktop_screening_hook.py

Cached database lookup + non-blocking UI helper for integrating Stage 5
CALPHAD Binary-Ensemble + Bartel SISSO screening into alloy_desktop_v2.py.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
for p in (REPO_ROOT, REPO_ROOT / "stage_five"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from general_ensemble import (
    DEFAULT_MIN_LINEAGES_PER_EDGE,
    DEFAULT_MIN_SURVIVAL_FRAC,
    compute_spec_sha256 as _engine_spec_sha256,
)
from dft_sisso_predictor import format_comparison_table
from display_flags import MAGNETIC_UNAVAILABLE_LINE
from ternary_lookup import ternary_note_lines
from prototype_match import SISSO_UNAVAILABLE, PrototypeFilter
from liquid_display import NOTE_UNAVAILABLE, liquid_note_lines
from stability_window import format_windows, windows_from_rows
from screen_ternary import (
    _connect_db,
    _has_prototype_columns,
    _has_run_filter_column,
    parse_ternary_formula,
    save_screening_to_db,
    screen_ternary,
)

log = logging.getLogger(__name__)

_DEFAULT_FILTER = object()     # "use the default PrototypeFilter" (None means: fallback off)


def parse_site_groups(text: str | None) -> tuple[tuple[str, ...], ...]:
    """'FE,SI' -> (('FE','SI'),); several groups separated by ';' or a new line: 'FE,SI; AL,GA'.

    A site group is a set of elements that substitute on one crystallographic site (e.g. Fe and Si
    in the La(Fe,Si)13 phase); the nearest-prototype distance then compares the group totals.
    Opt-in only: leave the field empty for the plain composition distance.
    """
    groups = []
    for chunk in re.split(r"[;\n]+", text or ""):
        chunk = chunk.strip()
        if not chunk:
            continue
        els = [e.strip().upper() for e in re.split(r"[,\s]+", chunk) if e.strip()]
        bad = [e for e in els if not re.fullmatch(r"[A-Z][A-Z]?", e)]
        if bad or len(els) < 2 or len(set(els)) != len(els):
            raise ValueError(
                f"Invalid site group {chunk!r}: use two or more different element symbols, e.g. FE,SI"
            )
        groups.append(tuple(els))
    flat = [e for g in groups for e in g]
    if len(flat) != len(set(flat)):
        raise ValueError("An element may belong to one site group only")
    return tuple(groups)


def composition_to_formula(at_composition: dict[str, float]) -> str:
    """{'Nd': 11.76, 'Fe': 82.35, 'B': 5.88} -> 'Nd11.76Fe82.35B5.88' (amounts are relative; the screening
    normalises them). Used to hand the FINAL atomic composition of the preview (unit and pre-alloy
    already resolved) to Stage 5, instead of the raw text of the formula field."""
    parts = [f"{el}{format(float(v), '.12g')}" for el, v in at_composition.items() if float(v) > 0]
    return "".join(parts)


def stage5_formula(typed_text: str | None, at_composition: dict[str, float]) -> str:
    """Formula handed to Stage 5 for the final atomic composition of the preview.

    If the typed text is a plain atomic formula that gives the same fractions (to 1e-6), it is used as
    typed, so the GUI and the CLI hit the same cache entry; otherwise (wt%, pre-alloy, rounded input)
    the resolved composition is written out with 12 significant digits."""
    text = (typed_text or "").strip()
    if text:
        try:
            from pymatgen.core import Composition
            typed = {str(k).upper(): v for k, v in Composition(text).fractional_composition.get_el_amt_dict().items()}
            tot = sum(float(v) for v in at_composition.values() if float(v) > 0)
            want = {str(k).upper(): float(v) / tot for k, v in at_composition.items() if float(v) > 0}
            if set(typed) == set(want) and all(abs(typed[k] - want[k]) <= 1e-6 for k in want):
                return text
        except Exception:
            pass
    return composition_to_formula(at_composition)


def stage5_applicable(at_composition: dict[str, float]) -> tuple[bool, str]:
    """Stage 5 (binary ensemble of the three edges + SISSO) is defined for ternary compositions."""
    n = sum(1 for v in at_composition.values() if float(v) > 0)
    if n == 3:
        return True, ""
    return False, f"Stage 5 screening needs a ternary composition (this one has {n} elements)."


def prototype_options(fallback: bool = True, site_groups_text: str | None = "") -> PrototypeFilter | None:
    """Options of the GUI -> filter. fallback=False: exact Materials Project matches only (None)."""
    if not fallback:
        return None
    return PrototypeFilter(site_groups=parse_site_groups(site_groups_text))


def describe_prototype_filter(flt: dict | PrototypeFilter | None) -> str:
    if flt is None:
        return "off (exact Materials Project matches only)"
    d = flt.as_dict() if isinstance(flt, PrototypeFilter) else flt
    groups = "; ".join("+".join(g) for g in d.get("site_groups") or []) or "none"
    anchors = ",".join(d.get("anchors") or []) or "minority element"
    return (f"on (max Δx {d['max_dx']}, anchor {anchors} within {d['anchor_tol']}, "
            f"site groups: {groups}, up to {d['max_prototypes']} prototypes)")


def compute_spec_sha256(
    formula: str,
    temperatures: list[float] | None = None,
    suppress: list[str] | None = None,
    min_survival_frac: float = DEFAULT_MIN_SURVIVAL_FRAC,
    min_lineages_per_edge: int = DEFAULT_MIN_LINEAGES_PER_EDGE,
) -> str:
    """Cache key. Uses the engine's own function (same normalisation, rounding, rules version and
    gate parameters), so the key cannot drift from the hash the engine stores with a run. The TDB
    collection is not part of the key: after the binary files change, force a recompute."""
    elements, fractions, _ = parse_ternary_formula(formula)
    return _engine_spec_sha256(elements, fractions, temperatures, suppress, min_survival_frac, min_lineages_per_edge)


def _table_exists(cur, table: str) -> bool:
    cur.execute("SELECT 1 FROM information_schema.tables WHERE table_schema = 'alloy_lab' AND table_name = %s;", (table,))
    return cur.fetchone() is not None


def link_run_to_sample(run_id: int, sample_code: str) -> str:
    """Link a Stage 5 run to a sample (after the sample has been submitted). Returns a one-line message.

    With migration 012 one run can belong to several samples (a cached run is reused for the same composition);
    without it only the old single column is available, so a run that already belongs to another sample is
    not re-linked."""
    conn = _connect_db()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SET search_path TO alloy_lab;")
            cur.execute("SELECT id FROM samples WHERE sample_id = %s;", (sample_code,))
            row = cur.fetchone()
            if row is None:
                return f"Stage 5 run {run_id} not linked: sample {sample_code} not found in the database"
            sid = row[0]
            cur.execute("SELECT sample_id FROM calphad_ensemble_runs WHERE id = %s;", (run_id,))
            run = cur.fetchone()
            if run is None:
                return f"Stage 5 run {run_id} not linked: run not found"
            old = run[0]
            if _table_exists(cur, "calphad_run_samples"):
                cur.execute("INSERT INTO calphad_run_samples (run_id, sample_id) VALUES (%s, %s) ON CONFLICT DO NOTHING;",
                            (run_id, sid))
                if old is None:
                    cur.execute("UPDATE calphad_ensemble_runs SET sample_id = %s WHERE id = %s;", (sid, run_id))
                return f"Stage 5 run {run_id} linked to sample {sample_code}"
            if old is None:
                cur.execute("UPDATE calphad_ensemble_runs SET sample_id = %s WHERE id = %s;", (sid, run_id))
                return f"Stage 5 run {run_id} linked to sample {sample_code}"
            if old == sid:
                return f"Stage 5 run {run_id} is already linked to sample {sample_code}"
            return (f"Stage 5 run {run_id} belongs to another sample and was not linked "
                    "(apply migration 012_stage5_sample_links.sql to link one run to several samples)")
    finally:
        conn.close()


def fetch_runs_for_sample(sample_code: str) -> list[dict]:
    """Stage 5 runs linked to a sample (link table if present, plus the old single column), newest first."""
    conn = _connect_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SET search_path TO alloy_lab;")
            cur.execute("SELECT id FROM samples WHERE sample_id = %s;", (sample_code,))
            row = cur.fetchone()
            if row is None:
                return []
            sid = row[0]
            via_link = ("id IN (SELECT run_id FROM calphad_run_samples WHERE sample_id = %s) OR "
                        if _table_exists(cur, "calphad_run_samples") else "")
            params = ([sid] if via_link else []) + [sid]
            cur.execute(
                f"""SELECT id, formula, system_name, gate_passed, n_survivors, n_total_combos, created_at
                    FROM calphad_ensemble_runs WHERE {via_link}sample_id = %s ORDER BY created_at DESC;""",
                tuple(params),
            )
            keys = ("run_id", "formula", "system", "gate_passed", "n_survivors", "n_total", "created_at")
            return [dict(zip(keys, r)) for r in cur.fetchall()]
    finally:
        conn.close()


def format_sample_runs(runs: list[dict]) -> list[str]:
    """Lines for the Quick Lookup tab."""
    if not runs:
        return []
    lines = [f"\nStage 5 screening runs ({len(runs)}):"]
    for r in runs:
        lines.append(f"  run {r['run_id']}: {r['formula']} ({r['system']}), gates {'PASS' if r['gate_passed'] else 'FAIL'}, "
                     f"{r['n_survivors']}/{r['n_total']} combinations, {str(r['created_at'])[:16]}")
    lines.append("  (press 'CALPHAD + SISSO Screen' with the same composition to show the result)")
    return lines


def _comparison_columns(cur) -> set[str]:
    cur.execute("SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'alloy_lab' AND table_name = 'calphad_dft_comparison';")
    return {r[0] for r in cur.fetchall()}


def fetch_cached_screening(
    formula: str,
    temperatures: list[float] | None = None,
    suppress: list[str] | None = None,
    prototype_filter=_DEFAULT_FILTER,
) -> dict | None:
    """
    Check alloy_lab.calphad_ensemble_runs for an existing run matching `formula`
    (by spec_sha256) AND the same prototype options (the options decide which SISSO rows were
    stored). Returns formatted dict if cached, else None.

    Before migration 010 the table has no prototype_filter column: only runs made without the
    fallback could exist, so the cache is served only when the fallback is off; otherwise the
    screening is recomputed.
    """
    flt = PrototypeFilter() if prototype_filter is _DEFAULT_FILTER else prototype_filter
    flt_json = json.dumps(flt.as_dict()) if flt is not None else None
    sha = compute_spec_sha256(formula, temperatures, suppress)
    conn = _connect_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SET search_path TO alloy_lab;")
            has_filter_col = _has_run_filter_column(cur)
            if not has_filter_col and flt is not None:
                return None
            where = "spec_sha256 = %s"
            params = [sha]
            if has_filter_col:
                where += " AND prototype_filter IS NOT DISTINCT FROM %s::jsonb"
                params.append(flt_json)
            cur.execute(
                f"""
                SELECT id, formula, system_name, n_total_combos, n_survivors,
                       gate_passed, gate_summary, created_at
                FROM calphad_ensemble_runs
                WHERE {where}
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                tuple(params),
            )
            run = cur.fetchone()
            if not run:
                return None

            run_id, db_formula, sys_name, n_tot, n_surv, gate_passed, gate_summary, created_at = run
            avail = _comparison_columns(cur)
            want = ["temperature_k", "threshold_median_kj", "threshold_p05_kj", "threshold_p95_kj",
                    "competing_assemblage", "mp_id", "candidate_formula", "dgf_sisso_kj",
                    "stability_margin_kj", "verdict"]
            optional = ["match_type", "prototype_formula", "delta_x", "comparable",
                        "ref_correction_kj", "dgf_sisso_ser_kj", "margin_ser_kj",
                        "threshold_composition", "verdict_at_prototype", "notes"]
            cols = want + [c for c in optional if c in avail]
            order = ("ORDER BY comparable DESC NULLS LAST, delta_x NULLS FIRST, mp_id, temperature_k"
                     if "comparable" in avail else "ORDER BY mp_id, temperature_k")
            cur.execute(f"SELECT {', '.join(cols)} FROM calphad_dft_comparison WHERE run_id = %s {order};", (run_id,))
            names = {"temperature_k": "T_K", "threshold_median_kj": "threshold_median_kJ",
                     "threshold_p05_kj": "threshold_p05_kJ", "threshold_p95_kj": "threshold_p95_kJ",
                     "mp_id": "material_id", "candidate_formula": "formula", "dgf_sisso_kj": "dGf_sisso_kJ",
                     "stability_margin_kj": "stability_margin_kJ", "ref_correction_kj": "ref_correction_kJ",
                     "dgf_sisso_ser_kj": "dGf_sisso_ser_kJ", "margin_ser_kj": "margin_ser_kJ"}
            rows = [{names.get(c, c): v for c, v in zip(cols, r)} for r in cur.fetchall()]
            has_proto = "match_type" in avail

            return {
                "cached": True,
                "run_id": run_id,
                "spec_sha256": sha,
                "formula": db_formula,
                "system": sys_name,
                "n_total": n_tot,
                "n_survivors": n_surv,
                "gate_passed": gate_passed,
                "gate_summary": gate_summary,
                "created_at": str(created_at),
                "prototype_filter": json.loads(flt_json) if flt_json else None,
                "prototype_filter_known": has_filter_col,
                "rows": rows,
            }
    finally:
        conn.close()


def _liquid_note(result: dict, rows: list[dict]) -> list[str]:
    """Liquid-fraction note read from a stored, verified record (display only). The bundle for the lookup is rebuilt from the
    result: spec hash as stored with the run, target composition from the formula (the engine's own parser), prototype
    compositions from the rows. Any failure (missing key, unparsable formula, bad record) gives one line and nothing else."""
    try:
        elements, fractions, _ = parse_ternary_formula(result["formula"])
        bundle = {"ensemble": {"spec_sha256": result["spec_sha256"], "target_composition": dict(zip(elements, fractions))},
                  "comparison": rows}
        lines = liquid_note_lines(bundle)
    except Exception:
        return [NOTE_UNAVAILABLE]
    return lines


def format_screening_summary(result: dict) -> str:
    """Format cached or fresh Stage 5 result into clean monospace text for Tkinter ScrolledText."""
    tag = f"[CACHED DB run_id={result['run_id']}]" if result.get("cached") else f"[NEW RUN saved run_id={result.get('run_id')}]"
    lines = [
        f"=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening {tag} ===",
        f"Formula: {result['formula']}   System: {result['system']}",
        f"Gate: {'PASS' if result['gate_passed'] else 'FAIL'}  "
        f"(Survivors: {result['n_survivors']}/{result['n_total']})",
    ]
    if result.get("prototype_filter_known", True):
        lines.append(f"Nearest-prototype fallback: {describe_prototype_filter(result.get('prototype_filter'))}")
    lines.append("")
    if not result["gate_passed"]:
        lines.append("ensemble_unreliable: the competing-binary ensemble failed its gates (G1/G2); "
                     "the margin is not interpreted.")
        lines.append("")

    ternary_note = ternary_note_lines(result.get("system", ""))     # report only: which full ternary TDBs exist (not used)
    rows = result.get("rows", [])
    if not rows:
        lines.append("No comparison rows recorded.")
        lines.extend(["", *ternary_note])
        return "\n".join(lines)

    if rows[0]["material_id"] == "NO_MP_ENTRY" and rows[0].get("verdict") == SISSO_UNAVAILABLE:
        reason = f": {result['sisso_error']}" if result.get("sisso_error") else ""
        lines.append(f"[{SISSO_UNAVAILABLE}] The Materials Project / SISSO step did not run{reason}")
        lines.append("Competing binary threshold band (the CALPHAD part is complete; fix the key / network and "
                     "use 'Force recompute' to add the SISSO part):")
        lines.append(f"{'T (K)':>7} | {'Median':>8} | {'[5%, 95%] Band':>17} | Competing Assemblage")
        lines.append("-" * 68)
        for r in rows:
            lines.append(
                f"{r['T_K']:>7.0f} | {r['threshold_median_kJ']:>+8.3f} | "
                f"[{r['threshold_p05_kJ']:>+6.2f}, {r['threshold_p95_kJ']:>+6.2f}] | {r['competing_assemblage']}"
            )
    elif rows[0]["material_id"] == "NO_MP_ENTRY":
        lines.append("[no_dft_entry] No MP entry at the target composition or within the prototype filter. Competing binary threshold band:")
        lines.append(f"{'T (K)':>7} | {'Median':>8} | {'[5%, 95%] Band':>17} | Competing Assemblage")
        lines.append("-" * 68)
        for r in rows:
            lines.append(
                f"{r['T_K']:>7.0f} | {r['threshold_median_kJ']:>+8.3f} | "
                f"[{r['threshold_p05_kJ']:>+6.2f}, {r['threshold_p95_kJ']:>+6.2f}] | {r['competing_assemblage']}"
            )
    else:
        lines.extend(format_comparison_table(rows))
        if result.get("cached"):      # rows read back from the database carry no magnetization value
            lines.append(MAGNETIC_UNAVAILABLE_LINE)
        wins = windows_from_rows(rows)
        if wins:
            lines.append("")
            lines.extend(format_windows(wins))
        lines.append("")
        lines.extend(_liquid_note(result, rows))
    lines.extend(["", *ternary_note])
    return "\n".join(lines)


def run_screening_async(
    formula: str,
    on_complete: Callable[[str], None],
    on_error: Callable[[str], None] | None = None,
    sample_code: str | None = None,
    tdb_dir: Path | None = None,
    workers: int | None = None,
    force_recompute: bool = False,
    on_progress: Callable[[int, int], None] | None = None,
    schedule: Callable[[Callable[[], None]], None] | None = None,
    prototype_filter=_DEFAULT_FILTER,
    on_run_id: Callable[[int], None] | None = None,
) -> None:
    """
    Background worker for alloy_desktop_v2.py:
      1. Returns cached PostgreSQL result immediately if available (unless force_recompute=True).
      2. Otherwise runs screen_ternary() + save_screening_to_db() in a daemon thread.

    The callbacks are called from the worker thread. Tkinter widgets must only be touched from the
    main thread, so pass `schedule=lambda fn: root.after(0, fn)` and every callback is delivered
    through it. With schedule=None the callbacks run directly in the worker thread (only safe for
    thread-agnostic callbacks, e.g. a queue.put).

    `prototype_filter`: PrototypeFilter (default: the standard filter), or None to use exact
    Materials Project matches only. Build it from the GUI fields with prototype_options().
    """
    flt = PrototypeFilter() if prototype_filter is _DEFAULT_FILTER else prototype_filter
    def _post(fn, *args) -> None:
        if fn is None:
            return
        if schedule is None:
            fn(*args)
        else:
            schedule(lambda: fn(*args))

    def _worker():
        try:
            if not force_recompute:
                cached = fetch_cached_screening(formula, prototype_filter=flt)
                if cached is not None:
                    _post(on_run_id, cached["run_id"])
                    _post(on_complete, format_screening_summary(cached))
                    return

            tdb_path = tdb_dir or Path(os.environ.get("SGTE_BINARY_DIR", REPO_ROOT / "data" / "tdb" / "sgte_binary"))
            n_workers = workers or min(20, max(4, (os.cpu_count() or 4) - 4))
            progress = (lambda done, total: _post(on_progress, done, total)) if on_progress else None
            bundle = screen_ternary(formula=formula, tdb_dir=tdb_path, workers=n_workers, progress_callback=progress,
                                    prototype_filter=flt)
            ens = bundle["ensemble"]
            g = ens["gates"]
            run_id = save_screening_to_db(
                formula=formula,
                ensemble_report=ens,
                sisso_report=bundle["sisso"],
                comparison_rows=bundle["comparison"],
                sample_code=sample_code,
                prototype_filter=flt.as_dict() if flt else None,
            )
            _post(on_run_id, run_id)
            fresh = {
                "cached": False,
                "run_id": run_id,
                "spec_sha256": ens["spec_sha256"],
                "formula": bundle["reduced_formula"],
                "system": ens["system"],
                "n_total": g["G1_survival"]["total"],
                "n_survivors": g["G1_survival"]["survived"],
                "gate_passed": g["gate_passed"],
                "prototype_filter": flt.as_dict() if flt else None,
                "sisso_error": bundle["sisso"].get("error") if bundle["sisso"].get("match_type") == SISSO_UNAVAILABLE else None,
                "rows": bundle["comparison"] or [
                    {
                        "T_K": float(t_str),
                        "threshold_median_kJ": s["median_kJ"],
                        "threshold_p05_kJ": s["p05_kJ"],
                        "threshold_p95_kJ": s["p95_kJ"],
                        "competing_assemblage": s["dominant_competing_assemblage"],
                        "material_id": "NO_MP_ENTRY",
                        "verdict": SISSO_UNAVAILABLE if bundle["sisso"].get("match_type") == SISSO_UNAVAILABLE else "no_dft_entry",
                    }
                    for t_str, s in ens["threshold_distribution"].items()
                    if s
                ],
            }
            _post(on_complete, format_screening_summary(fresh))
        except Exception as exc:
            log.exception("Stage 5 screening failed for %s", formula)   # never swallow silently
            _post(on_error, f"Stage 5 screening error: {type(exc).__name__}: {exc}")

    threading.Thread(target=_worker, daemon=True).start()
