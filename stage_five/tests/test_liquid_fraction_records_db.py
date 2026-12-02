"""Step C5: the database tests of 014_liquid_fraction_records.sql. They run only against a scratch connection and are skipped otherwise.

How to run them (nothing is ever applied to schema alloy_lab):
    export PGHOST=... PGPORT=... PGUSER=... PGPASSWORD=...      # the usual libpq variables of a SCRATCH server or database
    export PGDATABASE=...                                       # required here, so that no default database is hit by accident
    export FUNNEL_SCRATCH_SCHEMA=lf_scratch_c5                  # a schema name that does NOT exist yet
    python -m pytest stage_five/tests/test_liquid_fraction_records_db.py

Same scheme as test_funnel_db.py (013): the module creates the scratch schema inside ONE transaction, applies the SQL file with its first
line (SET search_path) pointed at the scratch schema, runs every test inside its own savepoint, and rolls everything back at the end.
Nothing is committed. The run is refused if FUNNEL_SCRATCH_SCHEMA is alloy_lab (or a system schema), has an odd name, or already exists.
Needs psycopg2.
"""
import copy
import json
import os
import re
from pathlib import Path

import pytest

import funnel_freeze as F                              # stage_five is on sys.path via conftest.py
import liquid_fraction_load as LL

STAGE5 = Path(__file__).resolve().parents[1]
SQL_PATH = STAGE5 / "014_liquid_fraction_records.sql"
RECORDS = STAGE5 / "records"
SCHEMA = os.environ.get("FUNNEL_SCRATCH_SCHEMA", "").strip()

if not SCHEMA:
    pytest.skip("database tests skipped: FUNNEL_SCRATCH_SCHEMA is not set (see the docstring of this file for the scratch connection)",
                allow_module_level=True)
if not (os.environ.get("PGDATABASE") or os.environ.get("PGSERVICE")):
    pytest.skip("database tests skipped: no scratch connection configured (set PGDATABASE or PGSERVICE and the other libpq variables)",
                allow_module_level=True)
psycopg2 = pytest.importorskip("psycopg2", reason="database tests skipped: psycopg2 is not installed")

SCRATCH_NAME = SCHEMA.strip('"').lower()
FORBIDDEN_SCHEMAS = {"alloy_lab", "public", "information_schema"}
CHECK, NOT_NULL, FK, RESTRICT, UNIQUE = "23514", "23502", "23503", "23001", "23505"
FK_TRUNCATE = "0A000"            # PostgreSQL refuses a plain TRUNCATE of a referenced table itself, before any trigger is reached
NAMES = ["liquid_fraction_B-Fe-Nd_Nd2Fe14B.json", "liquid_fraction_Fe-La-Si_La7.1Fe82.1Si10.8.json",
         "liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json"]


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
def one(cur, sql, params=None):
    cur.execute(sql, params)
    return cur.fetchone()


def rows(cur, sql, params=None):
    cur.execute(sql, params)
    return cur.fetchall()


def refused(cur, sql, params=None, *, state, constraint=None):
    """The statement must fail with this SQLSTATE (one, or any of a tuple) and constraint; effects are rolled back."""
    states = {state} if isinstance(state, str) else set(state)
    cur.execute("SAVEPOINT attempt")
    try:
        cur.execute(sql, params)
    except psycopg2.Error as err:
        cur.execute("ROLLBACK TO SAVEPOINT attempt")
        assert err.pgcode in states, f"SQLSTATE {err.pgcode}, expected {sorted(states)}: {err}"
        if constraint:
            assert err.diag.constraint_name == constraint, f"constraint {err.diag.constraint_name}, expected {constraint}"
        return str(err)
    cur.execute("ROLLBACK TO SAVEPOINT attempt")
    pytest.fail("the database accepted a statement that must be refused: " + sql[:80])


def load_all(cur):
    return LL.load_records(cur.connection, SCRATCH_NAME, RECORDS, apply=True)


