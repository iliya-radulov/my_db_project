"""Step B2: the database tests of 013_funnel_predictions.sql. They run only against a scratch connection and are skipped otherwise.

How to run them (nothing is ever applied to schema alloy_lab):
    export PGHOST=... PGPORT=... PGUSER=... PGPASSWORD=...      # the usual libpq variables of a SCRATCH server or database
    export PGDATABASE=...                                       # required here, so that no default database is hit by accident
    export FUNNEL_SCRATCH_SCHEMA=funnel_scratch_b2             # a schema name that does NOT exist yet
    python -m pytest stage_five/tests/test_funnel_db.py

Every test runs inside ONE transaction that is rolled back at the end (each test inside its own savepoint): the module creates the
scratch schema in that transaction, applies the SQL file with its first line (SET search_path) pointed at the scratch schema, and
rolls everything back. Nothing is committed. The run is refused if FUNNEL_SCRATCH_SCHEMA is alloy_lab (or a system schema), has an odd
name, or already exists. Needs psycopg2.
"""
import json
import os
import re
from pathlib import Path

import pytest

import funnel_freeze as F                              # stage_five is on sys.path via conftest.py

SQL_PATH = Path(__file__).resolve().parents[1] / "013_funnel_predictions.sql"
SCHEMA = os.environ.get("FUNNEL_SCRATCH_SCHEMA", "").strip()

if not SCHEMA:
    pytest.skip("database tests skipped: FUNNEL_SCRATCH_SCHEMA is not set (see the docstring of this file for the scratch connection)",
                allow_module_level=True)
if not (os.environ.get("PGDATABASE") or os.environ.get("PGSERVICE")):
    pytest.skip("database tests skipped: no scratch connection configured (set PGDATABASE or PGSERVICE and the other libpq variables)",
                allow_module_level=True)
psycopg2 = pytest.importorskip("psycopg2", reason="database tests skipped: psycopg2 is not installed")

from test_funnel_freeze import FRACTIONS, row_for, track_b      # noqa: E402  (the same hand-built Track B outputs)

SCRATCH_NAME = SCHEMA.strip('"').lower()                 # the scratch schema; a constant, because the connection object takes no new attributes
FORBIDDEN_SCHEMAS = {"alloy_lab", "public", "information_schema"}
CHECK, NOT_NULL, FK, RESTRICT, BAD_JSON = "23514", "23502", "23503", "23001", "22P02"
FK_TRUNCATE = "0A000"            # PostgreSQL refuses a plain TRUNCATE of a referenced table itself, before any trigger is reached


# ---------------------------------------------------------------------------------------------- the scratch transaction
def _migration_text(schema):
    lines = SQL_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
    assert lines[0].strip() == "SET search_path TO alloy_lab;"
    text = f"SET search_path TO {schema};\n" + "".join(lines[1:])
    assert "alloy_lab" not in text                       # the real schema is never named in what is sent to the server
    return text


@pytest.fixture(scope="module")
def conn():
    name = SCRATCH_NAME
    if name in FORBIDDEN_SCHEMAS or name.startswith("pg_") or not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", name):
        pytest.fail(f"refusing to run: FUNNEL_SCRATCH_SCHEMA={SCHEMA!r} is not a valid scratch schema name "
                    "(never alloy_lab, public or a system schema)", pytrace=False)
    connection = psycopg2.connect()                      # libpq variables only
    try:
        cur = connection.cursor()
        cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (name,))
        if cur.fetchone():
            pytest.fail(f"refusing to run: the schema {name!r} already exists; these tests create their own scratch schema inside a "
                        "transaction and roll it back, so give a name that is not in use", pytrace=False)
        cur.execute(f"CREATE SCHEMA {name}")
        cur.execute(_migration_text(name))
        yield connection
    finally:
        connection.rollback()                            # nothing is ever committed
        connection.close()


@pytest.fixture()
def cur(conn):
    c = conn.cursor()
    c.execute("SAVEPOINT test_start")
    yield c
    c.execute("ROLLBACK TO SAVEPOINT test_start")


# ---------------------------------------------------------------------------------------------- helpers
def _insert_sql():
    marks = ["%s::jsonb" if c in F.JSONB_COLUMNS else "%s" for c in F.INSERT_COLUMNS]
    return f"INSERT INTO funnel_predictions ({', '.join(F.INSERT_COLUMNS)}) VALUES ({', '.join(marks)}) RETURNING id"


