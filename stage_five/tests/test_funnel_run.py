"""Step B3b: the funnel_run command (validation, routing, Gate 3 cache read, Track B on the full composition, dry run, commit).

Pure Python with fakes for Track B, the Stage 5 cache, the formula parser, the connection and the typed answer: no scikit-learn, pycalphad,
pymatgen or database is needed (the one real-Track-B test skips without scikit-learn). The real-database tests are in test_funnel_run_db.py.
"""
import ast
import copy
import hashlib
import inspect
import io
import json
import math
import re
from pathlib import Path

import pytest

import funnel_freeze as F                              # stage_five is on sys.path via conftest.py
import funnel_routing as R
import funnel_run as FR
from test_funnel_freeze import FRACTIONS, COMPOSITION, track_b

STAGE5 = Path(__file__).resolve().parents[1]
RULE_SHA = R.rule_text_sha256()
PINNED_ROUTED = "19ff7aa36a87c99cb5dc8cac1405a2133f70b92b4406611ea99d3925b4e634b4"     # B3a funnel_freeze, routing but no gate3_result
_REAL_CONVERTER = F._track_b_module


# ---------------------------------------------------------------------------------------------- fakes
def ctf(comp):                                         # = desktop_screening_hook.composition_to_formula (a test double; parity test below)
    return "".join(f"{el}{format(float(v), '.12g')}" for el, v in comp.items() if float(v) > 0)


def parse(text):                                       # a tiny formula parser standing in for pymatgen: Elements with optional amounts
    if not re.fullmatch(r"(?:[A-Z][a-z]?\d*\.?\d*)+", text):
        raise ValueError("not a formula")
    out = {}
    for el, amt in re.findall(r"([A-Z][a-z]?)(\d*\.?\d*)", text):
        out[el] = out.get(el, 0.0) + (float(amt) if amt else 1.0)
    return out


class FakeGate3:
    def __init__(self, cache=None, fail=None):
        self.cache, self.fail = cache or {}, fail
        self.fetched, self.s5, self.ctf = [], [], []

    def stage5_formula(self, typed, comp):
        self.s5.append((typed, dict(comp)))
        return typed.strip() if typed else ctf(comp)

    def composition_to_formula(self, comp):
        self.ctf.append(dict(comp))
        return ctf(comp)

    def compute_spec_sha256(self, formula):             # like the engine: normalised fractions rounded to 12 decimals, largest first
        amounts = parse(formula)
        total = sum(amounts.values())
        items = sorted(((el.upper(), round(a / total, 12)) for el, a in amounts.items()), key=lambda kv: (-kv[1], kv[0]))
        return hashlib.sha256(json.dumps(items).encode()).hexdigest()

    def fetch_cached_screening(self, formula):
        self.fetched.append(formula)
        if self.fail:
            raise self.fail
        return self.cache.get(formula)


def host_formula(composition):
    """The formula the command must look up for a doped ternary: the ORIGINAL amounts of the three hosts (text or mapping)."""
    composition = parse(composition) if isinstance(composition, str) else dict(composition)
    route = R.route_gate3(composition)
    return ctf({el: composition[el] for el in route["parent_ternary_composition"]})


def cached_run(formula, run_id=41):
    return {"cached": True, "run_id": run_id, "formula": formula, "system": "A-B-C", "n_total": 84, "n_survivors": 78, "gate_passed": True,
            "gate_summary": {"big": "dict"}, "created_at": "2026-11-30 10:00:00+00", "prototype_filter": {"x": 1},
            "rows": [{"T_K": 300.0, "threshold_median_kJ": -3.25, "material_id": "mp-1", "formula": "AB", "verdict": "stable",
                      "threshold_p05_kJ": 1.0, "dGf_sisso_kJ": 2.0, "notes": "x"},
                     {"T_K": 600.0, "threshold_median_kJ": 1.5, "material_id": "mp-2", "formula": "AC", "verdict": "unstable", "comparable": True}]}


class FakeTrackB:
    def __init__(self, status="in_family"):
        self.status, self.calls = status, []

    def __call__(self, composition, anneal_time_h, anneal_temp_K, field_T, data_path):
        self.calls.append({"composition": copy.deepcopy(composition), "same_object": composition, "anneal_time_h": anneal_time_h,
                           "anneal_temp_K": anneal_temp_K, "field_T": field_T, "data": data_path})
        return track_b(self.status, field=field_T)


class FakeConn:
    def __init__(self, log, fail=False):
        self.log, self.fail, self.stmts = log, fail, []

    def cursor(self):
        return self

    def execute(self, sql, params=None):
        self.stmts.append((sql, params))
        if self.fail and sql.startswith("INSERT"):
            raise RuntimeError("insert refused")

    def fetchone(self):
        return (7,)

    def commit(self):
        self.log.append("commit")

    def rollback(self):
        self.log.append("rollback")

    def close(self):
        self.log.append("close")


class Connector:
    def __init__(self, fail=False):
        self.conns, self.log, self.fail = [], [], fail

    def __call__(self):
        conn = FakeConn(self.log, self.fail)
        self.conns.append(conn)
        return conn


