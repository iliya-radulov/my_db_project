"""Step B2: funnel_freeze.py (canonical JSON, hash, columns from the Track B output) and the static checks of 013_funnel_predictions.sql.

Pure Python, no database. The tests that need a real Track B output (scikit-learn) skip themselves without it; the database tests are
in test_funnel_db.py. Everything here runs on the standard library plus numpy.
"""
import copy
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

import funnel_freeze as F                              # stage_five is on sys.path via conftest.py

STAGE5 = Path(__file__).resolve().parents[1]
SQL_PATH = STAGE5 / "013_funnel_predictions.sql"
SQL = SQL_PATH.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------- a Track B output of the real shape
def track_b(status="in_family", *, tc=312.345678912345, ds=4.2, field=2.0, distance=0.0123456789123):
    """A hand-built output of track_b_predict.predict with the keys of the real one (a test below compares it with the real thing)."""
    withheld = status in ("out_of_domain", "not_run")
    domain = {"status": status, "distance": None if status == "not_run" else distance,
              "nearest": None if status == "not_run" else {"nims_id": 7, "nims_ids": [7, 9], "formula": "La Fe Si"},
              "reason": "empty composition" if status == "not_run" else None,
              "n_training_rows": 20, "n_unique_compositions": 18, "p95": 0.05, "p99": 0.0912345678912345}
    if withheld:
        predictions = {"withheld": f"{status}: no numbers"}
    else:
        predictions = {"Tc": {"unit": "K", "primary": {"model": "ridge", "value": tc}, "baselines": {"gbr": 301.5, "mean": 290.0}}}
        if field is None:
            predictions["dS"] = {"unit": "J/kg K", "primary": None, "baselines": None, "field_T": None,
                                 "reason": "no valid field_T given: |dS| depends on the field"}
        else:
            predictions["dS"] = {"unit": "J/kg K", "primary": {"model": "gbr", "value": ds}, "baselines": {"ridge": 3.9},
                                 "field_T": field}
    return {"rule_version": "track_b_domain_rule_v1", "domain": domain,
            "label": "extrapolation risk" if status == "borderline_domain" else None, "predictions": predictions,
            "error_figures": None if withheld else {"Tc": {"unit": "K", "paper_holdout": {"ridge": 14.3}}},
            "limit": "The domain check compares composition only, not annealing time, annealing temperature or field.",
            "provenance": {"rule_version": "track_b_domain_rule_v1", "rule_file_sha256": "ab" * 32, "script_sha256": "cd" * 32,
                           "nims_file_sha256": None, "excluded_papers": ["10.1/x"], "python": "3.13.1", "numpy": "2.0.0",
                           "pandas": "3.0.0", "scikit_learn": "1.9.0", "restore_T_tr": {"T_tr": True, "dS": False},
                           "training_rows_with_empty_interstitial_taken_as_0_for_the_domain": 0}}


FRACTIONS = {"La": 0.0625, "Fe": 0.8125, "Si": 0.125}
COMPOSITION = {"La": 1.0, "Fe": 13.0, "Si": 2.0}


def row_for(status="in_family", **kw):
    args = dict(contract_version="2.1-test", formula_input="LaFe13Si2", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                track_b=track_b(status), field_T=2.0)
    args.update(kw)
    return F.assemble_row(**args)


# ---------------------------------------------------------------------------------------------- 1: the canonicalizer
def test_keys_are_sorted_separators_compact_and_insertion_order_does_not_matter():
    a = {"b": 1, "a": {"y": 2, "x": [3, {"q": 1, "p": 2}]}}
    b = {"a": {"x": [3, {"p": 2, "q": 1}], "y": 2}, "b": 1}
    assert F.canonicalize(a) == F.canonicalize(b) == '{"a":{"x":[3,{"p":2,"q":1}],"y":2},"b":1}'
    assert " " not in F.canonicalize({"a": [1, 2], "b": {"c": 3}})


def test_golden_text_and_hash_do_not_drift():
    text = F.canonicalize({"b": [1.5, 2.0, -0.0], "a": {"y": None, "x": "é"}})
    assert text == '{"a":{"x":"\\u00e9","y":null},"b":[1.5,2,0]}'
    assert F.payload_sha256(text) == "1f6bc044e6d6ec202e8415aa49e5b9b2c58677a14b278652b8c345e4d55e0307"      # sha256sum of the text
    text = F.canonicalize({"x": 0.1 + 0.2, "n": 1e22})
    assert text == '{"n":10000000000000000000000,"x":0.3}'
    assert F.payload_sha256(text) == "8fad45d47e624f1e62452cd37c706fb75ccad1390c9279312d76411501cd0db0"


def test_floats_are_rounded_to_nine_decimals():
    out = json.loads(F.canonicalize([0.1 + 0.2, 1 / 3, 123456.7890123456, 0.0000000006, -0.0000000006]))
    assert out == [0.3, 0.333333333, 123456.789012346, 1e-09, -1e-09]
    assert F.canonicalize(1 / 3) == "0.333333333" and F.canonicalize(2 / 3) == "0.666666667"


def test_minus_zero_is_zero_and_a_value_that_rounds_to_zero_is_zero_not_minus_zero():
    for x in (-0.0, np.float64(-0.0), np.float32(-0.0), -1e-12, 1e-12, -4e-10):
        assert F.canonicalize(x) == "0", x
        assert F.canonicalize({"v": [x]}) == '{"v":[0]}'
    assert "-0" not in F.canonicalize([-0.0, -1e-12, 0.5])


def test_integral_floats_are_written_as_ints():
    assert F.canonicalize([2.0, 100.0, -3.0, 2.0000000004, 1e22, 7.0]) == "[2,100,-3,2,10000000000000000000000,7]"
    assert F.canonicalize(True) == "true" and F.canonicalize(1) == "1" and F.canonicalize(False) == "false"   # bool stays bool
    assert F.canonicalize({"a": 1.0}) == F.canonicalize({"a": 1})


