"""Step B3a: Gate 3 routing (funnel_routing.py), its frozen rule text, and the additive gate3_routing argument of funnel_freeze.py.

Pure Python (standard library plus numpy for scalar checks). The tests that need a real converter of Track B skip without scikit-learn.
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
import funnel_routing as R
from test_funnel_freeze import COMPOSITION, row_for, track_b

STAGE5 = Path(__file__).resolve().parents[1]
RULE_SHA256 = "2642d29c58c31bafd057a8446d8456269771abc374924a69621f1019d53b1960"      # the frozen rule text


def route(**amounts):
    return R.route_gate3(amounts)


def reason(result):
    return result["reason"]


# ---------------------------------------------------------------------------------------------- the output shape
def test_output_has_exactly_the_keys_of_the_scope_and_plain_values():
    out = route(Nd=11.76, Fe=82.35, B=5.88)
    assert list(out) == ["rule_version", "gate3_mode", "reason", "parent_ternary_composition", "removed_dopants",
                         "total_dopant_at_frac", "host_count", "limits"]
    assert out["rule_version"] == "funnel_routing_rule_v1" == R.RULE_VERSION
    assert out["limits"] == {"dopant_below": 0.03, "total_dopant_below": 0.05}
    assert R.MODES == ("exact_ternary", "parent_ternary_doped", "not_applicable")
    assert R.REASONS == ("invalid_composition", "quaternary_or_higher", "total_dopant_exceeds_limit", "doped_binary", "binary_or_fewer")


def test_every_output_is_canonical_json_safe_and_free_of_timestamps():
    cases = [{"Nd": 11.76, "Fe": 82.35, "B": 5.88}, {"La": 7, "Fe": 80, "Si": 12.5, "Cr": 0.5}, {"Fe": 1}, {}, {"Fe": -1},
             {"La": 1, "Fe": 13, "Si": 2, "H": 3.6}, {"A": 30, "B": 30, "C": 30, "D": 10}, {"Fe": 50, "Co": 49, "Ni": 1},
             {"Fe": np.float64(90), "Co": np.int64(5), "Ni": np.float32(5)}]
    for composition in cases:
        text = F.canonicalize(R.route_gate3(composition))
        assert json.loads(text) == json.loads(F.canonicalize(json.loads(text)))
        assert not re.search(r"\d{4}-\d{2}-\d{2}", text) and "time" not in text.lower()


# ---------------------------------------------------------------------------------------------- the host / dopant boundary
def test_exactly_0_03_is_a_host():
    out = route(A=3, B=48.5, C=48.5)                      # A is exactly 0.03
    assert out["gate3_mode"] == "exact_ternary" and out["host_count"] == 3 and out["removed_dopants"] == {}


def test_just_below_0_03_is_a_dopant():
    out = route(A=2.99999, B=30, C=30, D=37.00001)        # A is 0.0299999 after normalisation
    assert out["gate3_mode"] == "parent_ternary_doped" and out["host_count"] == 3
    assert out["removed_dopants"]["A"] == pytest.approx(0.0299999, abs=1e-9) and out["removed_dopants"]["A"] < 0.03


@pytest.mark.parametrize("noise", [1e-12, -1e-12, 4e-10, -4e-10])
def test_float_noise_around_0_03_does_not_flip(noise):
    base = route(A=3, B=48.5, C=48.5)
    noisy = route(A=3 + noise, B=48.5, C=48.5)
    assert noisy == base and noisy["gate3_mode"] == "exact_ternary"
    low = route(A=2.9999, B=48.5, C=48.5005)             # a dopant by more than the 9-decimal noise stays a dopant
    assert "A" in low["removed_dopants"] and low["reason"] == "doped_binary"


def test_fractions_are_rounded_to_nine_decimals_before_the_comparison():
    out = route(A=2.99999999995, B=48.500000000025, C=48.500000000025)       # 0.0299999999995 rounds up to 0.03: a host
    assert out["gate3_mode"] == "exact_ternary"


# ---------------------------------------------------------------------------------------------- the cumulative cap
def test_total_dopant_exactly_0_05_is_not_applicable():
    out = route(A=45, B=45, C=5, D=2.5, E=2.5)            # two dopants of 0.025: total exactly 0.05
    assert out["gate3_mode"] == "not_applicable" and reason(out) == "total_dopant_exceeds_limit"
    assert out["total_dopant_at_frac"] == 0.05 and out["parent_ternary_composition"] is None
    assert out["removed_dopants"] == {"D": 0.025, "E": 0.025}                # filled although not applicable


def test_total_dopant_0_0499_is_applicable():
    out = route(A=45.005, B=45.005, C=5, D=2.495, E=2.495)                    # 0.0499 in total
    assert out["total_dopant_at_frac"] == pytest.approx(0.0499, abs=1e-9) and out["total_dopant_at_frac"] < 0.05
    assert out["gate3_mode"] == "parent_ternary_doped"


def test_three_dopants_of_2_5_at_percent_exceed_the_limit():
    out = route(A=30, B=30, C=32.5, D=2.5, E=2.5, F=2.5)
    assert out["gate3_mode"] == "not_applicable" and reason(out) == "total_dopant_exceeds_limit"
    assert out["total_dopant_at_frac"] == pytest.approx(0.075) and set(out["removed_dopants"]) == {"D", "E", "F"}
    assert out["host_count"] == 3


def test_one_dopant_of_2_5_at_percent_gives_a_parent_ternary_that_sums_to_one():
    out = route(A=30, B=30, C=37.5, D=2.5)
    assert out["gate3_mode"] == "parent_ternary_doped" and out["reason"] is None
    parent = out["parent_ternary_composition"]
    assert set(parent) == {"A", "B", "C"} and math.fsum(parent.values()) == pytest.approx(1.0, abs=1e-15)
    assert parent["A"] == pytest.approx(0.3 / 0.975) and parent["C"] == pytest.approx(0.375 / 0.975)
    assert out["removed_dopants"] == {"D": 0.025} and out["total_dopant_at_frac"] == 0.025 and out["host_count"] == 3


def test_the_parent_is_renormalised_so_its_sum_is_one_not_0_975():
    out = route(Fe=80, La=7.5, Si=10, Cr=2.5)
    assert math.fsum(out["parent_ternary_composition"].values()) == pytest.approx(1.0, abs=1e-15)
    assert out["parent_ternary_composition"]["Fe"] == pytest.approx(0.8 / 0.975)


# ---------------------------------------------------------------------------------------------- the other rules
def test_three_elements_with_one_trace_element_are_a_doped_binary():
    out = route(Fe=50, Co=49, Ni=1)
    assert out["gate3_mode"] == "not_applicable" and reason(out) == "doped_binary" and out["host_count"] == 2
    assert out["removed_dopants"] == {"Ni": 0.01} and out["total_dopant_at_frac"] == 0.01 and out["parent_ternary_composition"] is None


@pytest.mark.parametrize("composition", [{"Fe": 50, "Co": 50}, {"Fe": 100}, {"Fe": 7}, {"Fe": 60, "Co": 40, "Ni": 0}])
def test_binary_and_unary_are_binary_or_fewer(composition):
    out = R.route_gate3(composition)
    assert out["gate3_mode"] == "not_applicable" and reason(out) == "binary_or_fewer"
    assert out["removed_dopants"] == {} and out["total_dopant_at_frac"] == 0.0


def test_one_host_with_dopants_is_binary_or_fewer():
    out = route(Fe=98, Co=1, Ni=1)
    assert reason(out) == "binary_or_fewer" and out["host_count"] == 1 and out["removed_dopants"] == {}


def test_four_hosts_are_quaternary_or_higher_also_with_extra_dopants():
    assert reason(route(A=25, B=25, C=25, D=25)) == "quaternary_or_higher"
    out = route(A=24, B=24, C=24, D=24, E=2, F=2)
    assert reason(out) == "quaternary_or_higher" and out["host_count"] == 4 and out["removed_dopants"] == {}
    assert reason(route(A=20, B=20, C=20, D=20, E=20)) == "quaternary_or_higher"


def test_the_quaternary_check_comes_before_the_dopant_cap():
    out = route(A=22, B=22, C=22, D=22, E=4, F=4, G=4)                      # dopants sum 0.12 but four hosts: quaternary first
    assert reason(out) == "quaternary_or_higher"


def test_nd_fe_b_is_an_exact_ternary_because_b_is_5_88_at_percent():
    out = route(Nd=11.76, Fe=82.35, B=5.88)
    assert out["gate3_mode"] == "exact_ternary" and out["reason"] is None and out["host_count"] == 3
    assert math.fsum(out["parent_ternary_composition"].values()) == pytest.approx(1.0, abs=1e-15)
    assert out["removed_dopants"] == {} and out["total_dopant_at_frac"] == 0.0


def test_the_exact_ternary_parent_also_sums_to_one_when_the_rounded_fractions_do_not():
    out = route(A=1, B=1, C=1)                                  # 0.333333333 three times would sum to 0.999999999
    assert out["gate3_mode"] == "exact_ternary"
    assert math.fsum(out["parent_ternary_composition"].values()) == pytest.approx(1.0, abs=1e-15)


def test_la_fe_si_with_hydrogen():
    base = {"La": 7.1, "Fe": 80.0, "Si": 11.5}
    h36 = route(**base, H=3.6)                                                # H is 3.6 at.%: a fourth host
    assert reason(h36) == "quaternary_or_higher" and h36["host_count"] == 4
    h1 = route(**base, H=1.0)                                                 # 1 at.% H: a dopant of a ternary
    assert h1["gate3_mode"] == "parent_ternary_doped" and h1["removed_dopants"] == {"H": pytest.approx(1.0 / 99.6, abs=1e-9)}
    assert set(h1["parent_ternary_composition"]) == {"La", "Fe", "Si"}


@pytest.mark.parametrize("composition", [{}, None, "Fe", [("Fe", 1)], 5, {"Fe": -1.0, "La": 2.0}, {"Fe": float("nan")},
                                         {"Fe": float("inf")}, {"Fe": "10"}, {"Fe": None}, {"Fe": True}, {"Fe": 0}, {"Fe": 0.0, "La": 0},
                                         {"": 1.0}, {"  ": 1.0}, {1: 1.0}, {"Fe": 1e308, "La": 1e308}, {"Fe": [1]}, {"Fe": complex(1, 1)}])
def test_invalid_input_is_invalid_composition_and_never_an_exception(composition):
    out = R.route_gate3(composition)
    assert out["gate3_mode"] == "not_applicable" and reason(out) == "invalid_composition"
    assert out["parent_ternary_composition"] is None and out["removed_dopants"] == {} and out["host_count"] == 0
    F.canonicalize(out)


def test_amounts_of_zero_are_ignored():
    assert route(A=30, B=30, C=40, D=0, E=0.0) == route(A=30, B=30, C=40)
    assert route(A=30, B=30, C=40, D=0)["host_count"] == 3


# ---------------------------------------------------------------------------------------------- invariances and spelling
@pytest.mark.parametrize("composition", [{"A": 30, "B": 30, "C": 37.5, "D": 2.5}, {"A": 45, "B": 45, "C": 5, "D": 2.5, "E": 2.5},
                                         {"Nd": 11.76, "Fe": 82.35, "B": 5.88}, {"Fe": 50, "Co": 49, "Ni": 1}])
def test_scale_invariance(composition):
    base = R.route_gate3(composition)
    for factor in (10, 0.01, 1000, 1 / 3):
        scaled = R.route_gate3({k: v * factor for k, v in composition.items()})
        assert scaled["gate3_mode"] == base["gate3_mode"] and scaled["reason"] == base["reason"]
        assert scaled["host_count"] == base["host_count"] and set(scaled["removed_dopants"]) == set(base["removed_dopants"])
        for key in ("parent_ternary_composition", "removed_dopants"):
            a, b = base[key], scaled[key]
            assert (a is None) == (b is None) and (a is None or all(abs(a[k] - b[k]) < 2e-9 for k in a))


def test_input_order_invariance_gives_the_same_output():
    items = [("La", 7.1), ("Fe", 80.0), ("Si", 11.5), ("H", 1.0)]
    first = R.route_gate3(dict(items))
    for order in (items[::-1], items[1:] + items[:1], sorted(items)):
        out = R.route_gate3(dict(order))
        assert out == first and F.canonicalize(out) == F.canonicalize(first)
        assert list(out["parent_ternary_composition"]) == sorted(out["parent_ternary_composition"])


def test_elements_are_taken_as_typed_stripped_and_any_name_is_routed():
    out = R.route_gate3({" Xx ": 30, "Yy": 30, "Zz": 40})
    assert out["gate3_mode"] == "exact_ternary" and set(out["parent_ternary_composition"]) == {"Xx", "Yy", "Zz"}
    assert set(R.route_gate3({"fe": 30, "FE": 30, "Fe": 40})["parent_ternary_composition"]) == {"fe", "FE", "Fe"}      # no case folding
    merged = R.route_gate3({"Fe": 30, " Fe": 30, "La": 40})                    # the same name twice after stripping: summed
    assert reason(merged) == "binary_or_fewer" and merged["host_count"] == 2


def test_numpy_scalars_and_fractions_work_as_amounts():
    out = R.route_gate3({"A": np.float64(30), "B": np.int64(30), "C": np.float32(40)})
    assert out["gate3_mode"] == "exact_ternary"
    F.canonicalize(out)


def test_the_input_is_not_changed_and_the_output_does_not_alias_it():
    composition = {"A": 30, "B": 30, "C": 37.5, "D": 2.5}
    before = copy.deepcopy(composition)
    out = R.route_gate3(composition)
    assert composition == before
    out["parent_ternary_composition"]["A"] = 99
    assert R.route_gate3(composition)["parent_ternary_composition"]["A"] != 99
    out["limits"]["dopant_below"] = 1.0
    assert R.LIMITS["dopant_below"] == 0.03


def test_the_function_is_pure_and_identical_on_every_call():
    composition = {"La": 7.1, "Fe": 80.0, "Si": 11.5, "H": 1.0}
    assert len({F.canonicalize(R.route_gate3(composition)) for _ in range(5)}) == 1


# ---------------------------------------------------------------------------------------------- the module and the frozen rule text
def test_the_module_uses_only_the_standard_library():
    src = (STAGE5 / "funnel_routing.py").read_text(encoding="utf-8")
    imported = set(re.findall(r"^\s*(?:from|import)\s+([A-Za-z_][\w.]*)", src, re.M))
    assert imported <= {"__future__", "hashlib", "math", "collections.abc", "numbers", "pathlib"}, imported
    assert "stage_one" not in src and "track_b_predict" not in src and "psycopg2" not in src


def test_the_rule_file_exists_is_hashed_and_names_the_version_and_numbers():
    text = R.RULE_FILE.read_text(encoding="utf-8")
    assert R.rule_text_sha256() == hashlib.sha256(R.RULE_FILE.read_bytes()).hexdigest()
    assert "funnel_routing_rule_v1" in text and "0.03" in text and "0.05" in text
    for code in R.REASONS + R.MODES:
        assert code in text
    assert "rule_text_sha256" not in R.route_gate3({"A": 1, "B": 1, "C": 1})
    assert R.rule_text_sha256() == RULE_SHA256


def test_the_missing_rule_file_gives_none_without_changing_the_output(monkeypatch, tmp_path):
    expected = R.route_gate3({"A": 1, "B": 1, "C": 1})
    monkeypatch.setattr(R, "RULE_FILE", tmp_path / "missing.md")
    assert R.rule_text_sha256() is None and R.route_gate3({"A": 1, "B": 1, "C": 1}) == expected


def test_the_thresholds_are_the_written_constants():
    assert R.DOPANT_BELOW == 0.03 and R.TOTAL_DOPANT_BELOW == 0.05 and R.DECIMALS == 9


# ---------------------------------------------------------------------------------------------- funnel_freeze with routing
PINNED_PLAIN = "3c2864f47a2d6cdcfdfc3a951ce2bd48a78333f3771028757f68f57eaac8b232"      # row_for() before B3a (master 219a559)
PINNED_GATES = "b6216bceeef7077b006a47df063323c9c05bdc8e2dc6f547d81338afb720f092"      # with gates 1 to 3 and anneal values, before B3a


def test_without_routing_the_payload_and_hash_are_exactly_as_before():
    assert row_for()["payload_sha256"] == PINNED_PLAIN
    row = row_for(gate1_verdict="g1", gate2_tier="t2", gate3_mode="exact_ternary", gate3_verdict="v3", gate3_calphad_run_id=41,
                  anneal_time_h=24, anneal_temp_K=1273.0)
    assert row["payload_sha256"] == PINNED_GATES
    assert "gate3_routing" not in json.loads(row["payload_canonical"])["gates"]
    assert row_for(gate3_routing=None)["payload_sha256"] == PINNED_PLAIN


def test_with_routing_the_payload_carries_it_and_gate3_mode_is_taken_from_it():
    routing = R.route_gate3(COMPOSITION | {"Cr": 0.1})                         # La, Fe, Si hosts plus a trace dopant
    assert routing["gate3_mode"] == "parent_ternary_doped"
    row = row_for(gate3_routing=routing)
    assert row["gate3_mode"] == "parent_ternary_doped"
    gates = json.loads(row["payload_canonical"])["gates"]
    assert gates["gate3_routing"] == json.loads(F.canonicalize(routing)) and gates["gate3_mode"] == "parent_ternary_doped"
    assert row["payload_sha256"] != PINNED_PLAIN
    assert row["payload_sha256"] == hashlib.sha256(row["payload_canonical"].encode("utf-8")).hexdigest()
    F.validate_row(row)


@pytest.mark.parametrize("composition, mode", [({"A": 30, "B": 30, "C": 40}, "exact_ternary"), ({"A": 30, "B": 30, "C": 37.5, "D": 2.5},
                                               "parent_ternary_doped"), ({"A": 50, "B": 50}, "not_applicable"), ({}, "not_applicable")])
def test_all_three_modes_are_accepted_and_stored(composition, mode):
    routing = R.route_gate3(composition)
    row = row_for(gate3_routing=routing)
    assert row["gate3_mode"] == mode and json.loads(row["payload_canonical"])["gates"]["gate3_routing"]["gate3_mode"] == mode


def test_the_same_gate3_mode_argument_is_allowed_a_different_one_raises():
    routing = R.route_gate3({"A": 30, "B": 30, "C": 40})
    assert row_for(gate3_routing=routing, gate3_mode="exact_ternary")["gate3_mode"] == "exact_ternary"
    for other in ("parent_ternary_doped", "not_applicable", "something"):
        with pytest.raises(ValueError, match="contradicts"):
            row_for(gate3_routing=routing, gate3_mode=other)


def test_freeze_record_also_refuses_a_contradicting_gate3_mode(stub_converter):
    routing = R.route_gate3({"A": 30, "B": 30, "C": 40})
    with pytest.raises(ValueError, match="contradicts"):
        F.freeze_record("2.1-test", "x", COMPOSITION, track_b(), gate3_routing=routing, gate3_mode="not_applicable")


@pytest.mark.parametrize("bad", ["exact", "", None, "Exact_Ternary", 3, "not applicable"])
def test_a_routing_with_a_mode_outside_the_three_values_raises(bad):
    routing = R.route_gate3({"A": 30, "B": 30, "C": 40})
    routing["gate3_mode"] = bad
    with pytest.raises(ValueError, match="invalid gate3_mode"):
        row_for(gate3_routing=routing)
    missing = {k: v for k, v in routing.items() if k != "gate3_mode"}
    with pytest.raises(ValueError, match="invalid gate3_mode"):
        row_for(gate3_routing=missing)


@pytest.mark.parametrize("bad", ["exact_ternary", 5, ["exact_ternary"], 1.0])
def test_a_routing_that_is_not_a_mapping_raises(bad):
    with pytest.raises(ValueError, match="gate3_routing"):
        row_for(gate3_routing=bad)


def test_the_mode_alone_is_not_validated_without_routing():
    assert row_for(gate3_mode="free text")["gate3_mode"] == "free text"                 # free text in SQL and without routing


@pytest.fixture()
def stub_converter(monkeypatch):
    """A stand-in for track_b_predict (which needs scikit-learn) that records what Gate 4's converter is given."""
    seen = []

    class Stub:
        @staticmethod
        def query_to_true_fractions(composition):
            seen.append(copy.deepcopy(composition))
            total = math.fsum(composition.values())
            return {k: v / total for k, v in composition.items() if v}, None
    monkeypatch.setattr(F, "_track_b_module", lambda: Stub)
    return seen


