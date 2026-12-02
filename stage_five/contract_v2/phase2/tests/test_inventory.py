"""Tests of inventory.py (Phase 2, step C6): synthetic folders, fake engine functions and a fake Materials Project client only.

No real TDB, no key, no network, no equilibrium. Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/tests/test_inventory.py
The tests that need pymatgen (real phase diagram of synthetic entries) are skipped where it is missing.
"""
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PHASE2 = HERE.parent
REPO = PHASE2.parents[2]
sys.path.insert(0, str(REPO / "stage_three"))
spec = importlib.util.spec_from_file_location("phase2_inventory", PHASE2 / "inventory.py")
INV = importlib.util.module_from_spec(spec)
sys.modules["phase2_inventory"] = INV
spec.loader.exec_module(INV)
import tdb_lookup                                                # noqa: E402  the engine's own lookup (pure, no pycalphad)

KEY = "SECRETKEYVALUE0123456789abcdef"


# ------------------------------------------------------------------------------------------------ fakes
def fake_lineage(stem):
    """Stand-in for the engine's extract_lineage on synthetic names such as 'FeLa-16Che' -> 'Che16'."""
    tag = stem.split("-")[1]
    return tag[2:] + tag[:2]


def make_tdb_dir(tmp_path, files):
    d = tmp_path / "tdb"
    d.mkdir()
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    return d


def fake_audit(exclude=()):
    """Stand-in for audit_binary_candidates: files of the folder that match the pairs, minus `exclude`; raises like the engine for < 3 pairs."""
    def audit(elements, tdb_dir):
        index = tdb_lookup.build_index(Path(tdb_dir))
        found = tdb_lookup.find_binaries(elements, index)
        if len(found) < 3:
            raise RuntimeError(f"Need 3 binary pairs for {elements}, found {len(found)}")
        valid, log = {}, []
        for pair, paths in sorted(found.items(), key=lambda kv: "-".join(sorted(kv[0]))):
            label = "-".join(sorted(pair))
            valid[label] = [p for p in paths if p.name not in exclude]
            log += [{"file": p.name, "pair": label, "status": "excluded", "reason": "synthetic"} for p in paths if p.name in exclude]
        return valid, log
    return audit


class Comp:
    def __init__(self, elements):
        self.elements = elements


class FakeEntry:
    def __init__(self, entry_id, elements):
        self.entry_id, self.composition = entry_id, Comp(elements)


class FakeMPR:
    def __init__(self, entries_by_chemsys=None, fail=(), release=None):
        self.calls, self.fail, self.entries_by_chemsys = [], set(fail), entries_by_chemsys or {}
        if release is not None:
            self.get_database_version = lambda: release

    def get_entries_in_chemsys(self, elements, additional_criteria=None):
        key = "-".join(sorted(elements))
        self.calls.append((key, additional_criteria))
        if key in self.fail:
            raise RuntimeError(f"boom {key} using key {KEY}")
        if key in self.entries_by_chemsys:
            return self.entries_by_chemsys[key]
        els = sorted(elements)
        return [FakeEntry(f"mp-{e}-GGA", [e]) for e in els] + ([FakeEntry(f"mp-{key}-b-GGA", els)] if len(els) == 2 else [])

    def __exit__(self, *a):
        return False


def stub_ternary(entries, elements, deps):
    return {"n_entries": len(entries), "n_ternary": 3, "min_e_hull": 0.01, "n_hull_ok": 2,
            "hull_ok": [{"material_id": "mp-1", "formula": "X", "spacegroup": "P1", "e_hull": 0.01, "n_atoms_cell": 4, "magnetic_ordering": "not returned"}]}


def deps_for(tmp_path, mpr=None, *, files=None, predictor=object(), engine_error=None, exclude=(), key_resolver=lambda: KEY, mp_factory=None):
    return INV.Deps(audit=fake_audit(exclude), extract_lineage=fake_lineage, build_index=tdb_lookup.build_index, find_binaries=tdb_lookup.find_binaries,
                    mp_factory=mp_factory or (lambda key: mpr), key_resolver=key_resolver, predictor=predictor, engine_error=engine_error)


FILES_FES = {"FeLa-16Che.tdb": "a", "FeLa-09Pov.tdb": "b", "FeSi-12Ohn.tdb": "c", "FeSi-17Cui.tdb": "d", "LaSi-10Zho.tdb": "e", "LaSi-20Xu.tdb": "f"}


@pytest.fixture()
def tdb(tmp_path):
    return make_tdb_dir(tmp_path, FILES_FES)


@pytest.fixture()
def quiet_results(tmp_path):
    d = tmp_path / "results"
    d.mkdir()
    return d


