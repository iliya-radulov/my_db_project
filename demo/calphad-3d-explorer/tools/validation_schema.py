#!/usr/bin/env python3
"""
demo/calphad-3d-explorer/tools/validation_schema.py

Schemas of the validation layer of the explorer, with hand-written validators (no extra dependency).

  calphad-reference-report/1   written by check_dataset.py: reference points evaluated directly with
                               pycalphad for one TDB (offline; the browser never runs pycalphad)
  calphad-model-card/1         written by hand: the judgements the checker cannot make (range of use,
                               limitations, approval), tied to a TDB by its SHA-256

The explorer pairs a report and a card with a loaded dataset by comparing tdb.sha256 with the dataset's
system.source.tdb_sha256.

Usage:  python validation_schema.py FILE.json [FILE.json ...]   (validates by the "schema" field; exit 1 on problems)
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

REPORT_SCHEMA = "calphad-reference-report/1"
CARD_SCHEMA = "calphad-model-card/1"

QUANTITIES = ("t_liquidus_K", "t_solidus_K", "phases_at_T", "solubility_limit", "t_upper_stability_K")
# pass / fail: the quantity was determined and compared; not_evaluable: the model gave no value (phase absent
# or never single phase in the scan, point not converged, outside the temperature range); error: the row could
# not be processed (bad input, exception).
STATES = ("pass", "fail", "not_evaluable", "error")
# How the reference value is known.
EVIDENCE = ("measured", "inferred", "assessment_target", "model_formula", "unknown")
# Whether the TDB was fitted to this datum.
IN_SAMPLE = ("yes", "no", "unknown")
CARD_STATUS = ("reference", "exploratory", "not_recommended")
SUMMARY_KEYS = ("total", "pass", "fail", "not_evaluable", "error")

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def parse_choice(value: str, allowed: tuple[str, ...], what: str, row_id: str = "") -> str:
    """Empty -> 'unknown'; anything else must be one of `allowed` (case-insensitive)."""
    v = (value or "").strip().lower().replace(" ", "_").replace("-", "_")
    if not v:
        return "unknown"
    if v not in allowed:
        where = f" (row {row_id})" if row_id else ""
        raise ValueError(f"{what}{where}: {value!r} is not one of {', '.join(allowed)}")
    return v


def summarize(rows: list[dict]) -> dict:
    """Per class: total / pass / fail / not_evaluable / error."""
    out: dict[str, dict] = {}
    for r in rows:
        s = out.setdefault(r["class"], {k: 0 for k in SUMMARY_KEYS})
        s["total"] += 1
        s[r["state"]] += 1
    return out


def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _check_composition(comp, elements, where, problems, allow_none=False):
    if comp is None:
        if not allow_none:
            problems.append(f"{where}: missing composition")
        return
    if not isinstance(comp, dict) or sorted(comp) != sorted(elements):
        problems.append(f"{where}: composition must have exactly the elements {elements}")
        return
    if not all(_is_num(v) and -1e-9 <= v <= 1 + 1e-9 for v in comp.values()):
        problems.append(f"{where}: fractions must be numbers in [0, 1]")
    elif abs(sum(comp.values()) - 1.0) > 1e-4:
        problems.append(f"{where}: fractions sum to {sum(comp.values()):.5f}, not 1")


def validate_report(rep) -> list[str]:
    """Problems found in a calphad-reference-report/1 (empty list = valid)."""
    p: list[str] = []
    if not isinstance(rep, dict):
        return ["not a JSON object"]
    if rep.get("schema") != REPORT_SCHEMA:
        p.append(f"schema is {rep.get('schema')!r}, expected {REPORT_SCHEMA!r}")
        return p
    for key in ("created_utc", "checker", "tdb", "reference_set", "elements", "settings", "summary", "rows"):
        if key not in rep:
            p.append(f"missing key {key!r}")
    if p:
        return p
    chk = rep["checker"]
    for k in ("name", "version", "script_sha256", "pycalphad"):
        if not isinstance(chk.get(k), str) or not chk.get(k):
            p.append(f"checker.{k} missing")
    if isinstance(chk.get("script_sha256"), str) and not _HEX64.match(chk["script_sha256"]):
        p.append("checker.script_sha256 is not a SHA-256")
    if not isinstance(rep["tdb"].get("file"), str) or not _HEX64.match(str(rep["tdb"].get("sha256", ""))):
        p.append("tdb.file / tdb.sha256 missing or malformed")
    rs = rep["reference_set"]
    if not isinstance(rs.get("csv_file"), str) or not _HEX64.match(str(rs.get("csv_sha256", ""))):
        p.append("reference_set.csv_file / csv_sha256 missing or malformed")
    els = rep["elements"]
    if not (isinstance(els, list) and len(els) == 3 and all(isinstance(e, str) and e for e in els)):
        p.append("elements must be a list of three element symbols")
        return p
    if not isinstance(rep["rows"], list):
        return p + ["rows must be a list"]
    ids = set()
    for i, r in enumerate(rep["rows"]):
        where = f"rows[{i}] ({r.get('id', '?') if isinstance(r, dict) else '?'})"
        if not isinstance(r, dict):
            p.append(f"{where}: not an object")
            continue
        for k in ("id", "class", "quantity", "state", "evidence", "in_sample", "source", "reference", "position"):
            if k not in r:
                p.append(f"{where}: missing {k!r}")
        if r.get("id") in ids:
            p.append(f"{where}: duplicate id")
        ids.add(r.get("id"))
        if r.get("state") not in STATES:
            p.append(f"{where}: state {r.get('state')!r} not in {STATES}")
        if r.get("evidence") not in EVIDENCE:
            p.append(f"{where}: evidence {r.get('evidence')!r} not in {EVIDENCE}")
        if r.get("in_sample") not in IN_SAMPLE:
            p.append(f"{where}: in_sample {r.get('in_sample')!r} not in {IN_SAMPLE}")
        if r.get("quantity") not in QUANTITIES and r.get("state") != "error":
            p.append(f"{where}: quantity {r.get('quantity')!r} not in {QUANTITIES}")
        if r.get("state") in ("pass", "fail"):
            if r.get("model") is None:
                p.append(f"{where}: state {r.get('state')} needs a model value")
            if r.get("quantity") != "phases_at_T" and not _is_num(r.get("difference")):
                p.append(f"{where}: state {r.get('state')} needs a numeric difference")
        pos = r.get("position")
        if r.get("state") == "error":
            continue
        if not isinstance(pos, dict):
            p.append(f"{where}: position missing")
            continue
        _check_composition(pos.get("composition"), els, f"{where}.position.composition", p)
        _check_composition(pos.get("model_composition"), els, f"{where}.position.model_composition", p, allow_none=True)
        q = r.get("quantity")
        if q in ("phases_at_T", "solubility_limit") and not _is_num(pos.get("T_K")):
            p.append(f"{where}: position.T_K needed for {q}")
        if q in ("t_liquidus_K", "t_solidus_K", "t_upper_stability_K") and not _is_num(pos.get("T_reference_K")):
            p.append(f"{where}: position.T_reference_K needed for {q}")
    if isinstance(rep["rows"], list) and all(isinstance(r, dict) and r.get("state") in STATES and "class" in r for r in rep["rows"]):
        if summarize(rep["rows"]) != rep["summary"]:
            p.append("summary does not match the rows")
    return p


def validate_model_card(card) -> list[str]:
    """Problems found in a calphad-model-card/1 (empty list = valid)."""
    p: list[str] = []
    if not isinstance(card, dict):
        return ["not a JSON object"]
    if card.get("schema") != CARD_SCHEMA:
        return [f"schema is {card.get('schema')!r}, expected {CARD_SCHEMA!r}"]
    for key in ("title", "system", "tdb", "reference_sets", "validity", "status", "limitations", "approval"):
        if key not in card:
            p.append(f"missing key {key!r}")
    if p:
        return p
    if not isinstance(card["title"], str) or not card["title"].strip():
        p.append("title must be a non-empty string")
    s = card["system"]
    if not (isinstance(s.get("elements"), list) and len(s["elements"]) == 3 and all(isinstance(e, str) for e in s["elements"])):
        p.append("system.elements must list three element symbols")
    t = card["tdb"]
    if not isinstance(t.get("file"), str) or not _HEX64.match(str(t.get("sha256", ""))):
        p.append("tdb.file / tdb.sha256 missing or malformed")
    if not isinstance(card["reference_sets"], list):
        p.append("reference_sets must be a list (hashes of the CSVs the report was made from; may be empty)")
    else:
        for i, rs in enumerate(card["reference_sets"]):
            if not _HEX64.match(str(rs.get("csv_sha256", ""))):
                p.append(f"reference_sets[{i}].csv_sha256 malformed")
    v = card["validity"]
    for k in ("qualitative_max_K", "qualitative_min_K"):
        if v.get(k) is not None and not _is_num(v.get(k)):
            p.append(f"validity.{k} must be a number or null")
    lo, hi = v.get("qualitative_min_K"), v.get("qualitative_max_K")
    if _is_num(lo) and _is_num(hi) and lo >= hi:
        p.append("validity.qualitative_min_K must be below qualitative_max_K")
    if not isinstance(v.get("note"), str):
        p.append("validity.note must be a string")
    if card["status"] not in CARD_STATUS:
        p.append(f"status {card['status']!r} not in {CARD_STATUS}")
    lim = card["limitations"]
    if not (isinstance(lim, list) and lim and all(isinstance(x, str) and x.strip() for x in lim)):
        p.append("limitations must be a non-empty list of strings")
    a = card["approval"]
    if not isinstance(a, dict) or set(a) != {"by", "date"}:
        p.append("approval must be {by, date} (both null while the card is a draft)")
    elif (a["by"] is None) != (a["date"] is None):
        p.append("approval.by and approval.date must both be set or both be null")
    return p


def validate_file(path: Path) -> list[str]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = data.get("schema") if isinstance(data, dict) else None
    if schema == REPORT_SCHEMA:
        return validate_report(data)
    if schema == CARD_SCHEMA:
        return validate_model_card(data)
    return [f"unknown schema {schema!r}"]


def main(argv=None) -> int:
    files = (argv if argv is not None else sys.argv[1:])
    if not files:
        print(__doc__)
        return 2
    bad = 0
    for f in files:
        problems = validate_file(Path(f))
        print(f"{f}: {'OK' if not problems else f'{len(problems)} problem(s)'}")
        for q in problems:
            print("  -", q)
        bad += bool(problems)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