@pytest.fixture(autouse=True)
def stub_converter(monkeypatch):
    """The Gate 4 side of freeze_record converts the composition with track_b_predict (scikit-learn); here a recording stand-in."""
    seen = []

    class Stub:
        @staticmethod
        def query_to_true_fractions(composition):
            seen.append(copy.deepcopy(composition))
            total = math.fsum(v for v in composition.values())
            return {k: v / total for k, v in composition.items() if v}, None
    monkeypatch.setattr(F, "_track_b_module", lambda: Stub)
    return seen


BASE = ["--contract-version", "2.1-test"]
DOPED = "La7.1Fe80Si11.5Cr1.4"                          # three hosts and one dopant: parent_ternary_doped
EXACT = "La7.1Fe80Si12.9"                               # an exact ternary


def run(argv, *, gate3=None, tb=None, inputs=(), connect=None, parse_formula=parse):
    out, err = io.StringIO(), io.StringIO()
    answers = iter(inputs)
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return next(answers)
    code = FR.main(argv, track_b_fn=tb or FakeTrackB(), gate3=gate3 or FakeGate3(), parse_formula=parse_formula, connect=connect,
                   input_fn=ask, out=out, err=err)
    return code, out.getvalue(), err.getvalue(), prompts


def row_of(argv, **kw):
    args = vars(FR.build_parser().parse_args(argv))
    return FR.build_row(args, track_b_fn=kw.get("tb") or FakeTrackB(), gate3=kw.get("gate3") or FakeGate3(), parse_formula=parse)


# ---------------------------------------------------------------------------------------------- 1. validation: Gate 2 tier
@pytest.mark.parametrize("tier", ["1", "2", "3", "4"])
def test_the_four_tiers_are_accepted_and_stored_as_text(tier):
    code, out, err, _ = run(["--composition", EXACT, *BASE, "--gate2-tier", tier])
    assert code == 0 and f"gate2_tier = {tier}" in out
    assert row_of(["--composition", EXACT, *BASE, "--gate2-tier", tier])[0]["gate2_tier"] == tier


@pytest.mark.parametrize("tier", ["T1", "5", "0", "one", "", " 1", "1 ", "01", "1.0", "-1", "tier 1", "I", "١"])
def test_any_other_tier_is_refused_in_the_dry_run_and_before_commit(tier):
    for extra in ([], ["--commit"]):
        connect, tb, gate3 = Connector(), FakeTrackB(), FakeGate3()
        code, out, err, prompts = run(["--composition", EXACT, *BASE, "--gate2-tier", tier, *extra], tb=tb, gate3=gate3, connect=connect)
        assert code == 2 and "gate2-tier" in err and out == "" and prompts == []
        assert connect.conns == [] and tb.calls == [] and gate3.fetched == []             # stopped before anything was computed or opened


def test_no_tier_means_null_and_the_gate_one_argument_does_not_exist(capsys):
    code, out, _, _ = run(["--composition", EXACT, *BASE])
    assert code == 0 and "gate2_tier = None" in out and "gate1_verdict = None" in out
    assert FR.main(["--composition", EXACT, *BASE, "--gate1-verdict", "pass"], track_b_fn=FakeTrackB(), gate3=FakeGate3()) == 2
    assert "gate1" not in " ".join(a for a in FR.build_parser().format_help().split() if a.startswith("--gate1"))


# ---------------------------------------------------------------------------------------------- 1. validation: the other arguments
@pytest.mark.parametrize("version", ["1.1", "2.1", "2.1-test", "v1", "1", "2026-12-01", "rc.1-b"])
def test_version_labels_are_accepted(version):
    assert run(["--composition", EXACT, "--contract-version", version])[0] == 0


@pytest.mark.parametrize("version", ["", " ", "1 1", "1.1!", "1,1", "1.1\n", "é1", "1/1", "v 2", "1_1", "(1)"])
def test_stray_characters_in_the_version_label_are_refused(version):
    for extra in ([], ["--commit"]):
        connect = Connector()
        code, out, err, prompts = run(["--composition", EXACT, "--contract-version", version, *extra], connect=connect)
        assert code == 2 and "contract-version" in err and out == "" and prompts == [] and connect.conns == []


def test_the_contract_version_is_required_without_a_default(capsys):
    assert FR.main(["--composition", EXACT], track_b_fn=FakeTrackB(), gate3=FakeGate3()) == 2
    assert "--contract-version" in capsys.readouterr().err


@pytest.mark.parametrize("field", ["0", "-1", "-0.5", "nan", "inf", "-inf"])
def test_a_field_must_be_finite_and_positive(field):
    code, out, err, _ = run(["--composition", EXACT, *BASE, "--field-T=" + field])
    assert code == 2 and "field-T" in err and out == ""


@pytest.mark.parametrize("option", ["--anneal-time-h", "--anneal-temp-K"])
@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_annealing_values_must_be_finite(option, value):
    code, out, err, _ = run(["--composition", EXACT, *BASE, f"{option}={value}"])
    assert code == 2 and option in err and out == ""