def record_row_sql_params(key=0):
    """A valid row for liquid_fraction_records, made by the Python side."""
    rec = json.loads((RECORDS / NAMES[key]).read_text(encoding="utf-8"))
    row, _ = LL.record_to_rows(rec, NAMES[key])
    return row


def insert_record(cur, row):
    cur.execute(LL._record_sql(SCRATCH_NAME).replace("ON CONFLICT (payload_sha256) DO NOTHING ", ""), LL._record_params(row))
    return cur.fetchone()[0]


def insert_point(cur, record_id, label="c", t=800.0, f=0.0, status="ok", dropped=None):
    cur.execute("INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status, dropped_phase) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id", (record_id, label, t, f, status, dropped))
    return cur.fetchone()[0]


# ---------------------------------------------------------------------------------------------- the scratch schema itself
def test_the_tests_run_in_the_scratch_schema_and_never_in_the_real_one(cur):
    assert one(cur, "SHOW search_path")[0].strip('"').lower() == SCRATCH_NAME != "alloy_lab"
    assert one(cur, "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = %s AND c.relname IN ('liquid_fraction_records', 'liquid_fraction_points', "
                    "'v_liquid_fraction_summary')", (SCRATCH_NAME,))[0] == 3


def test_applying_the_file_a_second_time_changes_nothing_and_keeps_the_rows_and_triggers(cur):
    objects = ("SELECT 'c', conname FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE n.nspname = %s "
               "UNION ALL SELECT 't', tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_namespace n ON "
               "n.oid = c.relnamespace WHERE n.nspname = %s AND NOT tgisinternal "
               "UNION ALL SELECT 'r', c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s "
               "UNION ALL SELECT 'f', proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = %s "
               "ORDER BY 1, 2")
    args = (SCRATCH_NAME,) * 4
    before = rows(cur, objects, args)
    assert len([r for r in before if r[0] == "t"]) == 4 and len([r for r in before if r[0] == "c"]) >= 9
    load_all(cur)
    cur.execute(_migration_text(SCRATCH_NAME))
    cur.execute(_migration_text(SCRATCH_NAME))
    assert rows(cur, objects, args) == before
    assert one(cur, "SELECT count(*) FROM liquid_fraction_records")[0] == 3 and one(cur, "SELECT count(*) FROM liquid_fraction_points")[0] == 880
    refused(cur, "UPDATE liquid_fraction_records SET record_file = 'x'", state=RESTRICT)           # the triggers were recreated
    refused(cur, "TRUNCATE liquid_fraction_points", state=RESTRICT)


