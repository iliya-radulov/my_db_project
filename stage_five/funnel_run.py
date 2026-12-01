#!/usr/bin/env python3
"""funnel_run (Step B3b): one command that takes a composition through the funnel and freezes ONE row of ``funnel_predictions``.

    python stage_five/funnel_run.py --composition "Nd2Fe14B" --contract-version 2.1 --field-T 2 [--commit]

Steps, in this order (any failure stops the command; nothing is printed as a row and nothing is written):
  1. validate every argument (free text that becomes a column is checked here, there is no value list in SQL);
  2. ``funnel_routing.route_gate3(composition)``, recomputed here and never accepted from outside;
  3. Track B ``predict`` on the FULL composition (dopants and interstitials intact, never the parent ternary);
  4. Gate 3: only if the routing mode is ``exact_ternary`` or ``parent_ternary_doped``: READ the Stage 5 cache with
     ``fetch_cached_screening`` (read-only; the command never runs CALPHAD and never writes to the Stage 5 tables).
     A cache miss is recorded as ``not_evaluated`` with the formula to run in the desktop app, not an error;
  5. ``funnel_freeze.freeze_record``; ``gate3_verdict`` and ``gate1_verdict`` stay NULL (no vocabulary is invented);
  6. print every column value that would be stored and the payload hash. Default: a DRY RUN that writes nothing.
     With ``--commit`` the first 8 characters of the hash must be typed back; then ONE INSERT in ONE transaction.

Everything that touches the outside is injectable (``track_b_fn``, ``gate3`` backend, ``parse_formula``, ``connect``,
``input_fn``), so the tests need neither scikit-learn, pycalphad, pymatgen nor a database. The heavy modules are imported lazily:
``track_b_predict`` (scikit-learn, pandas) and ``nims_dataset`` by the default Track B function, ``desktop_screening_hook``
(pymatgen, pycalphad, psycopg2) by the default Gate 3 backend, ``pymatgen.core`` by the default formula parser and ``psycopg2`` by the
default connection (libpq environment variables, nothing hard-coded).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Mapping
from numbers import Real
from types import SimpleNamespace

import funnel_freeze as F
import funnel_routing as R

TIERS = ("1", "2", "3", "4")                  # the tiers of the Stage 1 lookup (1 near-exact match ... 4 nothing found)
VERSION_LABEL = re.compile(r"[A-Za-z0-9.\-]+")
SCHEMA_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ROW_KEYS = ("T_K", "threshold_median_kJ", "material_id", "formula", "verdict")      # what is kept of each stored per-temperature row
APPLICABLE = (R.MODE_EXACT, R.MODE_DOPED)


class ArgumentError(ValueError):
    """A refused argument: the command stops before anything is computed, printed as a row or written."""


class RunError(RuntimeError):
    """The run cannot produce a row (Track B or the Gate 3 cache read failed, or the freeze found an inconsistency)."""


# ------------------------------------------------------------------------------------------------ 1. validation
def _finite(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ArgumentError(f"{name} must be a number, not {value!r}") from None
    if math.isnan(number) or math.isinf(number):
        raise ArgumentError(f"{name} must be finite, not {value!r}")
    return number


def _non_blank(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ArgumentError(f"{name} must not be blank")
    return value


def validate_arguments(*, composition_text, contract_version, field_T=None, anneal_time_h=None, anneal_temp_K=None, gate2_tier=None,
                       ledger_entry_id=None, notes=None, schema="alloy_lab") -> dict:
    """The cleaned values, or ``ArgumentError``. ``gate2_tier`` must be exactly '1', '2', '3' or '4'; ``contract_version`` only letters,
    digits, dots and dashes; ``field_T`` > 0; annealing values finite; ledger entry and notes not blank; schema a plain identifier."""
    _non_blank(composition_text, "--composition")
    if not isinstance(contract_version, str) or not VERSION_LABEL.fullmatch(contract_version):
        raise ArgumentError(f"--contract-version must be a version label of letters, digits, dots and dashes (for example 1.1 or 2.1), "
                            f"not {contract_version!r}")
    if gate2_tier is not None and gate2_tier not in TIERS:
        raise ArgumentError(f"--gate2-tier must be exactly one of {', '.join(TIERS)}, not {gate2_tier!r}")
    clean = {"contract_version": contract_version, "gate2_tier": gate2_tier}
    if field_T is not None:
        clean["field_T"] = _finite(field_T, "--field-T")
        if not clean["field_T"] > 0:
            raise ArgumentError(f"--field-T must be greater than 0, not {field_T!r}")
    if anneal_time_h is not None:
        clean["anneal_time_h"] = _finite(anneal_time_h, "--anneal-time-h")
    if anneal_temp_K is not None:
        clean["anneal_temp_K"] = _finite(anneal_temp_K, "--anneal-temp-K")
    for name, value in (("--ledger-entry-id", ledger_entry_id), ("--notes", notes)):
        if value is not None:
            _non_blank(value, name)
    if not isinstance(schema, str) or not SCHEMA_NAME.fullmatch(schema):
        raise ArgumentError(f"--schema must be a plain schema name, not {schema!r}")
    clean.update(ledger_entry_id=ledger_entry_id, notes=notes, schema=schema)
    return clean


def _clean_mapping(mapping):
    if not isinstance(mapping, Mapping) or not mapping:
        raise ArgumentError("--composition must be a formula or a non-empty JSON mapping of element to amount")
    out = {}
    for element, amount in mapping.items():
        if not isinstance(element, str) or not element.strip():
            raise ArgumentError(f"invalid element name {element!r}")
        if isinstance(amount, bool) or not isinstance(amount, Real) or not math.isfinite(float(amount)) or float(amount) < 0:
            raise ArgumentError(f"the amount of {element!r} must be a finite non-negative number, not {amount!r}")
        out[element] = float(amount) if not isinstance(amount, int) else amount
    if not any(v > 0 for v in out.values()):
        raise ArgumentError("the composition has no atoms")
    return out


def _pymatgen_parse(text):
    from pymatgen.core import Composition                          # lazily: only a formula string needs it
    return {str(el): float(amt) for el, amt in Composition(text).get_el_amt_dict().items()}


def parse_composition(text, parse_formula=None):
    """``(mapping element -> amount, typed_text)``. A JSON object is taken as typed (``typed_text`` is then ''); anything else is a
    formula, reduced to the mapping of element amounts as typed (like pymatgen's ``get_el_amt_dict``)."""
    text = _non_blank(text, "--composition").strip()
    if text.startswith("{"):
        try:
            return _clean_mapping(json.loads(text)), ""
        except json.JSONDecodeError as err:
            raise ArgumentError(f"--composition looks like JSON but is not valid: {err}") from None
        except ArgumentError as err:
            raise ArgumentError(f"--composition: {err}") from None
    try:
        mapping = (parse_formula or _pymatgen_parse)(text)
    except Exception as err:                                       # any parser failure is a refused argument
        raise ArgumentError(f"--composition {text!r} is not a formula that can be read: {err}") from None
    try:
        return _clean_mapping(mapping), text
    except ArgumentError as err:
        raise ArgumentError(f"--composition: {err}") from None


# ------------------------------------------------------------------------------------------------ the default outside world
def default_track_b(composition, anneal_time_h, anneal_temp_K, field_T, data_path):
    """Track B ``prepare`` on the NIMS file, then ``predict`` on the FULL composition (needs scikit-learn and the data file)."""
    import track_b_predict as T
    from nims_dataset import DEFAULT_PATH, load_nims               # put on sys.path by track_b_predict
    path = data_path or DEFAULT_PATH
    return T.predict(T.prepare(load_nims(path), path), composition, anneal_time_h, anneal_temp_K, field_T)


def default_gate3():
    """The real Stage 5 helpers (read-only use: formulas, the cache key and ``fetch_cached_screening``). Heavy imports, done lazily."""
    import desktop_screening_hook as H
    return SimpleNamespace(stage5_formula=H.stage5_formula, composition_to_formula=H.composition_to_formula,
                           compute_spec_sha256=H.compute_spec_sha256, fetch_cached_screening=H.fetch_cached_screening)


def default_connect():
    import psycopg2
    return psycopg2.connect()                                       # libpq environment variables only


# ------------------------------------------------------------------------------------------------ 4. Gate 3 (read only)
def host_amounts(composition, parent):
    """The ORIGINAL amounts (as typed, names stripped like the routing does) of the elements of the parent ternary. The Stage 5 formula
    of a doped ternary is built from these, not from the 9-decimal-rounded parent fractions, so the cache key equals the one of a
    desktop run typed with the same host amounts."""
    amounts = {}
    for element, value in composition.items():
        name = element.strip()
        if name in parent:                                         # a host always has a positive amount
            amounts[name] = amounts.get(name, 0.0) + float(value)
    return {name: amounts[name] for name in parent}


def gate3_step(route, composition, typed_text, backend):
    """``(gate3_result, run_id)``. Only an applicable routing mode reads the cache; a miss is a recorded fact, not an error."""
    if route["gate3_mode"] not in APPLICABLE:
        return {"source": "not_applicable", "reason": route["reason"]}, None
    if route["gate3_mode"] == R.MODE_EXACT:
        formula = backend.stage5_formula(typed_text, composition)
    else:
        formula = backend.composition_to_formula(host_amounts(composition, route["parent_ternary_composition"]))
    key = backend.compute_spec_sha256(formula)
    try:
        cached = backend.fetch_cached_screening(formula)
    except Exception as err:                                        # a database failure is NOT a cache miss
        raise RunError(f"the Gate 3 cache read failed ({type(err).__name__}: {err}); nothing was frozen") from err
    if not cached:
        return {"source": "not_evaluated", "reason": "no cached run", "formula": formula, "spec_sha256": key}, None
    rows = [{k: row.get(k) for k in ROW_KEYS} for row in cached.get("rows") or []]
    result = {"source": "cache", "run_id": cached["run_id"], "formula": cached.get("formula", formula), "gate_passed": cached.get("gate_passed"),
              "n_total": cached.get("n_total"), "n_survivors": cached.get("n_survivors"),
              "rows": rows, "spec_sha256": key}
    return result, cached["run_id"]


# ------------------------------------------------------------------------------------------------ 2 to 5: the row
def build_row(args: dict, *, track_b_fn=None, gate3=None, parse_formula=None, data_path=None):
    """``(row, info)``: validate, route, Track B, Gate 3 read, freeze. ``args`` holds the raw option values (see ``main``)."""
    clean = validate_arguments(composition_text=args["composition"], contract_version=args["contract_version"], field_T=args.get("field_T"),
                               anneal_time_h=args.get("anneal_time_h"), anneal_temp_K=args.get("anneal_temp_K"),
                               gate2_tier=args.get("gate2_tier"), ledger_entry_id=args.get("ledger_entry_id"), notes=args.get("notes"),
                               schema=args.get("schema", "alloy_lab"))
    composition, typed_text = parse_composition(args["composition"], parse_formula)
    route = R.route_gate3(composition)                              # recomputed here, never accepted from outside
    try:
        track_b = (track_b_fn or default_track_b)(composition, clean.get("anneal_time_h"), clean.get("anneal_temp_K"), clean.get("field_T"),
                                                  data_path)         # the FULL composition, never the parent ternary
    except Exception as err:
        raise RunError(f"Track B failed ({type(err).__name__}: {err})") from err
    rule_sha = R.rule_text_sha256()
    if rule_sha is None:
        raise RunError("the routing rule file funnel_routing_rule_v1.md is missing; its hash must be stored with the row")
    result, run_id = gate3_step(route, composition, typed_text, gate3 or (default_gate3() if route["gate3_mode"] in APPLICABLE else None))
    try:
        row = F.freeze_record(clean["contract_version"], args["composition"].strip(), composition, track_b,
                              is_retrospective=bool(args.get("retrospective")), ledger_entry_id=clean["ledger_entry_id"],
                              gate1_verdict=None, gate2_tier=clean["gate2_tier"], gate3_verdict=None, gate3_calphad_run_id=run_id,
                              anneal_time_h=clean.get("anneal_time_h"), anneal_temp_K=clean.get("anneal_temp_K"),
                              field_T=clean.get("field_T"), notes=clean["notes"], gate3_routing=route, gate3_result=result,
                              gate3_routing_rule_sha256=rule_sha)
    except (ValueError, TypeError) as err:
        raise RunError(f"the row cannot be frozen: {err}") from err
    return row, {"route": route, "gate3_result": result, "schema": clean["schema"]}


# ------------------------------------------------------------------------------------------------ 6. print and commit
def format_row(row) -> list:
    lines = []
    for column in F.INSERT_COLUMNS:
        value = row[column]
        if column == "payload_json":
            value = "(the same text as payload_canonical, stored as JSONB)"
        lines.append(f"{column} = {value}")
    lines.append(f"payload hash (sha256) = {row['payload_sha256']}")
    return lines


def insert_row(row, schema, connect):
    """ONE transaction: SET search_path, INSERT, commit. Returns the new id. Rolls back on any error."""
    sql, params = F.insert_statement(row)
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(f"SET search_path TO {schema}")
        cur.execute(sql, params)
        new_id = cur.fetchone()[0]
        conn.commit()
        return new_id
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def build_parser():
    p = argparse.ArgumentParser(prog="funnel_run", description="Take a composition through the funnel and freeze one row (dry run by default).")
    p.add_argument("--composition", required=True, help="a formula (Nd2Fe14B) or a JSON mapping of element to amount")
    p.add_argument("--contract-version", dest="contract_version", required=True, help="version label, for example 1.1 or 2.1 (no default)")
    p.add_argument("--field-T", dest="field_T", type=float, help="field in tesla (> 0) for the |dS| prediction")
    p.add_argument("--anneal-time-h", dest="anneal_time_h", type=float)
    p.add_argument("--anneal-temp-K", dest="anneal_temp_K", type=float)
    p.add_argument("--gate2-tier", dest="gate2_tier", help="exactly 1, 2, 3 or 4 (the Stage 1 tier); nothing else is accepted")
    p.add_argument("--retrospective", action="store_true", help="the prediction is made after the outcome was known")
    p.add_argument("--ledger-entry-id", dest="ledger_entry_id")
    p.add_argument("--notes")
    p.add_argument("--data", help="NIMS file (default: the dataset of stage_four/mce_nims)")
    p.add_argument("--schema", default="alloy_lab", help="schema of funnel_predictions (default alloy_lab; tests pass a scratch schema)")
    p.add_argument("--commit", action="store_true", help="write the row after typing back the first 8 characters of the hash")
    return p


def main(argv=None, *, track_b_fn=None, gate3=None, parse_formula=None, connect=None, input_fn=input, out=None, err=None) -> int:
    """Exit codes: 0 dry run or committed; 1 a run failure or an aborted commit; 2 a refused argument."""
    out = out or sys.stdout
    err = err or sys.stderr
    try:
        ns = build_parser().parse_args(argv)
    except SystemExit as exit_:                                    # argparse: 2 for a bad option, 0 for --help
        return exit_.code if isinstance(exit_.code, int) else 2
    args = vars(ns)
    try:
        row, info = build_row(args, track_b_fn=track_b_fn, gate3=gate3, parse_formula=parse_formula, data_path=args.get("data"))
    except ArgumentError as problem:
        print(f"refused: {problem}", file=err)
        return 2
    except RunError as problem:
        print(f"error: {problem}", file=err)
        return 1
    for line in format_row(row):
        print(line, file=out)
    if not ns.commit:
        print("DRY RUN: nothing written", file=out)
        return 0
    print(f"COMMIT requested for schema {info['schema']}: nothing is written until the hash is confirmed. The table is immutable; "
          "a wrong row can never be deleted.", file=out)
    answer = input_fn(f"Type the first 8 characters of the payload hash ({row['payload_sha256'][:8]}) to write this row: ")
    if answer != row["payload_sha256"][:8]:
        print("aborted: the confirmation does not match, nothing written", file=err)
        return 1
    try:
        new_id = insert_row(row, info["schema"], connect or default_connect)
    except Exception as problem:
        print(f"error: the insert failed and was rolled back ({type(problem).__name__}: {problem})", file=err)
        return 1
    print(f"COMMITTED: funnel_predictions id {new_id} in schema {info['schema']}", file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