def insert(cur, row):
    cur.execute(_insert_sql(), tuple(row[c] for c in F.INSERT_COLUMNS))      # no Python validation: the database must refuse by itself
    return cur.fetchone()[0]


def refused(cur, sql, params=None, *, state, constraint=None, column=None):
    """The statement must fail with this SQLSTATE (one, or any of a tuple) and constraint or column; effects are rolled back."""
    states = {state} if isinstance(state, str) else set(state)
    cur.execute("SAVEPOINT attempt")
    try:
        cur.execute(sql, params)
    except psycopg2.Error as err:
        cur.execute("ROLLBACK TO SAVEPOINT attempt")
        assert err.pgcode in states, f"SQLSTATE {err.pgcode}, expected {sorted(states)}: {err}"
        if constraint:
            assert err.diag.constraint_name == constraint, f"constraint {err.diag.constraint_name}, expected {constraint}"
        if column:
            assert err.diag.column_name == column
        return str(err)
    cur.execute("ROLLBACK TO SAVEPOINT attempt")
    pytest.fail("the database accepted a statement that must be refused: " + sql[:80])


def one(cur, sql, params=None):
    cur.execute(sql, params)
    return cur.fetchone()


def rows(cur, sql, params=None):
    cur.execute(sql, params)
    return cur.fetchall()


def insert_outcome(cur, prediction_id, *, tc=None, ds=None, field=None, composition=None, source="doi:10.0/test", notes=None):
    cur.execute("INSERT INTO funnel_outcomes (prediction_id, measured_composition_frac, measured_tc_k, measured_abs_ds_j_kg_k, "
                "measured_field_t, source, notes) VALUES (%s, %s::jsonb, %s, %s, %s, %s, %s) RETURNING id",
                (prediction_id, None if composition is None else json.dumps(composition), tc, ds, field, source, notes))
    return cur.fetchone()[0]


# ---------------------------------------------------------------------------------------------- the scratch schema itself
def test_the_tests_run_in_the_scratch_schema_and_never_in_the_real_one(cur):
    assert one(cur, "SHOW search_path")[0].strip('"').lower() == SCRATCH_NAME != "alloy_lab"
    assert one(cur, "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = %s AND c.relname IN ('funnel_predictions', 'funnel_outcomes')", (SCRATCH_NAME,))[0] == 2


def test_applying_the_file_a_second_time_changes_nothing_and_keeps_the_rows_and_triggers(cur):
    objects = ("SELECT 'c', conname FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE n.nspname = %s "
               "UNION ALL SELECT 't', tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON "
               "n.oid = c.relnamespace WHERE n.nspname = %s AND NOT tgisinternal "
               "UNION ALL SELECT 'r', c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s "
               "UNION ALL SELECT 'f', proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = %s "
               "ORDER BY 1, 2")
    args = (SCRATCH_NAME,) * 4
    before = rows(cur, objects, args)
    assert len([r for r in before if r[0] == "t"]) == 4 and len([r for r in before if r[0] == "c"]) >= 11
    pid = insert(cur, row_for())
    cur.execute(_migration_text(SCRATCH_NAME))
    cur.execute(_migration_text(SCRATCH_NAME))
    assert rows(cur, objects, args) == before
    assert one(cur, "SELECT count(*) FROM funnel_predictions WHERE id = %s", (pid,))[0] == 1
    refused(cur, "UPDATE funnel_predictions SET notes = 'x'", state=RESTRICT)                   # the triggers were recreated
    refused(cur, "TRUNCATE funnel_predictions, funnel_outcomes", state=RESTRICT)
    refused(cur, "TRUNCATE funnel_outcomes", state=RESTRICT)


# ---------------------------------------------------------------------------------------------- accepted rows
@pytest.mark.parametrize("status", F.STATUSES)
def test_a_valid_row_of_every_status_is_accepted_and_reads_back(cur, status):
    row = row_for(status)
    pid = insert(cur, row)
    got = one(cur, "SELECT gate4_domain_status, gate4_nn_distance, gate4_pred_tc_k, gate4_pred_abs_ds_j_kg_k, gate4_field_t, "
                   "is_retrospective, created_at IS NOT NULL, payload_json = payload_canonical::jsonb FROM funnel_predictions "
                   "WHERE id = %s", (pid,))
    assert got == (status, row["gate4_nn_distance"], row["gate4_pred_tc_k"], row["gate4_pred_abs_ds_j_kg_k"], row["gate4_field_t"],
                   False, True, True)
    assert one(cur, "SELECT composition_at_frac FROM funnel_predictions WHERE id = %s", (pid,))[0] == FRACTIONS


