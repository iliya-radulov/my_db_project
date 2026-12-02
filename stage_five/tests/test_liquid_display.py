"""Step C4: liquid-fraction note in the display, read from stored records (liquid_display.py and its wiring).

No test here needs the database, the network or a computation of a liquid fraction. The tests of the module itself need only the standard
library and numpy. The wiring tests (screen_ternary.py, desktop_screening_hook.py) import those modules and are skipped where pymatgen or
pycalphad are not installed (as the existing hook tests are).
"""
import copy
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import liquid_display as LD
import funnel_freeze

STAGE5 = Path(__file__).resolve().parents[1]
RECORDS = STAGE5 / "records"
RESULTS = STAGE5 / "results"
SCREEN = RESULTS / "screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json"
ENSEMBLE_ND = RESULTS / "ensemble_B-Fe-Nd_Nd2Fe14B.json"
F_ND = "liquid_fraction_B-Fe-Nd_Nd2Fe14B.json"
F_TARGET = "liquid_fraction_Fe-La-Si_La7.1Fe82.1Si10.8.json"
F_PROTO = "liquid_fraction_Fe-La-Si_LaFe9Si4_mp-662529_at_prototype.json"
GRID = ["800.0", "1000.0", "1100.0", "1200.0", "1300.0", "1375.0", "1450.0", "1600.0"]


def flat(lines):
    """The lines as one text with single spaces (the wrapped continuation lines are indented)."""
    return " ".join(" ".join(lines).split())


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@pytest.fixture()
def screen():            # a fresh copy for every test: one that mutated it would otherwise be invisible to the next
    return load_json(SCREEN)


@pytest.fixture(scope="module")
def index():
    idx, skipped = LD.load_record_index()
    assert skipped == []
    return idx


def entry(index, name):
    return next(e for e in index if e["file"] == name)


def rehash(record):
    record["payload_sha256"] = funnel_freeze.payload_sha256(funnel_freeze.canonicalize(record["payload"]))
    return record


def copy_records(tmp_path, names=(F_ND, F_TARGET, F_PROTO)):
    d = tmp_path / "records"
    d.mkdir()
    for n in names:
        (d / n).write_text((RECORDS / n).read_text(encoding="utf-8"), encoding="utf-8")
    return d


def synthetic(medians, *, mode=None, spec="s" * 64, comp=None, fvals=None, nulls=0):
    """A minimal hash-valid record with the given medians on the grid (per-point values: all equal to the median unless given)."""
    comp = comp or {"A": 0.5, "B": 0.3, "C": 0.2}
    combos = []
    for k in range(4):
        temps = {}
        for t, m in zip(GRID, medians):
            v = (fvals or {}).get(t, [m] * 4)[k]
            temps[t] = {"f_liquid": v, "status": "ok"}
        combos.append({"combo_id": f"c{k}", "temperatures": temps})
    for t in GRID[:1]:
        for k in range(nulls):
            combos[k]["temperatures"][t]["f_liquid"] = None
    payload = {"spec_sha256": spec, "target_composition": comp, "temperatures": GRID, "combinations": combos,
               "summary": {t: {"median": m, "min": m, "max": m, "n_evaluated": 4, "n_null": 0} for t, m in zip(GRID, medians)},
               "combos_with_fallback": [], "dropped_phases": {}}
    if mode == "override":
        payload["composition_mode"] = "override"
        payload["evaluation_composition"] = comp
        payload["target_composition"] = {"A": 0.1, "B": 0.1, "C": 0.8}
    return rehash({"payload": payload, "payload_sha256": "", "meta": {}})


def index_of(tmp_path, records):
    d = tmp_path / "idx"
    d.mkdir()
    for i, r in enumerate(records):
        (d / f"liquid_fraction_{i:02d}.json").write_text(json.dumps(r), encoding="utf-8")
    return LD.load_record_index(d)


# ------------------------------------------------------------------------------------------------ 1. the index
def test_the_three_real_records_load(index):
    assert [e["file"] for e in index] == sorted([F_ND, F_TARGET, F_PROTO])
    for e in index:
        assert len(e["sha256"]) == 64 and e["payload"]["summary"]