# ------------------------------------------------------------------------------------------------ systems
def test_parse_system_ignores_element_order_and_case():
    assert INV.parse_system("Mn-Ni-Sn") == INV.parse_system("sn-MN-ni") == ("Mn", "Ni", "Sn")
    assert INV.system_key(("Sn", "Mn", "Ni")) == "Mn-Ni-Sn"


@pytest.mark.parametrize("bad", ["Fe-Si", "Fe-Fe-Si", "Fe-Si-Xx-Yy", "F1-Si-Fe", "Fe--Si", "", "Feee-Si-La"])
def test_bad_systems_are_refused(bad):
    with pytest.raises(ValueError):
        INV.parse_system(bad)


def test_the_default_pool_is_the_one_of_the_scope():
    assert INV.DEFAULT_POOL == ["Fe-La-Si", "B-Fe-Nd", "Mn-Ni-Sn", "Cr-Fe-Ni", "Al-Fe-Mn", "Mn-Ni-Si", "Co-Ge-Mn", "Ga-Mn-Ni", "In-Mn-Ni", "Fe-P-Si",
                                "Ge-Gd-Si", "Co-Mn-Si", "Fe-Mn-P", "Al-Fe-Si"]
    for s in INV.DEFAULT_POOL:
        INV.parse_system(s)


# ------------------------------------------------------------------------------------------------ 1. TDB coverage
def test_pair_coverage_from_the_file_names(tmp_path, tdb, capsys):
    cov = INV.tdb_coverage(("Fe", "La", "Si"), tdb, deps_for(tmp_path))
    assert cov["error"] is None and cov["missing_pairs"] == [] and sorted(cov["pairs"]) == ["FE-LA", "FE-SI", "LA-SI"]
    assert [f["file"] for f in cov["pairs"]["FE-SI"]["files"]] and capsys.readouterr().out == ""        # the engine's warnings are not printed


def test_pairs_without_an_assessment_are_listed_by_name(tmp_path):
    d = make_tdb_dir(tmp_path, {"FeLa-16Che.tdb": "a", "FeSi-12Ohn.tdb": "c"})
    cov = INV.tdb_coverage(("Fe", "La", "Si"), d, deps_for(tmp_path))
    assert cov["missing_pairs"] == ["La-Si"]
    assert cov["error"] and "Need 3 binary pairs" in cov["error"]                      # the engine's audit raises: reported, not raised


def test_the_lineages_per_edge_are_the_engines_distinct_lineages(tmp_path, tdb):
    cov = INV.tdb_coverage(("Fe", "La", "Si"), tdb, deps_for(tmp_path))
    assert cov["pairs"]["FE-LA"]["lineages"] == ["Che16", "Pov09"] and cov["pairs"]["LA-SI"]["lineages"] == ["Xu20", "Zho10"]
    assert cov["n_lineages_min"] == 2


def test_two_files_of_one_lineage_count_once(tmp_path):
    d = make_tdb_dir(tmp_path, {"FeLa-16Che.tdb": "a", "FeLa-16Che-corrected.tdb": "b", "FeSi-12Ohn.tdb": "c", "FeSi-17Cui.tdb": "d",
                                "LaSi-10Zho.tdb": "e", "LaSi-20Xu.tdb": "f"})
    cov = INV.tdb_coverage(("Fe", "La", "Si"), d, deps_for(tmp_path))
    assert len(cov["pairs"]["FE-LA"]["files"]) == 2 and cov["pairs"]["FE-LA"]["lineages"] == ["Che16"] and cov["n_lineages_min"] == 1


def test_audit_exclusions_do_not_count_and_are_listed(tmp_path, tdb):
    cov = INV.tdb_coverage(("Fe", "La", "Si"), tdb, deps_for(tmp_path, exclude={"FeLa-09Pov.tdb"}))
    assert cov["pairs"]["FE-LA"]["lineages"] == ["Che16"] and cov["pairs"]["FE-LA"]["excluded"] == ["FeLa-09Pov.tdb: synthetic"]


def test_the_per_file_sha256_is_the_sha256_of_the_file(tmp_path, tdb):
    cov = INV.tdb_coverage(("Fe", "La", "Si"), tdb, deps_for(tmp_path))
    for pair in cov["pairs"].values():
        for f in pair["files"]:
            assert f["sha256"] == hashlib.sha256((tdb / f["file"]).read_bytes()).hexdigest()


def test_the_report_labels_the_hash_and_the_upper_bound(tmp_path, tdb, quiet_results):
    inv = INV.build_inventory([("Fe", "La", "Si")], tdb, [quiet_results], True, deps_for(tmp_path), today="2026-12-02")
    text = INV.render(inv)
    assert "per-file sha256, NOT the engine's collection hash" in text and "available lineages after audit, upper bound for G2" in text
    assert "tdb_collection_sha256" not in text.replace("NOT the engine's collection hash", "")


