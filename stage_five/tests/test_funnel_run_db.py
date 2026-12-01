"""Step B3b: the commit path of funnel_run against a SCRATCH schema. Skipped unless a scratch connection is configured.

Same rules and environment variables as test_funnel_db.py (PGDATABASE or PGSERVICE, the libpq variables, FUNNEL_SCRATCH_SCHEMA naming a
schema that does not exist yet); the run is refused for alloy_lab; everything happens in one transaction that is rolled back. The command
is given a connection factory that returns the test transaction itself, whose commit and close do nothing, so nothing is ever committed
and schema alloy_lab is never named.
"""
import io

import pytest

import funnel_freeze as F
import funnel_run as FR
from test_funnel_db import SCRATCH_NAME, conn, cur, one, refused, RESTRICT                       # noqa: F401  (fixtures; the module skip applies here too)
from test_funnel_run import BASE, DOPED, EXACT, FakeGate3, FakeTrackB, cached_run, ctf, parse, row_of


class ScratchTransaction:
    """Stands in for psycopg2.connect(): hands out the test's own cursor, never commits, never closes."""

    def __init__(self, cursor):
        self._cursor, self.calls = cursor, []

    def __call__(self):
        return self

    def cursor(self):
        return self._cursor

    def commit(self):
        self.calls.append("commit")

    def rollback(self):
        self.calls.append("rollback")

    def close(self):
        self.calls.append("close")


@pytest.fixture(autouse=True)
def _stub_converter(monkeypatch):
    class Stub:
        @staticmethod
        def query_to_true_fractions(composition):
            total = sum(composition.values())
            return {k: v / total for k, v in composition.items() if v}, None
    monkeypatch.setattr(F, "_track_b_module", lambda: Stub)


def command(cur, argv, answers):
    out, err = io.StringIO(), io.StringIO()
    tx = ScratchTransaction(cur)
    code = FR.main(argv, track_b_fn=FakeTrackB(), gate3=FakeGate3(), parse_formula=parse, connect=tx, input_fn=lambda prompt: next(answers),
                   out=out, err=err)
    return code, out.getvalue(), err.getvalue(), tx


def count(cur):
    return one(cur, "SELECT count(*) FROM funnel_predictions")[0]


def test_a_confirmed_commit_inserts_exactly_the_printed_row_into_the_scratch_schema(cur):
    argv = ["--composition", DOPED, *BASE, "--field-T", "2", "--gate2-tier", "4", "--ledger-entry-id", "L-9", "--schema", SCRATCH_NAME]
    row, _ = row_of(argv[:-2])
    code, out, err, tx = command(cur, [*argv, "--commit"], iter([row["payload_sha256"][:8]]))
    assert code == 0 and err == "" and tx.calls == ["commit", "close"] and count(cur) == 1
    new_id = int(out.split("COMMITTED: funnel_predictions id ")[1].split()[0])
    stored = one(cur, "SELECT " + ", ".join(F.INSERT_COLUMNS) + " FROM funnel_predictions WHERE id = %s", (new_id,))
    expected = [row[c] for c in F.INSERT_COLUMNS]
    for column, got, want in zip(F.INSERT_COLUMNS, stored, expected):
        if column in ("composition_at_frac", "payload_json"):
            continue                                                          # JSONB columns come back parsed; compared below
        assert got == want, column
    assert one(cur, "SELECT payload_json = payload_canonical::jsonb, payload_sha256 = encode(sha256(convert_to(payload_canonical, 'UTF8')), 'hex') "
                    "FROM funnel_predictions WHERE id = %s", (new_id,)) == (True, True)
    assert one(cur, "SELECT gate3_mode, gate3_verdict, gate1_verdict, gate2_tier FROM funnel_predictions WHERE id = %s", (new_id,)) == \
        ("parent_ternary_doped", None, None, "4")


def test_a_committed_row_is_immutable(cur):
    row, _ = row_of(["--composition", EXACT, *BASE])
    code, *_ = command(cur, ["--composition", EXACT, *BASE, "--schema", SCRATCH_NAME, "--commit"], iter([row["payload_sha256"][:8]]))
    assert code == 0
    refused(cur, "UPDATE funnel_predictions SET notes = 'x'", state=RESTRICT)
    refused(cur, "DELETE FROM funnel_predictions", state=RESTRICT)


def test_the_dry_run_and_a_wrong_confirmation_write_nothing(cur):
    before = count(cur)
    code, out, _, tx = command(cur, ["--composition", EXACT, *BASE, "--schema", SCRATCH_NAME], iter(()))
    assert code == 0 and "DRY RUN: nothing written" in out and tx.calls == [] and count(cur) == before
    code, out, err, tx = command(cur, ["--composition", EXACT, *BASE, "--schema", SCRATCH_NAME, "--commit"], iter(["nope"]))
    assert code == 1 and "aborted" in err and tx.calls == [] and count(cur) == before


def test_a_refused_argument_writes_nothing_and_a_cache_miss_is_stored_as_a_fact(cur):
    before = count(cur)
    code, _, err, tx = command(cur, ["--composition", EXACT, *BASE, "--gate2-tier", "T1", "--schema", SCRATCH_NAME, "--commit"], iter(["x"]))
    assert code == 2 and tx.calls == [] and count(cur) == before
    row, _ = row_of(["--composition", EXACT, *BASE])
    command(cur, ["--composition", EXACT, *BASE, "--schema", SCRATCH_NAME, "--commit"], iter([row["payload_sha256"][:8]]))
    assert one(cur, "SELECT payload_json -> 'gates' -> 'gate3_result' ->> 'source', gate3_calphad_run_id FROM funnel_predictions "
                    "ORDER BY id DESC LIMIT 1") == ("not_evaluated", None)


def test_a_cached_run_id_and_the_rule_hash_are_stored(cur):
    parent = ctf(FR.R.route_gate3(parse(DOPED))["parent_ternary_composition"])
    out, err = io.StringIO(), io.StringIO()
    gate3 = FakeGate3(cache={parent: cached_run(parent, 77)})
    row, _ = row_of(["--composition", DOPED, *BASE], gate3=gate3)
    tx = ScratchTransaction(cur)
    code = FR.main(["--composition", DOPED, *BASE, "--schema", SCRATCH_NAME, "--commit"], track_b_fn=FakeTrackB(), gate3=gate3, parse_formula=parse,
                   connect=tx, input_fn=lambda p: row["payload_sha256"][:8], out=out, err=err)
    assert code == 0
    assert one(cur, "SELECT gate3_calphad_run_id, payload_json -> 'gates' ->> 'gate3_routing_rule_sha256' FROM funnel_predictions "
                    "ORDER BY id DESC LIMIT 1") == (77, FR.R.rule_text_sha256())
