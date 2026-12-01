"""Freeze a funnel prediction (Step B2): canonical JSON, the hash, and the columns of ``funnel_predictions``.

The SQL side (013_funnel_predictions.sql) only VERIFIES what is computed here:
    payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex')      and      payload_json = payload_canonical::jsonb
The hash is computed here and nowhere else, over the canonical TEXT, never over JSONB.

The payload (one dict, no timestamp; the freeze time is ``created_at`` of the table, set by the database):
    {"contract_version", "query": {"composition", "anneal_time_h", "anneal_temp_K", "field_T"},
     "gates": {"gate1_verdict", "gate2_tier", "gate3_mode", "gate3_verdict", "gate3_calphad_run_id"},
     "track_b": <the full output dict of track_b_predict.predict, provenance included>}

Canonical form (``canonicalize``): keys sorted, compact separators, ASCII only, NaN and Inf refused (``allow_nan=False``), every float
rounded to 9 decimals, -0.0 written as 0, an integral float written as an int, numpy scalars converted to Python scalars. Anything that is
not null / bool / int / float / str / list / tuple / dict with str keys is refused (no silent str()). The same input always gives the same
text and so the same hash.

``columns_from_track_b`` is the ONE function that takes the five ``gate4_*`` columns from the Track B output. ``freeze_record`` builds a
whole row (20 columns; ``id`` and ``created_at`` come from the database) and ``insert_statement`` turns it into an INSERT.
Gates 1 to 3 are plain arguments (no routing here). Importing this module needs only the standard library; the true atomic fractions come
from ``track_b_predict.query_to_true_fractions``, imported on first use (that module needs scikit-learn).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Mapping
from numbers import Real

DECIMALS = 9                                                     # floats are rounded to this many decimals before hashing
IN_FAMILY, BORDERLINE, OUT_OF_DOMAIN, NOT_RUN = "in_family", "borderline_domain", "out_of_domain", "not_run"   # = track_b_predict
STATUSES = (IN_FAMILY, BORDERLINE, OUT_OF_DOMAIN, NOT_RUN)
WITH_NUMBERS = (IN_FAMILY, BORDERLINE)                           # only these two statuses may carry predictions
WITHHELD_STATUSES = (OUT_OF_DOMAIN, NOT_RUN)

# the columns an INSERT supplies, in table order (id and created_at are the database's: created_at is the only freeze time)
INSERT_COLUMNS = (
    "contract_version", "is_retrospective", "ledger_entry_id", "formula_input", "system_key", "composition_at_frac",
    "gate1_verdict", "gate2_tier", "gate3_mode", "gate3_verdict", "gate3_calphad_run_id",
    "gate4_domain_status", "gate4_nn_distance", "gate4_pred_tc_k", "gate4_pred_abs_ds_j_kg_k", "gate4_field_t",
    "payload_canonical", "payload_json", "payload_sha256", "notes",
)
JSONB_COLUMNS = ("composition_at_frac", "payload_json")          # sent as JSON text and cast with ::jsonb
GATE4_COLUMNS = ("gate4_domain_status", "gate4_nn_distance", "gate4_pred_tc_k", "gate4_pred_abs_ds_j_kg_k", "gate4_field_t")
# the names of the CHECK constraints of funnel_predictions that validate_row mirrors (a test keeps the two lists equal)
CHECK_NAMES = (
    "funnel_predictions_contract_version_not_blank", "funnel_predictions_gate4_domain_status_valid",
    "funnel_predictions_numbers_only_in_domain", "funnel_predictions_field_paired_with_ds", "funnel_predictions_field_positive",
    "funnel_predictions_payload_sha256_matches", "funnel_predictions_payload_json_matches",
)


# ------------------------------------------------------------------------------------------------ canonical JSON
def _number(x: float, path: str):
    """A float as the canonical number: rounded to DECIMALS, -0.0 -> 0, an integral value as an int; NaN and Inf refused."""
    if math.isnan(x) or math.isinf(x):
        raise ValueError(f"{path}: NaN or infinite number refused (pass None for a missing value)")
    r = round(x, DECIMALS)
    if r == 0:                                                   # also -0.0 and values that round to zero
        return 0
    if r.is_integer():
        return int(r)
    return r


def canonical_value(obj, path: str = "$"):
    """``obj`` as plain JSON-ready Python (dict with str keys, list, str, int, float, bool, None), canonical numbers included."""
    np = sys.modules.get("numpy")                                # numpy scalars cannot exist if numpy was never imported
    if obj is None or isinstance(obj, bool):
        return obj
    if np is not None and isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, int):
        return int(obj)
    if np is not None and isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, float):
        return _number(float(obj), path)
    if np is not None and isinstance(obj, np.floating):
        return _number(float(obj), path)
    if isinstance(obj, str):
        if "\x00" in obj:
            raise ValueError(f"{path}: NUL character in a string (JSONB cannot store it)")
        try:
            obj.encode("utf-8")
        except UnicodeEncodeError as err:
            raise ValueError(f"{path}: string is not valid Unicode text ({err.reason})") from None
        return str(obj)
    if isinstance(obj, Mapping):
        out = {}
        for key, value in obj.items():
            if not isinstance(key, str):
                raise TypeError(f"{path}: key {key!r} is not a string")
            out[str(key)] = canonical_value(value, f"{path}.{key}")
        return out
    if isinstance(obj, (list, tuple)):
        return [canonical_value(v, f"{path}[{i}]") for i, v in enumerate(obj)]
    raise TypeError(f"{path}: {type(obj).__name__} cannot be written as canonical JSON")


def canonicalize(obj) -> str:
    """The canonical JSON text of ``obj`` (see the module docstring). This exact text is what is hashed and stored."""
    return json.dumps(canonical_value(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def payload_sha256(canonical: str) -> str:
    """Hex sha256 of the UTF-8 bytes of the canonical text; equals the SQL expression of the CHECK."""
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------ the payload
def build_payload(contract_version, composition, track_b, *, anneal_time_h=None, anneal_temp_K=None, field_T=None,
                  gate1_verdict=None, gate2_tier=None, gate3_mode=None, gate3_verdict=None, gate3_calphad_run_id=None,
                  gate3_routing=None, gate3_result=None, gate3_routing_rule_sha256=None) -> dict:
    """The one dict that is canonicalised and hashed (no timestamp). ``gate3_routing`` (the dict of ``funnel_routing.route_gate3``),
    ``gate3_result`` (the facts of the Gate 3 step) and ``gate3_routing_rule_sha256`` are added to ``gates`` only when given; without
    them the payload is exactly what it was before B3a."""
    gates = {"gate1_verdict": gate1_verdict, "gate2_tier": gate2_tier, "gate3_mode": gate3_mode,
             "gate3_verdict": gate3_verdict, "gate3_calphad_run_id": gate3_calphad_run_id}
    if gate3_routing is not None:
        gates["gate3_routing"] = gate3_routing
    if gate3_result is not None:
        gates["gate3_result"] = gate3_result
    if gate3_routing_rule_sha256 is not None:
        gates["gate3_routing_rule_sha256"] = gate3_routing_rule_sha256
    return {
        "contract_version": contract_version,
        "query": {"composition": composition, "anneal_time_h": anneal_time_h, "anneal_temp_K": anneal_temp_K, "field_T": field_T},
        "gates": gates,
        "track_b": track_b,
    }


def _routing_modes():
    try:
        import funnel_routing                                     # stage_five on sys.path (standard library only)
    except ModuleNotFoundError as err:
        if err.name != "funnel_routing":
            raise
        from stage_five import funnel_routing
    return funnel_routing.MODES


def resolve_gate3_mode(gate3_mode, gate3_routing):
    """The ``gate3_mode`` of a row. Without routing it is the argument as given. With routing it is ``gate3_routing["gate3_mode"]``,
    which must be one of the three routing modes (validated here, not in SQL); a different ``gate3_mode`` argument raises ValueError."""
    if gate3_routing is None:
        return gate3_mode
    if not isinstance(gate3_routing, Mapping):
        raise ValueError("gate3_routing must be the dict returned by funnel_routing.route_gate3")
    mode = gate3_routing.get("gate3_mode")
    if mode not in _routing_modes():
        raise ValueError(f"gate3_routing has an invalid gate3_mode {mode!r}; expected one of {_routing_modes()}")
    if gate3_mode is not None and gate3_mode != mode:
        raise ValueError(f"gate3_mode {gate3_mode!r} contradicts gate3_routing[\"gate3_mode\"] = {mode!r}")
    return mode


# ------------------------------------------------------------------------------------------------ the columns of the Track B output
def _as_number(value, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value) or math.isinf(value):
        raise ValueError(f"track_b: {what} is not a finite number: {value!r}")
    return float(value)


def _as_dict(value, what: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"track_b: {what} is missing or not a dict")
    return value


def columns_from_track_b(track_b) -> dict:
    """The five ``gate4_*`` columns from the full output dict of ``track_b_predict.predict``. This is the one mapping.

        gate4_domain_status      = track_b["domain"]["status"]
        gate4_nn_distance        = track_b["domain"]["distance"]
        gate4_pred_tc_k          = track_b["predictions"]["Tc"]["primary"]["value"]
        gate4_pred_abs_ds_j_kg_k = track_b["predictions"]["dS"]["primary"]["value"]
        gate4_field_t            = track_b["predictions"]["dS"]["field_T"]

    With status ``not_run`` or ``out_of_domain`` the predictions are the "withheld" dict and all numbers are None (the distance too
    for ``not_run``). With no valid field, |dS| and its field are both None (Tc stays). Values are read from the canonical form, so
    they equal what the payload holds. A Track B output that contradicts itself (a withheld status with predictions, a prediction
    without a value, a |dS| without its field) raises ``ValueError``; nothing is guessed.
    """
    t = _as_dict(canonical_value(track_b), "output")
    domain = _as_dict(t.get("domain"), "domain")
    status = domain.get("status")
    if status not in STATUSES:
        raise ValueError(f"track_b: unknown domain status {status!r}")
    predictions = t.get("predictions")
    cols = {"gate4_domain_status": status, "gate4_nn_distance": None, "gate4_pred_tc_k": None,
            "gate4_pred_abs_ds_j_kg_k": None, "gate4_field_t": None}
    if status == NOT_RUN:
        if domain.get("distance") is not None:
            raise ValueError("track_b: status not_run but a distance is given")
    else:
        distance = _as_number(domain.get("distance"), "domain.distance")
        if not 0.0 <= distance <= 1.0:
            raise ValueError(f"track_b: domain.distance {distance} is outside [0, 1]")
        cols["gate4_nn_distance"] = distance
    if status in WITHHELD_STATUSES:
        if not (isinstance(predictions, dict) and set(predictions) == {"withheld"}):
            raise ValueError(f"track_b: status {status} must come with the 'withheld' predictions only, not {predictions!r}")
        return cols
    predictions = _as_dict(predictions, "predictions")
    if set(predictions) != {"Tc", "dS"}:
        raise ValueError(f"track_b: predictions of status {status} must have Tc and dS, found {sorted(predictions)}")
    tc_primary = _as_dict(_as_dict(predictions["Tc"], "predictions.Tc").get("primary"), "predictions.Tc.primary")
    cols["gate4_pred_tc_k"] = _as_number(tc_primary.get("value"), "predictions.Tc.primary.value")
    ds = _as_dict(predictions["dS"], "predictions.dS")
    primary, field = ds.get("primary"), ds.get("field_T")
    if primary is None and field is None:
        return cols                                              # no valid field was given: |dS| and its field are both None
    if primary is None or field is None:
        raise ValueError("track_b: predictions.dS has a primary prediction without a field_T, or a field_T without a prediction")
    cols["gate4_pred_abs_ds_j_kg_k"] = _as_number(_as_dict(primary, "predictions.dS.primary").get("value"),
                                                  "predictions.dS.primary.value")
    cols["gate4_field_t"] = _as_number(field, "predictions.dS.field_T")
    if not cols["gate4_field_t"] > 0:
        raise ValueError(f"track_b: predictions.dS.field_T must be positive, not {cols['gate4_field_t']}")
    return cols


# ------------------------------------------------------------------------------------------------ the true atomic fractions
def _track_b_module():
    try:
        import track_b_predict                                    # stage_five on sys.path (tests, scripts in stage_five)
    except ModuleNotFoundError as err:
        if err.name != "track_b_predict":                         # a missing dependency (scikit-learn) must not be hidden
            raise
        from stage_five import track_b_predict                    # imported as a package
    return track_b_predict


def _fractions_as_typed(composition) -> dict:
    """Amounts of atoms as typed, normalised by their total; any element name. For a ``not_run`` query whose elements Track B does
    not know. Raises ``ValueError`` if the input is not a mapping of finite, non-negative numbers with a positive sum."""
    if not isinstance(composition, Mapping) or not composition:
        raise ValueError("the composition is not a non-empty mapping; no fractions can be built from it")
    amounts = {}
    for element, value in composition.items():
        name = element.strip() if isinstance(element, str) else ""
        if not name:
            raise ValueError(f"the composition has an invalid element name {element!r}")
        if isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"non-numeric amount for {element!r}: {value!r}")
        value = float(value)
        if math.isnan(value) or math.isinf(value) or value < 0:
            raise ValueError(f"amount for {element!r} is not a finite non-negative number: {value!r}")
        if value > 0:
            amounts[name] = amounts.get(name, 0.0) + value
    total = math.fsum(amounts.values())
    if not total > 0:
        raise ValueError("the composition has no atoms")
    return {name: amount / total for name, amount in amounts.items()}


def composition_to_fractions(composition, status: str, converter=None) -> dict:
    """``composition_at_frac``: the true atomic fractions (element -> fraction, sum 1, zero amounts dropped, numbers canonical).

    They are those of ``track_b_predict.query_to_true_fractions``. If that returns None, Track B could not run (``not_run``) and the
    fractions are built from the input as typed when that is possible; otherwise ``ValueError``. A status that contradicts the
    conversion (not_run with fractions, or fractions missing for any other status) raises ``ValueError`` too.
    """
    converter = converter or _track_b_module().query_to_true_fractions
    fractions, reason = converter(composition)
    if fractions is None:
        if status != NOT_RUN:
            raise ValueError(f"track_b status is {status} but the composition cannot be converted ({reason})")
        fractions = _fractions_as_typed(composition)
    elif status == NOT_RUN:
        raise ValueError("track_b status is not_run but the composition converts to true fractions")
    out = {}
    for element, value in fractions.items():
        value = canonical_value(float(value), f"composition_at_frac.{element}")
        if value != 0:
            out[str(element)] = value
    if not out:
        raise ValueError("the composition has no atoms")
    return out


# ------------------------------------------------------------------------------------------------ the row
def assemble_row(*, contract_version, formula_input, composition_at_frac, composition, track_b, is_retrospective=False,
                 ledger_entry_id=None, system_key=None, gate1_verdict=None, gate2_tier=None, gate3_mode=None, gate3_verdict=None,
                 gate3_calphad_run_id=None, anneal_time_h=None, anneal_temp_K=None, field_T=None, notes=None,
                 gate3_routing=None, gate3_result=None, gate3_routing_rule_sha256=None) -> dict:
    """The 20 insertable columns from explicit true fractions (no scikit-learn needed). ``freeze_record`` calls this.
    With ``gate3_routing`` the payload carries it and ``gate3_mode`` is taken from it (see ``resolve_gate3_mode``).
    ``gate3_result`` (a dict) is stored as ``payload["gates"]["gate3_result"]`` and ``gate3_routing_rule_sha256`` (a string) as
    ``payload["gates"]["gate3_routing_rule_sha256"]``; neither changes any column."""
    if gate3_result is not None and not isinstance(gate3_result, Mapping):
        raise ValueError("gate3_result must be a dict")
    if gate3_routing_rule_sha256 is not None and not isinstance(gate3_routing_rule_sha256, str):
        raise ValueError("gate3_routing_rule_sha256 must be a string")
    gate3_mode = resolve_gate3_mode(gate3_mode, gate3_routing)
    if not isinstance(contract_version, str) or not contract_version.strip():
        raise ValueError("contract_version is required and must be a non-blank string")
    if not isinstance(formula_input, str) or not formula_input.strip():
        raise ValueError("formula_input is required and must be a non-blank string")
    if not isinstance(is_retrospective, bool):
        raise TypeError("is_retrospective must be True or False")
    if gate3_calphad_run_id is not None and (isinstance(gate3_calphad_run_id, bool) or not isinstance(gate3_calphad_run_id, int)):
        raise TypeError("gate3_calphad_run_id must be an integer or None")
    for name, value in (("ledger_entry_id", ledger_entry_id), ("system_key", system_key), ("gate1_verdict", gate1_verdict),
                        ("gate2_tier", gate2_tier), ("gate3_mode", gate3_mode), ("gate3_verdict", gate3_verdict), ("notes", notes)):
        if value is not None and not isinstance(value, str):
            raise TypeError(f"{name} must be a string or None")
    cols = columns_from_track_b(track_b)
    payload = build_payload(contract_version, composition, track_b, anneal_time_h=anneal_time_h, anneal_temp_K=anneal_temp_K,
                            field_T=field_T, gate1_verdict=gate1_verdict, gate2_tier=gate2_tier, gate3_mode=gate3_mode,
                            gate3_verdict=gate3_verdict, gate3_calphad_run_id=gate3_calphad_run_id, gate3_routing=gate3_routing,
                            gate3_result=gate3_result, gate3_routing_rule_sha256=gate3_routing_rule_sha256)
    canonical = canonicalize(payload)
    row = {
        "contract_version": contract_version, "is_retrospective": is_retrospective, "ledger_entry_id": ledger_entry_id,
        "formula_input": formula_input, "system_key": system_key, "composition_at_frac": canonicalize(composition_at_frac),
        "gate1_verdict": gate1_verdict, "gate2_tier": gate2_tier, "gate3_mode": gate3_mode, "gate3_verdict": gate3_verdict,
        "gate3_calphad_run_id": gate3_calphad_run_id, **cols,
        "payload_canonical": canonical, "payload_json": canonical, "payload_sha256": payload_sha256(canonical), "notes": notes,
    }
    validate_row(row)
    return row


def freeze_record(contract_version, formula_input, composition, track_b, *, is_retrospective=False, ledger_entry_id=None,
                  system_key=None, gate1_verdict=None, gate2_tier=None, gate3_mode=None, gate3_verdict=None,
                  gate3_calphad_run_id=None, anneal_time_h=None, anneal_temp_K=None, field_T=None, notes=None,
                  gate3_routing=None, gate3_result=None, gate3_routing_rule_sha256=None) -> dict:
    """The row of ``funnel_predictions`` for one Track B prediction (without id and created_at, which the database sets).

    ``contract_version`` is required (no default). ``composition`` is the query as given to ``track_b_predict.predict`` and ``track_b``
    is the full dict that call returned. ``anneal_time_h``, ``anneal_temp_K`` and ``field_T`` are the query values as given (pass None
    for a missing one; NaN is refused). Raises ``ValueError`` if anything is inconsistent.

    ``gate3_routing`` (optional) is the dict of ``funnel_routing.route_gate3``: it is stored in the payload as
    ``payload["gates"]["gate3_routing"]`` and ``gate3_mode`` is taken from it. Gate 4 is NOT routed: ``composition_at_frac`` and the
    Track B output always belong to the FULL ``composition`` as given (dopants and interstitials intact), never to the parent ternary.
    ``gate3_result`` and ``gate3_routing_rule_sha256`` (optional) are stored in ``payload["gates"]`` and change nothing else.
    """
    cols = columns_from_track_b(track_b)
    fractions = composition_to_fractions(composition, cols["gate4_domain_status"])
    return assemble_row(contract_version=contract_version, formula_input=formula_input, composition_at_frac=fractions,
                        composition=composition, track_b=track_b, is_retrospective=is_retrospective, ledger_entry_id=ledger_entry_id,
                        system_key=system_key, gate1_verdict=gate1_verdict, gate2_tier=gate2_tier, gate3_mode=gate3_mode,
                        gate3_verdict=gate3_verdict, gate3_calphad_run_id=gate3_calphad_run_id, anneal_time_h=anneal_time_h,
                        anneal_temp_K=anneal_temp_K, field_T=field_T, notes=notes, gate3_routing=gate3_routing, gate3_result=gate3_result,
                        gate3_routing_rule_sha256=gate3_routing_rule_sha256)


# ------------------------------------------------------------------------------------------------ the checks of the table, in Python
def validate_row(row: Mapping) -> None:
    """The CHECK constraints of funnel_predictions, mirrored. Raises ``ValueError`` naming each violated constraint; the database
    enforces the same checks (a test compares the names with the SQL file)."""
    if tuple(row) != INSERT_COLUMNS:
        raise ValueError(f"the row must have exactly the columns {INSERT_COLUMNS} in this order, not {tuple(row)}")
    failed = []
    cv = row["contract_version"]
    if not isinstance(cv, str) or len(cv.strip(" ")) == 0:                                   # length(btrim(x)) > 0
        failed.append("funnel_predictions_contract_version_not_blank")
    status = row["gate4_domain_status"]
    if status not in STATUSES:
        failed.append("funnel_predictions_gate4_domain_status_valid")
    tc, ds, field = row["gate4_pred_tc_k"], row["gate4_pred_abs_ds_j_kg_k"], row["gate4_field_t"]
    if not (status in WITH_NUMBERS or (tc is None and ds is None and field is None)):
        failed.append("funnel_predictions_numbers_only_in_domain")
    if (ds is None) != (field is None):
        failed.append("funnel_predictions_field_paired_with_ds")
    if not (field is None or field > 0):
        failed.append("funnel_predictions_field_positive")
    canonical, digest, as_json = row["payload_canonical"], row["payload_sha256"], row["payload_json"]
    if not (isinstance(canonical, str) and digest == payload_sha256(canonical)):
        failed.append("funnel_predictions_payload_sha256_matches")
    try:
        same = json.loads(canonical) == json.loads(as_json)
    except (TypeError, ValueError):
        same = False
    if not same:
        failed.append("funnel_predictions_payload_json_matches")
    if failed:
        raise ValueError("row violates: " + ", ".join(failed))


def insert_statement(row: Mapping) -> tuple:
    """(sql, params) of an INSERT of ``row`` (psycopg2 style %s placeholders; the JSONB columns are cast from their JSON text).
    The statement returns the new id. Run it in a connection whose search_path is the schema of the table."""
    validate_row(row)
    marks = ["%s::jsonb" if c in JSONB_COLUMNS else "%s" for c in INSERT_COLUMNS]
    sql = f"INSERT INTO funnel_predictions ({', '.join(INSERT_COLUMNS)}) VALUES ({', '.join(marks)}) RETURNING id"
    return sql, tuple(row[c] for c in INSERT_COLUMNS)