def test_an_engine_that_does_not_import_is_reported_not_raised(tmp_path, tdb):
    cov = INV.tdb_coverage(("Fe", "La", "Si"), tdb, deps_for(tmp_path, engine_error="ModuleNotFoundError: pycalphad"))
    assert cov["error"].startswith("engine not importable") and "pycalphad" in cov["error"]


def test_the_tdb_folder_default_follows_the_environment(monkeypatch):
    monkeypatch.setenv("SGTE_BINARY_DIR", "/somewhere/sgte")
    assert INV.default_tdb_dir() == Path("/somewhere/sgte")
    monkeypatch.delenv("SGTE_BINARY_DIR")
    assert INV.default_tdb_dir() == REPO / "data" / "tdb" / "sgte_binary"


def test_git_tracked_tdb_files(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "tdb").mkdir(parents=True)
    (repo / "tdb" / "FeLa-16Che.tdb").write_text("x")
    (repo / "tdb" / "other.txt").write_text("y")
    git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@x", *a], check=True, capture_output=True)
    git("init", "-q")
    git("add", "tdb/FeLa-16Che.tdb")
    monkeypatch.setattr(INV, "REPO", repo)
    got = INV.git_tracked_tdb(repo / "tdb")
    assert got["error"] is None and got["tracked"] == ["tdb/FeLa-16Che.tdb"]
    monkeypatch.setattr(INV, "REPO", tmp_path / "nowhere")
    assert INV.git_tracked_tdb(repo / "tdb")["error"]


# ------------------------------------------------------------------------------------------------ 2. stored reports
def write_report(path, *, system="FE-LA-SI", passed=True, combos=5, survived=4, screen=False):
    rep = {"system": system, "target_composition": {"FE": 0.8, "LA": 0.1, "SI": 0.1}, "spec_sha256": "ab" * 32,
           "gates": {"gate_passed": passed, "G1_survival": {"survived": survived, "total": combos, "pass": passed},
                     "G2_lineage_coverage": {"pass": passed}}, "combinations": [{"x": i} for i in range(combos)]}
    path.write_text(json.dumps({"ensemble": rep, "comparison": []} if screen else rep), encoding="utf-8")


def test_the_stored_report_reader_on_a_synthetic_report(tmp_path):
    p = tmp_path / "ensemble_Fe-La-Si_x.json"
    write_report(p, combos=20, survived=16)
    r = INV.read_report(p)
    assert (r["system"], r["spec_sha256"], r["n_combinations"], r["n_survivors"], r["g1_pass"], r["g2_pass"], r["gate_passed"], r["error"]) == \
        ("FE-LA-SI", "ab" * 32, 20, 16, True, True, True, None)
    assert r["sha256"] == hashlib.sha256(p.read_bytes()).hexdigest() and r["target_composition"] == {"FE": 0.8, "LA": 0.1, "SI": 0.1}
    assert r["system_key"] == "Fe-La-Si"


def test_a_screen_bundle_is_read_through_its_ensemble(tmp_path):
    p = tmp_path / "screen_Fe-La-Si_x.json"
    write_report(p, screen=True, passed=False)
    r = INV.read_report(p)
    assert r["kind"] == "screen" and r["gate_passed"] is False and r["n_combinations"] == 5


def test_bad_report_files_are_reported_not_raised(tmp_path):
    (tmp_path / "ensemble_a.json").write_text("{not json")
    (tmp_path / "ensemble_b.json").write_text("[1]")
    (tmp_path / "screen_c.json").write_text(json.dumps({"ensemble": 5}))
    rows = INV.read_reports([tmp_path, tmp_path / "missing"])
    assert [r["file"] for r in rows] == ["ensemble_a.json", "ensemble_b.json", "screen_c.json"]
    assert rows[0]["error"] and rows[1]["error"]


def test_report_status_names_the_result(tmp_path):
    write_report(tmp_path / "ensemble_ok.json")
    write_report(tmp_path / "ensemble_bad.json", passed=False)
    rows = INV.read_reports([tmp_path])
    s = INV.report_status(rows, ("Fe", "La", "Si"))
    assert s.startswith("report exists (") and "ensemble_ok.json: gate passed" in s and "ensemble_bad.json: gate FAILED" in s
    assert INV.report_status(rows, ("Mn", "Ni", "Sn")) is None


def test_the_reader_recomputes_nothing(tmp_path):
    write_report(tmp_path / "ensemble_a.json", combos=7, survived=1, passed=True)           # stored values are shown even when inconsistent
    r = INV.read_reports([tmp_path])[0]
    assert (r["n_combinations"], r["n_survivors"], r["gate_passed"]) == (7, 1, True)