def test_the_sql_hash_equals_the_python_hash_also_for_non_ascii_text(cur):
    payload = {"contract_version": "2.1-test", "note": "Fe₂O₃ é \U0001f600 中"}
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)        # real UTF-8 characters, not escapes
    assert not text.isascii()
    row = row_for()
    row.update(payload_canonical=text, payload_json=text, payload_sha256=F.payload_sha256(text))
    pid = insert(cur, row)
    assert one(cur, "SELECT payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex') FROM funnel_predictions "
                    "WHERE id = %s", (pid,))[0] is True


def test_the_python_canonical_text_of_a_real_looking_payload_is_accepted_as_jsonb(cur):
    row = row_for(gate1_verdict="v1", gate3_calphad_run_id=7, anneal_time_h=24, anneal_temp_K=1273.5, field_T=2.0)
    pid = insert(cur, row)
    assert one(cur, "SELECT payload_json -> 'gates' ->> 'gate3_calphad_run_id', payload_json -> 'query' -> 'anneal_temp_K' "
                    "FROM funnel_predictions WHERE id = %s", (pid,)) == ("7", 1273.5)
    assert one(cur, "SELECT payload_json -> 'track_b' -> 'predictions' -> 'Tc' -> 'primary' -> 'value' "
                    "FROM funnel_predictions WHERE id = %s", (pid,))[0] == row["gate4_pred_tc_k"]


def test_a_missing_field_gives_a_row_with_tc_and_without_ds_and_field(cur):
    row = row_for("in_family", track_b=track_b("in_family", field=None), field_T=None)
    assert row["gate4_pred_tc_k"] is not None and row["gate4_pred_abs_ds_j_kg_k"] is None and row["gate4_field_t"] is None
    pid = insert(cur, row)
    assert one(cur, "SELECT gate4_pred_tc_k IS NOT NULL, gate4_pred_abs_ds_j_kg_k IS NULL, gate4_field_t IS NULL "
                    "FROM funnel_predictions WHERE id = %s", (pid,)) == (True, True, True)


def test_defaults_and_the_minimal_row(cur):
    row = row_for()
    cur.execute("INSERT INTO funnel_predictions (contract_version, formula_input, composition_at_frac, gate4_domain_status, "
                "payload_canonical, payload_json, payload_sha256) VALUES (%s, %s, %s::jsonb, 'not_run', %s, %s::jsonb, %s) "
                "RETURNING id, is_retrospective, created_at, ledger_entry_id, system_key, gate1_verdict, gate2_tier, gate3_mode, "
                "gate3_verdict, gate3_calphad_run_id, gate4_nn_distance, notes",
                ("2.1-test", "x", row["composition_at_frac"], row["payload_canonical"], row["payload_json"], row["payload_sha256"]))
    got = cur.fetchone()
    assert got[1] is False and got[2] is not None and all(v is None for v in got[3:])


def test_there_is_no_unique_constraint_so_an_identical_rerun_is_stored_again(cur):
    row = row_for()
    first, second = insert(cur, row), insert(cur, row)
    assert second > first
    assert one(cur, "SELECT count(*), count(DISTINCT payload_sha256) FROM funnel_predictions WHERE payload_sha256 = %s",
               (row["payload_sha256"],)) == (2, 1)
    assert one(cur, "SELECT count(*) FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = current_schema() AND c.relname = 'funnel_predictions' AND i.indisunique AND NOT i.indisprimary")[0] == 0
    assert one(cur, "SELECT count(*) FROM pg_indexes WHERE schemaname = current_schema() AND tablename = 'funnel_predictions' "
                    "AND position('(payload_sha256)' in indexdef) > 0")[0] == 1                                   # the plain index exists


def test_the_insert_statement_of_funnel_freeze_is_the_one_used_here_and_works(cur):
    row = row_for()
    sql, params = F.insert_statement(row)
    assert sql == _insert_sql()
    cur.execute(sql, params)
    assert cur.fetchone()[0] > 0


# ---------------------------------------------------------------------------------------------- refused rows: every check once
def _broken(**changes):
    row = row_for("in_family")
    row.update(changes)
    return row