def test_numpy_scalars_are_converted_like_python_scalars():
    plain = {"f": 0.123456789012, "i": 5, "b": True, "g": 2.0, "l": [0.5, 3]}
    nps = {"f": np.float64(0.123456789012), "i": np.int64(5), "b": np.bool_(True), "g": np.float32(2.0), "l": [np.float64(0.5), np.int32(3)]}
    assert F.canonicalize(nps) == F.canonicalize(plain) == '{"b":true,"f":0.123456789,"g":2,"i":5,"l":[0.5,3]}'
    assert F.canonical_value(np.float32(0.5)) == 0.5 and type(F.canonical_value(np.int64(5))) is int
    assert type(F.canonical_value(np.bool_(False))) is bool


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf"), np.nan, np.float32("nan"), np.float64("inf")])
def test_nan_and_infinity_are_refused_anywhere(bad):
    for obj in (bad, [bad], {"a": {"b": [1, bad]}}):
        with pytest.raises(ValueError, match="NaN or infinite"):
            F.canonicalize(obj)
    with pytest.raises(ValueError, match=r"\$\.a\.b\[1\]"):                       # the message names the place
        F.canonicalize({"a": {"b": [1, bad]}})


def test_the_json_encoder_itself_refuses_nan():
    # a second line of defence: allow_nan=False in the dump call, not only the canonical_value guard
    src = Path(F.__file__).read_text(encoding="utf-8")
    assert "allow_nan=False" in src and "sort_keys=True" in src and 'separators=(",", ":")' in src


@pytest.mark.parametrize("bad", [{1, 2}, b"bytes", complex(1, 2), np.array([1.0, 2.0]), object(), {"k": {1, 2}}, range(3)])
def test_unknown_types_are_refused_not_stringified(bad):
    with pytest.raises(TypeError):
        F.canonicalize(bad)


def test_non_string_keys_nul_and_lone_surrogates_are_refused():
    with pytest.raises(TypeError, match="not a string"):
        F.canonicalize({1: "a"})
    with pytest.raises(TypeError, match="not a string"):
        F.canonicalize({"a": {2.5: 1}})
    with pytest.raises(ValueError, match="NUL"):
        F.canonicalize({"a": "x\x00y"})
    with pytest.raises(ValueError, match="Unicode"):
        F.canonicalize({"a": "\ud800"})


def test_output_is_ascii_and_the_hash_is_sha256_of_its_utf8_bytes():
    text = F.canonicalize({"name": "Fe₂O₃ é", "emoji": "\U0001f600"})
    assert text.isascii() and "\\u2082" in text and "\\ud83d\\ude00" in text
    assert F.payload_sha256(text) == hashlib.sha256(text.encode("utf-8")).hexdigest() and len(F.payload_sha256(text)) == 64
    assert F.payload_sha256(text) == F.payload_sha256(text) != F.payload_sha256(text + " ")


def test_canonicalizing_twice_is_stable_and_tuples_are_lists():
    obj = {"z": (1.5, 2.0), "a": [0.1 + 0.2, {"k": None}]}
    once = F.canonicalize(obj)
    assert F.canonicalize(json.loads(once)) == once
    assert F.canonicalize({"x": (1, 2)}) == F.canonicalize({"x": [1, 2]})


# ---------------------------------------------------------------------------------------------- 2: the payload and identical reruns
def test_identical_inputs_give_identical_payload_text_and_hash_on_every_call():
    rows = [row_for() for _ in range(3)] + [row_for(composition={"Si": 2.0, "Fe": 13.0, "La": 1.0})]
    assert len({r["payload_canonical"] for r in rows}) == 1 and len({r["payload_sha256"] for r in rows}) == 1
    assert rows[0]["payload_json"] == rows[0]["payload_canonical"]


def test_the_payload_is_the_one_dict_of_the_scope_and_holds_no_timestamp():
    row = row_for(gate1_verdict="g1", gate2_tier="t2", gate3_mode="m3", gate3_verdict="v3", gate3_calphad_run_id=41,
                  anneal_time_h=24, anneal_temp_K=1273.0)
    p = json.loads(row["payload_canonical"])
    assert set(p) == {"contract_version", "query", "gates", "track_b"} and p["contract_version"] == "2.1-test"
    assert p["query"] == {"composition": COMPOSITION, "anneal_time_h": 24, "anneal_temp_K": 1273, "field_T": 2}
    assert p["gates"] == {"gate1_verdict": "g1", "gate2_tier": "t2", "gate3_mode": "m3", "gate3_verdict": "v3", "gate3_calphad_run_id": 41}
    assert p["track_b"] == json.loads(F.canonicalize(track_b()))                 # the full output, provenance included
    assert "provenance" in p["track_b"] and "rule_file_sha256" in p["track_b"]["provenance"]
    text = row["payload_canonical"]
    assert not re.search(r"\d{4}-\d{2}-\d{2}", text) and not re.search(r"\d{2}:\d{2}", text)

    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)
    assert not {k.lower() for k in keys(p)} & {"timestamp", "created", "created_at", "frozen_at", "generated", "date", "datetime"}
    assert "created_at" not in row and "id" not in row                           # the freeze time is the database's alone


def test_the_row_has_the_twenty_insertable_columns_in_table_order():
    row = row_for()
    assert tuple(row) == F.INSERT_COLUMNS and len(F.INSERT_COLUMNS) == 20
    assert row["payload_sha256"] == hashlib.sha256(row["payload_canonical"].encode("utf-8")).hexdigest()
    assert json.loads(row["payload_json"]) == json.loads(row["payload_canonical"])
    assert json.loads(row["composition_at_frac"]) == FRACTIONS