# ------------------------------------------------------------------------------------------------ 5. eligibility, rule by rule
def cov_ok(n=2, missing=()):
    pairs = {p: {"files": [], "lineages": [f"L{i}" for i in range(n)], "excluded": []} for p in ("FE-LA", "FE-SI", "LA-SI")}
    return {"system": "Fe-La-Si", "pairs": pairs, "missing_pairs": list(missing), "error": None, "n_lineages_min": n}


def mp_ok(n_hull_ok=1, compounds=1, min_hull=0.01, system="Fe-La-Si"):
    return ({"queried": True, "systems": {system: {"n_hull_ok": n_hull_ok, "min_e_hull": min_hull, "n_ternary": 3}}},
            {p: {"n_compounds": compounds, "n_entries": compounds + 2} for p in ("Fe-La", "Fe-Si", "La-Si")})


SISSO_OK = {"predictor_imports": True, "predictor_error": None}
EL = ("Fe", "La", "Si")


def elig(cov=None, mp=None, edges=None, sisso=SISSO_OK, report=None):
    if mp is None:
        mp, edges = mp_ok()
    return INV.eligibility(cov or cov_ok(), mp, edges, sisso, report, EL)


def test_all_rules_pass():
    e = elig()
    assert e["status"] == "ELIGIBLE" and e["failing_rule"] is None and all(v["pass"] is True for v in e["rules"].values())


def test_rule_a_one_lineage_on_an_edge_fails_and_names_the_edge():
    c = cov_ok()
    c["pairs"]["FE-SI"]["lineages"] = ["only"]
    e = elig(cov=c)
    assert e["status"] == "NOT ELIGIBLE" and e["failing_rule"] == "a" and "FE-SI: 1 lineage" in e["rules"]["a"]["detail"]


def test_rule_a_a_missing_pair_fails():
    e = elig(cov=cov_ok(missing=["La-Si"]))
    assert e["failing_rule"] == "a" and "no assessment: La-Si" in e["rules"]["a"]["detail"]


def test_rule_a_an_engine_error_fails_with_the_error_text():
    c = {"system": "Fe-La-Si", "pairs": {}, "missing_pairs": [], "error": "RuntimeError: Need 3 binary pairs", "n_lineages_min": None}
    e = elig(cov=c)
    assert e["status"] == "NOT ELIGIBLE" and e["failing_rule"] == "a" and "Need 3 binary pairs" in e["rules"]["a"]["detail"]


def test_rule_b_no_ternary_entry_at_the_limit_fails():
    mp, edges = mp_ok(n_hull_ok=0, min_hull=0.031)
    e = elig(mp=mp, edges=edges)
    assert e["failing_rule"] == "b" and "0 ternary entries" in e["rules"]["b"]["detail"] and "0.031" in e["rules"]["b"]["detail"]


def test_rule_c_a_binary_edge_without_a_compound_fails_and_names_it():
    mp, edges = mp_ok()
    edges["La-Si"]["n_compounds"] = 0
    e = elig(mp=mp, edges=edges)
    assert e["failing_rule"] == "c" and "La-Si" in e["rules"]["c"]["detail"]


def test_rule_d_the_predictor_must_import():
    e = elig(sisso={"predictor_imports": False, "predictor_error": "ModuleNotFoundError: pymatgen"})
    assert e["failing_rule"] == "d" and "pymatgen" in e["rules"]["d"]["detail"]


@pytest.mark.parametrize("fail,expected", [("ab", "a"), ("bc", "b"), ("abcd", "a"), ("cd", "c"), ("bd", "b"), ("ad", "a")])
def test_the_first_failing_rule_wins(fail, expected):
    c = cov_ok(n=1 if "a" in fail else 2)
    mp, edges = mp_ok(n_hull_ok=0 if "b" in fail else 1, compounds=0 if "c" in fail else 1)
    e = elig(cov=c, mp=mp, edges=edges, sisso={"predictor_imports": "d" not in fail, "predictor_error": "x"})
    assert e["status"] == "NOT ELIGIBLE" and e["failing_rule"] == expected


def test_without_mp_the_mp_rules_are_not_decided_not_failed():
    e = INV.eligibility(cov_ok(), {"queried": False, "systems": {}}, {}, SISSO_OK, None, EL)
    assert e["status"] == "NOT DECIDED" and e["failing_rule"] == "b" and e["rules"]["b"]["pass"] is None and e["rules"]["b"]["detail"] == "not queried"


def test_a_failing_rule_before_an_undecided_one_still_names_the_failing_rule():
    e = INV.eligibility(cov_ok(n=1), {"queried": False, "systems": {}}, {}, SISSO_OK, None, EL)
    assert e["status"] == "NOT ELIGIBLE" and e["failing_rule"] == "a"