CHECK_CASES = [
    ("funnel_predictions_numbers_only_in_domain", "out_of_domain status with a prediction",
     lambda: _broken(gate4_domain_status="out_of_domain")),
    ("funnel_predictions_numbers_only_in_domain", "not_run status with a prediction",
     lambda: _broken(gate4_domain_status="not_run")),
    ("funnel_predictions_numbers_only_in_domain", "out_of_domain status with a Tc alone",
     lambda: _broken(gate4_domain_status="out_of_domain", gate4_pred_abs_ds_j_kg_k=None, gate4_field_t=None)),
    ("funnel_predictions_numbers_only_in_domain", "not_run status with a field and |dS| alone",
     lambda: _broken(gate4_domain_status="not_run", gate4_pred_tc_k=None)),
    ("funnel_predictions_field_paired_with_ds", "a field without |dS|", lambda: _broken(gate4_pred_abs_ds_j_kg_k=None)),
    ("funnel_predictions_field_paired_with_ds", "|dS| without a field", lambda: _broken(gate4_field_t=None)),
    ("funnel_predictions_field_positive", "field zero", lambda: _broken(gate4_field_t=0.0)),
    ("funnel_predictions_field_positive", "field negative", lambda: _broken(gate4_field_t=-2.0)),
    ("funnel_predictions_contract_version_not_blank", "empty contract_version", lambda: _broken(contract_version="")),
    ("funnel_predictions_contract_version_not_blank", "blank contract_version", lambda: _broken(contract_version="   ")),
    ("funnel_predictions_gate4_domain_status_valid", "an unknown status",
     lambda: _broken(gate4_domain_status="almost", gate4_nn_distance=None, gate4_pred_tc_k=None, gate4_pred_abs_ds_j_kg_k=None,
                     gate4_field_t=None)),
    ("funnel_predictions_payload_sha256_matches", "a wrong hash", lambda: _broken(payload_sha256="0" * 64)),
    ("funnel_predictions_payload_sha256_matches", "an upper-case hash", lambda: _broken(payload_sha256=row_for()["payload_sha256"].upper())),
    ("funnel_predictions_payload_sha256_matches", "a truncated hash", lambda: _broken(payload_sha256=row_for()["payload_sha256"][:-1])),
    ("funnel_predictions_payload_sha256_matches", "a canonical text changed after hashing",
     lambda: _broken(payload_canonical=row_for()["payload_canonical"] + " ")),
    ("funnel_predictions_payload_json_matches", "a payload_json that is another document",
     lambda: _broken(payload_json='{"contract_version":"other"}')),
]


@pytest.mark.parametrize("check, why, make", CHECK_CASES, ids=[c[1] for c in CHECK_CASES])
def test_every_check_refuses_its_breakage_with_its_own_name(cur, check, why, make):
    row = make()
    with pytest.raises(ValueError, match=check):                                  # the Python mirror says the same
        F.validate_row(row)
    refused(cur, _insert_sql(), tuple(row[c] for c in F.INSERT_COLUMNS), state=CHECK, constraint=check)
    assert one(cur, "SELECT count(*) FROM funnel_predictions")[0] == 0


def test_not_null_columns_and_invalid_json_are_refused(cur):
    for column in ("contract_version", "formula_input", "composition_at_frac", "gate4_domain_status", "payload_canonical",
                   "payload_json", "payload_sha256", "is_retrospective"):
        row = row_for()
        row[column] = None
        refused(cur, _insert_sql(), tuple(row[c] for c in F.INSERT_COLUMNS), state=NOT_NULL, column=column)
    row = row_for()
    row["payload_json"] = "this is not json"
    refused(cur, _insert_sql(), tuple(row[c] for c in F.INSERT_COLUMNS), state=BAD_JSON)
    row = row_for()
    row["payload_canonical"] = "this is not json"
    row["payload_json"] = "{}"
    row["payload_sha256"] = F.payload_sha256("this is not json")
    refused(cur, _insert_sql(), tuple(row[c] for c in F.INSERT_COLUMNS), state=BAD_JSON)         # the cast in the CHECK fails


def test_no_verdict_value_is_checked_in_sql_gate_texts_are_free(cur):
    for text in ("anything at all", "", "PASS", "x" * 500):
        pid = insert(cur, row_for(gate1_verdict=text, gate2_tier=text, gate3_mode=text, gate3_verdict=text))
        assert one(cur, "SELECT gate1_verdict, gate3_verdict FROM funnel_predictions WHERE id = %s", (pid,)) == (text, text)