def test_freeze_record_keeps_gate_four_on_the_full_composition_not_the_parent(stub_converter):
    seen = stub_converter
    composition = {"La": 7.1, "Fe": 80.0, "Si": 11.5, "Cr": 1.4}
    routing = R.route_gate3(composition)
    assert routing["gate3_mode"] == "parent_ternary_doped" and "Cr" in routing["removed_dopants"]
    row = F.freeze_record("2.1-test", "LaFeSiCr", composition, track_b("in_family"), gate3_routing=routing)
    assert seen == [composition]                                                        # the converter (Gate 4 side) saw the FULL composition
    fractions = json.loads(row["composition_at_frac"])
    assert set(fractions) == {"La", "Fe", "Si", "Cr"} and fractions["Cr"] == pytest.approx(1.4 / 100.0, abs=1e-9)
    assert math.fsum(fractions.values()) == pytest.approx(1.0, abs=1e-8)
    assert fractions != json.loads(F.canonicalize(routing["parent_ternary_composition"]))
    payload = json.loads(row["payload_canonical"])
    assert payload["query"]["composition"] == composition                               # the payload query is the full composition too
    assert payload["gates"]["gate3_routing"]["parent_ternary_composition"].keys() == {"La", "Fe", "Si"}


def test_a_real_freeze_record_with_routing_uses_the_full_composition_for_gate_four():
    pytest.importorskip("sklearn")
    import track_b_predict as T
    from test_track_b_predict import QUERY, synthetic_nims
    ctx = T.prepare(synthetic_nims())
    composition = dict(QUERY)                                                           # La, Fe, Si and 1.4 Cr (a dopant)
    routing = R.route_gate3(composition)
    assert routing["gate3_mode"] == "parent_ternary_doped"
    out = T.predict(ctx, composition, field_T=2.0)
    row = F.freeze_record("2.1-test", "typed formula", composition, out, field_T=2.0, gate3_routing=routing)
    x, _ = T.query_to_true_fractions(composition)
    assert json.loads(row["composition_at_frac"]) == {k: round(v, 9) for k, v in x.items() if round(v, 9) != 0}
    assert "Cr" in json.loads(row["composition_at_frac"]) and row["gate3_mode"] == "parent_ternary_doped"
    parent_out = T.predict(ctx, routing["parent_ternary_composition"], field_T=2.0)
    assert out["domain"]["distance"] != parent_out["domain"]["distance"]               # Track B was NOT run on the parent
    assert json.loads(row["payload_canonical"])["track_b"]["domain"]["distance"] == round(out["domain"]["distance"], 9)


def test_the_existing_row_columns_and_checks_are_unchanged_by_routing():
    row = row_for(gate3_routing=R.route_gate3({"A": 30, "B": 30, "C": 40}))
    assert tuple(row) == F.INSERT_COLUMNS and len(row) == 20
    plain = row_for()
    for key in row:
        if key not in ("gate3_mode", "payload_canonical", "payload_json", "payload_sha256"):
            assert row[key] == plain[key], key