def test_valid_annealing_and_field_values_are_stored():
    code, out, _, _ = run(["--composition", EXACT, *BASE, "--field-T", "2", "--anneal-time-h", "24", "--anneal-temp-K", "1273"])
    assert code == 0
    payload = json.loads(row_of(["--composition", EXACT, *BASE, "--field-T", "2", "--anneal-time-h", "24", "--anneal-temp-K", "1273"])[0]
                         ["payload_canonical"])
    assert payload["query"]["field_T"] == 2 and payload["query"]["anneal_time_h"] == 24 and payload["query"]["anneal_temp_K"] == 1273


@pytest.mark.parametrize("option", ["--ledger-entry-id", "--notes"])
@pytest.mark.parametrize("value", ["", "   ", "\t"])
def test_a_blank_ledger_entry_or_note_is_refused(option, value):
    code, out, err, _ = run(["--composition", EXACT, *BASE, option, value])
    assert code == 2 and option in err and out == ""


def test_a_ledger_entry_and_notes_are_stored_as_given_and_retrospective_sets_the_flag():
    row, _ = row_of(["--composition", EXACT, *BASE, "--ledger-entry-id", "L-7", "--notes", "typed note", "--retrospective"])
    assert (row["ledger_entry_id"], row["notes"], row["is_retrospective"]) == ("L-7", "typed note", True)
    assert row_of(["--composition", EXACT, *BASE])[0]["is_retrospective"] is False


@pytest.mark.parametrize("schema", ["alloy lab", "a;drop table x", "1abc", "a-b", "", "x.y", "a'b"])
def test_the_schema_must_be_a_plain_name(schema):
    code, out, err, _ = run(["--composition", EXACT, *BASE, "--schema", schema])
    assert code == 2 and "schema" in err and out == ""


@pytest.mark.parametrize("composition", ["", "   ", "{", "{}", '{"Fe": -1}', '{"Fe": "10"}', '{"Fe": true}', '{"Fe": 0}', '{"": 1}', "[1, 2]",
                                         "not a formula", "Fe-1", '{"Fe": NaN}', '{"Fe": 1e999}'])
def test_an_unusable_composition_is_refused(composition):
    connect = Connector()
    code, out, err, _ = run(["--composition", composition, *BASE], connect=connect)
    assert code == 2 and "composition" in err and out == "" and connect.conns == []


def test_a_json_mapping_and_a_formula_give_the_same_mapping():
    a, _ = row_of(["--composition", "La7.1Fe80Si12.9", *BASE])
    b, _ = row_of(["--composition", '{"La": 7.1, "Fe": 80, "Si": 12.9}', *BASE])
    assert json.loads(a["payload_canonical"])["query"] == json.loads(b["payload_canonical"])["query"]
    assert a["formula_input"] == "La7.1Fe80Si12.9" and b["formula_input"] == '{"La": 7.1, "Fe": 80, "Si": 12.9}'


# ---------------------------------------------------------------------------------------------- 2. the routing is recomputed here
def test_the_routing_in_the_row_is_the_recomputed_one():
    row, info = row_of(["--composition", DOPED, *BASE])
    expected = R.route_gate3(parse(DOPED))
    assert info["route"] == expected
    payload = json.loads(row["payload_canonical"])
    assert payload["gates"]["gate3_routing"] == json.loads(F.canonicalize(expected))
    assert row["gate3_mode"] == expected["gate3_mode"] == "parent_ternary_doped"


def test_no_routing_can_be_passed_in_from_outside():
    for fn in (FR.main, FR.build_row):
        names = set(inspect.signature(fn).parameters)
        assert not {"route", "routing", "gate3_routing", "gate3_mode"} & names
    assert not any(a.dest in ("route", "routing", "gate3_routing", "gate3_mode") for a in FR.build_parser()._actions)
    with pytest.raises(TypeError):
        FR.main(["--composition", EXACT, *BASE], routing={"gate3_mode": "exact_ternary"})
    for option in ("--gate3-mode", "--routing", "--gate3-verdict"):
        assert FR.main(["--composition", EXACT, *BASE, option, "x"], track_b_fn=FakeTrackB(), gate3=FakeGate3()) == 2


def test_a_routing_smuggled_into_the_arguments_is_ignored():
    fake = R.route_gate3({"A": 30, "B": 30, "C": 40})                     # an exact ternary, whatever the typed composition is
    args = vars(FR.build_parser().parse_args(["--composition", "La50Fe50", *BASE]))
    for key in ("route", "routing", "gate3_routing", "gate3_mode"):
        row, info = FR.build_row({**args, key: fake if key != "gate3_mode" else "exact_ternary"}, track_b_fn=FakeTrackB(), gate3=FakeGate3(),
                                 parse_formula=parse)
        assert info["route"] == R.route_gate3(parse("La50Fe50")) and row["gate3_mode"] == "not_applicable"


def test_the_same_mapping_goes_to_routing_track_b_and_freeze(stub_converter):
    tb = FakeTrackB()
    row, _ = row_of(["--composition", DOPED, *BASE], tb=tb)
    assert tb.calls[0]["composition"] == parse(DOPED)
    assert stub_converter == [parse(DOPED)]
    assert json.loads(row["payload_canonical"])["query"]["composition"] == json.loads(F.canonicalize(parse(DOPED)))


