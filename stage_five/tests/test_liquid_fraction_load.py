"""Step C5: the loader of the liquid-fraction records (liquid_fraction_load.py), pure-Python tests. No database, no network, no pycalphad.

The database side (014_liquid_fraction_records.sql) is tested in test_liquid_fraction_records_db.py, against a scratch schema only.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

import funnel_freeze
import liquid_fraction_load as LL

STAGE5 = Path(__file__).resolve().parents[1]
RECORDS = STAGE5 / "records"
NAMES = {"nd": "liquid_fraction_B-Fe-Nd_Nd2Fe14B.json",
         "target": "liquid_fraction_Fe-La-Si_La7.1Fe82.1Si10.8.json",
         "proto": "liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json"}
EXPECTED = {   # records' own combinations times temperatures, and the mapped columns
    "nd": dict(n_combinations=78, n_points=624, n_fallback=0, mode="target", system="B-Fe-Nd", dropped={}),
    "target": dict(n_combinations=16, n_points=128, n_fallback=8, mode="target", system="Fe-La-Si", dropped={"BCC_4SL": 64}),
    "proto": dict(n_combinations=16, n_points=128, n_fallback=8, mode="override", system="Fe-La-Si", dropped={"BCC_4SL": 64}),
}


def load(key):
    return json.loads((RECORDS / NAMES[key]).read_text(encoding="utf-8"))


def rehash(record):
    record["payload_sha256"] = funnel_freeze.payload_sha256(funnel_freeze.canonicalize(record["payload"]))
    return record


def tiny(*, mode=None, partial=False):
    """A small hash-valid record in the real layout."""
    combos = []
    for k in range(2):
        temps = {}
        for t, f in (("800.0", 0.0), ("1600.0", 0.9)):
            temps[t] = {"f_liquid": f, "status": "ok", "flags": [], "phases": {}}
        combos.append({"combo_id": f"c{k}", "status": "evaluated", "temperatures": temps, "flags": [], "files": []})
    payload = {"tool": "liquid_fraction", "allow_fallback": False, "spec_sha256": "a" * 64, "report_sha256": "b" * 64,
               "report_file": "ensemble_A-B-C_x.json", "target_composition": {"A": 0.5, "B": 0.3, "C": 0.2},
               "temperatures": [800.0, 1600.0], "combinations": combos, "combos_with_fallback": [], "dropped_phases": {},
               "summary": {"800.0": {"median": 0.0}, "1600.0": {"median": 0.9}}}
    if mode == "override":
        payload["composition_mode"] = "override"
        payload["evaluation_composition"] = {"A": 0.6, "B": 0.3, "C": 0.1}
    if partial:
        payload["partial"] = True
    return rehash({"payload": payload, "payload_sha256": "", "meta": {"host": "x"}})


# ------------------------------------------------------------------------------------------------ the three real records
@pytest.mark.parametrize("key", ["nd", "target", "proto"])
def test_the_real_records_convert(key):
    row, points = LL.record_to_rows(load(key), NAMES[key])
    e = EXPECTED[key]
    assert row["record_file"] == NAMES[key] and row["system_key"] == e["system"] and row["composition_mode"] == e["mode"]
    assert row["n_combinations"] == e["n_combinations"] and row["n_fallback"] == e["n_fallback"] and row["dropped_phases"] == e["dropped"]
    assert len(points) == e["n_points"]


@pytest.mark.parametrize("key", ["nd", "target", "proto"])
def test_row_counts_equal_the_records_own_combinations_times_temperatures(key):
    payload = load(key)["payload"]
    row, points = LL.record_to_rows(load(key), NAMES[key])
    n_temps = len(payload["temperatures"])
    assert len(points) == len(payload["combinations"]) * n_temps == row["n_combinations"] * n_temps
    assert {p["temperature_k"] for p in points} == set(payload["temperatures"])
    labels = {p["combination_label"] for p in points}
    assert labels == {c["combo_id"] for c in payload["combinations"]} and len(labels) == row["n_combinations"]


@pytest.mark.parametrize("key", ["nd", "target", "proto"])
def test_the_canonical_text_rehashes_to_the_record_hash(key):
    rec = load(key)
    row, _ = LL.record_to_rows(rec, NAMES[key])
    assert hashlib.sha256(row["payload_canonical"].encode("utf-8")).hexdigest() == rec["payload_sha256"] == row["payload_sha256"]
    assert row["payload_canonical"] == funnel_freeze.canonicalize(rec["payload"])
    assert json.loads(row["payload_canonical"]) == rec["payload"]
    assert funnel_freeze.canonicalize(json.loads(row["payload_canonical"])) == row["payload_canonical"]       # byte for byte


def test_the_mapped_columns_of_the_three_records():
    nd, _ = LL.record_to_rows(load("nd"), NAMES["nd"])
    target, _ = LL.record_to_rows(load("target"), NAMES["target"])
    proto, _ = LL.record_to_rows(load("proto"), NAMES["proto"])
    assert nd["evaluation_composition"] == nd["target_composition"] and target["evaluation_composition"] == target["target_composition"]
    assert proto["target_composition"] == target["target_composition"] and proto["evaluation_composition"] != proto["target_composition"]
    assert proto["evaluation_composition"] == load("proto")["payload"]["evaluation_composition"]
    assert (nd["spec_sha256"][:8], target["spec_sha256"][:8], proto["spec_sha256"][:8]) == ("316cc2db", "f69a41ac", "f69a41ac")
    assert nd["report_sha256"][:8] == "b338d088" and target["report_sha256"][:8] == "26889422" and nd["allow_fallback"] is True


def test_fallback_points_carry_status_and_dropped_phase():
    _, points = LL.record_to_rows(load("target"), NAMES["target"])
    fb = [p for p in points if p["status"] == "fallback"]
    assert len(fb) == 64 and {p["dropped_phase"] for p in fb} == {"BCC_4SL"}
    assert {p["status"] for p in points} == {"ok", "fallback"} and all(p["dropped_phase"] is None for p in points if p["status"] == "ok")


def test_point_values_are_the_stored_numbers():
    payload = load("proto")["payload"]
    _, points = LL.record_to_rows(load("proto"), NAMES["proto"])
    stored = {(c["combo_id"], float(t)): pt["f_liquid"] for c in payload["combinations"] for t, pt in c["temperatures"].items()}
    assert {(p["combination_label"], p["temperature_k"]): p["f_liquid"] for p in points} == stored


def test_the_rows_carry_no_timestamp_host_or_path():
    for key in NAMES:
        row, points = LL.record_to_rows(load(key), NAMES[key])
        assert "created_at" not in row and "meta" not in row and "/" not in row["record_file"]
        assert "generated_utc" not in row["payload_canonical"] and "host" not in set(row)


def test_a_path_is_reduced_to_the_file_name():
    row, _ = LL.record_to_rows(load("nd"), "/some/dir/" + NAMES["nd"])
    assert row["record_file"] == NAMES["nd"]


# ------------------------------------------------------------------------------------------------ refusals
def test_a_record_with_one_changed_value_is_refused():
    rec = load("proto")
    rec["payload"]["combinations"][0]["temperatures"]["1600.0"]["f_liquid"] = 0.5
    with pytest.raises(LL.RecordError, match="does not verify"):
        LL.record_to_rows(rec, "x.json")


def test_a_wrong_stored_hash_is_refused():
    rec = load("nd")
    rec["payload_sha256"] = "0" * 64
    with pytest.raises(LL.RecordError, match="does not verify"):
        LL.record_to_rows(rec)


def test_a_partial_record_is_refused_even_with_a_valid_hash():
    with pytest.raises(LL.RecordError, match="partial"):
        LL.record_to_rows(tiny(partial=True))
    LL.record_to_rows(tiny())                                              # the same record without the flag loads


def test_not_a_record_is_refused():
    for bad in ({}, [], {"payload": 1}, {"payload": {}, "payload_sha256": 5}, "text", None):
        with pytest.raises(LL.RecordError):
            LL.record_to_rows(bad)


def test_a_payload_the_canonicalizer_does_not_reproduce_is_refused(monkeypatch):
    calls = []
    real = funnel_freeze.canonicalize

    def unstable(obj):
        calls.append(1)
        return real(obj) + (" " if len(calls) % 2 == 0 else "")            # the second call gives another text

    monkeypatch.setattr(LL.funnel_freeze, "canonicalize", unstable)
    with pytest.raises(LL.RecordError, match="byte for byte"):
        LL.record_to_rows(tiny())


def test_a_canonical_text_that_does_not_hash_to_the_record_hash_is_refused(monkeypatch):
    monkeypatch.setattr(LL.funnel_freeze, "payload_sha256", lambda text: "f" * 64)
    with pytest.raises(LL.RecordError, match="hash"):
        LL.record_to_rows(tiny())


@pytest.mark.parametrize("mutate,match", [
    (lambda p: p.__setitem__("composition_mode", "weird"), "composition_mode"),
    (lambda p: p.__setitem__("composition_mode", "override"), "layout"),                   # override without evaluation_composition
    (lambda p: p.__setitem__("combinations", []), "no combinations"),
    (lambda p: p.pop("spec_sha256"), "layout"),
    (lambda p: p.__setitem__("target_composition", {}), "non-empty"),
    (lambda p: p["combinations"][0]["temperatures"]["800.0"].__setitem__("f_liquid", 1.5), "f_liquid"),
    (lambda p: p["combinations"][0]["temperatures"]["800.0"].__setitem__("f_liquid", -0.1), "f_liquid"),
    (lambda p: p["combinations"][0]["temperatures"]["800.0"].__setitem__("f_liquid", "0.1"), "f_liquid"),
    (lambda p: p["combinations"][0]["temperatures"]["800.0"].__setitem__("f_liquid", True), "f_liquid"),
    (lambda p: p["combinations"][0]["temperatures"]["800.0"].pop("status"), "status"),
    (lambda p: p["combinations"][1].__setitem__("combo_id", "c0"), "duplicate"),
    (lambda p: p["combinations"][0].pop("combo_id"), "layout"),
])
def test_odd_payloads_are_refused_with_a_reason(mutate, match):
    rec = tiny()
    mutate(rec["payload"])
    with pytest.raises(LL.RecordError, match=match):
        LL.record_to_rows(rehash(rec))


def test_null_points_are_kept_as_null_not_as_zero():
    rec = tiny()
    pt = rec["payload"]["combinations"][0]["temperatures"]["1600.0"]
    pt["f_liquid"], pt["status"] = None, "failed_direct"
    row, points = LL.record_to_rows(rehash(rec))
    by = {(p["combination_label"], p["temperature_k"]): p for p in points}
    assert by[("c0", 1600.0)]["f_liquid"] is None and by[("c0", 1600.0)]["status"] == "failed_direct"
    assert by[("c0", 800.0)]["f_liquid"] == 0.0 and by[("c1", 1600.0)]["f_liquid"] == 0.9
    assert len(points) == 4


def test_a_record_with_a_null_median_in_its_summary_still_loads_with_its_null_points():
    rec = tiny()
    for c in rec["payload"]["combinations"]:
        c["temperatures"]["1600.0"]["f_liquid"], c["temperatures"]["1600.0"]["status"] = None, "failed_direct"
    rec["payload"]["summary"]["1600.0"]["median"] = None
    row, points = LL.record_to_rows(rehash(rec))
    assert [p["f_liquid"] for p in points if p["temperature_k"] == 1600.0] == [None, None]


def test_override_record_mapping():
    row, _ = LL.record_to_rows(tiny(mode="override"))
    assert row["composition_mode"] == "override" and row["evaluation_composition"] == {"A": 0.6, "B": 0.3, "C": 0.1}
    assert row["target_composition"] == {"A": 0.5, "B": 0.3, "C": 0.2}


def test_system_key_is_sorted_and_capitalised():
    assert LL.system_key({"LA": 0.1, "FE": 0.8, "SI": 0.1}) == "Fe-La-Si" and LL.system_key({"ND": 1, "FE": 1, "B": 1}) == "B-Fe-Nd"


# ------------------------------------------------------------------------------------------------ load_records and the CLI
class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self.last = None

    def execute(self, sql, params=None):
        self.conn.statements.append((sql, params))
        self.last = sql
        if self.conn.fail_on and self.conn.fail_on in sql:
            raise RuntimeError("boom")

    def fetchone(self):
        if "liquid_fraction_records" in self.last and "RETURNING" in self.last:
            sha = self.conn.statements[-1][1][LL.RECORD_COLUMNS.index("payload_sha256")]
            if sha in self.conn.loaded:
                return None
            self.conn.loaded.add(sha)
            self.conn.next_id += 1
            return (self.conn.next_id,)

    def executemany(self, sql, rows):
        self.conn.statements.append((sql, list(rows)))
        if self.conn.fail_on and self.conn.fail_on in sql:
            raise RuntimeError("boom")


class FakeConn:
    def __init__(self, fail_on=None):
        self.statements, self.loaded, self.next_id, self.fail_on = [], set(), 0, fail_on
        self.commits = self.rollbacks = 0
        self.closed = False

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def test_dry_run_verifies_every_file_and_executes_no_sql():
    conn = FakeConn()
    res = LL.load_records(conn, "alloy_lab", RECORDS)
    assert [(r["file"], r["status"], r["n_points"]) for r in res] == [(NAMES["nd"], "would_insert", 624), (NAMES["target"], "would_insert", 128),
                                                                    (NAMES["proto"], "would_insert", 128)]
    assert conn.statements == [] and conn.commits == 0
    assert LL.load_records(None, "alloy_lab", RECORDS)[0]["status"] == "would_insert"             # no connection needed


def test_apply_inserts_in_the_given_transaction_without_committing():
    conn = FakeConn()
    res = LL.load_records(conn, "scratch", RECORDS, apply=True)
    assert [r["status"] for r in res] == ["inserted"] * 3 and conn.commits == 0 and conn.rollbacks == 0
    inserts = [s for s, _ in conn.statements if s.startswith("INSERT INTO")]
    assert len(inserts) == 6 and sum("liquid_fraction_points" in s for s in inserts) == 3
    assert all('"scratch".' in s for s in inserts)
    point_rows = [p for s, p in conn.statements if "liquid_fraction_points" in s]
    assert [len(r) for r in point_rows] == [624, 128, 128] and point_rows[0][0][0] == 1


def test_loading_twice_reports_already_loaded_and_inserts_nothing_more():
    conn = FakeConn()
    LL.load_records(conn, "scratch", RECORDS, apply=True)
    n = len(conn.statements)
    second = LL.load_records(conn, "scratch", RECORDS, apply=True)
    assert [r["status"] for r in second] == ["already_loaded"] * 3 and [r["n_points"] for r in second] == [0, 0, 0]
    assert not [s for s, _ in conn.statements[n:] if "liquid_fraction_points" in s]                 # no point rows the second time
    assert all("ON CONFLICT (payload_sha256) DO NOTHING" in s for s, _ in conn.statements if s.startswith("INSERT INTO") and "records" in s)


def test_the_database_only_receives_the_python_hash_and_never_hashes_anything():
    conn = FakeConn()
    LL.load_records(conn, "scratch", RECORDS, apply=True)
    sql = " ".join(s for s, _ in conn.statements)
    assert "sha256" not in sql.replace("payload_sha256", "").replace("spec_sha256", "").replace("report_sha256", "") and "encode(" not in sql
    sent = conn.statements[0][1]
    row, _ = LL.record_to_rows(load("nd"), NAMES["nd"])
    assert sent[LL.RECORD_COLUMNS.index("payload_sha256")] == load("nd")["payload_sha256"]
    assert sent[LL.RECORD_COLUMNS.index("payload_json")] == sent[LL.RECORD_COLUMNS.index("payload_canonical")] == row["payload_canonical"]
    assert json.loads(sent[LL.RECORD_COLUMNS.index("target_composition")]) == row["target_composition"]


def test_a_none_dropped_phases_is_sql_null_not_json_null():
    row, _ = LL.record_to_rows(tiny())
    row["dropped_phases"] = None
    assert LL._record_params(row)[LL.RECORD_COLUMNS.index("dropped_phases")] is None


def test_one_refused_file_stops_everything(tmp_path):
    d = tmp_path / "records"
    d.mkdir()
    for key in ("nd", "target"):
        (d / NAMES[key]).write_text((RECORDS / NAMES[key]).read_text(encoding="utf-8"), encoding="utf-8")
    bad = load("proto")
    bad["payload"]["summary"]["1600.0"]["median"] = 0.1
    (d / NAMES["proto"]).write_text(json.dumps(bad), encoding="utf-8")
    (d / "liquid_fraction_notjson.json").write_text("{not json", encoding="utf-8")
    conn = FakeConn()
    res = LL.load_records(conn, "scratch", d, apply=True)
    assert {r["file"]: r["status"] for r in res}[NAMES["proto"]] == "refused" and {r["file"]: r["status"] for r in res}["liquid_fraction_notjson.json"] == "refused"
    assert conn.statements == []                                                             # no SQL at all
    assert "does not verify" in [r for r in res if r["file"] == NAMES["proto"]][0]["reason"]
    assert [r for r in res if r["file"] == "liquid_fraction_notjson.json"][0]["reason"].startswith("unreadable")


def test_a_partial_record_file_is_refused_by_the_directory_loader(tmp_path):
    d = tmp_path / "r"
    d.mkdir()
    (d / "liquid_fraction_p.json").write_text(json.dumps(tiny(partial=True)), encoding="utf-8")
    res = LL.load_records(None, "scratch", d)
    assert res[0]["status"] == "refused" and "partial" in res[0]["reason"]


def test_the_schema_name_is_validated():
    for bad in ("", "a b", "a;drop table x", 'a"b', "1abc", "x" * 64, None):
        with pytest.raises(ValueError):
            LL.load_records(FakeConn(), bad, RECORDS)
    assert LL.check_schema("alloy_lab") == "alloy_lab" and LL.check_schema("funnel_scratch_c5") == "funnel_scratch_c5"


def test_cli_defaults_to_a_dry_run_and_prints_the_schema_first(capsys, monkeypatch):
    monkeypatch.setattr(LL, "_connect", lambda: (_ for _ in ()).throw(AssertionError("a dry run must not connect")))
    assert LL.main([]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("Target schema: alloy_lab") and "dry run" in out[0] and "nothing is touched" in out[0]
    assert out[1:] == [f"{NAMES['nd']}: would insert: 1 record row, 624 point rows", f"{NAMES['target']}: would insert: 1 record row, 128 point rows",
                       f"{NAMES['proto']}: would insert: 1 record row, 128 point rows"]


def test_cli_apply_commits_once_after_success(capsys, monkeypatch):
    conn = FakeConn()
    monkeypatch.setattr(LL, "_connect", lambda: conn)
    assert LL.main(["--schema", "scratch", "--apply"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("Target schema: scratch") and "INSERTED" in out.splitlines()[0] and out.count("inserted:") == 3
    assert conn.commits == 1 and conn.closed
    assert LL.main(["--schema", "scratch", "--apply"]) == 0
    assert capsys.readouterr().out.count("already loaded") == 3


def test_cli_apply_rolls_back_on_an_error_and_on_a_refused_file(capsys, monkeypatch, tmp_path):
    conn = FakeConn(fail_on="liquid_fraction_points")
    monkeypatch.setattr(LL, "_connect", lambda: conn)
    assert LL.main(["--apply"]) == 2
    assert conn.commits == 0 and conn.rollbacks == 1 and conn.closed and "nothing was committed" in capsys.readouterr().err
    d = tmp_path / "r"
    d.mkdir()
    (d / "liquid_fraction_x.json").write_text("{}", encoding="utf-8")
    conn2 = FakeConn()
    monkeypatch.setattr(LL, "_connect", lambda: conn2)
    assert LL.main(["--apply", "--records-dir", str(d)]) == 1
    assert conn2.commits == 0 and conn2.statements == [] and "REFUSED" in capsys.readouterr().out


def test_cli_without_a_database_configured_is_an_error(capsys, monkeypatch):
    for v in ("PGDATABASE", "PGSERVICE"):
        monkeypatch.delenv(v, raising=False)
    assert LL.main(["--apply"]) == 2
    assert "no database configured" in capsys.readouterr().err


def test_cli_rejects_a_bad_schema_and_reports_an_empty_directory(capsys, tmp_path):
    assert LL.main(["--schema", "a;b"]) == 2
    capsys.readouterr()
    assert LL.main(["--records-dir", str(tmp_path)]) == 0 and "no liquid_fraction_*.json" in capsys.readouterr().out


def test_cli_as_a_script_is_a_dry_run_by_default():
    import subprocess
    r = subprocess.run([sys.executable, "-I", "-B", str(STAGE5 / "liquid_fraction_load.py")], capture_output=True, text=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout.startswith("Target schema: alloy_lab  (dry run") and r.stdout.count("would insert") == 3


def test_the_module_imports_psycopg2_only_inside_connect():
    src = (STAGE5 / "liquid_fraction_load.py").read_text(encoding="utf-8")
    assert src.count("import psycopg2") == 1 and src.index("import psycopg2") > src.index("def _connect")
    assert "commit()" not in src.split("def main")[0]                                   # load_records never commits


def test_the_sql_file_names_the_real_schema_only_in_its_first_line():
    text = (STAGE5 / "014_liquid_fraction_records.sql").read_text(encoding="utf-8")
    assert text.splitlines()[0] == "SET search_path TO alloy_lab;" and text.count("alloy_lab") == 1 and "%" not in text