def test_contract_version_is_required_without_a_default_and_must_not_be_blank():
    with pytest.raises(TypeError):
        F.freeze_record("LaFe13Si2", COMPOSITION, track_b())                     # contract_version missing
    with pytest.raises(TypeError):
        F.assemble_row(formula_input="x", composition_at_frac=FRACTIONS, composition=COMPOSITION, track_b=track_b())
    for bad in ("", " ", "\t", "  \n", None, 2.1):
        with pytest.raises(ValueError, match="contract_version"):
            row_for(contract_version=bad)
    assert row_for(contract_version="1.1")["contract_version"] == "1.1"


def test_the_other_arguments_are_checked():
    with pytest.raises(ValueError, match="formula_input"):
        row_for(formula_input="  ")
    with pytest.raises(TypeError):
        row_for(is_retrospective="yes")
    with pytest.raises(TypeError):
        row_for(gate3_calphad_run_id=True)
    with pytest.raises(TypeError):
        row_for(gate3_calphad_run_id="41")
    with pytest.raises(TypeError):
        row_for(gate1_verdict=3)
    with pytest.raises(ValueError, match="NaN"):
        row_for(field_T=float("nan"))                                            # a missing field is None, not NaN
    assert row_for(is_retrospective=True, ledger_entry_id="L-1", system_key="La-Fe-Si", notes="n")["is_retrospective"] is True


# ---------------------------------------------------------------------------------------------- 3: the ONE mapping
def test_the_mapping_reads_the_five_paths_of_the_scope():
    out = track_b("in_family", tc=312.345678912345, ds=4.2, field=2.0, distance=0.0123456789123)
    assert F.columns_from_track_b(out) == {"gate4_domain_status": "in_family", "gate4_nn_distance": 0.012345679,
                                           "gate4_pred_tc_k": 312.345678912, "gate4_pred_abs_ds_j_kg_k": 4.2, "gate4_field_t": 2.0}
    assert tuple(F.columns_from_track_b(out)) == F.GATE4_COLUMNS


def test_the_columns_equal_the_values_in_the_payload_text():
    row = row_for("borderline_domain")
    p = json.loads(row["payload_json"])["track_b"]
    assert row["gate4_domain_status"] == p["domain"]["status"] == "borderline_domain"
    assert row["gate4_nn_distance"] == p["domain"]["distance"]
    assert row["gate4_pred_tc_k"] == p["predictions"]["Tc"]["primary"]["value"]
    assert row["gate4_pred_abs_ds_j_kg_k"] == p["predictions"]["dS"]["primary"]["value"]
    assert row["gate4_field_t"] == p["predictions"]["dS"]["field_T"]


@pytest.mark.parametrize("status", ["in_family", "borderline_domain"])
def test_in_domain_statuses_carry_all_five_values(status):
    cols = F.columns_from_track_b(track_b(status))
    assert all(cols[c] is not None for c in F.GATE4_COLUMNS) and cols["gate4_domain_status"] == status


def test_out_of_domain_has_the_distance_and_no_prediction_columns():
    cols = F.columns_from_track_b(track_b("out_of_domain", distance=0.31))
    assert cols == {"gate4_domain_status": "out_of_domain", "gate4_nn_distance": 0.31, "gate4_pred_tc_k": None,
                    "gate4_pred_abs_ds_j_kg_k": None, "gate4_field_t": None}


def test_not_run_has_no_numbers_at_all():
    cols = F.columns_from_track_b(track_b("not_run"))
    assert cols == {"gate4_domain_status": "not_run", "gate4_nn_distance": None, "gate4_pred_tc_k": None,
                    "gate4_pred_abs_ds_j_kg_k": None, "gate4_field_t": None}


def test_without_a_valid_field_ds_and_field_are_both_none_and_tc_is_kept():
    cols = F.columns_from_track_b(track_b("in_family", field=None))
    assert cols["gate4_pred_tc_k"] == 312.345678912
    assert cols["gate4_pred_abs_ds_j_kg_k"] is None and cols["gate4_field_t"] is None


def test_numpy_numbers_in_the_output_are_accepted_and_equal_the_python_ones():
    out = track_b("in_family")
    out["predictions"]["Tc"]["primary"]["value"] = np.float64(312.345678912345)
    out["predictions"]["dS"]["field_T"] = np.float32(2.0)
    out["domain"]["distance"] = np.float64(0.0123456789123)
    assert F.columns_from_track_b(out) == F.columns_from_track_b(track_b("in_family"))


def _mutated(status, edit):
    out = track_b(status)
    edit(out)
    return out