# ---------------------------------------------------------------------------------------------- 3. Gate 4 gets the FULL composition
def test_track_b_and_composition_at_frac_use_the_full_composition_not_the_parent_ternary(stub_converter):
    tb = FakeTrackB()
    row, info = row_of(["--composition", DOPED, *BASE], tb=tb)
    assert info["route"]["gate3_mode"] == "parent_ternary_doped" and "Cr" in info["route"]["removed_dopants"]
    assert tb.calls[0]["composition"] == parse(DOPED) and "Cr" in tb.calls[0]["composition"]
    assert stub_converter == [parse(DOPED)]
    fractions = json.loads(row["composition_at_frac"])
    assert set(fractions) == {"La", "Fe", "Si", "Cr"} and fractions["Cr"] == pytest.approx(1.4 / 100.0, abs=1e-9)
    assert fractions != json.loads(F.canonicalize(info["route"]["parent_ternary_composition"]))
    assert math.fsum(fractions.values()) == pytest.approx(1.0, abs=1e-8)


def test_track_b_gets_the_query_values_and_the_data_path():
    tb = FakeTrackB()
    args = vars(FR.build_parser().parse_args(["--composition", EXACT, *BASE, "--field-T", "2", "--anneal-time-h", "24", "--anneal-temp-K", "1273",
                                              "--data", "some/nims.xlsx"]))
    FR.build_row(args, track_b_fn=tb, gate3=FakeGate3(), parse_formula=parse, data_path=args["data"])
    call = tb.calls[0]
    assert (call["field_T"], call["anneal_time_h"], call["anneal_temp_K"], call["data"]) == (2.0, 24.0, 1273.0, "some/nims.xlsx")


# ---------------------------------------------------------------------------------------------- 4. Gate 3: read-only cache lookup
def test_an_exact_ternary_looks_up_the_stage5_formula_of_the_typed_text():
    gate3 = FakeGate3(cache={EXACT: cached_run(EXACT)})
    row, info = row_of(["--composition", EXACT, *BASE], gate3=gate3)
    assert gate3.fetched == [EXACT] and gate3.s5 == [(EXACT, parse(EXACT))] and gate3.ctf == []
    assert row["gate3_mode"] == "exact_ternary" and row["gate3_calphad_run_id"] == 41
    result = json.loads(row["payload_canonical"])["gates"]["gate3_result"]
    assert result["source"] == "cache" and result["run_id"] == 41 and result["formula"] == EXACT
    assert (result["gate_passed"], result["n_total"], result["n_survivors"]) == (True, 84, 78)
    assert result["spec_sha256"] == gate3.compute_spec_sha256(EXACT) and "created_at" not in result


def test_a_json_composition_uses_the_resolved_formula_not_typed_text():
    gate3 = FakeGate3()
    row_of(["--composition", '{"La": 7.1, "Fe": 80, "Si": 12.9}', *BASE], gate3=gate3)
    assert gate3.s5 == [("", {"La": 7.1, "Fe": 80, "Si": 12.9})] and gate3.fetched == ["La7.1Fe80Si12.9"]


def test_a_doped_ternary_looks_up_the_formula_of_the_parent_ternary():
    route = R.route_gate3(parse(DOPED))
    parent_formula = host_formula(DOPED)
    assert parent_formula == "Fe80La7.1Si11.5"                                  # the parent's element order, the ORIGINAL amounts
    gate3 = FakeGate3(cache={parent_formula: cached_run(parent_formula, 52)})
    row, _ = row_of(["--composition", DOPED, *BASE], gate3=gate3)
    assert gate3.ctf == [{"La": 7.1, "Fe": 80.0, "Si": 11.5}] and gate3.fetched == [parent_formula] and gate3.s5 == []
    assert set(gate3.ctf[0]) == set(route["parent_ternary_composition"])
    assert "Cr" not in parent_formula and row["gate3_calphad_run_id"] == 52 and row["gate3_mode"] == "parent_ternary_doped"


def _spec_key(composition_text, *extra):
    gate3 = FakeGate3()
    row, _ = row_of(["--composition", composition_text, *BASE, *extra], gate3=gate3)
    return json.loads(row["payload_canonical"])["gates"]["gate3_result"]["spec_sha256"], gate3.fetched[0]


def test_a_doped_ternary_and_its_plain_host_ternary_give_the_same_cache_key():
    doped_key, doped_formula = _spec_key("La1Fe12Si3Cr0.3")                      # hosts 1 : 12 : 3 and a 1.8 at.% dopant (fractions do not terminate)
    plain_key, _ = _spec_key("La1Fe12Si3")                                       # the plain ternary of the same host amounts
    scaled_key, _ = _spec_key("La10Fe120Si30")                                   # the same relative amounts, another spelling
    assert doped_formula == "Fe12La1Si3"
    assert doped_key == plain_key == scaled_key
    other_key, _ = _spec_key("La1Fe12Si3.1")
    assert other_key != doped_key                                                # the key does depend on the host amounts


def test_the_rounded_parent_would_have_given_another_key():
    route = R.route_gate3(parse("La1Fe12Si3Cr0.3"))
    rounded_formula = ctf(route["parent_ternary_composition"])                   # what B3b first used: 9-decimal-rounded, renormalised
    assert FakeGate3().compute_spec_sha256(rounded_formula) != FakeGate3().compute_spec_sha256("La1Fe12Si3")


