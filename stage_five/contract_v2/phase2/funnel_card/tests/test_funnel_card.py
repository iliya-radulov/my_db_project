"""Tests of funnel_card.py (Phase 2, step C'): synthetic fixtures that copy the real key structure, plus the committed real outputs as an integration test.

No pycalphad, no Materials Project, no network, no database. Run (repository root):
    python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/funnel_card/tests/test_funnel_card.py
"""
import hashlib
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
PHASE2 = FOLDER.parent
MODULE = FOLDER / "funnel_card.py"
spec = importlib.util.spec_from_file_location("phase2_funnel_card", MODULE)
F = importlib.util.module_from_spec(spec)
sys.modules["phase2_funnel_card"] = F
spec.loader.exec_module(F)

REAL_RUNS = PHASE2 / "c7b" / "runs_c7b"
REAL_REP = PHASE2 / "replicate_mac_20261202" / "c7b_runs"
REAL_CAND = PHASE2 / "PHASE2_CANDIDATES_20261202.json"
SHA = lambda b: hashlib.sha256(b).hexdigest()                                  # noqa: E731
ENV_D = {"label": "desktop (primary, environment of record)", "mp_api": "0.46.5", "numpy": "2.5.3", "platform": "Linux-test-x86_64", "pycalphad": "0.11.2",
         "python": "3.13.18", "scipy": "1.18.1"}
ENV_M = {**ENV_D, "label": "REPLICATE (not the environment of record)", "platform": "macOS-test-arm64"}
TEMPS = [800.0, 1000.0, 1600.0]


def wjson(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, sort_keys=True), encoding="utf-8")
    return path


def classify_doc(cid, formula, *, passed=True, flags=("offset_unchecked",), blocking=(), verdict="stable_outside_band", conf="low_indicative", g1=True, g2=True,
                 env=ENV_D, source="runs", hashes=None, hull_kj=0.5):
    eg = {"G1_survival": {"min_required": 5, "pass": g1, "survived": 16 if g1 else 2, "total": 20}, "G2_lineage_coverage": {"min_required": 2, "pass": g2,
          "surviving_lineages_per_edge": {"A-B": ["Xx01", "Yy02"]}}, "gate_passed": passed, "parameters": {}}
    res = {"confidence": conf, "contract_version": "2.1-draft", "param_table_sha256": "0" * 64, "target_verdict": verdict}
    prim = {"gate_inputs": {"g_comp": "not built", "max_binary_hull_err_kj": hull_kj if passed else None, "missing_equilibrium_binaries": [],
                            "g1_survival_pass": g1, "g2_lineage_pass": g2, "polymorph_spread_kj": None, "scope": "target"},
            "mask_K": [800.0, 1000.0] if passed else [], "ols_slope_J_per_K": 5.0 if passed else None, "result": res,
            "per_temperature": ([{"T_K": t, "f_L": 0.0 if t < 1500 else 0.9, "g": -3.0, "p05": -9.0, "p50": -8.0, "p95": -7.0, "d_band": 1.5 if t < 1500 else None,
                                  "in_solid_mask": t < 1500, "verdict": "stable_outside_band" if t < 1500 else None, "confidence": conf} for t in TEMPS] if passed else [])}
    if passed:
        res.update(flags=list(flags), blocking_flags=list(blocking), best_T_K=800.0, best_d_band_kj=1.5)
    doc = {"candidate": cid, "formula": formula, "system": "A-B-C", "environment": env, "mp_id": "mp-1", "mp_release": "2026.09.28", "role": "test",
           "experimental_status_context_only": "not_assigned_here", "inputs": {"engine_gates": eg, "g1": g1, "g2": g2, "outcome": "complete", "scope": "target",
                                                                                     "source": f"{source}/{cid}"},
           "input_hashes": hashes, "primary": prim, "provenance_sha256": None, "sensitivity_ser": None, "audit_primary": None, "audit_alt": None}
    return doc


def hull_doc(cid, hull_kj=0.5):
    pm = {"absent": [{"pair": "A-B", "x_center": 0.6, "present": False}], "ev_to_kj": 96.0, "max_binary_hull_err_kj": hull_kj, "missing_equilibrium_binaries": ["A-B@x=0.600"],
          "matched": [{"pair": "A-B", "entry_id": "mp-9-GGA", "formula": "AB", "x": 0.5, "e_hull_eV_atom": 0.01, "present": True}], "n_compounds": 2, "not_audited": [], "system": "A-B-C"}
    return {"candidate": cid, "environment": ENV_D, "note": None, "primary_manifest": pm, "alt_manifest_sensitivity": pm}