@pytest.mark.parametrize("status, edit, why", [
    ("out_of_domain", lambda o: o.update(predictions=track_b("in_family")["predictions"]), "out_of_domain with predictions"),
    ("not_run", lambda o: o.update(predictions=track_b("in_family")["predictions"]), "not_run with predictions"),
    ("out_of_domain", lambda o: o["predictions"].update(Tc={"primary": {"value": 1.0}}), "withheld dict plus a Tc"),
    ("not_run", lambda o: o["domain"].update(distance=0.2), "not_run with a distance"),
    ("in_family", lambda o: o.update(predictions={"withheld": "x"}), "in_family but withheld"),
    ("borderline_domain", lambda o: o.update(predictions=None), "no predictions at all"),
    ("in_family", lambda o: o["predictions"].pop("dS"), "dS block missing"),
    ("in_family", lambda o: o["predictions"].pop("Tc"), "Tc block missing"),
    ("in_family", lambda o: o["predictions"]["Tc"]["primary"].update(value=None), "Tc without a value"),
    ("in_family", lambda o: o["predictions"]["Tc"].update(primary=None), "Tc without primary"),
    ("in_family", lambda o: o["predictions"]["dS"].update(field_T=None), "dS prediction without a field"),
    ("in_family", lambda o: o["predictions"]["dS"].update(primary=None), "a field without a dS prediction"),
    ("in_family", lambda o: o["predictions"]["dS"].update(field_T=0.0), "field zero"),
    ("in_family", lambda o: o["predictions"]["dS"].update(field_T=-1.0), "field negative"),
    ("in_family", lambda o: o["predictions"]["dS"]["primary"].update(value=float("nan")), "NaN value"),
    ("in_family", lambda o: o["predictions"]["Tc"]["primary"].update(value=True), "boolean value"),
    ("in_family", lambda o: o["domain"].update(distance=None), "in_family without a distance"),
    ("in_family", lambda o: o["domain"].update(distance=1.5), "distance above 1"),
    ("in_family", lambda o: o["domain"].update(distance=-0.1), "negative distance"),
    ("in_family", lambda o: o["domain"].update(status="almost_in_family"), "unknown status"),
    ("in_family", lambda o: o["domain"].update(status=None), "no status"),
    ("in_family", lambda o: o.update(domain=None), "no domain block"),
])
def test_a_self_contradicting_track_b_output_raises_and_nothing_is_guessed(status, edit, why):
    with pytest.raises(ValueError):
        F.columns_from_track_b(_mutated(status, edit))
    with pytest.raises(ValueError):
        F.assemble_row(contract_version="2.1-test", formula_input="x", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                       track_b=_mutated(status, edit))


def test_a_ds_prediction_without_its_field_or_the_reverse_is_refused_by_the_pairing_rule_itself():
    for edit in (lambda o: o["predictions"]["dS"].update(field_T=None), lambda o: o["predictions"]["dS"].update(primary=None)):
        with pytest.raises(ValueError, match="without a field_T, or a field_T without a prediction"):
            F.columns_from_track_b(_mutated("in_family", edit))


def test_the_mapping_does_not_change_its_input():
    out = track_b("in_family")
    before = copy.deepcopy(out)
    F.columns_from_track_b(out)
    row_for()
    assert out == before


# ---------------------------------------------------------------------------------------------- 4: composition_at_frac
def _converter(table):
    return lambda composition: table


def test_the_fractions_come_from_the_converter_rounded_with_zero_entries_dropped():
    conv = _converter(({"La": 1 / 3, "Fe": 2 / 3 - 1e-12, "Si": 0.0, "Ni": 1e-12}, None))
    out = F.composition_to_fractions({"La": 1}, "in_family", conv)
    assert out == {"La": 0.333333333, "Fe": 0.666666667}
    assert F.composition_to_fractions({"Fe": 1}, "in_family", _converter(({"Fe": 1.0, "La": 0.0}, None))) == {"Fe": 1}


def test_not_run_builds_the_fractions_from_the_input_as_typed_when_it_can():
    none = lambda c: (None, "unsupported element(s): Xx")                         # noqa: E731
    assert F.composition_to_fractions({"Xx": 3, "Fe": 1}, "not_run", none) == {"Xx": 0.75, "Fe": 0.25}
    assert F.composition_to_fractions({"Xx": 3, " Fe ": 1.0, "La": 0}, "not_run", none) == {"Xx": 0.75, "Fe": 0.25}
    assert F.composition_to_fractions({"H": 1.0}, "not_run", none) == {"H": 1}
    assert F.composition_to_fractions({np.str_("Xx"): np.float64(2.0), "Fe": np.int64(2)}, "not_run", none) == {"Xx": 0.5, "Fe": 0.5}


@pytest.mark.parametrize("composition", [{}, None, "Fe", {"Fe": 0.0}, {"Fe": -1.0, "La": 2.0}, {"Fe": float("nan"), "La": 1.0},
                                         {"Fe": float("inf")}, {"Fe": "10"}, {"Fe": True}, {"": 1.0}, {1: 1.0}, [("Fe", 1)]])
def test_not_run_with_an_input_that_cannot_be_normalised_raises(composition):
    with pytest.raises(ValueError):
        F.composition_to_fractions(composition, "not_run", lambda c: (None, "bad input"))


def test_a_status_that_contradicts_the_conversion_raises():
    with pytest.raises(ValueError, match="in_family"):
        F.composition_to_fractions({"Xx": 1}, "in_family", lambda c: (None, "unsupported"))
    with pytest.raises(ValueError, match="out_of_domain"):
        F.composition_to_fractions({"Xx": 1}, "out_of_domain", lambda c: (None, "unsupported"))
    with pytest.raises(ValueError, match="not_run"):
        F.composition_to_fractions({"Fe": 1}, "not_run", _converter(({"Fe": 1.0}, None)))


def test_the_status_constants_are_the_four_domain_statuses():
    assert F.STATUSES == ("in_family", "borderline_domain", "out_of_domain", "not_run")
    assert F.WITH_NUMBERS == ("in_family", "borderline_domain")


# ---------------------------------------------------------------------------------------------- 5: validate_row mirrors every CHECK
def _break(row, **changes):
    broken = dict(row)
    broken.update(changes)
    return broken


def test_a_valid_row_of_every_status_passes_the_mirror():
    for status in F.STATUSES:
        F.validate_row(row_for(status))
    F.validate_row(row_for("in_family", track_b=track_b("in_family", field=None)))