def test_host_amounts_are_the_typed_amounts_with_stripped_names_and_zero_amounts_ignored():
    composition = {" La": 7.1, "Fe": 80, "Si": 11.5, "Cr": 1.4, "Ni": 0}
    route = R.route_gate3(composition)
    assert FR.host_amounts(composition, route["parent_ternary_composition"]) == {"Fe": 80.0, "La": 7.1, "Si": 11.5}


def test_no_timestamp_of_the_cached_run_is_stored_anywhere_in_the_payload():
    gate3 = FakeGate3(cache={EXACT: cached_run(EXACT)})
    assert gate3.cache[EXACT]["created_at"]                                      # the cache does return one
    row, _ = row_of(["--composition", EXACT, *BASE], gate3=gate3)
    payload = json.loads(row["payload_canonical"])
    assert "created_at" not in row["payload_canonical"] and "2026-11-30" not in row["payload_canonical"]
    assert set(payload["gates"]["gate3_result"]) == {"source", "run_id", "formula", "gate_passed", "n_total", "n_survivors", "rows", "spec_sha256"}


def test_the_cached_rows_are_reduced_to_the_five_listed_keys():
    gate3 = FakeGate3(cache={EXACT: cached_run(EXACT)})
    row, _ = row_of(["--composition", EXACT, *BASE], gate3=gate3)
    result = json.loads(row["payload_canonical"])["gates"]["gate3_result"]
    assert len(result["rows"]) == 2
    for stored in result["rows"]:
        assert set(stored) == {"T_K", "threshold_median_kJ", "material_id", "formula", "verdict"}
    assert result["rows"][0] == {"T_K": 300, "threshold_median_kJ": -3.25, "material_id": "mp-1", "formula": "AB", "verdict": "stable"}
    assert "gate_summary" not in result and "prototype_filter" not in result and "system" not in result


def test_a_cache_miss_is_recorded_as_not_evaluated_with_the_formula_to_run_not_an_error():
    gate3 = FakeGate3()
    code, out, err, _ = run(["--composition", EXACT, *BASE], gate3=gate3)
    assert code == 0 and err == "" and gate3.fetched == [EXACT]
    gate3 = FakeGate3()
    row, _ = row_of(["--composition", EXACT, *BASE], gate3=gate3)
    result = json.loads(row["payload_canonical"])["gates"]["gate3_result"]
    assert result == {"source": "not_evaluated", "reason": "no cached run", "formula": EXACT, "spec_sha256": gate3.compute_spec_sha256(EXACT)}
    assert row["gate3_calphad_run_id"] is None and row["gate3_verdict"] is None and row["gate3_mode"] == "exact_ternary"


@pytest.mark.parametrize("composition, reason", [("La50Fe50", "binary_or_fewer"), ("La50Fe49Cr1", "doped_binary"), ("La25Fe25Si25Co25", "quaternary_or_higher"),
                                                 ("La30Fe30Si30Cr10", "quaternary_or_higher"), ("La30Fe30Si30Cr5Co5", "quaternary_or_higher")])
def test_a_not_applicable_routing_never_reads_the_cache(composition, reason):
    gate3 = FakeGate3(cache={composition: cached_run(composition)})
    row, _ = row_of(["--composition", composition, *BASE], gate3=gate3)
    assert gate3.fetched == [] and gate3.s5 == [] and gate3.ctf == []
    assert json.loads(row["payload_canonical"])["gates"]["gate3_result"] == {"source": "not_applicable", "reason": reason}
    assert row["gate3_mode"] == "not_applicable" and row["gate3_calphad_run_id"] is None


def test_gate3_verdict_is_null_in_every_case_and_the_mode_comes_from_the_routing():
    cases = [(EXACT, FakeGate3(cache={EXACT: cached_run(EXACT)})), (EXACT, FakeGate3()), ("La50Fe50", FakeGate3()), (DOPED, FakeGate3())]
    for composition, gate3 in cases:
        row, info = row_of(["--composition", composition, *BASE], gate3=gate3)
        assert row["gate3_verdict"] is None and row["gate1_verdict"] is None
        assert row["gate3_mode"] == info["route"]["gate3_mode"]


def test_a_failing_cache_read_is_an_error_not_a_miss_and_writes_nothing():
    connect = Connector()
    code, out, err, prompts = run(["--composition", EXACT, *BASE, "--commit"], gate3=FakeGate3(fail=ConnectionError("db down")), connect=connect)
    assert code == 1 and "cache read failed" in err and "db down" in err and out == "" and prompts == [] and connect.conns == []


def test_a_track_b_failure_stops_the_command():
    def boom(*args):
        raise RuntimeError("no data file")
    code, out, err, _ = run(["--composition", EXACT, *BASE], tb=boom)
    assert code == 1 and "Track B failed" in err and out == ""