# ---------------------------------------------------------------------------------------------- immutability
def test_update_and_delete_are_refused_and_leave_the_row_unchanged(cur):
    pid = insert(cur, row_for(notes="original"))
    for statement in ("UPDATE funnel_predictions SET notes = 'changed' WHERE id = %s",
                      "UPDATE funnel_predictions SET gate4_pred_tc_k = 1.0 WHERE id = %s",
                      "UPDATE funnel_predictions SET payload_canonical = payload_canonical WHERE id = %s",
                      "DELETE FROM funnel_predictions WHERE id = %s"):
        message = refused(cur, statement, (pid,), state=RESTRICT)
        assert "refused" in message and "funnel_predictions" in message
    refused(cur, "UPDATE funnel_predictions SET notes = 'changed'", state=RESTRICT)
    refused(cur, "DELETE FROM funnel_predictions", state=RESTRICT)
    assert one(cur, "SELECT notes, count(*) OVER () FROM funnel_predictions WHERE id = %s", (pid,)) == ("original", 1)


@pytest.mark.parametrize("statement", ["TRUNCATE TABLE funnel_predictions CASCADE", "TRUNCATE funnel_predictions, funnel_outcomes",
                                       "TRUNCATE funnel_predictions, funnel_outcomes RESTART IDENTITY CASCADE"])
def test_truncate_of_the_predictions_is_refused_by_the_trigger(cur, statement):
    pid = insert(cur, row_for())
    assert "refused" in refused(cur, statement, state=RESTRICT)                   # the forms the foreign key does not stop
    assert one(cur, "SELECT count(*) FROM funnel_predictions WHERE id = %s", (pid,))[0] == 1


@pytest.mark.parametrize("statement", ["TRUNCATE funnel_predictions", "TRUNCATE funnel_predictions RESTART IDENTITY"])
def test_a_plain_truncate_of_the_predictions_is_refused_too(cur, statement):
    pid = insert(cur, row_for())
    refused(cur, statement, state=(RESTRICT, FK_TRUNCATE))                        # by the foreign key of funnel_outcomes, before the trigger
    assert one(cur, "SELECT count(*) FROM funnel_predictions WHERE id = %s", (pid,))[0] == 1


def test_the_outcomes_are_immutable_too(cur):
    pid = insert(cur, row_for())
    oid = insert_outcome(cur, pid, tc=300.0, notes="original")
    refused(cur, "UPDATE funnel_outcomes SET notes = 'changed' WHERE id = %s", (oid,), state=RESTRICT)
    refused(cur, "UPDATE funnel_outcomes SET measured_tc_k = 1 WHERE id = %s", (oid,), state=RESTRICT)
    refused(cur, "DELETE FROM funnel_outcomes WHERE id = %s", (oid,), state=RESTRICT)
    refused(cur, "TRUNCATE funnel_outcomes", state=RESTRICT)
    refused(cur, "TRUNCATE funnel_outcomes, funnel_predictions CASCADE", state=RESTRICT)
    assert one(cur, "SELECT notes FROM funnel_outcomes WHERE id = %s", (oid,))[0] == "original"


# ---------------------------------------------------------------------------------------------- funnel_outcomes
def test_an_outcome_needs_an_existing_prediction_and_a_source(cur):
    refused(cur, "INSERT INTO funnel_outcomes (prediction_id, source) VALUES (999999, 's')", state=FK)
    pid = insert(cur, row_for())
    refused(cur, "INSERT INTO funnel_outcomes (prediction_id, source) VALUES (%s, NULL)", (pid,), state=NOT_NULL, column="source")
    refused(cur, "INSERT INTO funnel_outcomes (source) VALUES ('s')", state=NOT_NULL, column="prediction_id")