BREAKAGES = [                                     # (name of the CHECK that must fail, the broken row)
    ("funnel_predictions_numbers_only_in_domain", lambda r: _break(r, gate4_domain_status="out_of_domain")),
    ("funnel_predictions_numbers_only_in_domain", lambda r: _break(r, gate4_domain_status="not_run")),
    ("funnel_predictions_numbers_only_in_domain", lambda r: _break(r, gate4_domain_status="out_of_domain", gate4_pred_abs_ds_j_kg_k=None,
                                                                   gate4_field_t=None)),         # a Tc alone is enough to violate
    ("funnel_predictions_field_paired_with_ds", lambda r: _break(r, gate4_pred_abs_ds_j_kg_k=None)),           # a field without |dS|
    ("funnel_predictions_field_paired_with_ds", lambda r: _break(r, gate4_field_t=None)),                      # |dS| without a field
    ("funnel_predictions_field_positive", lambda r: _break(r, gate4_field_t=0.0)),
    ("funnel_predictions_field_positive", lambda r: _break(r, gate4_field_t=-2.0)),
    ("funnel_predictions_contract_version_not_blank", lambda r: _break(r, contract_version="")),
    ("funnel_predictions_contract_version_not_blank", lambda r: _break(r, contract_version="   ")),
    ("funnel_predictions_contract_version_not_blank", lambda r: _break(r, contract_version=None)),
    ("funnel_predictions_gate4_domain_status_valid", lambda r: _break(r, gate4_domain_status="almost")),
    ("funnel_predictions_gate4_domain_status_valid", lambda r: _break(r, gate4_domain_status=None)),
    ("funnel_predictions_payload_sha256_matches", lambda r: _break(r, payload_sha256="0" * 64)),               # wrong hash
    ("funnel_predictions_payload_sha256_matches", lambda r: _break(r, payload_sha256=r["payload_sha256"].upper())),
    ("funnel_predictions_payload_sha256_matches", lambda r: _break(r, payload_sha256=r["payload_sha256"][:-1])),
    ("funnel_predictions_payload_sha256_matches", lambda r: _break(r, payload_canonical=r["payload_canonical"] + " ")),
    ("funnel_predictions_payload_json_matches", lambda r: _break(r, payload_json='{"contract_version":"other"}')),
    ("funnel_predictions_payload_json_matches", lambda r: _break(r, payload_json="not json")),
]


@pytest.mark.parametrize("check, make", BREAKAGES)
def test_each_check_is_mirrored_and_caught(check, make):
    base = row_for("in_family")
    with pytest.raises(ValueError) as err:
        F.validate_row(make(base))
    assert check in str(err.value)


def test_validate_row_needs_exactly_the_columns_in_order():
    row = row_for()
    with pytest.raises(ValueError, match="exactly the columns"):
        F.validate_row({k: v for k, v in row.items() if k != "notes"})
    with pytest.raises(ValueError, match="exactly the columns"):
        F.validate_row({**row, "id": 1})
    with pytest.raises(ValueError, match="exactly the columns"):
        F.validate_row(dict(reversed(list(row.items()))))


def test_the_sql_btrim_only_strips_spaces_so_the_mirror_does_too():
    row = row_for()
    F.validate_row(_break(row, contract_version="\t"))                           # length(btrim('\t')) = 1: the SQL check passes
    with pytest.raises(ValueError, match="contract_version"):
        row_for(contract_version="\t")                                           # freeze_record itself is stricter: any blank is refused


def test_insert_statement_has_one_placeholder_per_column_and_casts_the_jsonb_columns():
    row = row_for()
    sql, params = F.insert_statement(row)
    assert sql.count("%s") == 20 and sql.endswith("RETURNING id") and sql.count("%s::jsonb") == 2
    assert params == tuple(row[c] for c in F.INSERT_COLUMNS) and len(params) == 20
    cols = re.search(r"\((.*?)\) VALUES", sql).group(1).split(", ")
    assert tuple(cols) == F.INSERT_COLUMNS and "created_at" not in cols and "id" not in cols
    marks = re.search(r"VALUES \((.*)\) RETURNING", sql).group(1).split(", ")
    assert [m.endswith("::jsonb") for m in marks] == [c in ("composition_at_frac", "payload_json") for c in F.INSERT_COLUMNS]
    with pytest.raises(ValueError):
        F.insert_statement(_break(row, payload_sha256="0" * 64))                 # a broken row is never turned into an INSERT


# ---------------------------------------------------------------------------------------------- 6: static checks of the SQL file
def _statements():
    body = "\n".join(l for l in SQL.splitlines() if not l.lstrip().startswith("--"))
    return [re.sub(r"\s+", " ", s).strip() for s in re.split(r";\s*(?:\n|$)", body) if s.strip()]


def _create_table_body(name):
    m = re.search(rf"CREATE TABLE IF NOT EXISTS {name} \((.*?)\n\);", SQL, re.S)
    assert m, name
    return m.group(1)


def test_the_file_starts_with_the_search_path_line_and_has_no_percent_sign():
    assert SQL.splitlines()[0] == "SET search_path TO alloy_lab;"
    assert SQL.count("SET search_path") == 1
    assert "%" not in SQL                                                          # a client that formats parameters would misread it


def test_the_file_touches_no_existing_object():
    assert "literature_checks" not in SQL.lower()
    for forbidden in (r"\bALTER\s+TABLE", r"\bDROP\s+(TABLE|VIEW|SCHEMA|FUNCTION|INDEX|COLUMN)", r"\bINSERT\b", r"\bDELETE\s+FROM",
                      r"\bUPDATE\s+\w+\s+SET", r"\bCREATE\s+SCHEMA", r"\bGRANT\b", r"\bREVOKE\b", r"\bCREATE\s+EXTENSION"):
        assert not re.search(forbidden, SQL, re.I), forbidden
    created = set(re.findall(r"CREATE (?:OR REPLACE )?(?:UNIQUE )?(?:TABLE|VIEW|INDEX|FUNCTION|TRIGGER)(?: IF NOT EXISTS)? (\w+)", SQL))
    assert created == {"funnel_predictions", "funnel_outcomes", "v_funnel_outcomes", "v_funnel_pending", "funnel_refuse_change",
                       "idx_funnel_predictions_payload_sha256", "idx_funnel_predictions_created_at", "idx_funnel_outcomes_prediction_id",
                       "trg_funnel_predictions_immutable", "trg_funnel_predictions_no_truncate",
                       "trg_funnel_outcomes_immutable", "trg_funnel_outcomes_no_truncate"}
    earlier = ""
    for path in sorted(STAGE5.glob("0[0-1][0-9]_*.sql")):
        if path != SQL_PATH:
            earlier += path.read_text(encoding="utf-8")
    for name in created:
        assert not re.search(rf"\b{name}\b", earlier), f"{name} already appears in an earlier migration"
    assert not re.search(r"REFERENCES\s+(?!funnel_predictions)", SQL)               # no other foreign key (samples, runs, ledger)