def test_a_composition_that_cannot_be_frozen_is_an_error_and_prints_no_row():
    class NotRun:
        def __call__(self, composition, *rest):
            return track_b("not_run")
    code, out, err, _ = run(["--composition", '{"Xx": 3, "Fe": 10}', *BASE], tb=NotRun())
    assert code in (0, 1)                                           # a not_run row of a buildable composition is frozen
    code, out, err, _ = run(["--composition", EXACT, *BASE], tb=NotRun())
    assert code == 1 and "cannot be frozen" in err and out == ""    # but Track B's status must agree with the composition


# ---------------------------------------------------------------------------------------------- provenance in the payload
def test_the_rule_file_hash_is_stored_in_the_payload():
    row, _ = row_of(["--composition", EXACT, *BASE])
    gates = json.loads(row["payload_canonical"])["gates"]
    assert gates["gate3_routing_rule_sha256"] == RULE_SHA == R.rule_text_sha256() and len(RULE_SHA) == 64
    assert gates["gate3_routing"]["rule_version"] == "funnel_routing_rule_v1"


def test_a_missing_rule_file_stops_the_command(monkeypatch, tmp_path):
    monkeypatch.setattr(R, "RULE_FILE", tmp_path / "missing.md")
    code, out, err, _ = run(["--composition", EXACT, *BASE])
    assert code == 1 and "rule file" in err and out == ""


def test_the_payload_has_no_freeze_time_and_identical_runs_give_identical_hashes():
    a, _ = row_of(["--composition", DOPED, *BASE, "--field-T", "2"], gate3=FakeGate3(cache={host_formula(DOPED): cached_run("p")}))
    b, _ = row_of(["--composition", DOPED, *BASE, "--field-T", "2"], gate3=FakeGate3(cache={host_formula(DOPED): cached_run("p")}))
    assert a["payload_sha256"] == b["payload_sha256"] and a["payload_canonical"] == b["payload_canonical"]
    assert "created_at" not in a and "id" not in a


# ---------------------------------------------------------------------------------------------- funnel_freeze: gate3_result is additive
def test_without_gate3_result_and_rule_hash_the_payload_and_hash_are_as_before():
    routing = R.route_gate3({"La": 1, "Fe": 13, "Si": 2, "Cr": 0.1})
    row = F.assemble_row(contract_version="2.1-test", formula_input="LaFe13Si2", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                         track_b=track_b("in_family"), field_T=2.0, gate3_routing=routing)
    assert row["payload_sha256"] == PINNED_ROUTED
    same = F.assemble_row(contract_version="2.1-test", formula_input="LaFe13Si2", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                          track_b=track_b("in_family"), field_T=2.0, gate3_routing=routing, gate3_result=None, gate3_routing_rule_sha256=None)
    assert same["payload_sha256"] == PINNED_ROUTED
    gates = json.loads(row["payload_canonical"])["gates"]
    assert "gate3_result" not in gates and "gate3_routing_rule_sha256" not in gates


def test_with_gate3_result_it_is_stored_under_gates_and_changes_no_column():
    plain = F.assemble_row(contract_version="2.1-test", formula_input="x", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                           track_b=track_b("in_family"), field_T=2.0)
    result = {"source": "not_applicable", "reason": "binary_or_fewer"}
    row = F.assemble_row(contract_version="2.1-test", formula_input="x", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                         track_b=track_b("in_family"), field_T=2.0, gate3_result=result, gate3_routing_rule_sha256="ab" * 32)
    gates = json.loads(row["payload_canonical"])["gates"]
    assert gates["gate3_result"] == result and gates["gate3_routing_rule_sha256"] == "ab" * 32
    for key in row:
        if key not in ("payload_canonical", "payload_json", "payload_sha256"):
            assert row[key] == plain[key]
    for bad in ("text", 3, ["x"]):
        with pytest.raises(ValueError, match="gate3_result"):
            F.assemble_row(contract_version="2.1-test", formula_input="x", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                           track_b=track_b("in_family"), field_T=2.0, gate3_result=bad)
    with pytest.raises(ValueError, match="gate3_routing_rule_sha256"):
        F.assemble_row(contract_version="2.1-test", formula_input="x", composition_at_frac=FRACTIONS, composition=COMPOSITION,
                       track_b=track_b("in_family"), field_T=2.0, gate3_routing_rule_sha256=5)


# ---------------------------------------------------------------------------------------------- 6. dry run
def test_the_dry_run_prints_every_column_the_hash_and_the_dry_run_line_and_exits_zero():
    connect = Connector()
    code, out, err, prompts = run(["--composition", DOPED, *BASE, "--field-T", "2"], connect=connect)
    row, _ = row_of(["--composition", DOPED, *BASE, "--field-T", "2"])
    assert code == 0 and err == "" and prompts == []
    for column in F.INSERT_COLUMNS:
        assert re.search(rf"^{column} = ", out, re.M), column
    assert f"payload hash (sha256) = {row['payload_sha256']}" in out
    assert out.rstrip().splitlines()[-1] == "DRY RUN: nothing written"
    assert f"payload_canonical = {row['payload_canonical']}" in out and f"payload_sha256 = {row['payload_sha256']}" in out
    assert connect.conns == []                                      # the dry run never opens a connection of its own


