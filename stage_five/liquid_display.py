"""
stage_five/liquid_display.py

Liquid-fraction note for the Stage 5 display, read from STORED, hash-verified records (Step C4, option A).

The stability windows of the screening output say nothing about the competing equilibrium being mostly liquid at
the high temperatures. Since Step C2 hashed liquid-fraction records (`stage_five/records/liquid_fraction_*.json`,
made by `liquid_fraction.py`) exist. This module only READS them:

* a record is used only if `liquid_fraction.verify_record` is true, it is not `partial` and it has a non-null
  median at every temperature; every other file is skipped with a reason (never an exception);
* a record is matched EXACTLY: the same `spec_sha256` and the same composition (the record's
  `evaluation_composition` for an override record, else its `target_composition`) per element to 1e-6 after both
  are renormalised to sum 1. No fuzzy match, no nearest record; no match is stated plainly;
* a temperature is liquid-dominated if the stored MEDIAN liquid fraction is STRICTLY above 0.50 (exactly 0.50 is
  not: this is the contract's solid-state mask f_L <= 0.50);
* nothing is computed: no equilibrium, no fraction, no network, no database. The counts of combinations at or
  below 0.50 are counts of the stored per-point `f_liquid` values (null points are excluded and counted);
* display only: no class, verdict, stored value or record is changed.

CLI (the acceptance path, no Materials Project key, no compute):
    python stage_five/liquid_display.py --screen FILE.json [--records-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_RECORDS_DIR = HERE / "records"
RECORD_GLOB = "liquid_fraction_*.json"
LIQUID_THRESHOLD = 0.50          # strictly above: liquid-dominated; at or below: solid (contract solid-state mask)
COMPOSITION_TOL = 1e-6
WRAP = 100
NOTE_UNAVAILABLE = "Liquid fraction: note unavailable"
NEAREST_PROTOTYPE = "nearest_prototype"       # prototype_match.NEAREST_PROTOTYPE (pinned by a test; not imported: pymatgen)


# ------------------------------------------------------------------------------------------------ helpers
def _verify_record_fn():
    """`liquid_fraction.verify_record`, imported lazily (a failure here means no record is used)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    from liquid_fraction import verify_record
    return verify_record


def _grid(payload: dict) -> list[str]:
    return sorted(payload["summary"], key=float)


def _normalise(comp: dict) -> dict:
    vals = {str(k).upper(): float(v) for k, v in comp.items()}
    total = sum(vals.values())
    if not total > 0:
        raise ValueError("composition does not sum to a positive number")
    return {k: v / total for k, v in vals.items()}


def record_composition(payload: dict) -> dict:
    """The composition a record belongs to: `evaluation_composition` for an override record, else `target_composition`."""
    if payload.get("composition_mode") == "override":
        return payload["evaluation_composition"]
    return payload["target_composition"]


def _same_composition(a: dict, b: dict) -> bool:
    try:
        na, nb = _normalise(a), _normalise(b)
    except (TypeError, ValueError, AttributeError):
        return False
    return set(na) == set(nb) and all(abs(na[k] - nb[k]) <= COMPOSITION_TOL for k in na)


def _problems(payload: dict) -> str | None:
    """Why a (hash-verified) payload may not be used, or None."""
    if payload.get("partial"):
        return "partial record"
    summary = payload.get("summary")
    if not isinstance(summary, dict) or not summary:
        return "no summary"
    for t in _grid(payload):
        med = summary[t].get("median") if isinstance(summary[t], dict) else None
        if med is None:
            return f"null median at {float(t):.0f} K"
    return None