def test_the_file_is_safe_to_run_twice():
    for stmt in _statements():
        if stmt.startswith("CREATE TABLE"):
            assert stmt.startswith("CREATE TABLE IF NOT EXISTS "), stmt[:60]
        elif stmt.startswith("CREATE INDEX"):
            assert stmt.startswith("CREATE INDEX IF NOT EXISTS "), stmt[:60]
        elif stmt.startswith("CREATE VIEW") or stmt.startswith("CREATE FUNCTION"):
            pytest.fail("a plain CREATE VIEW or CREATE FUNCTION is not safe to run twice: " + stmt[:60])
    for name, table in re.findall(r"CREATE TRIGGER (\w+) .*? ON (\w+)", " ".join(_statements())):
        assert f"DROP TRIGGER IF EXISTS {name} ON {table};" in SQL                 # dropped first, so the file can run again
        assert SQL.index(f"DROP TRIGGER IF EXISTS {name} ON {table};") < SQL.index(f"CREATE TRIGGER {name}")
    assert "CREATE OR REPLACE VIEW v_funnel_outcomes" in SQL and "CREATE OR REPLACE VIEW v_funnel_pending" in SQL
    assert "CREATE OR REPLACE FUNCTION funnel_refuse_change" in SQL


EXPECTED_COLUMNS = [
    ("id", "SERIAL PRIMARY KEY"), ("created_at", "TIMESTAMPTZ NOT NULL DEFAULT now()"), ("contract_version", "TEXT NOT NULL"),
    ("is_retrospective", "BOOLEAN NOT NULL DEFAULT false"), ("ledger_entry_id", "TEXT"), ("formula_input", "TEXT NOT NULL"),
    ("system_key", "TEXT"), ("composition_at_frac", "JSONB NOT NULL"), ("gate1_verdict", "TEXT"), ("gate2_tier", "TEXT"),
    ("gate3_mode", "TEXT"), ("gate3_verdict", "TEXT"), ("gate3_calphad_run_id", "INTEGER"),
    ("gate4_domain_status", "TEXT NOT NULL"), ("gate4_nn_distance", "DOUBLE PRECISION"), ("gate4_pred_tc_k", "DOUBLE PRECISION"),
    ("gate4_pred_abs_ds_j_kg_k", "DOUBLE PRECISION"), ("gate4_field_t", "DOUBLE PRECISION"), ("payload_canonical", "TEXT NOT NULL"),
    ("payload_json", "JSONB NOT NULL"), ("payload_sha256", "TEXT NOT NULL"), ("notes", "TEXT"),
]


def _columns(table):
    cols = []
    for line in _create_table_body(table).split("CONSTRAINT")[0].splitlines():
        line = line.strip().rstrip(",")
        if line and not line.startswith("CONSTRAINT") and not line.startswith("CHECK") and not line.startswith("--"):
            name, rest = line.split(None, 1)
            cols.append((name, re.sub(r"\s+", " ", rest)))
    return cols


def test_funnel_predictions_has_the_22_columns_in_order_with_types_nulls_and_defaults():
    assert _columns("funnel_predictions") == EXPECTED_COLUMNS and len(EXPECTED_COLUMNS) == 22
    assert tuple(c for c, _ in EXPECTED_COLUMNS if c not in ("id", "created_at")) == F.INSERT_COLUMNS


def test_funnel_outcomes_has_its_nine_columns_and_the_foreign_key():
    assert _columns("funnel_outcomes") == [
        ("id", "SERIAL PRIMARY KEY"), ("created_at", "TIMESTAMPTZ NOT NULL DEFAULT now()"),
        ("prediction_id", "INTEGER NOT NULL REFERENCES funnel_predictions(id)"), ("measured_composition_frac", "JSONB"),
        ("measured_tc_k", "DOUBLE PRECISION"), ("measured_abs_ds_j_kg_k", "DOUBLE PRECISION"), ("measured_field_t", "DOUBLE PRECISION"),
        ("source", "TEXT NOT NULL"), ("notes", "TEXT")]


def test_units_are_in_the_column_names_and_no_liquid_fraction_field_exists():
    for name, _ in _columns("funnel_predictions") + _columns("funnel_outcomes"):
        assert "liquid" not in name and "frac" not in name.replace("composition_at_frac", "").replace("measured_composition_frac", "")
    numeric = [n for n, t in _columns("funnel_predictions") + _columns("funnel_outcomes") if t.startswith("DOUBLE")]
    assert all(n.endswith(("_k", "_j_kg_k", "_t", "_distance")) for n in numeric), numeric
    assert "liquid" not in SQL.lower() and not any("liquid" in c for c in F.INSERT_COLUMNS)


def _constraints(table):
    return {n: re.sub(r"\s+", " ", e).strip() for n, e in re.findall(
        r"CONSTRAINT (\w+)\s+CHECK \((.*?)\)(?:,\n|\n\))", _create_table_body(table) + "\n)", re.S)}