def test_the_dry_run_never_asks_never_connects_and_never_writes_even_with_hostile_hooks():
    def forbidden(*a, **k):
        raise AssertionError("the dry run must not touch the database or ask for a confirmation")
    code, out, err, _ = run(["--composition", EXACT, *BASE], connect=forbidden)
    assert code == 0
    out2, err2 = io.StringIO(), io.StringIO()
    assert FR.main(["--composition", EXACT, *BASE], track_b_fn=FakeTrackB(), gate3=FakeGate3(), parse_formula=parse, connect=forbidden,
                   input_fn=forbidden, out=out2, err=err2) == 0


def test_the_dry_run_output_is_the_same_text_as_the_commit_would_store():
    argv = ["--composition", DOPED, *BASE, "--field-T", "2", "--gate2-tier", "3", "--notes", "n"]
    _, dry, _, _ = run(argv)
    row, _ = row_of(argv)
    shown = dict(re.findall(r"^(\w+) = (.*)$", dry, re.M))
    for column in F.INSERT_COLUMNS:
        if column != "payload_json":
            assert shown[column] == str(row[column]), column


# ---------------------------------------------------------------------------------------------- 6. commit
def test_commit_needs_the_first_eight_characters_of_the_hash_then_inserts_once_in_one_transaction():
    row, _ = row_of(["--composition", EXACT, *BASE])
    connect = Connector()
    code, out, err, prompts = run(["--composition", EXACT, *BASE, "--commit"], inputs=[row["payload_sha256"][:8]], connect=connect)
    assert code == 0 and len(prompts) == 1 and row["payload_sha256"][:8] in prompts[0]
    assert len(connect.conns) == 1 and connect.log == ["commit", "close"]
    sql_calls = connect.conns[0].stmts
    assert sql_calls[0] == ("SET search_path TO alloy_lab", None)
    assert sql_calls[1] == F.insert_statement(row) and len(sql_calls) == 2
    assert "COMMITTED: funnel_predictions id 7 in schema alloy_lab" in out and "DRY RUN: nothing written" not in out


def test_commit_uses_the_schema_argument_only_through_set_search_path():
    row, _ = row_of(["--composition", EXACT, *BASE])
    connect = Connector()
    run(["--composition", EXACT, *BASE, "--commit", "--schema", "scratch_b3b"], inputs=[row["payload_sha256"][:8]], connect=connect)
    assert connect.conns[0].stmts[0] == ("SET search_path TO scratch_b3b", None)
    assert all("scratch_b3b" not in sql for sql, _ in connect.conns[0].stmts[1:])


@pytest.mark.parametrize("answer", ["", "yes", "y", "abcdefgh", "00000000", " ", "1234567", "XXXXXXXX"])
def test_a_wrong_confirmation_aborts_with_nothing_written(answer):
    connect = Connector()
    code, out, err, prompts = run(["--composition", EXACT, *BASE, "--commit"], inputs=[answer], connect=connect)
    assert code == 1 and "aborted" in err and connect.conns == [] and len(prompts) == 1


def test_the_confirmation_is_exact_not_a_prefix_a_suffix_or_upper_case():
    row, _ = row_of(["--composition", EXACT, *BASE])
    sha = row["payload_sha256"]
    answers = [sha[:7], sha[:9], sha[:8].upper() if sha[:8] != sha[:8].upper() else "Z" + sha[:7], " " + sha[:8], sha[:8] + " ", sha]
    for answer in answers:
        connect = Connector()
        code, *_ = run(["--composition", EXACT, *BASE, "--commit"], inputs=[answer], connect=connect)
        assert code == 1 and connect.conns == [], answer


def test_the_confirmation_belongs_to_this_row_not_to_another_one():
    other, _ = row_of(["--composition", DOPED, *BASE])
    connect = Connector()
    code, *_ = run(["--composition", EXACT, *BASE, "--commit"], inputs=[other["payload_sha256"][:8]], connect=connect)
    assert code == 1 and connect.conns == []


def test_a_failing_insert_is_rolled_back_and_reported():
    row, _ = row_of(["--composition", EXACT, *BASE])
    connect = Connector(fail=True)
    code, out, err, _ = run(["--composition", EXACT, *BASE, "--commit"], inputs=[row["payload_sha256"][:8]], connect=connect)
    assert code == 1 and "rolled back" in err and connect.log == ["rollback", "close"] and "COMMITTED" not in out


def test_the_committed_values_are_exactly_the_printed_ones():
    argv = ["--composition", DOPED, *BASE, "--field-T", "2", "--gate2-tier", "2", "--ledger-entry-id", "L-1", "--retrospective"]
    row, _ = row_of(argv)
    _, dry, _, _ = run(argv)
    connect = Connector()
    _, out, _, _ = run([*argv, "--commit"], inputs=[row["payload_sha256"][:8]], connect=connect)
    params = connect.conns[0].stmts[1][1]
    assert params == tuple(row[c] for c in F.INSERT_COLUMNS)
    assert dict(re.findall(r"^(\w+) = (.*)$", dry, re.M)) == {k: v for k, v in re.findall(r"^(\w+) = (.*)$", out, re.M) if k in
                                                                dict(re.findall(r"^(\w+) = (.*)$", dry, re.M))}