SPECS = {  # id: (formula, kwargs)
    "C1": ("AB2C", dict(flags=("hull_fidelity_missing_phase", "offset_unchecked"))),
    "C2": ("A2B", dict(flags=("dft_hull_fidelity_fail", "hull_fidelity_missing_phase", "offset_unchecked", "slope_drift_anomaly"), blocking=("dft_hull_fidelity_fail", "slope_drift_anomaly"),
                       verdict="dft_unreliable", conf="blocked")),
    "C3": ("ABC", dict(passed=False, g1=False, verdict="ensemble_unreliable", conf="blocked")),
    "C4": ("AC", dict(flags=("dft_hull_fidelity_fail", "offset_unchecked", "slope_unchecked"), blocking=("dft_hull_fidelity_fail",), verdict="dft_unreliable", conf="blocked")),
    "C5": ("BC", dict(flags=("hull_fidelity_unchecked", "offset_unchecked"), verdict="dft_unreliable", conf="blocked")),
    "C6": ("A3B", dict(passed=False, g1=False, g2=False, verdict="ensemble_unreliable", conf="blocked")),
}
REP_OVERRIDE = {"C1": dict(passed=False, g1=False, verdict="ensemble_unreliable", conf="blocked"), "C2": None}   # None = same as desktop


def build_world(root: Path, replicate=True) -> dict:
    """A miniature contract_v2/phase2 folder with every kind of file the card reads; returns the paths."""
    cv2 = root / "contract_v2"
    ph = cv2 / "phase2"
    (cv2 / F.FROZEN_NAME).parent.mkdir(parents=True, exist_ok=True)
    (cv2 / F.FROZEN_NAME).write_text("# frozen stand-in\n", encoding="utf-8")
    man1, man2 = ph / "BINARY_MANIFEST_X.json", ph / "manifest_desktop" / "BINARY_MANIFEST_DESKTOP_X.json"
    wjson(man1, {"m": 1})
    wjson(man2, {"m": 2})
    cand = {"file": "PHASE2_CANDIDATES_X", "contract_tag": "contract-v2.1-phase1", "contract_commit": "4c7ef77", "phase1b_tag": "contract-v2.1-phase1b", "phase1b_commit": "e0b5428",
            "candidates": [{"id": c, "formula": SPECS[c][0], "system": "A-B-C", "comp": {"A": 0.5, "B": 0.5}, "route": "equilibrium_anneal", "status": "not_assigned_here"} for c in SPECS]}
    cp = wjson(ph / "PHASE2_CANDIDATES_X.json", cand)
    (ph / F.FREEZE_FILE).write_text(f"{SHA(cp.read_bytes())}  {cp.name}\n", encoding="utf-8")
    runs = ph / "c7b" / "runs_c7b"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "PHASE2_CAMPAIGN_REPORT.md").write_text("Phase 2 candidates freeze (tag `contract-v2.1-phase2-candidates`, commit ecf4269; x) + manifest amendment (desktop manifest primary, commit 95d4914).\n",
                                                    encoding="utf-8")
    rep = ph / "replicate" / "c7b_runs"
    rep.mkdir(parents=True, exist_ok=True)
    for label, outdir, source, env in (("d", runs, "runs", ENV_D), ("r", rep, "replicate", ENV_M)):
        if label == "r" and not replicate:
            continue
        for cid, (formula, kw) in SPECS.items():
            kw = dict(kw)
            if label == "r" and cid in REP_OVERRIDE and REP_OVERRIDE[cid] is not None:
                kw = REP_OVERRIDE[cid]
            pdir = ph / source / cid
            ens = pdir / f"ensemble_{cid}.json"
            wjson(ens, {"e": cid})
            hs = {"ensemble_report": SHA(ens.read_bytes())}
            if kw.get("passed", True):
                wjson(pdir / f"screen_{cid}.json", {"s": cid})
                wjson(pdir / f"liquid_fraction_{cid}.json", {"l": cid})
                hs.update(screen_file=SHA((pdir / f"screen_{cid}.json").read_bytes()), liquid_record_file=SHA((pdir / f"liquid_fraction_{cid}.json").read_bytes()))
            prov = wjson(pdir / f"inputs_{cid}.json", {"candidate": cid, "hashes": hs})
            doc = classify_doc(cid, formula, env=env, source=source,
                               hashes={"candidate_json": SHA(cp.read_bytes()), "frozen_module": SHA((cv2 / F.FROZEN_NAME).read_bytes()),
                                       "manifests": {"primary": man2.name, "primary_sha256": SHA(man2.read_bytes()), "alt": man1.name, "alt_sha256": SHA(man1.read_bytes())}}, **kw)
            doc["provenance_sha256"] = SHA(prov.read_bytes())
            wjson(outdir / f"classify_{cid}.json", doc)
            if kw.get("passed", True):
                wjson(outdir / f"hull_audit_{cid}.json", hull_doc(cid))
    return {"phase2": ph, "cand": cp, "runs": runs, "rep": rep, "root": root}