# ------------------------------------------------------------------------------------------------ 1. index
def load_record_index(records_dir=None) -> tuple[list[dict], list[dict]]:
    """Scan `liquid_fraction_*.json` in `records_dir` (default: `records/` next to this module).

    Returns ``(index, skipped)``. ``index`` holds the usable records (hash verified, not partial, no null median) as
    ``{"file", "sha256", "payload"}`` in file-name order. ``skipped`` lists every other file as
    ``{"file", "reason", "kind", "spec_sha256", "composition"}`` (the last two only where the unverified file shows them,
    so that a note can say that the record that WOULD have matched was not used). Never raises on a bad file."""
    directory = Path(records_dir) if records_dir is not None else DEFAULT_RECORDS_DIR
    index, skipped = [], []
    try:
        files = sorted(directory.glob(RECORD_GLOB))
    except OSError:
        files = []

    def skip(path, kind, reason, payload=None):
        spec = comp = None
        if isinstance(payload, dict):
            try:
                spec, comp = payload.get("spec_sha256"), record_composition(payload)
            except (KeyError, TypeError, AttributeError):
                pass
        skipped.append({"file": path.name, "kind": kind, "reason": reason, "spec_sha256": spec, "composition": comp})

    try:
        verify = _verify_record_fn()
        verify_error = None
    except Exception as exc:                      # a missing dependency must not break the display
        verify, verify_error = None, f"{type(exc).__name__}: {exc}"
    for path in files:
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            payload = record["payload"]
            if not isinstance(payload, dict) or not isinstance(record.get("payload_sha256"), str):
                raise ValueError("not a record")
        except Exception as exc:
            skip(path, "unreadable", f"unreadable: {type(exc).__name__}")
            continue
        try:
            if verify is None:
                skip(path, "unverified", f"verify_record unavailable ({verify_error})", payload)
                continue
            if not verify(record):
                skip(path, "unverified", "payload_sha256 does not verify", payload)
                continue
            why = _problems(payload)
            if why:
                skip(path, "unusable", why, payload)
                continue
            _grid(payload)
            index.append({"file": path.name, "sha256": record["payload_sha256"], "payload": payload})
        except Exception as exc:
            skip(path, "unreadable", f"unreadable: {type(exc).__name__}")
    return index, skipped


# ------------------------------------------------------------------------------------------------ 2. matching
def find_record(index, spec_sha256, composition):
    """The record of `index` with exactly this `spec_sha256` and this composition (see the module docstring), else None.
    With several matches the first in file-name order is returned."""
    if not spec_sha256 or not composition:
        return None
    for entry in index:
        p = entry["payload"]
        try:
            if p.get("spec_sha256") == spec_sha256 and _same_composition(record_composition(p), composition):
                return entry
        except (KeyError, TypeError, AttributeError):
            continue
    return None


# ------------------------------------------------------------------------------------------------ 3. liquid-dominated runs
def _runs_in_grid(grid: list[float], chosen: list[float]) -> list[tuple[float, float]]:
    """Runs of consecutive GRID temperatures among `chosen`."""
    out, cur = [], None
    chosen_set = set(chosen)
    for t in grid:
        if t in chosen_set:
            cur = (cur[0], t) if cur else (t, t)
        elif cur:
            out.append(cur)
            cur = None
    if cur:
        out.append(cur)
    return out


def liquid_dominated(record, threshold: float = LIQUID_THRESHOLD) -> dict:
    """Per temperature the stored median liquid fraction; a temperature is liquid-dominated if the median is STRICTLY
    greater than `threshold`. `record` is an index entry (or a bare payload). Returns the runs of liquid-dominated grid
    temperatures, per-temperature statistics and the provenance (file, sha256 prefix, composition mode, fallback)."""
    entry = record if "payload" in record else {"file": None, "sha256": "", "payload": record}
    p = entry["payload"]
    grid_s = _grid(p)
    grid = [float(t) for t in grid_s]
    per_t = {}
    for t_s, t in zip(grid_s, grid):
        s = p["summary"][t_s]
        vals = []
        n_null = 0
        for combo in p.get("combinations", []):
            pt = combo.get("temperatures", {}).get(t_s)
            if pt is None:
                continue
            if pt.get("f_liquid") is None:
                n_null += 1
            else:
                vals.append(float(pt["f_liquid"]))
        per_t[t] = {"median": float(s["median"]), "min": s.get("min"), "max": s.get("max"), "n_evaluated": s.get("n_evaluated"),
                    "n_le": sum(v <= threshold for v in vals), "n_values": len(vals), "n_null_points": n_null}
    dominated = [t for t in grid if per_t[t]["median"] > threshold]
    solid = [t for t in grid if t not in dominated]
    combos = p.get("combinations", [])
    return {
        "file": entry["file"], "sha8": str(entry["sha256"])[:8], "composition_mode": p.get("composition_mode"),
        "threshold": threshold, "grid": grid, "per_T": per_t,
        "dominated": dominated, "dominated_runs": _runs_in_grid(grid, dominated),
        "solid": solid, "solid_runs": _runs_in_grid(grid, solid),
        "n_null_points": sum(v["n_null_points"] for v in per_t.values()),
        "fallback": {"n_combos": len(p.get("combos_with_fallback") or []), "n_total": len(combos),
                     "dropped_phases": dict(p.get("dropped_phases") or {})},
    }