def test_a_refused_argument_with_commit_neither_asks_nor_connects():
    connect = Connector()
    code, out, err, prompts = run(["--composition", EXACT, *BASE, "--gate2-tier", "5", "--commit"], inputs=["x"], connect=connect)
    assert code == 2 and prompts == [] and connect.conns == [] and out == ""


# ---------------------------------------------------------------------------------------------- what the command may import and do
def _imports(tree):
    top, lazy = set(), set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            top.add(node.module)
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        for node in ast.walk(fn):
            if isinstance(node, ast.Import):
                lazy.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                lazy.add(node.module)
    return top, lazy


def test_the_import_surface_is_the_standard_library_plus_two_lazy_groups():
    tree = ast.parse((STAGE5 / "funnel_run.py").read_text(encoding="utf-8"))
    top, lazy = _imports(tree)
    assert top == {"__future__", "argparse", "json", "math", "re", "sys", "collections.abc", "numbers", "types", "funnel_freeze", "funnel_routing"}
    assert lazy == {"track_b_predict", "nims_dataset", "desktop_screening_hook", "psycopg2", "pymatgen.core"}


def test_the_command_never_runs_calphad_and_never_writes_to_the_stage5_tables():
    src = (STAGE5 / "funnel_run.py").read_text(encoding="utf-8")
    code = re.sub(r'""".*?"""', "", src, flags=re.S)
    for forbidden in ("save_screening_to_db", "screen_ternary", "run_screening", "run_binary_ensemble", "calphad_ensemble", "calphad_dft", "calphad_run_samples", "link_run_to_sample",
                      "UPDATE ", "DELETE ", "TRUNCATE", "CREATE ", "DROP ", "ALTER "):
        assert forbidden not in code, forbidden
    assert code.count(".execute(") == 2 and "INSERT INTO" not in code and "insert_statement(row)" in code
    assert code.count("fetch_cached_screening") >= 2 and "desktop_screening_hook" in code


def test_the_module_has_no_hard_coded_connection_data():
    code = (STAGE5 / "funnel_run.py").read_text(encoding="utf-8")
    assert "password" not in code.lower() and "192.168" not in code and "POSTGRES_" not in code and "psycopg2.connect()" in code


def test_there_is_no_gate1_argument_in_the_parser():
    dests = {a.dest for a in FR.build_parser()._actions}
    assert not [d for d in dests if "gate1" in d] and "gate2_tier" in dests and "commit" in dests


# ---------------------------------------------------------------------------------------------- the real thing, where it can run
def test_the_default_formula_helpers_equal_the_test_doubles_where_pymatgen_exists():
    pytest.importorskip("pymatgen")
    pytest.importorskip("pycalphad")
    gate3 = FR.default_gate3()
    comp = {"Nd": 11.76, "Fe": 82.35, "B": 5.88}
    assert gate3.composition_to_formula(comp) == ctf(comp)
    assert gate3.stage5_formula("Nd2Fe14B", {"Nd": 2, "Fe": 14, "B": 1}) == "Nd2Fe14B"
    assert FR.parse_composition("Nd2Fe14B")[0] == {"Nd": 2.0, "Fe": 14.0, "B": 1.0}


def test_a_dry_run_with_the_real_track_b_on_synthetic_data_and_a_fake_cache(monkeypatch):
    pytest.importorskip("sklearn")
    import track_b_predict as T
    from test_track_b_predict import QUERY, synthetic_nims
    monkeypatch.setattr(F, "_track_b_module", _REAL_CONVERTER)
    ctx = T.prepare(synthetic_nims())
    seen = []

    def real_track_b(composition, anneal_time_h, anneal_temp_K, field_T, data_path):
        seen.append(copy.deepcopy(composition))
        return T.predict(ctx, composition, anneal_time_h, anneal_temp_K, field_T)
    composition = json.dumps(QUERY)                                   # La, Fe, Si and 1.4 Cr: a doped ternary
    route = R.route_gate3(QUERY)
    assert route["gate3_mode"] == "parent_ternary_doped"
    parent_formula = host_formula(QUERY)
    gate3 = FakeGate3(cache={parent_formula: cached_run(parent_formula, 9)})
    code, out, err, _ = run(["--composition", composition, *BASE, "--field-T", "2"], tb=real_track_b, gate3=gate3)
    assert code == 0 and err == "" and "DRY RUN: nothing written" in out
    assert seen == [QUERY] and gate3.fetched == [parent_formula]
    row, _ = FR.build_row(vars(FR.build_parser().parse_args(["--composition", composition, *BASE, "--field-T", "2"])), track_b_fn=real_track_b,
                          gate3=FakeGate3(cache={parent_formula: cached_run(parent_formula, 9)}), parse_formula=parse)
    x, _ = T.query_to_true_fractions(QUERY)
    assert "Cr" in json.loads(row["composition_at_frac"]) and json.loads(row["composition_at_frac"]) == {k: round(v, 9) for k, v in x.items() if round(v, 9) != 0}
    assert row["gate4_domain_status"] in F.STATUSES and row["gate3_calphad_run_id"] == 9 and row["gate3_verdict"] is None
    assert hashlib.sha256(row["payload_canonical"].encode()).hexdigest() == row["payload_sha256"]