@pytest.fixture
def world(tmp_path):
    return build_world(tmp_path / "w")


def go(w, out, **kw):
    kw.setdefault("allow_outside", True)
    return F.run(w["runs"], w["cand"], out, **kw)


def md_of(out):
    return (Path(out) / "funnel_cards.md").read_text(encoding="utf-8")


def html_of(out):
    return (Path(out) / "funnel_cards.html").read_text(encoding="utf-8")


def card_md(text, cid):
    m = re.search(rf"^## {cid}: .*?(?=^## C\d|\Z)", text, re.S | re.M)
    return m.group(0)


def card_of(cards, cid):
    return next(c for c in cards if c["id"] == cid)


# ---------------------------------------------------------------------------------------------- content of a card
def test_stopped_candidate_shows_later_gates_not_reached(world, tmp_path):
    cards, code = go(world, tmp_path / "o")
    assert code == 0
    c = card_of(cards, "C3")
    assert c["gcal"] == "stop (G1)" and c["reached"] is False
    rows = {g["gate"]: g["result"] for g in c["gates"]}
    for gate in ("structure scope", "G_DFT hull fidelity", "slope drift", "offset gate"):
        assert rows[gate] == "not reached"
    assert c["temps"] == [] and c["hull_rows"] == []
    assert "stop (G1, G2)" == card_of(cards, "C6")["gcal"]
    assert "all gates after G_CAL (not reached)" in c["sentence"]


@pytest.mark.parametrize("cid,hull,slope,offset", [("C1", "hull_fidelity_missing_phase", "no slope flag stored", "unchecked"),
                                                   ("C2", "dft_hull_fidelity_fail, hull_fidelity_missing_phase", "slope_drift_anomaly", "unchecked"),
                                                   ("C4", "dft_hull_fidelity_fail", "slope_unchecked", "unchecked"),
                                                   ("C5", "hull_fidelity_unchecked", "no slope flag stored", "unchecked")])
def test_flag_combinations_pass_through(world, tmp_path, cid, hull, slope, offset):
    cards, _ = go(world, tmp_path / "o")
    c = card_of(cards, cid)
    rows = {g["gate"]: g["result"] for g in c["gates"]}
    assert rows["G_DFT hull fidelity"] == hull and rows["slope drift"] == slope and rows["offset gate"] == offset
    assert c["flags"] == list(SPECS[cid][1]["flags"])