def test_outcome_checks_pair_the_field_with_ds_and_keep_it_positive(cur):
    pid = insert(cur, row_for())
    refused(cur, "INSERT INTO funnel_outcomes (prediction_id, measured_field_t, source) VALUES (%s, 2.0, 's')", (pid,), state=CHECK,
            constraint="funnel_outcomes_field_paired_with_ds")
    refused(cur, "INSERT INTO funnel_outcomes (prediction_id, measured_abs_ds_j_kg_k, source) VALUES (%s, 3.0, 's')", (pid,), state=CHECK,
            constraint="funnel_outcomes_field_paired_with_ds")
    for field in (0.0, -1.0):
        refused(cur, "INSERT INTO funnel_outcomes (prediction_id, measured_abs_ds_j_kg_k, measured_field_t, source) "
                     "VALUES (%s, 3.0, %s, 's')", (pid, field), state=CHECK, constraint="funnel_outcomes_field_positive")
    insert_outcome(cur, pid, tc=300.0)                                            # Tc alone is fine
    insert_outcome(cur, pid, ds=3.0, field=2.0)                                   # a pair is fine
    insert_outcome(cur, pid, composition={"Fe": 1.0})                             # a composition alone is fine


def test_several_outcomes_per_prediction_are_allowed(cur):
    pid = insert(cur, row_for())
    ids = [insert_outcome(cur, pid, tc=300.0 + k, source=f"doi:10.0/{k}") for k in range(3)]
    assert len(set(ids)) == 3
    assert one(cur, "SELECT count(*) FROM v_funnel_outcomes WHERE prediction_id = %s", (pid,))[0] == 3


# ---------------------------------------------------------------------------------------------- the views
def _prediction(cur, status="in_family", fractions=None, **kw):
    row = row_for(status, composition_at_frac=fractions or {"Fe": 0.8, "La": 0.2}, **kw)
    return insert(cur, row), row


def _view(cur, outcome_id):
    cur.execute("SELECT * FROM v_funnel_outcomes WHERE outcome_id = %s", (outcome_id,))
    names = [d[0] for d in cur.description]
    return dict(zip(names, cur.fetchone()))


def test_the_columns_of_the_outcome_view(cur):
    pid, _ = _prediction(cur)
    oid = insert_outcome(cur, pid, tc=300.0)
    got = _view(cur, oid)
    for name in ("outcome_id", "prediction_id", "gate4_domain_status", "gate4_pred_tc_k", "measured_tc_k", "tc_error_k", "ds_field_match",
                 "abs_ds_error_j_kg_k", "composition_drift"):
        assert name in got
    assert got["outcome_id"] == oid and got["prediction_id"] == pid and got["gate4_domain_status"] == "in_family"


def test_tc_error_is_predicted_minus_measured_and_null_if_either_is_missing(cur):
    pid, row = _prediction(cur)
    predicted = row["gate4_pred_tc_k"]
    assert _view(cur, insert_outcome(cur, pid, tc=predicted + 9.5))["tc_error_k"] == pytest.approx(-9.5)
    assert _view(cur, insert_outcome(cur, pid, tc=predicted - 4.0))["tc_error_k"] == pytest.approx(4.0)
    assert _view(cur, insert_outcome(cur, pid, ds=3.0, field=2.0))["tc_error_k"] is None            # no measured Tc
    withheld, _ = _prediction(cur, "out_of_domain")
    got = _view(cur, insert_outcome(cur, withheld, tc=300.0))
    assert got["tc_error_k"] is None and got["gate4_pred_tc_k"] is None and got["gate4_domain_status"] == "out_of_domain"


def test_the_ds_error_exists_only_when_the_fields_match_within_one_micro_tesla(cur):
    pid, row = _prediction(cur)                                                   # |dS| 4.2 at 2 T
    pred_ds = row["gate4_pred_abs_ds_j_kg_k"]
    same = _view(cur, insert_outcome(cur, pid, ds=3.5, field=2.0))
    assert same["ds_field_match"] is True and same["abs_ds_error_j_kg_k"] == pytest.approx(pred_ds - 3.5)
    near = _view(cur, insert_outcome(cur, pid, ds=3.5, field=2.0000005))                          # 5e-7 T away
    assert near["ds_field_match"] is True and near["abs_ds_error_j_kg_k"] == pytest.approx(pred_ds - 3.5)
    far = _view(cur, insert_outcome(cur, pid, ds=3.5, field=2.00001))                             # 1e-5 T away
    assert far["ds_field_match"] is False and far["abs_ds_error_j_kg_k"] is None
    other = _view(cur, insert_outcome(cur, pid, ds=6.0, field=5.0))
    assert other["ds_field_match"] is False and other["abs_ds_error_j_kg_k"] is None
    assert other["measured_abs_ds_j_kg_k"] == 6.0 and other["measured_field_t"] == 5.0              # the numbers are still shown