# ------------------------------------------------------------------------------------------------ 4. text
def _wrap(text: str) -> list[str]:
    return textwrap.wrap(text, width=WRAP, subsequent_indent="  ", break_long_words=True, break_on_hyphens=False)


def _fmt_runs(runs) -> str:
    return ", ".join(f"{a:.0f} K" if a == b else f"{a:.0f}-{b:.0f} K" for a, b in runs)


def format_liquid_lines(info_or_reason) -> list[str]:
    """Plain-text lines (at most 100 characters) for the result of `liquid_dominated` or for a reason dict
    ``{"reason": "no_record"}``, ``{"reason": "not_verified", "file": ...}``, ``{"reason": "not_used", "file": ..., "detail": ...}``
    (None is the same as no_record)."""
    x = info_or_reason
    if x is None or (isinstance(x, dict) and x.get("reason") == "no_record"):
        return _wrap("Liquid fraction: no stored record for this composition (not dimmed).")
    if isinstance(x, dict) and x.get("reason") == "not_verified":
        return _wrap(f"Liquid fraction: record {x['file']} not verified, not used.")
    if isinstance(x, dict) and x.get("reason") == "not_used":
        return _wrap(f"Liquid fraction: record {x['file']} not used ({x.get('detail', 'unusable')}).")
    info = x
    mode = ", composition override" if info.get("composition_mode") == "override" else ""
    head = f"Liquid fraction (stored record {info['file']}, sha256 {info['sha8']}...{mode}): "
    lim = f"{info['threshold']:.2f}"
    lines = []
    if info["dominated"]:
        solid = info["solid_runs"]
        if not solid:
            where = "at no temperature of the grid"
        elif len(solid) == 1 and solid[0][0] == info["grid"][0]:
            where = f"up to {solid[0][1]:.0f} K"
        else:
            where = _fmt_runs(solid)
        lines += _wrap(head + f"the competing equilibrium is mostly liquid (median fraction > {lim}) at "
                       f"{_fmt_runs(info['dominated_runs'])}; the windows above are not meaningful there, read them only where "
                       f"it is solid ({where}).")
        stats = "; ".join(
            f"{t:.0f} K: median {info['per_T'][t]['median']:.3f}, min {float(info['per_T'][t]['min']):.3f}, "
            f"max {float(info['per_T'][t]['max']):.3f}, {info['per_T'][t]['n_le']} of {info['per_T'][t]['n_values']} "
            f"combinations <= {lim}" for t in info["dominated"])
        lines += _wrap(f"  Stored values at these temperatures: {stats}; null points excluded: {info['n_null_points']}.")
    else:
        tail = f" ({info['n_null_points']} null points excluded from the counts)" if info["n_null_points"] else ""
        lines += _wrap(head + f"no temperature of the grid has a median liquid fraction above {lim}{tail}.")
    fb = info["fallback"]
    if fb["n_combos"]:
        phases = ", ".join(sorted(fb["dropped_phases"])) or "a phase named in the record"
        lines += _wrap(f"{fb['n_combos']} of {fb['n_total']} combinations were computed without {phases} "
                       f"(leave-one-phase-out fallback).")
    return lines