def test_a_changed_value_is_skipped_as_unverified(tmp_path):
    d = copy_records(tmp_path)
    r = load_json(d / F_PROTO)
    r["payload"]["summary"]["1600.0"]["median"] = 0.25
    (d / F_PROTO).write_text(json.dumps(r), encoding="utf-8")
    idx, skipped = LD.load_record_index(d)
    assert [e["file"] for e in idx] == sorted([F_ND, F_TARGET])
    assert [(s["file"], s["kind"]) for s in skipped] == [(F_PROTO, "unverified")] and "does not verify" in skipped[0]["reason"]


def test_a_partial_record_is_skipped(tmp_path):
    d = copy_records(tmp_path, ())
    r = synthetic([0.0] * 8)
    r["payload"]["partial"] = True
    (d / "liquid_fraction_x.json").write_text(json.dumps(rehash(r)), encoding="utf-8")
    idx, skipped = LD.load_record_index(d)
    assert idx == [] and skipped[0]["kind"] == "unusable" and skipped[0]["reason"] == "partial record"


def test_a_record_with_a_null_median_is_skipped(tmp_path):
    d = copy_records(tmp_path, ())
    r = synthetic([0.0] * 8)
    r["payload"]["summary"]["1450.0"]["median"] = None
    (d / "liquid_fraction_x.json").write_text(json.dumps(rehash(r)), encoding="utf-8")
    idx, skipped = LD.load_record_index(d)
    assert idx == [] and skipped[0]["reason"] == "null median at 1450 K"


def test_bad_files_are_skipped_without_raising(tmp_path):
    d = copy_records(tmp_path, (F_ND,))
    (d / "liquid_fraction_notjson.json").write_text("this is not json {", encoding="utf-8")
    (d / "liquid_fraction_nopayload.json").write_text(json.dumps({"hello": 1}), encoding="utf-8")
    (d / "liquid_fraction_list.json").write_text("[1, 2]", encoding="utf-8")
    (d / "liquid_fraction_badsummary.json").write_text(json.dumps({"payload": {"summary": 5}, "payload_sha256": "x"}), encoding="utf-8")
    (d / "other.json").write_text("{}", encoding="utf-8")                              # not matched by the glob at all
    idx, skipped = LD.load_record_index(d)
    assert [e["file"] for e in idx] == [F_ND]
    assert sorted(s["file"] for s in skipped) == ["liquid_fraction_badsummary.json", "liquid_fraction_list.json", "liquid_fraction_nopayload.json",
                                                  "liquid_fraction_notjson.json"]


def test_a_missing_directory_gives_an_empty_index(tmp_path):
    assert LD.load_record_index(tmp_path / "nowhere") == ([], [])


def test_without_verify_record_no_record_is_used(monkeypatch):
    def boom():
        raise ImportError("no module")
    monkeypatch.setattr(LD, "_verify_record_fn", boom)
    idx, skipped = LD.load_record_index()
    assert idx == [] and len(skipped) == 3 and all(s["kind"] == "unverified" and "verify_record unavailable" in s["reason"] for s in skipped)


def test_the_index_uses_liquid_fraction_verify_record():
    import liquid_fraction
    assert LD._verify_record_fn() is liquid_fraction.verify_record


# ------------------------------------------------------------------------------------------------ 2. matching
def test_find_record_matches_on_spec_and_composition(index, screen):
    ens = screen["ensemble"]
    assert find_file(index, ens["spec_sha256"], ens["target_composition"]) == F_TARGET
    proto = screen["comparison"][0]["threshold_composition"]["composition"]
    assert find_file(index, ens["spec_sha256"], proto) == F_PROTO
    nd = load_json(ENSEMBLE_ND)
    assert find_file(index, nd["spec_sha256"], nd["target_composition"]) == F_ND


def find_file(index, spec, comp):
    e = LD.find_record(index, spec, comp)
    return e["file"] if e else None


def test_find_record_needs_the_same_spec(index, screen):
    assert LD.find_record(index, "0" * 64, screen["ensemble"]["target_composition"]) is None
    assert LD.find_record(index, None, screen["ensemble"]["target_composition"]) is None


def test_one_fraction_off_by_1e_minus_4_does_not_match(index, screen):
    spec = screen["ensemble"]["spec_sha256"]
    comp = dict(screen["ensemble"]["target_composition"])
    comp["FE"] += 1e-4
    assert LD.find_record(index, spec, comp) is None
    comp["FE"] -= 1e-4 - 4e-7                                                          # inside 1e-6 after renormalising: matches
    assert find_file(index, spec, comp) == F_TARGET