def test_the_field_flag_is_never_null(cur):
    pid, _ = _prediction(cur)
    no_measured_field = _view(cur, insert_outcome(cur, pid, tc=300.0))
    assert no_measured_field["ds_field_match"] is False and no_measured_field["abs_ds_error_j_kg_k"] is None
    no_predicted_field, _ = _prediction(cur, track_b=track_b("in_family", field=None), field_T=None)
    got = _view(cur, insert_outcome(cur, no_predicted_field, ds=3.0, field=2.0))
    assert got["ds_field_match"] is False and got["abs_ds_error_j_kg_k"] is None and got["gate4_field_t"] is None
    withheld, _ = _prediction(cur, "not_run")
    got = _view(cur, insert_outcome(cur, withheld, ds=3.0, field=2.0))
    assert got["ds_field_match"] is False and got["abs_ds_error_j_kg_k"] is None


@pytest.mark.parametrize("predicted, measured, drift", [
    ({"Fe": 0.8, "La": 0.2}, {"Fe": 0.8, "La": 0.2}, 0.0),
    ({"Fe": 0.8, "La": 0.2}, {"Fe": 0.7, "La": 0.2, "Si": 0.1}, 0.1),                  # an element only in the measurement counts
    ({"Fe": 1.0}, {"Fe": 0.5, "La": 0.5}, 0.5),                                        # an element only in the prediction counts
    ({"Fe": 1.0}, {"Ni": 1.0}, 1.0),                                                   # disjoint
    ({"Fe": 0.5, "La": 0.3, "Si": 0.2}, {"La": 0.3, "Si": 0.1, "Fe": 0.4, "Ni": 0.2}, 0.2),
])
def test_composition_drift_is_half_the_l1_distance_over_the_union_of_elements(cur, predicted, measured, drift):
    pid, _ = _prediction(cur, fractions=predicted)
    assert _view(cur, insert_outcome(cur, pid, tc=300.0, composition=measured))["composition_drift"] == pytest.approx(drift, abs=1e-12)


def test_composition_drift_is_null_without_a_usable_measured_composition(cur):
    pid, _ = _prediction(cur)
    assert _view(cur, insert_outcome(cur, pid, tc=300.0))["composition_drift"] is None                  # not reported
    for odd in ("null", "[1, 2]", '"Fe"', "3"):                                                           # JSON that is not an object
        cur.execute("INSERT INTO funnel_outcomes (prediction_id, measured_composition_frac, source) VALUES (%s, %s::jsonb, 's') "
                    "RETURNING id", (pid, odd))
        assert _view(cur, cur.fetchone()[0])["composition_drift"] is None
    assert one(cur, "SELECT count(*) FROM v_funnel_outcomes")[0] == 5                                    # and the view does not fail


def test_pending_lists_the_predictions_without_an_outcome_until_one_arrives(cur):
    a, _ = _prediction(cur)
    b, _ = _prediction(cur, "out_of_domain")
    pending = {r[0] for r in rows(cur, "SELECT prediction_id FROM v_funnel_pending")}
    assert {a, b} <= pending
    insert_outcome(cur, a, tc=300.0)
    assert {r[0] for r in rows(cur, "SELECT prediction_id FROM v_funnel_pending")} == {b}
    insert_outcome(cur, a, tc=301.0)                                              # a second outcome does not bring it back
    assert {r[0] for r in rows(cur, "SELECT prediction_id FROM v_funnel_pending")} == {b}
    cur.execute("SELECT * FROM v_funnel_pending WHERE prediction_id = %s", (b,))
    got = dict(zip([d[0] for d in cur.description], cur.fetchone()))
    assert got["gate4_domain_status"] == "out_of_domain" and got["contract_version"] == "2.1-test" and got["formula_input"] == "LaFe13Si2"


def test_the_views_do_not_change_what_is_stored(cur):
    pid, row = _prediction(cur)
    insert_outcome(cur, pid, tc=300.0, composition={"Fe": 1.0})
    rows(cur, "SELECT * FROM v_funnel_outcomes")
    rows(cur, "SELECT * FROM v_funnel_pending")
    assert one(cur, "SELECT payload_sha256, composition_at_frac FROM funnel_predictions WHERE id = %s", (pid,)) == \
        (row["payload_sha256"], {"Fe": 0.8, "La": 0.2})