EXPECTED_CHECKS = {
    "funnel_predictions_contract_version_not_blank": "length(btrim(contract_version)) > 0",
    "funnel_predictions_gate4_domain_status_valid":
        "gate4_domain_status IN ('in_family', 'borderline_domain', 'out_of_domain', 'not_run')",
    "funnel_predictions_numbers_only_in_domain":
        "(gate4_domain_status IN ('in_family', 'borderline_domain')) OR (gate4_pred_tc_k IS NULL AND gate4_pred_abs_ds_j_kg_k IS NULL "
        "AND gate4_field_t IS NULL)",
    "funnel_predictions_field_paired_with_ds": "(gate4_pred_abs_ds_j_kg_k IS NULL) = (gate4_field_t IS NULL)",
    "funnel_predictions_field_positive": "gate4_field_t IS NULL OR gate4_field_t > 0",
    "funnel_predictions_payload_sha256_matches": "payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex')",
    "funnel_predictions_payload_json_matches": "payload_json = payload_canonical::jsonb",
}


def test_the_checks_are_exactly_those_of_the_scope_in_positive_form():
    found = _constraints("funnel_predictions")
    assert found == EXPECTED_CHECKS
    assert set(found) == set(F.CHECK_NAMES)                                        # the Python mirror covers every SQL check
    assert _constraints("funnel_outcomes") == {
        "funnel_outcomes_field_paired_with_ds": "(measured_abs_ds_j_kg_k IS NULL) = (measured_field_t IS NULL)",
        "funnel_outcomes_field_positive": "measured_field_t IS NULL OR measured_field_t > 0"}
    assert not re.search(r"\bNOT\s*\(|<>|!=", "".join(found.values()))               # positive form: no negated condition


def test_no_value_list_for_gate1_to_gate3_in_sql_and_the_four_statuses_are_named():
    for expr in _constraints("funnel_predictions").values():
        assert not re.search(r"gate[123]_", expr)
    assert not re.search(r"gate[123]_\w+\s+(NOT\s+)?IN\s*\(", SQL, re.I) and not re.search(r"gate[123]_\w+\s*=\s*'", SQL)
    assert "'in_family', 'borderline_domain', 'out_of_domain', 'not_run'" in SQL


def test_the_hash_is_only_verified_in_sql_never_computed_and_never_taken_from_jsonb():
    assert SQL.count("sha256(") == 1 and "encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex')" in SQL
    for forbidden in (r"\bmd5\s*\(", r"\bdigest\s*\(", r"sha(224|384|512)\s*\(", r"hashtext", r"sha256\s*\(\s*payload_json",
                      r"sha256\s*\([^)]*::\s*(text|bytea)", r"payload_json\s*::\s*text", r"jsonb_\w+\s*\(\s*payload"):
        assert not re.search(forbidden, SQL, re.I), forbidden
    assert not re.search(r"DEFAULT[^,\n]*(sha256|encode)", SQL)                     # the hash is never a default or generated column
    assert not re.search(r"GENERATED", SQL, re.I)
    assert not re.search(r"BEFORE INSERT", SQL, re.I)                              # no trigger that could fill the hash in


def test_no_unique_constraint_and_the_hash_has_a_plain_index():
    assert not re.search(r"\bUNIQUE\b", SQL, re.I)
    assert "CREATE INDEX IF NOT EXISTS idx_funnel_predictions_payload_sha256 ON funnel_predictions(payload_sha256);" in SQL
    assert not re.search(r"PRIMARY KEY\s*\([^)]*payload_sha256", SQL) and not re.search(r"EXCLUDE\b", SQL)


def test_immutability_triggers_cover_update_delete_and_truncate_on_both_tables():
    text = " ".join(_statements())
    for table, stem in (("funnel_predictions", "trg_funnel_predictions"), ("funnel_outcomes", "trg_funnel_outcomes")):
        assert (f"CREATE TRIGGER {stem}_immutable BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW "
                "EXECUTE FUNCTION funnel_refuse_change()") in text
        assert (f"CREATE TRIGGER {stem}_no_truncate BEFORE TRUNCATE ON {table} FOR EACH STATEMENT "
                "EXECUTE FUNCTION funnel_refuse_change()") in text
    fn = re.search(r"CREATE OR REPLACE FUNCTION funnel_refuse_change\(\).*?\$\$;", SQL, re.S).group(0)
    assert "RAISE EXCEPTION" in fn and "restrict_violation" in fn and not re.search(r"\bRETURN\b", fn)      # it can only refuse
    assert "RETURNS trigger" in fn


def test_views_are_defined_with_the_agreed_columns_and_rules():
    outcomes = re.search(r"CREATE OR REPLACE VIEW v_funnel_outcomes AS(.*?);\n", SQL, re.S).group(1)
    final = outcomes[outcomes.rindex("SELECT j."):]
    for col in ("outcome_id", "prediction_id", "gate4_domain_status", "gate4_pred_tc_k", "measured_tc_k", "tc_error_k", "ds_field_match",
                "abs_ds_error_j_kg_k", "composition_drift"):
        assert re.search(rf"\b{col}\b", final), col
    assert "j.gate4_pred_tc_k - j.measured_tc_k AS tc_error_k" in final
    assert "CASE WHEN j.ds_field_match" in final and "<= 0.000001" in outcomes
    assert "0.5 * sum(abs(coalesce(a.v, 0) - coalesce(b.v, 0)))" in final and "FULL JOIN" in final
    pending = re.search(r"CREATE OR REPLACE VIEW v_funnel_pending AS(.*?);\n", SQL + "\n", re.S).group(1)
    assert "NOT EXISTS (SELECT 1 FROM funnel_outcomes o WHERE o.prediction_id = p.id)" in pending


def test_static_sql_has_no_other_schema_or_database_reference():
    assert not re.search(r"\b(alloy_lab|public|postgres)\.", SQL)
    assert len(re.findall(r"alloy_lab", SQL)) == 1                                 # only the first line names the schema


# ---------------------------------------------------------------------------------------------- 7: with a real Track B output
@pytest.fixture(scope="module")
def real():
    pytest.importorskip("sklearn")
    import track_b_predict as T
    from test_track_b_predict import QUERY, synthetic_nims
    return T, QUERY, T.prepare(synthetic_nims())