# ------------------------------------------------------------------------------------------------ 5. bundle
def _fmt_comp(comp: dict) -> str:
    return ", ".join(f"{str(k).title()} {float(v):.4f}" for k, v in comp.items())


def _note(spec, comp, index, skipped):
    entry = find_record(index, spec, comp)
    if entry is not None:
        return format_liquid_lines(liquid_dominated(entry))
    for s in skipped:
        if s.get("spec_sha256") == spec and s.get("composition") and _same_composition(s["composition"], comp):
            if s["kind"] == "unverified":
                return format_liquid_lines({"reason": "not_verified", "file": s["file"]})
            return format_liquid_lines({"reason": "not_used", "file": s["file"], "detail": s["reason"]})
    return format_liquid_lines({"reason": "no_record"})


def notes_for_bundle(bundle: dict, index, skipped=()) -> list[tuple[str, list[str]]]:
    """Notes of a screen bundle: one at the target composition and one at the composition of every nearest-prototype
    material that has a `threshold_composition.composition`. Returns ``[(heading, lines)]``. Does not modify `bundle`;
    raises (KeyError and the like) if the bundle lacks `ensemble.spec_sha256` or `ensemble.target_composition`."""
    ens = bundle["ensemble"]
    spec, target = ens["spec_sha256"], ens["target_composition"]
    if not spec or not target:
        raise KeyError("spec_sha256 / target_composition")
    notes = [(f"Target composition ({_fmt_comp(target)})", _note(spec, target, index, skipped))]
    seen = set()
    for row in bundle.get("comparison") or []:
        mid = row.get("material_id")
        if row.get("match_type") != NEAREST_PROTOTYPE or mid in seen:
            continue
        tc = row.get("threshold_composition")
        if isinstance(tc, str):
            try:
                tc = json.loads(tc)
            except ValueError:
                tc = None
        comp = tc.get("composition") if isinstance(tc, dict) else None
        if not comp:
            continue
        seen.add(mid)
        notes.append((f"{row.get('formula', '?')} ({mid}) at its own composition ({_fmt_comp(comp)})", _note(spec, comp, index, skipped)))
    return notes


def render_notes(notes) -> list[str]:
    """Final display lines (each at most 100 characters): a heading line, then the note lines; blank line between notes."""
    out = []
    for i, (heading, lines) in enumerate(notes):
        if i:
            out.append("")
        out += _wrap(heading + ":")
        out += lines
    return out


def liquid_note_lines(bundle: dict, records_dir=None) -> list[str]:
    """`render_notes(notes_for_bundle(...))` that never raises: any failure gives the single line `NOTE_UNAVAILABLE`."""
    try:
        index, skipped = load_record_index(records_dir)
        return render_notes(notes_for_bundle(bundle, index, skipped))
    except Exception:
        return [NOTE_UNAVAILABLE]


# ------------------------------------------------------------------------------------------------ 6. CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--screen", type=Path, required=True, help="a stored screen bundle (JSON)")
    ap.add_argument("--records-dir", type=Path, default=None, help="directory of liquid_fraction_*.json (default: stage_five/records)")
    a = ap.parse_args(argv)
    try:
        bundle = json.loads(a.screen.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"cannot read the screen file {a.screen}: {exc}", file=sys.stderr)
        return 2
    index, skipped = load_record_index(a.records_dir)
    try:
        lines = render_notes(notes_for_bundle(bundle, index, skipped))
    except Exception as exc:
        print(f"{NOTE_UNAVAILABLE} ({type(exc).__name__}: the screen file lacks ensemble.spec_sha256 / target_composition)")
        return 1
    print("\n".join(lines))
    if skipped:
        print("\nRecords skipped: " + "; ".join(f"{s['file']} ({s['reason']})" for s in skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