def test_renormalisation_noise_and_stoichiometric_amounts_match(index, screen):
    spec = screen["ensemble"]["spec_sha256"]
    proto = screen["comparison"][0]["threshold_composition"]["composition"]            # 6 decimals; the record has 9 decimals
    assert find_file(index, spec, proto) == F_PROTO
    assert find_file(index, spec, {"fe": 9, "si": 4, "la": 1}) == F_PROTO              # amounts instead of fractions, any case
    assert find_file(index, spec, {k: v * 3 for k, v in proto.items()}) == F_PROTO


def test_override_record_matches_its_evaluation_composition_not_its_target(index, screen):
    spec = screen["ensemble"]["spec_sha256"]
    target = screen["ensemble"]["target_composition"]
    proto = screen["comparison"][0]["threshold_composition"]["composition"]
    e = LD.find_record(index, spec, proto)
    assert e["payload"]["composition_mode"] == "override" and e["payload"]["target_composition"] != e["payload"]["evaluation_composition"]
    assert LD.find_record(index, spec, target)["file"] == F_TARGET


def test_different_elements_do_not_match(index, screen):
    spec = screen["ensemble"]["spec_sha256"]
    assert LD.find_record(index, spec, {"FE": 0.821, "LA": 0.071, "SI": 0.054, "B": 0.054}) is None
    assert LD.find_record(index, spec, {"FE": 0.821, "LA": 0.071, "B": 0.108}) is None
    assert LD.find_record(index, spec, {}) is None and LD.find_record([], spec, {"FE": 1}) is None


def test_match_is_exact_no_nearest_record(index, screen):
    spec = screen["ensemble"]["spec_sha256"]
    near = {"FE": 0.80, "LA": 0.08, "SI": 0.12}                                        # near the target, no record
    assert LD.find_record(index, spec, near) is None


def test_with_two_matches_the_first_file_name_wins(tmp_path):
    a, b = synthetic([0.0] * 8), synthetic([0.9] * 8)
    idx, skipped = index_of(tmp_path, [a, b])
    assert skipped == [] and LD.find_record(idx, "s" * 64, {"A": 0.5, "B": 0.3, "C": 0.2})["file"] == "liquid_fraction_00.json"


# ------------------------------------------------------------------------------------------------ 3. liquid_dominated
def dominated_of(tmp_path, medians, **kw):
    idx, skipped = index_of(tmp_path, [synthetic(medians, **kw)])
    assert skipped == []
    return LD.liquid_dominated(idx[0])