def test_the_file_touches_no_object_of_another_migration(cur):
    created = {r[0] for r in rows(cur, "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                                       "WHERE n.nspname = %s AND c.relkind IN ('r', 'v', 'S')", (SCRATCH_NAME,))}
    assert created == {"liquid_fraction_records", "liquid_fraction_points", "v_liquid_fraction_summary",
                       "liquid_fraction_records_id_seq", "liquid_fraction_points_id_seq"}
    assert {r[0] for r in rows(cur, "SELECT proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = %s",
                               (SCRATCH_NAME,))} == {"liquid_fraction_refuse_change"}              # its own function: no dependence on 013


# ---------------------------------------------------------------------------------------------- loading the real records
def test_all_three_real_records_load(cur):
    res = load_all(cur)
    assert [(r["file"], r["status"], r["n_points"]) for r in res] == [(NAMES[0], "inserted", 624), (NAMES[1], "inserted", 128),
                                                                    (NAMES[2], "inserted", 128)]
    got = rows(cur, "SELECT record_file, system_key, composition_mode, allow_fallback, n_combinations, n_fallback, dropped_phases, "
                    "left(spec_sha256, 8), created_at IS NOT NULL FROM liquid_fraction_records ORDER BY id")
    assert got == [(NAMES[0], "B-Fe-Nd", "target", True, 78, 0, {}, "316cc2db", True),
                   (NAMES[1], "Fe-La-Si", "target", True, 16, 8, {"BCC_4SL": 64}, "f69a41ac", True),
                   (NAMES[2], "Fe-La-Si", "override", True, 16, 8, {"BCC_4SL": 64}, "f69a41ac", True)]
    assert rows(cur, "SELECT r.n_combinations * 8, count(p.id) FROM liquid_fraction_records r JOIN liquid_fraction_points p "
                     "ON p.record_id = r.id GROUP BY r.id, r.n_combinations ORDER BY r.id") == [(624, 624), (128, 128), (128, 128)]


def test_the_stored_hash_is_the_python_hash_and_the_database_agrees(cur):
    load_all(cur)
    for name, (sha, ok, jsonok) in zip(NAMES, rows(cur, "SELECT payload_sha256, payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex'), "
                                                          "payload_json = payload_canonical::jsonb FROM liquid_fraction_records ORDER BY id")):
        rec = json.loads((RECORDS / name).read_text(encoding="utf-8"))
        assert sha == rec["payload_sha256"] and ok is True and jsonok is True


def test_the_payload_is_stored_whole_and_queryable(cur):
    load_all(cur)
    assert one(cur, "SELECT payload_json -> 'summary' -> '1600.0' ->> 'median' FROM liquid_fraction_records WHERE record_file = %s", (NAMES[2],))[0] == "0.908367"
    assert one(cur, "SELECT payload_json ->> 'composition_mode', evaluation_composition ->> 'LA' FROM liquid_fraction_records WHERE record_file = %s",
               (NAMES[2],)) == ("override", "0.071428571")
    assert one(cur, "SELECT evaluation_composition = target_composition FROM liquid_fraction_records WHERE record_file = %s", (NAMES[1],))[0] is True


def test_loading_twice_adds_no_rows(cur):
    load_all(cur)
    ids = (rows(cur, "SELECT id FROM liquid_fraction_records ORDER BY id"), rows(cur, "SELECT id FROM liquid_fraction_points ORDER BY id"))
    second = load_all(cur)
    assert [r["status"] for r in second] == ["already_loaded"] * 3
    assert one(cur, "SELECT count(*) FROM liquid_fraction_records")[0] == 3 and one(cur, "SELECT count(*) FROM liquid_fraction_points")[0] == 880
    assert (rows(cur, "SELECT id FROM liquid_fraction_records ORDER BY id"), rows(cur, "SELECT id FROM liquid_fraction_points ORDER BY id")) == ids


def test_a_null_point_is_stored_as_null_and_counted_by_the_view(cur):
    row = record_row_sql_params(1)
    rid = insert_record(cur, row)
    insert_point(cur, rid, "a", 800.0, 0.1)
    insert_point(cur, rid, "b", 800.0, None, "failed_direct")
    insert_point(cur, rid, "c", 800.0, 0.9)
    assert one(cur, "SELECT f_liquid IS NULL, status FROM liquid_fraction_points WHERE combination_label = 'b'") == (True, "failed_direct")
    n_eval, n_null, med, mn, mx, solid, dom = one(cur, "SELECT n_evaluated, n_null, median, min, max, n_solid_dominated, liquid_dominated "
                                                       "FROM v_liquid_fraction_summary")
    assert (n_eval, n_null, mn, mx, solid) == (2, 1, 0.1, 0.9, 1) and abs(med - 0.5) < 1e-12 and dom is False        # a null is never a zero


# ---------------------------------------------------------------------------------------------- refused rows
def test_a_wrong_hash_is_refused_by_the_check(cur):
    row = record_row_sql_params(0)
    row["payload_sha256"] = "0" * 64
    refused(cur, LL._record_sql(SCRATCH_NAME), LL._record_params(row), state=CHECK, constraint="liquid_fraction_records_payload_sha256_matches")


def test_a_canonical_text_changed_after_hashing_is_refused(cur):
    row = record_row_sql_params(0)
    row["payload_canonical"] = row["payload_canonical"] + " "
    refused(cur, LL._record_sql(SCRATCH_NAME), LL._record_params(row), state=CHECK, constraint="liquid_fraction_records_payload_sha256_matches")


def test_payload_json_must_be_the_same_document(cur):
    row = record_row_sql_params(0)
    params = list(LL._record_params(row))
    params[LL.RECORD_COLUMNS.index("payload_json")] = '{"other":1}'
    refused(cur, LL._record_sql(SCRATCH_NAME), tuple(params), state=CHECK, constraint="liquid_fraction_records_payload_json_matches")


@pytest.mark.parametrize("changes,constraint", [
    ({"payload_sha256": "A" * 64}, "liquid_fraction_records_payload_sha256_format"),
    ({"payload_sha256": "abc"}, "liquid_fraction_records_payload_sha256_format"),
    ({"composition_mode": "other"}, "liquid_fraction_records_composition_mode_valid"),
    ({"n_combinations": 0}, "liquid_fraction_records_n_combinations_positive"),
    ({"n_fallback": -1}, "liquid_fraction_records_n_fallback_not_negative"),
])
def test_each_check_of_the_records_table_refuses(cur, changes, constraint):
    row = record_row_sql_params(0)
    row.update(changes)
    refused(cur, LL._record_sql(SCRATCH_NAME), LL._record_params(row), state=CHECK, constraint=constraint)


@pytest.mark.parametrize("column", ["record_file", "spec_sha256", "composition_mode", "target_composition", "evaluation_composition",
                                    "allow_fallback", "n_combinations", "n_fallback", "payload_canonical", "payload_json", "payload_sha256"])
def test_not_null_columns_of_the_records_table(cur, column):
    row = record_row_sql_params(0)
    row[column] = None
    if column == "payload_json":
        params = list(LL._record_params(row))
        params[LL.RECORD_COLUMNS.index("payload_json")] = None
        refused(cur, LL._record_sql(SCRATCH_NAME), tuple(params), state=NOT_NULL)
    else:
        refused(cur, LL._record_sql(SCRATCH_NAME), LL._record_params(row), state=(NOT_NULL, CHECK))


def test_the_same_payload_hash_cannot_be_inserted_twice_without_the_conflict_clause(cur):
    row = record_row_sql_params(0)
    insert_record(cur, row)
    refused(cur, LL._record_sql(SCRATCH_NAME).replace("ON CONFLICT (payload_sha256) DO NOTHING ", ""), LL._record_params(row), state=UNIQUE,
            constraint="liquid_fraction_records_payload_sha256_unique")
    cur.execute(LL._record_sql(SCRATCH_NAME), LL._record_params(row))
    assert cur.fetchone() is None                                                                # with the clause: skipped, no error


@pytest.mark.parametrize("f", [-0.000001, 1.000001, 2.0])
def test_f_liquid_must_be_between_zero_and_one(cur, f):
    rid = insert_record(cur, record_row_sql_params(0))
    refused(cur, "INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status) VALUES (%s, 'c', 800, %s, 'ok')",
            (rid, f), state=CHECK, constraint="liquid_fraction_points_f_liquid_in_range")


@pytest.mark.parametrize("f", [0.0, 0.5, 1.0, None])
def test_the_edges_of_the_f_liquid_range_are_accepted(cur, f):
    rid = insert_record(cur, record_row_sql_params(0))
    insert_point(cur, rid, "c", 800.0, f)


def test_the_points_table_checks(cur):
    rid = insert_record(cur, record_row_sql_params(0))
    insert_point(cur, rid, "c", 800.0, 0.2)
    refused(cur, "INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status) VALUES (%s, 'c', 800, 0.3, 'ok')",
            (rid,), state=UNIQUE, constraint="liquid_fraction_points_unique_point")
    insert_point(cur, rid, "c", 1000.0, 0.3)                                                      # another temperature
    insert_point(cur, rid, "d", 800.0, 0.3)                                                       # another combination
    refused(cur, "INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status) VALUES (%s, 'e', 800, 0.3, NULL)",
            (rid,), state=NOT_NULL)
    refused(cur, "INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status) VALUES (%s, NULL, 800, 0.3, 'ok')",
            (rid,), state=NOT_NULL)
    refused(cur, "INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status) VALUES (%s, 'e', NULL, 0.3, 'ok')",
            (rid,), state=NOT_NULL)
    refused(cur, "INSERT INTO liquid_fraction_points (record_id, combination_label, temperature_k, f_liquid, status) VALUES (999999, 'e', 800, 0.3, 'ok')",
            state=FK)
    insert_point(cur, rid, "f", 800.0, 0.3, status="any status text is accepted")                # no value list in SQL


# ---------------------------------------------------------------------------------------------- immutability
@pytest.mark.parametrize("table", ["liquid_fraction_records", "liquid_fraction_points"])
def test_update_delete_and_truncate_are_refused(cur, table):
    load_all(cur)
    col = "record_file" if table == "liquid_fraction_records" else "status"
    refused(cur, f"UPDATE {table} SET {col} = 'changed'", state=RESTRICT)
    first = f"(SELECT min(id) FROM {table})"                                       # sequences are not rolled back: ids do not start at 1
    refused(cur, f"UPDATE {table} SET {col} = 'changed' WHERE id = {first}", state=RESTRICT)
    refused(cur, f"DELETE FROM {table}", state=RESTRICT)
    refused(cur, f"DELETE FROM {table} WHERE id = {first}", state=RESTRICT)
    # a plain TRUNCATE of the referenced table is stopped by PostgreSQL itself (0A000) before the trigger; the other forms reach the trigger
    refused(cur, f"TRUNCATE {table}", state=(RESTRICT, FK_TRUNCATE))
    refused(cur, f"TRUNCATE {table} CASCADE", state=RESTRICT)
    refused(cur, "TRUNCATE liquid_fraction_records, liquid_fraction_points", state=RESTRICT)
    assert one(cur, "SELECT count(*) FROM liquid_fraction_records")[0] == 3 and one(cur, "SELECT count(*) FROM liquid_fraction_points")[0] == 880
    assert one(cur, "SELECT count(*) FROM liquid_fraction_records WHERE record_file = 'changed'")[0] == 0


def test_the_refusal_names_the_table_and_uses_restrict_violation(cur):
    load_all(cur)
    msg = refused(cur, "DELETE FROM liquid_fraction_points WHERE id = (SELECT min(id) FROM liquid_fraction_points)", state=RESTRICT)
    assert "DELETE on " in msg and "liquid_fraction_points is refused: the record is immutable" in msg


# ---------------------------------------------------------------------------------------------- the view
def test_the_view_equals_the_records_stored_summary_at_every_temperature(cur):
    """The record's summary is numpy.median of the stored 6-decimal values rounded to 6 decimals; percentile_cont of the same values differs
    from it by at most 5e-7 (the average of two middle values), so the tolerance is 1e-6. min and max are the stored values themselves."""
    load_all(cur)
    for name in NAMES:
        summary = json.loads((RECORDS / name).read_text(encoding="utf-8"))["payload"]["summary"]
        got = {t: r for t, *r in rows(cur, "SELECT temperature_k, n_evaluated, n_null, median, min, max FROM v_liquid_fraction_summary "
                                             "WHERE record_file = %s", (name,))}
        assert sorted(got) == sorted(float(t) for t in summary) and len(got) == 8
        for t_key, s in summary.items():
            n_eval, n_null, med, mn, mx = got[float(t_key)]
            assert (n_eval, n_null) == (s["n_evaluated"], s["n_null"])
            assert abs(med - s["median"]) <= 1e-6 and abs(mn - s["min"]) <= 1e-9 and abs(mx - s["max"]) <= 1e-9, (name, t_key)


def test_the_view_counts_solid_dominated_points_like_the_summary_counts_liquid_ones(cur):
    load_all(cur)
    for name in NAMES:
        payload = json.loads((RECORDS / name).read_text(encoding="utf-8"))["payload"]
        for t_key in payload["summary"]:
            vals = [c["temperatures"][t_key]["f_liquid"] for c in payload["combinations"]]
            n = one(cur, "SELECT n_solid_dominated FROM v_liquid_fraction_summary WHERE record_file = %s AND temperature_k = %s",
                    (name, float(t_key)))[0]
            assert n == sum(v <= 0.5 for v in vals)


def test_liquid_dominated_matches_the_rule_of_the_display_on_the_real_records(cur):
    import liquid_display as LD
    load_all(cur)
    index, skipped = LD.load_record_index()
    assert skipped == []
    for entry in index:
        info = LD.liquid_dominated(entry)
        db = {t: d for t, d in rows(cur, "SELECT temperature_k, liquid_dominated FROM v_liquid_fraction_summary WHERE record_file = %s", (entry["file"],))}
        assert [t for t in sorted(db) if db[t]] == info["dominated"], entry["file"]
        for t, per in info["per_T"].items():
            assert one(cur, "SELECT n_solid_dominated FROM v_liquid_fraction_summary WHERE record_file = %s AND temperature_k = %s", (entry["file"], t))[0] == per["n_le"]
    expected = {NAMES[0]: [1450.0, 1600.0], NAMES[1]: [], NAMES[2]: [1600.0]}
    for name, want in expected.items():
        got = [r[0] for r in rows(cur, "SELECT temperature_k FROM v_liquid_fraction_summary WHERE record_file = %s AND liquid_dominated ORDER BY 1", (name,))]
        assert got == want


def test_liquid_dominated_is_strict_and_null_when_nothing_is_evaluated(cur):
    rid = insert_record(cur, record_row_sql_params(2))
    for label, f in (("a", 0.5), ("b", 0.5), ("c", 0.5)):
        insert_point(cur, rid, label, 800.0, f)
    for label, f in (("a", 0.5000001), ("b", 0.5000001), ("c", 0.4)):
        insert_point(cur, rid, label, 1000.0, f)
    for label in "ab":
        insert_point(cur, rid, label, 1100.0, None, "failed_direct")
    got = {t: (d, s) for t, d, s in rows(cur, "SELECT temperature_k, liquid_dominated, n_solid_dominated FROM v_liquid_fraction_summary")}
    assert got[800.0] == (False, 3)                      # exactly 0.50 is solid
    assert got[1000.0] == (True, 1)                      # median 0.5000001
    assert got[1100.0] == (None, 0)


def test_the_view_carries_the_record_columns(cur):
    load_all(cur)
    assert one(cur, "SELECT record_file, system_key, composition_mode, n_fallback FROM v_liquid_fraction_summary WHERE record_file = %s LIMIT 1",
               (NAMES[2],)) == (NAMES[2], "Fe-La-Si", "override", 8)
    assert {c for (c,) in rows(cur, "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = 'v_liquid_fraction_summary'",
                               (SCRATCH_NAME,))} >= {"record_id", "record_file", "system_key", "composition_mode", "n_fallback", "temperature_k", "n_evaluated",
                                                     "n_null", "median", "min", "max", "n_solid_dominated", "liquid_dominated"}


def test_the_sql_file_has_no_percent_sign_and_no_other_schema():
    text = SQL_PATH.read_text(encoding="utf-8")
    assert "%" not in text and text.count("alloy_lab") == 1


def test_refuses_the_real_schema_name():
    """The guard of the scratch fixture: a name of the real schema is never accepted (the check itself, without a connection)."""
    for bad in ("alloy_lab", "public", "information_schema", "pg_catalog", "Bad-Name"):
        name = bad.strip('"').lower()
        assert name in FORBIDDEN_SCHEMAS or name.startswith("pg_") or not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", name)
    assert SCRATCH_NAME != "alloy_lab"