def test_unchecked_candidate_is_never_shown_as_plainly_passed(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    text = md_of(tmp_path / "o")
    for c in cards:
        if c["reached"]:
            assert "offset_unchecked" in c["sentence"], c["id"]
            assert {g["gate"]: g["result"] for g in c["gates"]}["offset gate"] == "unchecked"
            assert not re.search(r"offset gate \| pass", card_md(text, c["id"]))
    c5 = card_of(cards, "C5")
    assert "hull_fidelity_unchecked" in c5["sentence"] and "offset_unchecked" in c5["sentence"]
    c4 = card_of(cards, "C4")
    assert "slope_unchecked" in c4["sentence"]
    ov = [r for r in F.build_overview(cards, None)["rows"] if r["id"] == "C1"][0]
    assert ov["offset"] == "unchecked"
    assert "Unchecked: offset_unchecked." in card_of(cards, "C1")["sentence"]


def test_rag_and_trackb_lines_on_every_card(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    md, hh = md_of(tmp_path / "o"), html_of(tmp_path / "o")
    for c in cards:
        block = card_md(md, c["id"])
        assert "optional, not wired into this funnel" in block and "not run for the Phase 2 candidates" in block
        assert "RAG advisor" in block and "Track B / ledger" in block
    assert hh.count("optional, not wired into this funnel") == len(cards)
    assert hh.count("not run for the Phase 2 candidates") == len(cards)


def test_banner_limitations_environment_and_provenance_on_every_card(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    md = md_of(tmp_path / "o")
    assert md.count(F.BANNER) == len(cards) + 1
    for c in cards:
        block = card_md(md, c["id"])
        assert "Environment of record: desktop (Linux-test-x86_64, Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pycalphad 0.11.2, mp_api 0.46.5)" in block
        for line in F.LIMITATIONS:
            assert line in block
        assert hashlib.sha256(MODULE.read_bytes()).hexdigest() in block
        assert "tag contract-v2.1-phase2-candidates, commit ecf4269" in block and "commit 95d4914" in block
        assert "tag contract-v2.1-phase1, commit 4c7ef77" in block
        assert "Experimental status (context only, not an input)" in block


def test_replicate_environment_is_not_called_environment_of_record(world, tmp_path):
    cards, _ = F.run(world["rep"], world["cand"], tmp_path / "o", allow_outside=True)
    assert all(c["env_line"].startswith("Environment: REPLICATE") for c in cards if c["status"] == "ok")
    assert not any("Environment of record" in c["env_line"] for c in cards)


def test_values_not_stored_print_the_fixed_phrase(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    c3 = card_of(cards, "C3")
    assert c3["flags"] == F.NOT_STORED and "flags: not in the stored results" in card_md(md_of(tmp_path / "o"), "C3")
    c1 = card_of(cards, "C1")
    assert "threshold: not in the stored results" in {g["gate"]: g["number"] for g in c1["gates"]}["G_DFT hull fidelity"]
    row = [t for t in c1["temps"] if t["T"] == 1600.0][0]
    assert row["verdict"] == F.NOT_STORED


def test_per_temperature_table_marks_masked_points(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    block = card_md(md_of(tmp_path / "o"), "C1")
    assert "| 1600 | 0.9000 | -3.0000 | -9.0000 | -8.0000 | -7.0000 | not in the stored results | not in the stored results | no (masked) |" in block
    assert "| 800 | 0.0000 | -3.0000 |" in block


def test_hash_columns_are_twelve_hex_plus_file_name(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    g = {x["gate"]: x for x in card_of(cards, "C1")["gates"]}
    assert re.fullmatch(r"[0-9a-f]{12} ensemble_C1\.json \(ok\)", g["G_CAL (ensemble calibration, G1/G2)"]["hash"])
    assert re.fullmatch(r"[0-9a-f]{12} screen_C1\.json \(ok\)", g["structure scope"]["hash"])
    assert re.match(r"[0-9a-f]{12} hull_audit_C1\.json; manifest [0-9a-f]{12} BINARY_MANIFEST_DESKTOP_X\.json \(ok\)", g["G_DFT hull fidelity"]["hash"])


def test_hash_not_in_checkout_is_recorded_not_reverified(world, tmp_path):
    shutil.rmtree(world["phase2"] / "runs" / "C1")
    (world["phase2"] / "manifest_desktop" / "BINARY_MANIFEST_DESKTOP_X.json").unlink()
    cards, code = go(world, tmp_path / "o")
    c = card_of(cards, "C1")
    assert c["status"] == "ok" and code == 0
    assert c["hashes"]["provenance"]["status"] == F.NOT_VERIFIED and c["hashes"]["manifest_primary"]["status"] == F.NOT_VERIFIED
    assert "ensemble_report" not in c["hashes"]
    g = {x["gate"]: x for x in c["gates"]}
    assert g["G_CAL (ensemble calibration, G1/G2)"]["hash"] == F.NOT_STORED and F.NOT_VERIFIED in g["G_DFT hull fidelity"]["hash"]


# ---------------------------------------------------------------------------------------------- replicate
def test_replicate_line_only_with_the_option(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    assert all(c["replicate"] is None for c in cards)
    assert "Mac replicate" not in md_of(tmp_path / "o") and "Mac replicate" not in html_of(tmp_path / "o")
    cards, _ = go(world, tmp_path / "o2", replicate_dir=world["rep"])
    assert all(c["replicate"] for c in cards if c["status"] == "ok")
    assert "Mac replicate (macOS-test-arm64): stop (G1), ensemble_unreliable, blocked" in card_md(md_of(tmp_path / "o2"), "C1")


def test_environment_dependent_sentence_only_when_gcal_differs(world, tmp_path):
    cards, _ = go(world, tmp_path / "o", replicate_dir=world["rep"])
    md = md_of(tmp_path / "o")
    assert F.ENV_DEPENDENT in card_md(md, "C1")
    for cid in ("C2", "C3", "C4", "C5", "C6"):
        assert F.ENV_DEPENDENT not in card_md(md, cid), cid
    assert md.count(F.ENV_DEPENDENT) == 1
    assert "G_CAL result differs from the desktop for C1." in md


def test_overview_replicate_sentence_comes_from_the_files(world, tmp_path):
    for cid, kw in (("C3", dict(passed=True, flags=("offset_unchecked",), verdict="stable_outside_band", conf="low_indicative")),):
        REP_OVERRIDE[cid] = kw
    try:
        w2 = build_world(tmp_path / "w2")
        go(w2, tmp_path / "o", replicate_dir=w2["rep"])
        assert "differs from the desktop for C1, C3." in md_of(tmp_path / "o")
    finally:
        REP_OVERRIDE.pop("C3")
    REP_OVERRIDE_NONE = {"C1": None}
    saved = dict(REP_OVERRIDE)
    REP_OVERRIDE.clear()
    REP_OVERRIDE.update(REP_OVERRIDE_NONE)
    try:
        w3 = build_world(tmp_path / "w3")
        go(w3, tmp_path / "o3", replicate_dir=w3["rep"])
        txt = md_of(tmp_path / "o3")
        assert "differs from the desktop for no candidate read." in txt and F.ENV_DEPENDENT not in txt
    finally:
        REP_OVERRIDE.clear()
        REP_OVERRIDE.update(saved)


def test_replicate_never_feeds_primary_lines(world, tmp_path):
    a, _ = go(world, tmp_path / "o")
    b, _ = go(world, tmp_path / "o2", replicate_dir=world["rep"])
    for x, y in zip(a, b):
        for k in ("gcal", "verdict", "confidence", "flags", "gates", "temps", "env_line"):
            assert x[k] == y[k], (x["id"], k)


def test_replicate_hash_mismatch_is_reported_on_the_line_only(world, tmp_path):
    p = world["phase2"] / "replicate" / "C2" / "ensemble_C2.json"
    p.write_text('{"tampered": 1}', encoding="utf-8")
    cards, code = go(world, tmp_path / "o", replicate_dir=world["rep"])
    c2 = card_of(cards, "C2")
    assert c2["status"] == "ok" and code == 0 and not c2["replicate"]["ok"]
    assert "Mac replicate: not in the stored results (hash mismatch" in c2["replicate"]["text"]


# ---------------------------------------------------------------------------------------------- hashes and keys stop a candidate
@pytest.mark.parametrize("victim,what", [("runs/C2/ensemble_C2.json", "ensemble report"), ("runs/C2/screen_C2.json", "screen"), ("runs/C2/liquid_fraction_C2.json", "liquid-fraction record"),
                                         ("runs/C2/inputs_C2.json", "provenance file"), ("BINARY_MANIFEST_X.json", "manifest (alt)"),
                                         ("manifest_desktop/BINARY_MANIFEST_DESKTOP_X.json", "manifest (primary)")])
def test_hash_mismatch_stops_that_candidate_and_says_so(world, tmp_path, victim, what):
    p = world["phase2"] / victim
    p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
    cards, code = go(world, tmp_path / "o")
    assert code == 3
    stopped = [c for c in cards if c["status"] != "ok"]
    assert stopped and any(what in c["stop_reasons"][0] and "hash mismatch" in c["stop_reasons"][0] for c in stopped)
    assert "Card stopped" in md_of(tmp_path / "o") and "Card stopped" in html_of(tmp_path / "o")
    if "manifest" not in what:                       # a manifest is shared by every candidate; the others only by their own inputs
        assert [c for c in cards if c["status"] == "ok"], "the other candidates are still written"


def test_candidate_file_mismatch_stops_every_candidate(world, tmp_path):
    world["cand"].write_text(world["cand"].read_text(encoding="utf-8") + "\n", encoding="utf-8")
    cards, code = go(world, tmp_path / "o")
    assert code == 3 and all(c["status"] == "stopped" for c in cards)
    assert all("candidate file" in c["stop_reasons"][0] for c in cards)


def test_frozen_module_mismatch_stops(world, tmp_path):
    (world["phase2"].parent / F.FROZEN_NAME).write_text("# changed\n", encoding="utf-8")
    cards, code = go(world, tmp_path / "o")
    assert code == 3 and all("frozen module" in c["stop_reasons"][0] for c in cards)


@pytest.mark.parametrize("path,fname", [("primary.result.confidence", "classify_C1.json"), ("primary.result.target_verdict", "classify_C1.json"), ("inputs.engine_gates", "classify_C1.json"),
                                        ("primary.per_temperature", "classify_C1.json"), ("primary.ols_slope_J_per_K", "classify_C1.json"), ("environment", "classify_C1.json"),
                                        ("input_hashes", "classify_C1.json")])
def test_missing_key_stops_with_its_name(world, tmp_path, path, fname):
    p = world["runs"] / fname
    doc = json.loads(p.read_text(encoding="utf-8"))
    cur = doc
    parts = path.split(".")
    for k in parts[:-1]:
        cur = cur[k]
    del cur[parts[-1]]
    p.write_text(json.dumps(doc), encoding="utf-8")
    cards, code = go(world, tmp_path / "o")
    c1 = card_of(cards, "C1")
    assert code == 3 and c1["status"] == "stopped" and f"key missing: {path}" in c1["stop_reasons"][0]
    assert card_of(cards, "C2")["status"] == "ok"


def test_missing_hull_audit_file_stops_a_passed_candidate_only(world, tmp_path):
    (world["runs"] / "hull_audit_C2.json").unlink()
    cards, code = go(world, tmp_path / "o")
    assert code == 3 and "file missing: hull_audit_C2.json" in card_of(cards, "C2")["stop_reasons"][0]
    assert card_of(cards, "C3")["status"] == "ok"


def test_hull_audit_and_classify_disagreement_stops(world, tmp_path):
    p = world["runs"] / "hull_audit_C1.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["primary_manifest"]["max_binary_hull_err_kj"] = 9.9
    p.write_text(json.dumps(d), encoding="utf-8")
    cards, _ = go(world, tmp_path / "o")
    assert "disagree on max_binary_hull_err_kj" in card_of(cards, "C1")["stop_reasons"][0]


def test_unknown_candidate_id_is_refused(world, tmp_path):
    with pytest.raises(F.CardStop, match="unknown candidate"):
        go(world, tmp_path / "o", only=["C99"])


def test_only_option_builds_only_those_cards(world, tmp_path):
    cards, _ = go(world, tmp_path / "o", only=["C2", "C3"])
    assert [c["id"] for c in cards] == ["C2", "C3"]
    assert "3 of 2" not in md_of(tmp_path / "o") and "1 of 2 stopped at G_CAL; 1 of 2 passed G_CAL" in md_of(tmp_path / "o")


# ---------------------------------------------------------------------------------------------- the two renderers agree
def test_markdown_and_html_carry_the_same_verdict_confidence_flags(world, tmp_path):
    cards, _ = go(world, tmp_path / "o", replicate_dir=world["rep"])
    md, hh = md_of(tmp_path / "o"), html_of(tmp_path / "o")
    for c in cards:
        for text in (card_md(md, c["id"]), re.search(rf'<section class="card [^"]*" id="{c["id"]}">.*?</section>', hh, re.S).group(0)):
            assert f"Verdict: {c['verdict']}; confidence: {c['confidence']}" in text
            assert (F.join(c["flags"]) if isinstance(c["flags"], list) else c["flags"]) in text
            assert c["sentence"] in text
            if c["replicate"]:
                assert c["replicate"]["text"] in text
    assert md.count("## C") == hh.count('<section class="card')


def test_html_has_no_network_reference_no_script_no_external_resource(world, tmp_path):
    go(world, tmp_path / "o", replicate_dir=world["rep"])
    hh = html_of(tmp_path / "o")
    low = hh.lower()
    assert "http" not in low and "<script" not in low and "<link" not in low and "<img" not in low and "@import" not in low and "url(" not in low
    assert "prefers-color-scheme" in hh and "<!doctype html>" in low


def test_html_escapes_text_from_files(world, tmp_path):
    p = world["runs"] / "classify_C1.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["primary"]["result"]["target_verdict"] = "<b>x</b>"
    p.write_text(json.dumps(d), encoding="utf-8")
    go(world, tmp_path / "o")
    assert "<b>x</b>" not in html_of(tmp_path / "o") and "&lt;b&gt;x&lt;/b&gt;" in html_of(tmp_path / "o")


def test_no_ranking_or_judging_words(world, tmp_path):
    go(world, tmp_path / "o", replicate_dir=world["rep"])
    text = (md_of(tmp_path / "o") + html_of(tmp_path / "o")).lower()
    for w in ("recommended", "promising", "best candidate", " safe", "validated predictor is", "score", "rank 1"):
        assert w not in text.replace("not a validated predictor", "").replace("no ranking", "").replace("no experimental validation", ""), w
    assert "validated" not in text.replace("not a validated predictor", "")


# ---------------------------------------------------------------------------------------------- nothing leaks, nothing outside, nothing changes
def test_no_absolute_home_path_or_key_like_string_in_any_output(world, tmp_path):
    go(world, tmp_path / "o", replicate_dir=world["rep"])
    for text in (md_of(tmp_path / "o"), html_of(tmp_path / "o")):
        assert "/home/" not in text and "/Users/" not in text and not re.search(r"\b[A-Za-z0-9]{32}\b", text)


@pytest.mark.parametrize("bad", ["/home/someone/x", "/Users/someone/x", "A" * 32, "my_api_key"])
def test_a_forbidden_string_from_a_file_stops_the_run_and_writes_nothing(world, tmp_path, bad):
    p = world["runs"] / "classify_C1.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["primary"]["result"]["flags"] = ["offset_unchecked", bad]
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(F.CardStop, match="forbidden string"):
        go(world, tmp_path / "o")
    assert not (tmp_path / "o").exists()


def test_out_dir_outside_the_repository_is_refused_without_the_scratch_flag(world, tmp_path):
    with pytest.raises(F.CardStop, match="outside the repository folder"):
        F.run(world["runs"], world["cand"], tmp_path / "o")
    assert not (tmp_path / "o").exists()
    inside = F.repo_root(FOLDER) / "stage_five" / "contract_v2" / "phase2" / "funnel_card" / "_never_written_by_this_test"
    assert F.check_out_dir(inside, False) == inside.resolve()
    assert not inside.exists()


def test_out_dir_dotdot_escape_is_refused(world, tmp_path):
    sneaky = FOLDER / ".." / ".." / ".." / ".." / ".." / "tmp" / "x_card_escape"
    with pytest.raises(F.CardStop, match="outside the repository folder"):
        F.check_out_dir(sneaky, False)


def test_only_the_two_files_are_written_and_inputs_are_untouched(world, tmp_path):
    def snap(root):
        return {str(p.relative_to(root)): SHA(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file()}
    before = snap(world["root"])
    go(world, tmp_path / "o", replicate_dir=world["rep"])
    assert snap(world["root"]) == before
    assert sorted(p.name for p in (tmp_path / "o").iterdir()) == ["funnel_cards.html", "funnel_cards.md"]


def test_output_is_deterministic(world, tmp_path):
    go(world, tmp_path / "a", replicate_dir=world["rep"])
    go(world, tmp_path / "b", replicate_dir=world["rep"])
    assert md_of(tmp_path / "a") == md_of(tmp_path / "b") and html_of(tmp_path / "a") == html_of(tmp_path / "b")


def test_generator_sha256_in_footer_is_the_file_hash(world, tmp_path):
    cards, _ = go(world, tmp_path / "o")
    assert all(c["provenance"]["generator_sha256"] == SHA(MODULE.read_bytes()) for c in cards)


def test_source_does_not_import_the_frozen_module_pycalphad_or_the_other_phase2_logic():
    src = MODULE.read_text(encoding="utf-8")
    imports = re.findall(r"^\s*(?:import|from)\s+([\w\.]+)", src, re.M)
    assert set(imports) <= {"__future__", "argparse", "hashlib", "html", "json", "re", "sys", "pathlib"}, set(imports)
    assert not re.search(r"^\s*(?:import|from)\s+(?:stage5|hull_audit|run_classify|pycalphad|numpy|importlib|subprocess|socket|urllib|psycopg2)", src, re.M)
    assert "MPRester" not in src and "os.environ" not in src


def test_source_computes_no_verdict_or_flag():
    src = MODULE.read_text(encoding="utf-8")
    for word in ("Verdict.", "classify_candidate", "TAU_", "ols_slope(", "DELTA_G_KIN", "GateInputs", "statistics", "math."):
        assert word not in src, word


def test_cli_exit_codes_and_scratch_flag(world, tmp_path, capsys):
    out = tmp_path / "cli"
    base = ["--runs-dir", str(world["runs"]), "--candidates", str(world["cand"]), "--out-dir", str(out)]
    assert F.main(base) == 2 and "outside the repository folder" in capsys.readouterr().err
    assert F.main(base + ["--allow-scratch-out-dir", "--only", "C1,C3"]) == 0
    assert "C1: pass (16/20); stable_outside_band; low_indicative" in capsys.readouterr().out
    p = world["runs"] / "classify_C3.json"
    p.write_text(p.read_text(encoding="utf-8").replace('"candidate"', '"candidatex"'), encoding="utf-8")
    assert F.main(base + ["--allow-scratch-out-dir", "--only", "C1,C3"]) == 3


# ---------------------------------------------------------------------------------------------- the committed real outputs
REAL = REAL_RUNS.is_dir() and REAL_REP.is_dir() and REAL_CAND.is_file() and (PHASE2 / "runs" / "C1").is_dir()
real = pytest.mark.skipif(not REAL, reason="the committed Phase 2 outputs (c7b/runs_c7b, replicate_mac_20261202/c7b_runs, candidate file, runs/) are not in this checkout")

TABLE = {"C1": ("pass (16/20)", "stable_outside_band", "low_indicative"), "C2": ("pass (78/84)", "dft_unreliable", "blocked"), "C3": ("stop (G1)", "ensemble_unreliable", "blocked"),
         "C4": ("pass (252/594)", "dft_unreliable", "blocked"), "C5": ("pass (145/350)", "dft_unreliable", "blocked"), "C6": ("stop (G1, G2)", "ensemble_unreliable", "blocked"),
         "C7": ("pass (60/72)", "dft_unreliable", "blocked"), "C8": ("stop (G1)", "ensemble_unreliable", "blocked")}


@pytest.fixture(scope="module")
def real_cards(tmp_path_factory):
    out = tmp_path_factory.mktemp("real")
    cards, code = F.run(REAL_RUNS, REAL_CAND, out, replicate_dir=REAL_REP, allow_outside=True)
    return cards, code, out


@real
def test_real_regression_table_desktop(real_cards):
    cards, code, _ = real_cards
    assert code == 0, [c["stop_reasons"] for c in cards if c["status"] != "ok"]
    assert {c["id"]: (c["gcal"], c["verdict"], c["confidence"]) for c in cards} == TABLE


@real
def test_real_c1_d_band_and_slope(real_cards):
    cards, _, out = real_cards
    c1 = card_of(cards, "C1")
    assert num_at(c1, 800.0) == "-2.6240"
    assert "OLS slope +5.063" in {g["gate"]: g["number"] for g in c1["gates"]}["slope drift"]
    assert "| 800 | 0.0000 |" in md_of(out) and "-2.6240" in card_md(md_of(out), "C1")


def num_at(c, t):
    return F.num([x for x in c["temps"] if x["T"] == t][0]["d_band"], 4)


@real
def test_real_replicate_c1_c5_stop_c2_c4_c7_same_verdict_confidence_flags(real_cards):
    cards, _, out = real_cards
    differing = [c["id"] for c in cards if c["replicate"]["differs"]]
    assert differing == ["C1", "C5"]
    for cid in ("C1", "C5"):
        assert card_of(cards, cid)["replicate"]["gcal"].startswith("stop")
    for cid in ("C2", "C4", "C7"):
        d, r = card_of(cards, cid), card_of(cards, cid)["replicate"]
        assert (r["verdict"], r["confidence"], r["flags"]) == (d["verdict"], d["confidence"], d["flags"])
    md = md_of(out)
    assert md.count(F.ENV_DEPENDENT) == 2 and "differs from the desktop for C1, C5." in md


@real
def test_real_every_hash_row_is_ok_and_outputs_are_clean(real_cards):
    cards, _, out = real_cards
    for c in cards:
        assert all(r["status"] in ("ok", "read") for r in c["hashes"].values()), (c["id"], c["hashes"])
        assert {"candidate_file", "frozen_module", "manifest_primary", "manifest_alt", "provenance"} <= set(c["hashes"])
    for text in (md_of(out), html_of(out)):
        assert "/home/" not in text and "/Users/" not in text
    assert "http" not in html_of(out).lower()
    assert "tag contract-v2.1-phase2-candidates, commit ecf4269" in md_of(out)


@real
def test_real_md_and_html_agree(real_cards):
    cards, _, out = real_cards
    md, hh = md_of(out), html_of(out)
    for c in cards:
        for t in (md, hh):
            assert c["verdict"] in t and c["confidence"] in t
        if isinstance(c["flags"], list):
            assert F.join(c["flags"]) in hh and F.join(c["flags"]) in md


@pytest.mark.parametrize("fake", ["/home/tester/repo/funnel_card", "/Users/tester/repo/funnel_card"])
def test_the_location_of_the_generator_never_appears_in_an_output(world, tmp_path, monkeypatch, fake):
    monkeypatch.setattr(F, "HERE", Path(fake))
    go(world, tmp_path / "o", replicate_dir=world["rep"])
    for text in (md_of(tmp_path / "o"), html_of(tmp_path / "o")):
        assert "tester" not in text and "/home/" not in text and "/Users/" not in text


def test_second_limitation_line_text_is_pinned(world, tmp_path):
    line = ("The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition "
            "behind a better neighbour.")
    assert F.LIMITATIONS[1] == line
    go(world, tmp_path / "o")
    assert md_of(tmp_path / "o").count(line) == len(SPECS) and html_of(tmp_path / "o").count(line) == len(SPECS)