def test_an_mp_failure_is_not_decided_with_the_reason():
    e = INV.eligibility(cov_ok(), {"queried": True, "systems": {"Fe-La-Si": {"error": "RuntimeError: timeout"}}}, {p: {"n_compounds": 1} for p in ("Fe-La", "Fe-Si", "La-Si")},
                        SISSO_OK, None, EL)
    assert e["status"] == "NOT DECIDED" and "timeout" in e["rules"]["b"]["detail"]


def test_the_stored_report_is_carried_into_the_table_row():
    assert elig(report="report exists (x: gate passed)")["report"] == "report exists (x: gate passed)"


def test_the_table_does_not_rank_it_keeps_the_pool_order(tmp_path, tdb, quiet_results):
    systems = [INV.parse_system(s) for s in ("Mn-Ni-Sn", "Fe-La-Si", "Cr-Fe-Ni")]
    inv = INV.build_inventory(systems, tdb, [quiet_results], True, deps_for(tmp_path), today="d")
    assert [r["system"] for r in inv["eligibility"]] == ["Mn-Ni-Sn", "Fe-La-Si", "Cr-Fe-Ni"]
    text = INV.render(inv).lower()
    assert not any(w in text for w in ("recommend", "we choose", "best candidate", "top candidate", "preferred", "score"))


# ------------------------------------------------------------------------------------------------ 3. Materials Project
def test_no_mp_makes_no_network_call_and_says_not_queried(tmp_path, tdb, quiet_results, capsys):
    created = []

    def boom(key):
        created.append(key)                                                  # an AssertionError would be swallowed as a "client failure"
        raise AssertionError("the client must not be created with --no-mp")
    out = tmp_path / "r.md"
    assert INV.main(["--tdb-dir", str(tdb), "--results-dir", str(quiet_results), "--system", "Fe-La-Si", "--no-mp", "--out", str(out)],
                    deps=deps_for(tmp_path, mp_factory=boom)) == 0
    text = out.read_text()
    assert created == [] and "cannot create" not in text
    assert "not queried" in text and "Key present: yes" in text and KEY not in text
    mpr = FakeMPR()
    INV.main(["--tdb-dir", str(tdb), "--results-dir", str(quiet_results), "--system", "Fe-La-Si", "--no-mp"], deps=deps_for(tmp_path, mpr))
    assert mpr.calls == []


