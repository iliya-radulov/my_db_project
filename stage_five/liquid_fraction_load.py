"""
stage_five/liquid_fraction_load.py

Loader of the hashed liquid-fraction records (`stage_five/records/liquid_fraction_*.json`) into the tables of migration
`014_liquid_fraction_records.sql` (Step C5). The JSON files stay the source of truth; the database holds a verified copy.

* `record_to_rows(record)` is PURE (no database): it refuses a record that fails `liquid_fraction.verify_record`, that is `partial`, or
  whose payload the `funnel_freeze` canonicalizer does not reproduce byte for byte, and returns the row of `liquid_fraction_records` and
  the rows of `liquid_fraction_points`. The canonical text is produced by `funnel_freeze.canonicalize`; its sha256 equals the record's
  `payload_sha256` before any SQL runs. The hash is computed ONLY here; the database only checks it (a CHECK), and no SQL below hashes anything.
* `load_records(conn, schema, records_dir, apply=False)`: verifies EVERY `liquid_fraction_*.json` first (one refused file means that nothing
  is inserted). With `apply=False` (the default) no SQL is executed at all. With `apply=True` it inserts, in the transaction of `conn`
  (the caller commits or rolls back), idempotently: a record whose `payload_sha256` already exists is reported as "already loaded" and
  skipped, without error.
* CLI: `python stage_five/liquid_fraction_load.py [--records-dir DIR] [--schema NAME] [--apply]`. Default: a dry run (no connection). The
  connection is made through the libpq variables (PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD; PGDATABASE or PGSERVICE is required).
  The target schema is printed before anything is done. Nothing in this module or in its tests applies anything to schema alloy_lab
  unless a person runs the CLI with `--apply`.

Mapping of the payload to the columns (the payload has no key for the system, the composition mode of a target record, or the number of
combinations; those are derived here, and the mapping is part of the tests):
  record_file            file name only
  system_key             sorted, capitalised element symbols of `target_composition`, joined with "-" (Fe-La-Si, B-Fe-Nd)
  spec_sha256, report_sha256, allow_fallback, dropped_phases   the payload keys of the same name
  composition_mode       "override" if the payload says so, "target" if it has no `composition_mode`; anything else is refused
  target_composition     payload `target_composition`
  evaluation_composition payload `evaluation_composition` for an override record, else `target_composition`
  n_combinations         number of entries of `combinations`
  n_fallback             number of COMBINATIONS in `combos_with_fallback`
  points                 one row per combination (`combo_id`) and temperature key of `combinations[].temperatures`:
                         f_liquid (NULL stays NULL), status (the point's own text), dropped_phase (None unless present)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (HERE,):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import funnel_freeze                                      # the canonicalizer of the funnel record: imported, never copied

DEFAULT_RECORDS_DIR = HERE / "records"
RECORD_GLOB = "liquid_fraction_*.json"
DEFAULT_SCHEMA = "alloy_lab"
SCHEMA_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,62}")

RECORD_COLUMNS = ["record_file", "system_key", "spec_sha256", "report_sha256", "composition_mode", "target_composition",
                  "evaluation_composition", "allow_fallback", "n_combinations", "n_fallback", "dropped_phases",
                  "payload_canonical", "payload_json", "payload_sha256"]
JSONB_COLUMNS = {"target_composition", "evaluation_composition", "dropped_phases", "payload_json"}
POINT_COLUMNS = ["combination_label", "temperature_k", "f_liquid", "status", "dropped_phase"]


class RecordError(ValueError):
    """A record that must not be loaded (the message says why)."""


def _verify_record(record):
    from liquid_fraction import verify_record             # lazily: imports numpy
    return verify_record(record)


def system_key(composition: dict) -> str:
    return "-".join(sorted(str(k).strip().title() for k in composition))


def record_to_rows(record: dict, record_file: str = "") -> tuple[dict, list[dict]]:
    """``(record_row, point_rows)`` of a record dict (`{"payload", "payload_sha256", "meta"}`); no database. Raises `RecordError` for a
    record that fails `verify_record`, is partial, or has a payload that the canonicalizer does not reproduce byte for byte; also for a
    record whose keys do not have the layout described in the module docstring. The rows contain no timestamp."""
    if not isinstance(record, dict) or not isinstance(record.get("payload"), dict) or not isinstance(record.get("payload_sha256"), str):
        raise RecordError("not a record (expected payload and payload_sha256)")
    payload = record["payload"]
    try:
        verified = _verify_record(record)
    except Exception as exc:
        raise RecordError(f"verify_record failed: {type(exc).__name__}: {exc}") from None
    if not verified:
        raise RecordError("payload_sha256 does not verify (the payload was changed or the hash is wrong)")
    if payload.get("partial"):
        raise RecordError("partial record (made with --limit or --combo): not loaded")
    canonical = funnel_freeze.canonicalize(payload)
    again = funnel_freeze.canonicalize(json.loads(canonical))
    if again != canonical:
        raise RecordError("the canonicalizer does not reproduce the payload byte for byte")
    sha = funnel_freeze.payload_sha256(canonical)
    if sha != record["payload_sha256"]:
        raise RecordError("the canonical text does not hash to the record's payload_sha256")

    try:
        target = payload["target_composition"]
        mode_key = payload.get("composition_mode")
        if mode_key is None:
            mode, evaluation = "target", target
        elif mode_key == "override":
            mode, evaluation = "override", payload["evaluation_composition"]
        else:
            raise RecordError(f"unknown composition_mode {mode_key!r}")
        combos = payload["combinations"]
        if not isinstance(combos, list) or not combos:
            raise RecordError("the record has no combinations")
        if not isinstance(target, dict) or not target or not isinstance(evaluation, dict) or not evaluation:
            raise RecordError("target_composition / evaluation_composition must be non-empty objects")
        spec = payload["spec_sha256"]
        if not isinstance(spec, str) or not spec:
            raise RecordError("spec_sha256 missing")
        row = {
            "record_file": Path(record_file).name if record_file else "",
            "system_key": system_key(target),
            "spec_sha256": spec,
            "report_sha256": payload.get("report_sha256"),
            "composition_mode": mode,
            "target_composition": target,
            "evaluation_composition": evaluation,
            "allow_fallback": bool(payload["allow_fallback"]),
            "n_combinations": len(combos),
            "n_fallback": len(payload.get("combos_with_fallback") or []),
            "dropped_phases": payload.get("dropped_phases"),
            "payload_canonical": canonical,
            "payload_json": payload,
            "payload_sha256": sha,
        }
        points, seen = [], set()
        for combo in combos:
            label = combo["combo_id"]
            if not isinstance(label, str) or not label:
                raise RecordError("a combination has no combo_id")
            if label in seen:
                raise RecordError(f"duplicate combo_id {label!r}")
            seen.add(label)
            for t_key, pt in (combo.get("temperatures") or {}).items():
                f = pt.get("f_liquid")
                if f is not None:
                    if isinstance(f, bool) or not isinstance(f, (int, float)) or not math.isfinite(f) or not 0 <= f <= 1:
                        raise RecordError(f"{label} at {t_key} K: f_liquid {f!r} is not a number in [0, 1] or null")
                    f = float(f)
                status = pt.get("status")
                if not isinstance(status, str) or not status:
                    raise RecordError(f"{label} at {t_key} K: the point has no status text")
                points.append({"combination_label": label, "temperature_k": float(t_key), "f_liquid": f, "status": status,
                               "dropped_phase": pt.get("dropped_phase")})
    except RecordError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise RecordError(f"the payload does not have the expected layout ({type(exc).__name__}: {exc})") from None
    return row, points


def check_schema(schema: str) -> str:
    if not isinstance(schema, str) or not SCHEMA_RE.fullmatch(schema):
        raise ValueError(f"not a valid schema name: {schema!r}")
    return schema


def read_record_file(path) -> dict:
    """The record dict of a file. Raises `RecordError` if it is not JSON."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RecordError(f"unreadable: {type(exc).__name__}") from None