def test_the_limit_is_strictly_above_one_half(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert dominated_of(tmp_path / "a", [0.0] * 7 + [0.5])["dominated"] == []
    assert dominated_of(tmp_path / "b", [0.0] * 7 + [0.5000001])["dominated"] == [1600.0]


def test_runs_are_contiguous_grid_temperatures(tmp_path):
    info = dominated_of(tmp_path, [0.0, 0.0, 0.6, 0.7, 0.2, 0.9, 0.9, 1.0])
    assert info["dominated"] == [1100.0, 1200.0, 1375.0, 1450.0, 1600.0]
    assert info["dominated_runs"] == [(1100.0, 1200.0), (1375.0, 1600.0)]
    assert info["solid_runs"] == [(800.0, 1000.0), (1300.0, 1300.0)]


def test_real_records_dominated_temperatures(index):
    nd = LD.liquid_dominated(entry(index, F_ND))
    assert nd["dominated"] == [1450.0, 1600.0] and nd["dominated_runs"] == [(1450.0, 1600.0)] and nd["solid_runs"] == [(800.0, 1375.0)]
    proto = LD.liquid_dominated(entry(index, F_PROTO))
    assert proto["dominated"] == [1600.0] and proto["dominated_runs"] == [(1600.0, 1600.0)] and proto["solid_runs"] == [(800.0, 1450.0)]
    target = LD.liquid_dominated(entry(index, F_TARGET))
    assert target["dominated"] == [] and target["dominated_runs"] == []


def test_real_record_counts_are_counts_of_stored_values(index):
    nd = LD.liquid_dominated(entry(index, F_ND))
    assert (nd["per_T"][1450.0]["n_le"], nd["per_T"][1450.0]["n_values"]) == (0, 78) and nd["per_T"][1375.0]["n_le"] == 78
    assert nd["per_T"][1450.0]["min"] == 0.504902 and nd["per_T"][1600.0]["max"] == 1.0
    proto = LD.liquid_dominated(entry(index, F_PROTO))
    assert (proto["per_T"][1600.0]["n_le"], proto["per_T"][1600.0]["n_values"]) == (0, 16)
    assert proto["per_T"][1450.0]["n_le"] == 16 and proto["n_null_points"] == 0                   # one combination at 0.3547 is still <= 0.50


def test_a_stored_half_counts_as_solid_and_nulls_are_excluded_and_counted(tmp_path):
    vals = {t: [0.5, 0.5, 0.6, 0.4] for t in GRID}
    info = dominated_of(tmp_path, [0.5] * 8, fvals=vals, nulls=2)
    assert info["per_T"][1000.0]["n_le"] == 3 and info["per_T"][1000.0]["n_values"] == 4        # 0.5 is solid
    assert info["per_T"][800.0]["n_le"] == 1 and info["per_T"][800.0]["n_values"] == 2 and info["per_T"][800.0]["n_null_points"] == 2
    assert info["n_null_points"] == 2


def test_provenance_of_the_record(index):
    proto = LD.liquid_dominated(entry(index, F_PROTO))
    assert proto["file"] == F_PROTO and proto["sha8"] == "07a6625f" and proto["composition_mode"] == "override"
    assert proto["fallback"] == {"n_combos": 8, "n_total": 16, "dropped_phases": {"BCC_4SL": 64}}
    nd = LD.liquid_dominated(entry(index, F_ND))
    assert nd["sha8"] == "6b7d0367" and nd["composition_mode"] is None and nd["fallback"]["n_combos"] == 0 and nd["fallback"]["n_total"] == 78


# ------------------------------------------------------------------------------------------------ 4. text
def lines_of(index, name):
    return LD.format_liquid_lines(LD.liquid_dominated(entry(index, name)))


def test_every_line_is_at_most_100_characters(index, screen):
    allx = [lines_of(index, n) for n in (F_ND, F_TARGET, F_PROTO)]
    allx += [LD.format_liquid_lines(x) for x in (None, {"reason": "no_record"}, {"reason": "not_verified", "file": "f" * 90 + ".json"},
                                                {"reason": "not_used", "file": F_PROTO, "detail": "partial record"})]
    allx += [render for render in [LD.render_notes(LD.notes_for_bundle(screen, index))]]
    for block in allx:
        assert block and all(len(line) <= 100 for line in block), [l for l in block if len(l) > 100]
    long_name = {"file": "x" * 250, "sha8": "abcdef12", "composition_mode": "override", "threshold": 0.5, "grid": [800.0], "per_T": {800.0: {}},
                 "dominated": [], "dominated_runs": [], "solid": [800.0], "solid_runs": [(800.0, 800.0)], "n_null_points": 0,
                 "fallback": {"n_combos": 0, "n_total": 1, "dropped_phases": {}}}
    assert all(len(line) <= 100 for line in LD.format_liquid_lines(long_name))


def test_liquid_dominated_sentence(index):
    text = flat(lines_of(index, F_ND))
    assert "stored record liquid_fraction_B-Fe-Nd_Nd2Fe14B.json" in text and "sha256 6b7d0367..." in text
    assert "mostly liquid (median fraction > 0.50) at 1450-1600 K" in text
    assert "the windows above are not meaningful there" in text and "up to 1375 K" in text
    assert "1450 K: median 0.672, min 0.505, max 0.736, 0 of 78 combinations <= 0.50" in text
    assert "1600 K: median 1.000, min 0.774, max 1.000, 0 of 78 combinations <= 0.50" in text
    assert "null points excluded: 0" in text


def test_prototype_record_sentence_names_the_override_and_one_temperature(index):
    text = flat(lines_of(index, F_PROTO))
    assert "sha256 07a6625f..., composition override" in text and "at 1600 K;" in text and "up to 1450 K" in text


def test_none_above_half_sentence(index):
    lines = lines_of(index, F_TARGET)
    text = flat(lines)
    assert "no temperature of the grid has a median liquid fraction above 0.50." in text and "mostly liquid" not in text
    assert "sha256 c59a74c8..." in text


def test_the_fallback_line_is_there_for_the_la_fe_si_records_and_not_for_nd_fe_b(index):
    for name in (F_TARGET, F_PROTO):
        assert "8 of 16 combinations were computed without BCC_4SL (leave-one-phase-out fallback)." in flat(lines_of(index, name))
    assert "fallback" not in flat(lines_of(index, F_ND)) and "computed without" not in flat(lines_of(index, F_ND))


def test_no_record_and_not_verified_sentences():
    assert LD.format_liquid_lines(None) == ["Liquid fraction: no stored record for this composition (not dimmed)."]
    assert LD.format_liquid_lines({"reason": "no_record"}) == ["Liquid fraction: no stored record for this composition (not dimmed)."]
    assert LD.format_liquid_lines({"reason": "not_verified", "file": "r.json"}) == ["Liquid fraction: record r.json not verified, not used."]
    assert LD.format_liquid_lines({"reason": "not_used", "file": "r.json", "detail": "partial record"}) == [
        "Liquid fraction: record r.json not used (partial record)."]


def test_null_points_are_stated(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    info = dominated_of(tmp_path / "a", [0.0] * 7 + [0.9], nulls=3)
    assert "null points excluded: 3" in flat(LD.format_liquid_lines(info))
    info = dominated_of(tmp_path / "b", [0.0] * 8, nulls=2)
    assert "2 null points excluded from the counts" in flat(LD.format_liquid_lines(info))


# ------------------------------------------------------------------------------------------------ 5. bundle
def test_notes_of_the_stored_screen_file(index, screen):
    notes = LD.notes_for_bundle(screen, index)
    heads = [h for h, _ in notes]
    assert heads[0].startswith("Target composition (Fe 0.8210, Si 0.1080, La 0.0710)")
    assert heads[1].startswith("LaFe9Si4 (mp-662529-GGA) at its own composition (Fe 0.6429, Si 0.2857, La 0.0714)")
    assert len(notes) == 4 and "mp-1211378-GGA" in heads[2] and "mp-1223067-GGA" in heads[3]
    t = flat(notes[0][1])
    assert "no temperature of the grid has a median liquid fraction above 0.50" in t and "8 of 16 combinations were computed without BCC_4SL" in t
    p = flat(notes[1][1])
    assert "at 1600 K" in p and "07a6625f" in p
    assert notes[2][1] == notes[3][1] == ["Liquid fraction: no stored record for this composition (not dimmed)."]


def test_the_bundle_is_not_mutated(index, screen):
    before = copy.deepcopy(screen)
    LD.notes_for_bundle(screen, index)
    LD.liquid_note_lines(screen)
    assert screen == before


def test_synthetic_nd_fe_b_bundle_says_1450_to_1600(index):
    rep = load_json(ENSEMBLE_ND)
    bundle = {"ensemble": {"spec_sha256": rep["spec_sha256"], "target_composition": rep["target_composition"]}, "comparison": [], "windows": {}}
    notes = LD.notes_for_bundle(bundle, index)
    assert len(notes) == 1
    text = flat(LD.render_notes(notes))
    assert "mostly liquid (median fraction > 0.50) at 1450-1600 K" in text and "up to 1375 K" in text and "computed without" not in text


def test_the_note_is_independent_of_the_windows(screen):
    assert screen["windows"] == {}                                         # the stored La-Fe-Si file has no exact match and no windows
    assert LD.liquid_note_lines(screen)[0].startswith("Target composition")


def test_a_bundle_without_spec_or_composition_raises_and_the_wrapper_says_unavailable(index, screen):
    for bad in ({"ensemble": {"target_composition": {"A": 1}}}, {"ensemble": {"spec_sha256": "x"}}, {}, {"ensemble": {"spec_sha256": "", "target_composition": {"A": 1}}}):
        with pytest.raises(Exception):
            LD.notes_for_bundle(bad, index)
        assert LD.liquid_note_lines(bad) == [LD.NOTE_UNAVAILABLE]


def test_an_unverified_record_that_would_match_is_named(tmp_path, screen):
    d = copy_records(tmp_path)
    r = load_json(d / F_PROTO)
    r["payload"]["summary"]["1600.0"]["median"] = 0.1
    (d / F_PROTO).write_text(json.dumps(r), encoding="utf-8")
    idx, skipped = LD.load_record_index(d)
    notes = LD.notes_for_bundle(screen, idx, skipped)
    assert flat(notes[1][1]) == f"Liquid fraction: record {F_PROTO} not verified, not used."
    assert "no temperature of the grid" in flat(notes[0][1])                  # the target record is fine


def test_a_partial_record_that_would_match_is_named_as_not_used(tmp_path, screen):
    d = copy_records(tmp_path, (F_ND,))
    r = load_json(RECORDS / F_PROTO)
    r["payload"]["partial"] = True
    (d / F_PROTO).write_text(json.dumps(rehash(r)), encoding="utf-8")
    idx, skipped = LD.load_record_index(d)
    notes = LD.notes_for_bundle(screen, idx, skipped)
    assert flat(notes[1][1]) == f"Liquid fraction: record {F_PROTO} not used (partial record)."
    assert notes[0][1] == ["Liquid fraction: no stored record for this composition (not dimmed)."]


def test_only_nearest_prototype_rows_with_a_composition_get_a_note(index, screen):
    rows = [dict(r) for r in screen["comparison"] if r["material_id"] == "mp-662529-GGA"][:1]
    base = {"ensemble": screen["ensemble"]}
    exact = dict(rows[0], match_type="exact_match", material_id="mp-1")
    nocomp = dict(rows[0], material_id="mp-2", threshold_composition=None)
    as_text = dict(rows[0], material_id="mp-3", threshold_composition=json.dumps(rows[0]["threshold_composition"]))
    dup = dict(rows[0], T_K=1000.0)
    notes = LD.notes_for_bundle(dict(base, comparison=[exact, nocomp, as_text, rows[0], dup]), index)
    assert [h.split("(")[1].split(")")[0] for h, _ in notes[1:]] == ["mp-3", "mp-662529-GGA"]


def test_the_prototype_label_is_the_one_of_prototype_match():
    pytest.importorskip("pymatgen")
    import prototype_match
    assert LD.NEAREST_PROTOTYPE == prototype_match.NEAREST_PROTOTYPE


# ------------------------------------------------------------------------------------------------ 6. CLI
def test_cli_prints_the_notes_of_the_stored_screen_file(capsys):
    assert LD.main(["--screen", str(SCREEN)]) == 0
    out = capsys.readouterr().out
    assert out.count("Liquid fraction") >= 4 and "Target composition (Fe 0.8210" in out and "at 1600 K" in out and "Records skipped" not in out
    assert all(len(l) <= 100 for l in out.splitlines())


def test_cli_as_a_script_needs_no_pycalphad_no_database_no_network():
    r = subprocess.run([sys.executable, "-I", "-B", str(STAGE5 / "liquid_display.py"), "--screen", str(SCREEN)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "mostly liquid" in r.stdout and "no temperature of the grid" in r.stdout
    src = (STAGE5 / "liquid_display.py").read_text(encoding="utf-8")
    for bad in ("pycalphad", "psycopg2", "urllib", "requests", "socket", "subprocess", "general_ensemble", "equilibrium("):
        assert bad not in src.replace("pycalphad can", "")


def test_cli_with_an_empty_records_dir_and_skipped_files(tmp_path, capsys):
    d = tmp_path / "r"
    d.mkdir()
    (d / "liquid_fraction_bad.json").write_text("{not json", encoding="utf-8")
    assert LD.main(["--screen", str(SCREEN), "--records-dir", str(d)]) == 0
    out = capsys.readouterr().out
    assert out.count("no stored record for this composition (not dimmed)") == 4 and "Records skipped: liquid_fraction_bad.json (unreadable" in out


def test_cli_errors(tmp_path, capsys):
    assert LD.main(["--screen", str(tmp_path / "missing.json")]) == 2
    bad = tmp_path / "s.json"
    bad.write_text(json.dumps({"ensemble": {}}), encoding="utf-8")
    assert LD.main(["--screen", str(bad)]) == 1 and "note unavailable" in capsys.readouterr().out


# ------------------------------------------------------------------------------------------------ 7. wiring (screen_ternary.py)
@pytest.fixture()
def S():
    pytest.importorskip("pycalphad")
    pytest.importorskip("pymatgen")
    import screen_ternary
    return screen_ternary


def run_screen_main(S, monkeypatch, capsys, bundle):
    monkeypatch.setattr(S, "screen_ternary", lambda **kw: bundle)
    monkeypatch.setattr(sys, "argv", ["screen_ternary.py", "--formula", "La7.1Fe82.1Si10.8"])
    S.main()
    return capsys.readouterr().out.splitlines()


def test_screen_ternary_prints_the_notes_after_the_windows(S, monkeypatch, capsys, screen):
    bundle = copy.deepcopy(screen)
    bundle["windows"] = {"mp-662529-GGA": {"stand_in": True}}
    monkeypatch.setattr(S, "format_windows", lambda w: ["WINDOWS-STAND-IN"])
    out = run_screen_main(S, monkeypatch, capsys, bundle)
    assert out.index("WINDOWS-STAND-IN") < next(i for i, l in enumerate(out) if l.startswith("Target composition ("))
    assert "mostly liquid (median fraction > 0.50) at 1600 K" in flat(out)


def test_screen_ternary_prints_the_notes_when_there_are_no_windows(S, monkeypatch, capsys, screen):
    out = run_screen_main(S, monkeypatch, capsys, copy.deepcopy(screen))
    assert any(l.startswith("Target composition (") for l in out) and not any("Stability window" in l for l in out)


def test_screen_ternary_survives_a_failing_note(S, monkeypatch, capsys, screen):
    def boom(bundle, records_dir=None):
        raise RuntimeError("boom")
    monkeypatch.setattr(S, "liquid_note_lines", boom)
    out = run_screen_main(S, monkeypatch, capsys, copy.deepcopy(screen))
    assert out[-1] == "Liquid fraction: note unavailable" and any(l.startswith("CALPHAD Gate:") for l in out)


def test_screen_ternary_does_not_mutate_the_bundle(S, monkeypatch, capsys, screen):
    bundle = copy.deepcopy(screen)
    run_screen_main(S, monkeypatch, capsys, bundle)
    assert bundle == screen


# ------------------------------------------------------------------------------------------------ 8. wiring (desktop_screening_hook.py)
@pytest.fixture()
def H():
    pytest.importorskip("pycalphad")
    pytest.importorskip("pymatgen")
    import desktop_screening_hook
    return desktop_screening_hook


def result_of(screen, **kw):
    ens = screen["ensemble"]
    base = {"cached": False, "run_id": 3, "formula": screen["reduced_formula"], "system": ens["system"], "gate_passed": True, "n_survivors": 16,
            "n_total": 84, "spec_sha256": ens["spec_sha256"], "prototype_filter_known": False, "rows": screen["comparison"]}
    return {**base, **kw}


def test_hook_summary_has_the_note_after_the_windows_and_before_the_ternary_note(H, screen, monkeypatch):
    monkeypatch.setattr(H, "ternary_note_lines", lambda system: ["TERNARY-NOTE"])
    monkeypatch.setattr(H, "format_windows", lambda w: ["WINDOWS-STAND-IN"])
    monkeypatch.setattr(H, "windows_from_rows", lambda rows: {"x": 1})
    out = H.format_screening_summary(result_of(screen)).splitlines()
    i_w, i_t, i_n = out.index("WINDOWS-STAND-IN"), next(i for i, l in enumerate(out) if l.startswith("Target composition (")), out.index("TERNARY-NOTE")
    assert i_w < i_t < i_n and out[i_n - 1] == "" and out[i_w + 1] == ""
    assert any("mostly liquid" in l for l in out) and any("no stored record for this composition" in l for l in out)
    assert all(len(l) <= 100 for l in out[i_t:i_n])


def test_hook_summary_without_windows_still_has_the_note(H, screen, monkeypatch):
    monkeypatch.setattr(H, "windows_from_rows", lambda rows: {})
    out = H.format_screening_summary(result_of(screen)).splitlines()
    assert any(l.startswith("Target composition (") for l in out)


def test_hook_summary_is_the_old_text_plus_the_new_lines_only(H, screen, monkeypatch):
    """Without the note the text is the old one plus one blank line; the note adds exactly its own lines (the old text itself is pinned
    byte for byte by the GOLDEN test of test_ternary_lookup.py)."""
    r = result_of(screen)
    note = H._liquid_note(r, r["rows"])
    with_note = H.format_screening_summary(r).splitlines()
    monkeypatch.setattr(H, "_liquid_note", lambda result, rows: [])
    without = H.format_screening_summary(r).splitlines()
    k = with_note.index(note[0])
    assert note and with_note[k:k + len(note)] == note and with_note[:k] == without[:k] and with_note[k + len(note):] == without[k:]
    assert without[k - 1] == "" and len(with_note) == len(without) + len(note)


def test_hook_summary_in_the_rows_only_branches_has_no_note(H, screen):
    band_only = {"T_K": 800.0, "threshold_median_kJ": -8.79, "threshold_p05_kJ": -9.2, "threshold_p95_kJ": -8.4,
                 "competing_assemblage": "A+B", "material_id": "NO_MP_ENTRY", "verdict": "no_dft_entry"}
    for rows in ([band_only], []):
        text = H.format_screening_summary(result_of(screen, rows=rows))
        assert "Liquid fraction" not in text and "Target composition (" not in text


def test_hook_note_unavailable_when_the_spec_key_is_missing_or_the_formula_is_bad(H, screen):
    r = result_of(screen)
    del r["spec_sha256"]
    text = H.format_screening_summary(r).splitlines()
    assert text.count("Liquid fraction: note unavailable") == 1 and text[0].startswith("=== Stage 5")
    bad = H.format_screening_summary(result_of(screen, formula="Nd2Fe14BXYZ not a formula")).splitlines()
    assert bad.count("Liquid fraction: note unavailable") == 1
    two = H.format_screening_summary(result_of(screen, formula="Fe2Si")).splitlines()           # not ternary: parse_ternary_formula raises
    assert two.count("Liquid fraction: note unavailable") == 1


def test_hook_note_failure_leaves_the_old_output_and_adds_one_line(H, screen, monkeypatch):
    r = result_of(screen)
    good = H.format_screening_summary(r).splitlines()
    k = next(i for i, l in enumerate(good) if l.startswith("Target composition ("))
    monkeypatch.setattr(H, "liquid_note_lines", lambda bundle: (_ for _ in ()).throw(RuntimeError("boom")))
    bad = H.format_screening_summary(r).splitlines()
    assert bad[:k] == good[:k] and bad[k:k + 1] == ["Liquid fraction: note unavailable"] and bad[k + 1:] == good[len(good) - (len(bad) - k - 1):]


def test_hook_result_is_not_mutated(H, screen):
    r = result_of(screen)
    before = copy.deepcopy(r)
    H.format_screening_summary(r)
    assert r == before


class _Cur:
    def __init__(self, conn):
        self.conn, self.last = conn, ""

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.last = sql

    def fetchone(self):
        if "information_schema" in self.last:
            return None
        if "FROM calphad_ensemble_runs" in self.last:
            return self.conn.run_row
        return None

    def fetchall(self):
        return []


class _Conn:
    def __init__(self, run_row):
        self.run_row = run_row

    def cursor(self):
        return _Cur(self)

    def close(self):
        pass


def test_the_cached_result_carries_the_spec_hash_of_the_formula_and_it_equals_the_stored_screen(H, screen, monkeypatch):
    """`sha` of the cached path is the engine's spec hash: for the stored La-Fe-Si screen it equals `ensemble.spec_sha256`."""
    run_row = (7, screen["reduced_formula"], screen["ensemble"]["system"], 84, 16, True, {}, "2026-12-01")
    monkeypatch.setattr(H, "_connect_db", lambda: _Conn(run_row))
    out = H.fetch_cached_screening(screen["reduced_formula"], prototype_filter=None)
    assert out["spec_sha256"] == H.compute_spec_sha256(screen["reduced_formula"]) == screen["ensemble"]["spec_sha256"]
    assert H.format_screening_summary({**out, "rows": screen["comparison"]}).count("Target composition (") == 1


def test_the_fresh_result_carries_ensemble_spec_sha256(H, screen, monkeypatch, tmp_path):
    ens = screen["ensemble"]
    monkeypatch.setattr(H, "screen_ternary", lambda **kw: {"reduced_formula": screen["reduced_formula"], "ensemble": ens, "sisso": screen["sisso"],
                                                         "comparison": screen["comparison"], "windows": {}})
    monkeypatch.setattr(H, "save_screening_to_db", lambda **kw: 9)
    done, errors = [], []
    ev = threading.Event()
    H.run_screening_async(screen["reduced_formula"], on_complete=lambda t: (done.append(t), ev.set()), on_error=lambda m: (errors.append(m), ev.set()),
                          tdb_dir=tmp_path, workers=1, force_recompute=True, prototype_filter=None)
    assert ev.wait(30) and not errors
    assert "Target composition (Fe 0.8210" in done[0] and "mostly liquid" in done[0] and "run_id=9" in done[0]