def test_a_failing_mp_system_is_reported_and_does_not_stop_the_others(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR(fail={"Fe-La-Si"})
    inv = INV.build_inventory([("Fe", "La", "Si"), ("Mn", "Ni", "Sn")], tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    assert "error" in inv["mp"]["systems"]["Fe-La-Si"] and "boom" in inv["mp"]["systems"]["Fe-La-Si"]["error"]
    assert inv["mp"]["systems"]["Mn-Ni-Sn"]["n_hull_ok"] == 2
    assert KEY not in json.dumps(inv, default=str)                                       # the error text does not echo the key
    rows = {r["system"]: r for r in inv["eligibility"]}
    assert rows["Fe-La-Si"]["rules"]["b"]["pass"] is None and rows["Mn-Ni-Sn"]["rules"]["b"]["pass"] in (True, None)


def test_a_failing_edge_is_reported_per_pair_and_does_not_stop_the_rest(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR(fail={"Fe-La"})
    inv = INV.build_inventory([("Fe", "La", "Si")], tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    assert "error" in inv["mp"]["edges"]["Fe-La"] and inv["mp"]["edges"]["Fe-Si"]["n_compounds"] == 1
    assert "Edge queries that failed: Fe-La" in INV.render(inv)


def test_a_client_that_cannot_be_created_is_reported_exit_zero(tmp_path, tdb, quiet_results, capsys):
    def bad(key):
        raise RuntimeError(f"cannot connect with {key}")
    assert INV.main(["--tdb-dir", str(tdb), "--results-dir", str(quiet_results), "--system", "Fe-La-Si"], deps=deps_for(tmp_path, mp_factory=bad)) == 0
    out = capsys.readouterr().out
    assert "cannot create the Materials Project client" in out and KEY not in out and "<key removed>" in out


def test_every_distinct_pair_and_system_is_queried_once(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR()
    systems = [INV.parse_system(s) for s in ("Fe-La-Si", "Fe-Si-Mn", "Mn-Si-Ni", "Fe-Mn-Ni")]       # Fe-Si, Fe-Mn, Mn-Si shared
    inv = INV.build_inventory(systems, tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    names = [c for c, _ in mpr.calls]
    assert len(names) == len(set(names)), names
    pairs = {p for s in systems for p in INV.pairs_of(s)}
    assert len(pairs) == 8 and names.count("Fe-Si") == 1 and names.count("Mn-Si") == 1
    assert len(names) == len(pairs) + len(systems) + 0                                # the key check reuses Fe-La-Si
    assert inv["mp"]["calls"] == names


def test_the_key_check_is_one_more_call_only_when_fe_la_si_is_not_in_the_pool(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR()
    INV.build_inventory([INV.parse_system("Mn-Ni-Sn")], tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    assert [c for c, _ in mpr.calls].count("Fe-La-Si") == 1 and len(mpr.calls) == 3 + 1 + 1


def test_the_call_is_the_pipelines_call(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR()
    INV.build_inventory([("Fe", "La", "Si")], tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    assert all(crit == {"thermo_types": ["GGA_GGA+U"]} for _, crit in mpr.calls)
    src = (PHASE2 / "inventory.py").read_text(encoding="utf-8")
    assert len(re.findall(r"mpr\.get_entries_in_chemsys\(", src)) == 1 and "summary.search" not in src and "materials." not in src      # no other MP call


def test_the_keycheck_finds_mp_662529(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR({"Fe-La-Si": [FakeEntry("mp-662529-GGA", ["Fe", "La", "Si"])]})
    inv = INV.build_inventory([("Fe", "La", "Si")], tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    assert inv["mp"]["keycheck"] == {"system": "Fe-La-Si", "found": True, "entry_ids": ["mp-662529-GGA"]}


def test_the_release_string_only_if_the_client_has_it():
    assert INV.client_info(FakeMPR(release="2025.09.25"))["release"] == "2025.09.25"
    assert INV.client_info(FakeMPR())["release"] == "not available from this client"
    boom = FakeMPR()
    boom.get_database_version = lambda: (_ for _ in ()).throw(RuntimeError("x"))
    assert INV.client_info(boom)["release"] == "not available from this client"
    assert INV.client_info(FakeMPR())["client"] == "mp_api.client.MPRester"


def test_edge_summary_counts_compounds_not_elements():
    entries = [FakeEntry("a", ["Fe"]), FakeEntry("b", ["Si"]), FakeEntry("c", ["Fe", "Si"]), FakeEntry("d", ["Fe", "Si"])]
    assert INV.edge_summary(entries, ("Fe", "Si")) == {"n_entries": 4, "n_compounds": 2}
    assert INV.edge_summary(entries[:2], ("Fe", "Si"))["n_compounds"] == 0


def test_rule_c_uses_compounds_so_an_edge_with_only_elements_fails(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR({"La-Si": [FakeEntry("a", ["La"]), FakeEntry("b", ["Si"])]})
    inv = INV.build_inventory([("Fe", "La", "Si")], tdb, [quiet_results], False, deps_for(tmp_path, mpr), today="d")
    e = inv["eligibility"][0]
    assert e["status"] == "NOT ELIGIBLE" and e["failing_rule"] == "c"


# ---- the E_hull columns with real pymatgen objects (skipped without pymatgen)
def real_entries(e_abc):
    pytest.importorskip("pymatgen")
    from pymatgen.entries.computed_entries import ComputedEntry
    ents = [ComputedEntry("A", 0.0, entry_id="mp-A"), ComputedEntry("B", 0.0, entry_id="mp-B"), ComputedEntry("C", 0.0, entry_id="mp-C"),
            ComputedEntry("AB", -0.2, entry_id="mp-AB"), ComputedEntry("A2B3C", e_abc, entry_id="mp-X")]
    return ents


def real_deps():
    pytest.importorskip("pymatgen")
    import dft_sisso_predictor
    return INV.Deps(predictor=dft_sisso_predictor)


def test_min_ternary_e_hull_is_shown_even_above_the_limit():
    ents = real_entries(-0.05)                      # a ternary above the hull: positive E_hull
    s = INV.ternary_summary(ents, ("A", "B", "C"), real_deps())
    assert s["n_ternary"] == 1 and s["min_e_hull"] is not None and s["min_e_hull"] > 0.025
    assert s["n_hull_ok"] == 0 and s["hull_ok"] == []


def test_ternary_entries_at_or_below_the_limit_are_listed_with_their_fields():
    ents = real_entries(-0.4 * 6)                   # strongly bound: on the hull
    s = INV.ternary_summary(ents, ("A", "B", "C"), real_deps())
    assert s["n_hull_ok"] == 1 and s["min_e_hull"] <= 0.025
    r = s["hull_ok"][0]
    assert r["material_id"] == "mp-X" and r["formula"] and r["e_hull"] <= 0.025 and r["n_atoms_cell"] is None and r["magnetic_ordering"] == "not returned"
    assert set(r) == {"material_id", "formula", "spacegroup", "e_hull", "n_atoms_cell", "magnetic_ordering"}


def test_a_system_without_ternary_entries_has_no_min_e_hull():
    ents = real_entries(0.0)[:4]
    s = INV.ternary_summary(ents, ("A", "B", "C"), real_deps())
    assert s["n_ternary"] == 0 and s["min_e_hull"] is None and s["n_hull_ok"] == 0


def test_the_e_hull_limit_is_inclusive_of_the_limit_value(monkeypatch):
    ents = real_entries(-0.4 * 6)
    pred = real_deps().predictor
    real = pred.build_candidates

    def fake(entries, target, pd0, flt, include_subsystems=False):
        out = real(entries, target, pd0, flt, include_subsystems)
        for c in out.values():
            c["e_above_hull_0K_eV_atom"] = 0.025
        return out
    monkeypatch.setattr(pred, "build_candidates", fake)
    assert INV.ternary_summary(ents, ("A", "B", "C"), INV.Deps(predictor=pred))["n_hull_ok"] == 1
    monkeypatch.setattr(pred, "build_candidates", lambda *a, **k: {c: dict(v, e_above_hull_0K_eV_atom=0.02501) for c, v in fake(*a, **k).items()})
    assert INV.ternary_summary(ents, ("A", "B", "C"), INV.Deps(predictor=pred))["n_hull_ok"] == 0


def test_without_the_predictor_the_ternary_summary_says_so():
    with pytest.raises(RuntimeError, match="not importable"):
        INV.ternary_summary([], ("A", "B", "C"), INV.Deps(predictor=None))


# ------------------------------------------------------------------------------------------------ 4. SISSO side
def test_the_sisso_side_reports_imports_only():
    s = INV.sisso_side(INV.Deps(predictor=None))
    assert s["predictor_imports"] is False
    assert set(s) == {"predictor_imports", "predictor_error", "pymatgen", "gibbs_entry_imports", "prototype_filter_imports", "hook_imports", "errors"}
    assert "release" not in " ".join(s) and "sha" not in " ".join(s)            # nothing invented: no release, no hash


# ------------------------------------------------------------------------------------------------ the whole run
def run_main(tmp_path, tdb, results, extra=(), **kw):
    out, js = tmp_path / "r.md", tmp_path / "r.json"
    deps = deps_for(tmp_path, **kw)
    rc = INV.main(["--tdb-dir", str(tdb), "--results-dir", str(results), "--system", "Fe-La-Si", "--out", str(out), "--json", str(js), *extra], deps=deps)
    return rc, out.read_text(encoding="utf-8"), js.read_text(encoding="utf-8")


def test_the_key_value_is_never_printed_stored_or_logged(tmp_path, tdb, quiet_results, monkeypatch, capsys, caplog):
    monkeypatch.setenv("MP_API_KEY", KEY)
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    mpr = FakeMPR(fail={"La-Si"})                                                  # its error text echoes the key
    rc, md, js = run_main(tmp_path, tdb, quiet_results, mpr=mpr)
    cap = capsys.readouterr()
    assert rc == 0
    for text in (md, js, cap.out, cap.err, caplog.text):
        assert KEY not in text
    assert "Key present: yes" in md and "<key removed>" in js
    printed = tmp_path / "printed"
    rc2 = INV.main(["--tdb-dir", str(tdb), "--results-dir", str(quiet_results), "--system", "Fe-La-Si"], deps=deps_for(tmp_path, mpr))
    assert rc2 == 0 and KEY not in capsys.readouterr().out and not printed.exists()


def test_key_present_is_yes_or_no_only(tmp_path, tdb, quiet_results, monkeypatch):
    def none():
        raise RuntimeError("MP_API_KEY not found")
    rc, md, js = run_main(tmp_path, tdb, quiet_results, ("--no-mp",), key_resolver=none)
    assert "Key present: no" in md and json.loads(js)["mp"]["key_present"] is False
    rc, md, js = run_main(tmp_path, tdb, quiet_results, ("--no-mp",))
    assert "Key present: yes" in md and json.loads(js)["mp"]["key_present"] is True


def test_default_prints_and_writes_nothing(tmp_path, tdb, quiet_results, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    assert INV.main(["--tdb-dir", str(tdb), "--results-dir", str(quiet_results), "--system", "Fe-La-Si", "--no-mp"], deps=deps_for(tmp_path)) == 0
    assert "## 5. Eligibility" in capsys.readouterr().out and sorted(p.name for p in tmp_path.iterdir()) == before


def test_exit_code_is_zero_even_when_every_part_fails(tmp_path, quiet_results, capsys):
    def bad(key):
        raise RuntimeError("down")
    d = deps_for(tmp_path, mp_factory=bad, engine_error="ModuleNotFoundError: pycalphad", predictor=None)
    assert INV.main(["--tdb-dir", str(tmp_path / "no_such_dir"), "--results-dir", str(quiet_results), "--system", "Fe-La-Si"], deps=d) == 0
    out = capsys.readouterr().out
    assert "NOT ELIGIBLE" in out and "engine not importable" in out


def test_bad_arguments_exit_nonzero(tmp_path, capsys):
    for argv in (["--system", "Fe-Si"], ["--system", "Fe-Fe-Si"], ["--bogus"]):
        with pytest.raises(SystemExit) as e:
            INV.main(argv, deps=deps_for(tmp_path))
        assert e.value.code == 2


def test_the_output_is_deterministic_apart_from_the_date_line(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    write_report(quiet_results / "ensemble_x.json")
    texts = []
    for day in ("2026-12-02", "2027-01-05"):
        monkeypatch.setattr(INV, "date", type("D", (), {"today": staticmethod(lambda d=day: type("X", (), {"isoformat": lambda s: d})())}))
        mpr = FakeMPR(release="r1")
        sub = tmp_path / day
        sub.mkdir()
        rc, md, js = run_main(sub, tdb, quiet_results, mpr=mpr)
        texts.append((md, js))
    strip = lambda t: "\n".join(l for l in t.splitlines() if "2026-12-02" not in l and "2027-01-05" not in l and "tdb_dir" not in l and "r.md" not in l)
    assert strip(texts[0][0]) == strip(texts[1][0]) and strip(texts[0][1]) == strip(texts[1][1])
    assert texts[0][0] != texts[1][0]                                                  # the date line itself differs


def test_duplicate_systems_in_any_order_are_one_system(tmp_path, tdb, quiet_results):
    rc, md, js = run_main(tmp_path, tdb, quiet_results, ("--system", "Si-La-Fe", "--no-mp"))
    assert json.loads(js)["meta"]["systems"] == ["Fe-La-Si"]


def test_no_engine_equilibrium_sisso_or_candidate_code_is_in_the_script():
    src = (PHASE2 / "inventory.py").read_text(encoding="utf-8")
    for bad in ("equilibrium(", "run_binary_ensemble", "rethreshold", "predict_sisso_formation_gibbs", "attach_sisso_energies", "classify_candidate",
                "psycopg2", "sqlite", "requests", "urllib", "socket"):
        assert bad not in src, bad
    assert "candidate_list" not in src.lower() and "CANDIDATES" not in src


def test_no_engine_logic_is_copied():
    src = (PHASE2 / "inventory.py").read_text(encoding="utf-8")
    for name in ("def extract_lineage", "def audit_binary_candidates", "def build_index", "def find_binaries", "def build_candidates", "def _spacegroup",
                 "def _e_hull"):
        assert name not in src
    assert "ge.audit_binary_candidates" in src and "ge.extract_lineage" in src


def tree_snapshot(root):
    snap = {}
    for p in Path(root).rglob("*"):
        parts = p.relative_to(root).parts
        if ".git" in parts or "__pycache__" in parts or ".pytest_cache" in parts or not p.is_file():
            continue
        st = p.stat()
        snap[p.relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)
    return snap


def test_the_script_changes_nothing_outside_its_folder(tmp_path, tdb, quiet_results, monkeypatch):
    monkeypatch.setattr(INV, "ternary_summary", stub_ternary)
    before = tree_snapshot(REPO)
    run_main(tmp_path, tdb, quiet_results, mpr=FakeMPR())
    INV.main(["--tdb-dir", str(tdb), "--results-dir", str(quiet_results), "--system", "Fe-La-Si"], deps=deps_for(tmp_path, FakeMPR()))
    assert tree_snapshot(REPO) == before                                   # no file added, removed or touched anywhere in the repository


def test_the_real_engine_names_are_there_to_import():
    """The functions the script imports exist in the engine under these names (needs pycalphad; skipped otherwise)."""
    pytest.importorskip("pycalphad")
    import general_ensemble as ge
    assert callable(ge.audit_binary_candidates) and callable(ge.extract_lineage) and ge.DEFAULT_MIN_LINEAGES_PER_EDGE == INV.MIN_LINEAGES
    assert ge.extract_lineage("FeLa-16Che") == "Che16"


def test_the_frozen_files_are_unchanged():
    man = {ln.split()[1]: ln.split()[0] for ln in (REPO / "stage_five/contract_v2/CONTRACT_V2_1_FREEZE.sha256").read_text().splitlines() if ln.strip()}
    for name, want in man.items():
        assert hashlib.sha256((REPO / "stage_five/contract_v2" / name).read_bytes()).hexdigest() == want, name