def _record_sql(schema: str) -> str:
    marks = ["%s::jsonb" if c in JSONB_COLUMNS else "%s" for c in RECORD_COLUMNS]
    return (f'INSERT INTO "{schema}".liquid_fraction_records ({", ".join(RECORD_COLUMNS)}) VALUES ({", ".join(marks)}) '
            "ON CONFLICT (payload_sha256) DO NOTHING RETURNING id")


def _point_sql(schema: str) -> str:
    return (f'INSERT INTO "{schema}".liquid_fraction_points (record_id, {", ".join(POINT_COLUMNS)}) '
            f'VALUES (%s, {", ".join(["%s"] * len(POINT_COLUMNS))})')


def _record_params(row: dict) -> tuple:
    """Parameters in RECORD_COLUMNS order: JSONB columns as JSON text (payload_json as the canonical text itself), None stays SQL NULL."""
    out = []
    for c in RECORD_COLUMNS:
        v = row[c]
        if c == "payload_json":
            v = row["payload_canonical"]
        elif c in JSONB_COLUMNS and v is not None:
            v = json.dumps(v, sort_keys=True)
        out.append(v)
    return tuple(out)


def load_records(conn, schema, records_dir=None, apply=False) -> list[dict]:
    """Verify every `liquid_fraction_*.json` of `records_dir` (default: `records/` next to this module) and, with ``apply=True``, insert the
    verified ones in the transaction of `conn` (no commit here). Returns one dict per file: ``{"file", "status", "n_points", "reason"}`` with
    status "would_insert" (dry run), "inserted", "already_loaded" or "refused". If any file is refused nothing is inserted (statuses of the
    others stay "verified"). With ``apply=False`` no SQL is executed and `conn` may be None."""
    check_schema(schema)
    directory = Path(records_dir) if records_dir is not None else DEFAULT_RECORDS_DIR
    files = sorted(directory.glob(RECORD_GLOB))
    results, prepared = [], []
    for path in files:
        try:
            row, points = record_to_rows(read_record_file(path), path.name)
        except RecordError as exc:
            results.append({"file": path.name, "status": "refused", "n_points": 0, "reason": str(exc)})
            continue
        results.append({"file": path.name, "status": "verified", "n_points": len(points), "reason": ""})
        prepared.append((results[-1], row, points))
    if not apply:
        for res in results:
            if res["status"] == "verified":
                res["status"] = "would_insert"
        return results
    if any(r["status"] == "refused" for r in results):
        return results                                    # nothing is inserted if any file is refused
    cur = conn.cursor()
    for res, row, points in prepared:
        cur.execute(_record_sql(schema), _record_params(row))
        got = cur.fetchone()
        if got is None:
            res["status"], res["n_points"] = "already_loaded", 0
            continue
        cur.executemany(_point_sql(schema), [(got[0], *(p[c] for c in POINT_COLUMNS)) for p in points])
        res["status"] = "inserted"
    return results