def _with_cutoffs(T, ctx, p95, p99):
    other = copy.copy(ctx)
    other.domain = copy.copy(ctx.domain)
    other.domain.p95, other.domain.p99 = p95, p99
    return other


def test_the_status_constants_equal_those_of_track_b_predict(real):
    T, _, _ = real
    assert (F.IN_FAMILY, F.BORDERLINE, F.OUT_OF_DOMAIN, F.NOT_RUN) == (T.IN_FAMILY, T.BORDERLINE, T.OUT_OF_DOMAIN, T.NOT_RUN)


def test_the_hand_built_output_has_the_keys_of_the_real_one(real):
    T, query, ctx = real
    out = T.predict(ctx, query, field_T=2.0)
    hand = track_b("in_family")
    assert set(out) == set(hand) and set(out["domain"]) == set(hand["domain"]) and set(out["provenance"]) == set(hand["provenance"])
    assert set(out["predictions"]) == set(hand["predictions"]) and set(out["predictions"]["dS"]) == set(hand["predictions"]["dS"])
    assert set(out["predictions"]["Tc"]) == set(hand["predictions"]["Tc"])
    nofield = T.predict(ctx, query, field_T=None)
    assert set(nofield["predictions"]["dS"]) == set(track_b("in_family", field=None)["predictions"]["dS"])
    nr = T.predict(ctx, {}, field_T=2.0)
    assert set(nr) == set(track_b("not_run")) and set(nr["domain"]) == set(track_b("not_run")["domain"])
    assert set(nr["predictions"]) == set(track_b("not_run")["predictions"]) == {"withheld"}


def _real_outputs(real):
    T, query, ctx = real
    d = T.predict(ctx, query, field_T=2.0)["domain"]["distance"]
    down = float(np.nextafter(d, 0.0))
    return {"in_family": (T.predict(_with_cutoffs(T, ctx, d, d + 1), query, field_T=2.0), query),
            "borderline_domain": (T.predict(_with_cutoffs(T, ctx, down, d), query, field_T=2.0), query),
            "out_of_domain": (T.predict(_with_cutoffs(T, ctx, down, down), query, field_T=2.0), query),
            "not_run": (T.predict(ctx, {"Xx": 3, "Fe": 10}, field_T=2.0), {"Xx": 3, "Fe": 10})}


def test_freezing_real_outputs_of_the_four_statuses(real):
    for status, (out, composition) in _real_outputs(real).items():
        row = F.freeze_record("2.1-test", "typed formula", composition, out, field_T=2.0, anneal_time_h=24.0, anneal_temp_K=1273.0)
        assert row["gate4_domain_status"] == status
        F.validate_row(row)
        p = json.loads(row["payload_json"])
        assert p["track_b"] == json.loads(F.canonicalize(out)) and p["query"]["composition"] == json.loads(F.canonicalize(composition))
        fractions = json.loads(row["composition_at_frac"])
        assert abs(math.fsum(fractions.values()) - 1.0) < 1e-7 and all(v > 0 for v in fractions.values())
        if status in ("in_family", "borderline_domain"):
            assert row["gate4_pred_tc_k"] == round(out["predictions"]["Tc"]["primary"]["value"], 9)
            assert row["gate4_pred_abs_ds_j_kg_k"] == round(out["predictions"]["dS"]["primary"]["value"], 9)
            assert row["gate4_field_t"] == 2.0
        else:
            assert row["gate4_pred_tc_k"] is None and row["gate4_pred_abs_ds_j_kg_k"] is None and row["gate4_field_t"] is None
    out_row = F.freeze_record("2.1-test", "typed formula", {"Xx": 3, "Fe": 10}, _real_outputs(real)["not_run"][0])
    assert json.loads(out_row["composition_at_frac"]) == {"Xx": 0.230769231, "Fe": 0.769230769}      # built from the input as typed


def test_fractions_equal_the_converter_of_track_b_and_a_real_no_field_keeps_tc(real):
    T, query, ctx = real
    x, _ = T.query_to_true_fractions(query)
    row = F.freeze_record("2.1-test", "typed formula", query, T.predict(ctx, query, field_T=None))
    assert json.loads(row["composition_at_frac"]) == {k: round(v, 9) for k, v in x.items() if round(v, 9) != 0}
    assert row["gate4_pred_tc_k"] is not None and row["gate4_pred_abs_ds_j_kg_k"] is None and row["gate4_field_t"] is None


def test_two_independent_real_predictions_freeze_to_the_same_hash(real):
    T, query, ctx = real
    rows = [F.freeze_record("2.1-test", "typed formula", dict(query), T.predict(ctx, query, anneal_time_h=24.0, anneal_temp_K=1273.0,
                                                                              field_T=2.0),
                            anneal_time_h=24.0, anneal_temp_K=1273.0, field_T=2.0) for _ in range(2)]
    assert rows[0]["payload_sha256"] == rows[1]["payload_sha256"] and rows[0]["payload_canonical"] == rows[1]["payload_canonical"]
    other = F.freeze_record("2.1-test", "typed formula", dict(query), T.predict(ctx, query, field_T=2.0), field_T=2.0)
    assert other["payload_sha256"] != rows[0]["payload_sha256"]                    # a different query gives a different hash


def test_a_real_not_run_output_with_an_unbuildable_composition_raises(real):
    T, _, ctx = real
    for composition in ({}, {"Fe": -1.0, "La": 2.0}, {"Fe": float("nan"), "La": 1.0}, {"Fe": "10"}):
        out = T.predict(ctx, composition, field_T=2.0)
        assert out["domain"]["status"] == "not_run"
        with pytest.raises(ValueError):
            F.freeze_record("2.1-test", "typed formula", composition, out)