# ------------------------------------------------------------------------------------------------ CLI
def _connect():
    if not (os.environ.get("PGDATABASE") or os.environ.get("PGSERVICE")):
        raise RuntimeError("no database configured: set PGDATABASE (or PGSERVICE) and the other libpq variables")
    import psycopg2                                        # lazily: only a real run needs it
    return psycopg2.connect()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--records-dir", type=Path, default=None, help="directory of liquid_fraction_*.json (default: stage_five/records)")
    ap.add_argument("--schema", default=DEFAULT_SCHEMA, help=f"target schema (default {DEFAULT_SCHEMA})")
    ap.add_argument("--apply", action="store_true", help="insert (one transaction); without it nothing is touched (dry run)")
    a = ap.parse_args(argv)
    try:
        schema = check_schema(a.schema)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Target schema: {schema}" + ("  (--apply: records will be INSERTED)" if a.apply else "  (dry run: nothing is touched, no database connection)"))
    directory = a.records_dir if a.records_dir is not None else DEFAULT_RECORDS_DIR
    conn = None
    if a.apply:
        try:
            conn = _connect()
        except Exception as exc:
            print(f"error: cannot connect: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    try:
        results = load_records(conn, schema, directory, apply=a.apply)
        if a.apply and not any(r["status"] == "refused" for r in results):
            conn.commit()
        elif conn is not None:
            conn.rollback()
    except Exception as exc:
        if conn is not None:
            conn.rollback()
        print(f"error: {type(exc).__name__}: {exc}; nothing was committed", file=sys.stderr)
        return 2
    finally:
        if conn is not None:
            conn.close()
    verb = {"would_insert": "would insert", "inserted": "inserted", "already_loaded": "already loaded", "refused": "REFUSED", "verified": "verified (not inserted)"}
    for r in results:
        extra = f" ({r['reason']})" if r["reason"] else ""
        if r["status"] in ("would_insert", "inserted"):
            extra = f": 1 record row, {r['n_points']} point rows"
        print(f"{r['file']}: {verb[r['status']]}{extra}")
    if not results:
        print(f"no {RECORD_GLOB} in {directory}")
    return 1 if any(r["status"] == "refused" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
