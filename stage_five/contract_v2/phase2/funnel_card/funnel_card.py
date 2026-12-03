#!/usr/bin/env python3
"""Contract v2.1 Phase 2, step C': one funnel card per Phase 2 candidate. A READ-ONLY FORMATTER.

Every verdict, confidence, flag, number and hash printed on a card is copied from a committed file (`classify_<id>.json`, `hull_audit_<id>.json`, the
candidate file, the provenance files). The card computes no verdict, no number, no flag and no threshold; it does not import the frozen reference module,
pycalphad, numpy, the hull audit or the classification runner. A value that is not in the stored files prints `not in the stored results`.

  python funnel_card.py --runs-dir <c7b/runs_c7b> --candidates <PHASE2_CANDIDATES json> [--replicate-dir <dir>] [--only C1,C5] [--out-dir <dir>]

Reads files only. No network, no database, no Materials Project key. Writes `funnel_cards.md` and `funnel_cards.html` into the out-dir, nothing else.
Exit codes: 0 all cards built; 3 a candidate was stopped (hash mismatch, missing file or key: the card says so, the others are still written); 2 usage.
Python standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOT_STORED = "not in the stored results"
NOT_REACHED = "not reached"
NOT_VERIFIED = "recorded, not re-verified"
BANNER = ("A screening design, not a validated predictor. No ranking, no experimental validation. "
          "Block rates are lower bounds (offset gate not built).")
RAG_LINE = "RAG advisor: optional, not wired into this funnel"
TRACKB_LINE = "not run for the Phase 2 candidates"
LIMITATIONS = (
    "The manifest compounds are a CALPHAD proxy and their experimental status was not checked.",
    "The hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary sensitive, and can hide a worse entry at the exact composition behind a better neighbour.",
    "The experimental status column is context, not an input.",
)
ENV_DEPENDENT = ("Environment dependent: this candidate's G_CAL result differs between the machines; "
                 "the desktop result is quoted only with its environment.")
FREEZE_FILE = "PHASE2_CANDIDATES_FREEZE.sha256"
FROZEN_NAME = "stage5_contract_v2_1_ref.py"
LEAK_PATTERNS = (re.compile(r"/home/"), re.compile(r"/Users/"), re.compile(r"\b[A-Za-z0-9]{32}\b"), re.compile(r"(?i)api[_-]?key"))


class CardStop(Exception):
    """A candidate (or the run) cannot be shown; the message says why."""


# ------------------------------------------------------------------------------------------------ small helpers
def sha256_file(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def short(h) -> str:
    return str(h)[:12]


def load_json(path: Path, what: str):
    if not Path(path).is_file():
        raise CardStop(f"file missing: {what} ({Path(path).name})")
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as e:
        raise CardStop(f"file is not valid JSON: {what} ({Path(path).name}): {e}")


def need(obj, path: str, where: str):
    """The value at a dotted path; a missing key stops the candidate and names the key. A stored null is returned as None."""
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise CardStop(f"key missing: {path} in {where}")
        cur = cur[part]
    return cur


def get(obj, path: str):
    """The value at a dotted path, or the sentinel NOT_STORED if the key is absent or null."""
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return NOT_STORED
        cur = cur[part]
    return NOT_STORED if cur is None else cur


def num(x, nd=3, signed=False) -> str:
    if x is None or x == NOT_STORED or isinstance(x, bool) or not isinstance(x, (int, float)):
        return NOT_STORED
    return f"{x:+.{nd}f}" if signed else f"{x:.{nd}f}"


def join(items) -> str:
    return ", ".join(str(i) for i in items) if items else "none"


# ------------------------------------------------------------------------------------------------ hash checks
def check(label: str, name: str, actual, recorded) -> dict:
    """One hash row. status: ok / MISMATCH / recorded, not re-verified (the file is not in the checkout)."""
    if recorded is None:
        return {"label": label, "file": name, "sha12": short(actual) if actual else NOT_STORED, "status": NOT_STORED}
    if actual is None:
        return {"label": label, "file": name, "sha12": short(recorded), "status": NOT_VERIFIED}
    return {"label": label, "file": name, "sha12": short(actual), "status": "ok" if actual == recorded else "MISMATCH"}


def find_file(base: Path, name: str):
    for cand in (base / name, *sorted(base.glob(f"*/{name}"))):
        if cand.is_file():
            return cand
    return None


def verify_inputs(cls: dict, cid: str, phase2: Path, cand_path: Path, where: str, cand_entry=None) -> dict:
    """Re-verify every hash recorded in a classify JSON that can be re-verified from the checkout. Returns {label: row}; a MISMATCH stops the candidate."""
    rows = {}
    rec = need(cls, "input_hashes", where)
    rows["candidate_file"] = check("candidate file", cand_path.name, sha256_file(cand_path), need(rec, "candidate_json", where))
    frozen = find_file(phase2.parent, FROZEN_NAME)
    rows["frozen_module"] = check("frozen module", FROZEN_NAME, sha256_file(frozen) if frozen else None, need(rec, "frozen_module", where))
    mans = need(rec, "manifests", where)
    for role in ("primary", "alt"):
        name = need(mans, role, where)
        f = find_file(phase2, name)
        rows[f"manifest_{role}"] = check(f"manifest ({role})", name, sha256_file(f) if f else None, need(mans, f"{role}_sha256", where))
    src = get(cls, "inputs.source")
    prov_rec = need(cls, "provenance_sha256", where)
    prov = (phase2 / src / f"inputs_{cid}.json") if src != NOT_STORED and (phase2 / src).is_dir() else None
    if prov is None and not re.fullmatch(r"[\w.\-]+/[\w.\-]+", str(src)):   # the stored source is a text, not a folder (the stored C2 report): find the provenance file by its recorded hash
        found = sorted(phase2.glob(f"*/{cid}/inputs_{cid}.json"))
        prov = next((f for f in found if sha256_file(f) == prov_rec), found[0] if found else None)
    rows["provenance"] = check("provenance file", f"inputs_{cid}.json", sha256_file(prov) if prov and prov.is_file() else None, prov_rec)
    hashes = {}
    if prov and prov.is_file() and rows["provenance"]["status"] == "ok":
        hashes = (json.loads(prov.read_text(encoding="utf-8")).get("hashes")) or {}
    if "stored_ensemble_report" in hashes and "ensemble_report" not in hashes and isinstance(cand_entry, dict):
        sr = (cand_entry.get("stored_report") or {}).get("file")
        f = (phase2.parents[2] / sr) if sr else None
        rows["ensemble_report"] = check("stored ensemble report", Path(sr).name if sr else NOT_STORED, sha256_file(f) if f and f.is_file() else None, hashes["stored_ensemble_report"])
    for key, label, fname in (("ensemble_report", "ensemble report", f"ensemble_{cid}.json"), ("liquid_record_file", "liquid-fraction record", f"liquid_fraction_{cid}.json"),
                              ("screen_file", "screen", f"screen_{cid}.json")):
        if key in hashes:
            f = prov.parent / fname
            rows[key] = check(label, fname, sha256_file(f) if f.is_file() else None, hashes[key])
    freeze = cand_path.parent / FREEZE_FILE
    if freeze.is_file():
        pins = {ln.split()[1]: ln.split()[0] for ln in freeze.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#") and len(ln.split()) >= 2}
        if cand_path.name in pins:
            rows["freeze_pin"] = check("candidate file vs freeze file", FREEZE_FILE, sha256_file(cand_path), pins[cand_path.name])
    bad = [r for r in rows.values() if r["status"] == "MISMATCH"]
    if bad:
        raise CardStop("hash mismatch: " + "; ".join(f"{r['label']} ({r['file']}): file {r['sha12']}..., recorded value differs" for r in bad))
    return rows


# ------------------------------------------------------------------------------------------------ the card data structure
def env_text(env: dict) -> str:
    return ", ".join([str(get(env, "platform")), f"Python {get(env, 'python')}", f"numpy {get(env, 'numpy')}", f"scipy {get(env, 'scipy')}",
                      f"pycalphad {get(env, 'pycalphad')}", f"mp_api {get(env, 'mp_api')}"])


def gcal_text(cls: dict, where: str) -> dict:
    """The G_CAL result copied from the stored gate block: pass/stop, survival k/n, which gates stopped."""
    g = need(cls, "inputs.engine_gates", where)
    g1, g2 = need(cls, "inputs.engine_gates.G1_survival", where), need(cls, "inputs.engine_gates.G2_lineage_coverage", where)
    passed = bool(need(cls, "inputs.engine_gates.gate_passed", where))
    stopped = [n for n, d in (("G1", g1), ("G2", g2)) if not d.get("pass")]
    text = "pass" if passed else "stop (" + ", ".join(stopped) + ")"
    return {"passed": passed, "stopped_gates": stopped, "g1": g1, "g2": g2,
            "short": f"{text} ({need(cls, 'inputs.engine_gates.G1_survival.survived', where)}/{need(cls, 'inputs.engine_gates.G1_survival.total', where)})" if passed else text}


def hull_rows(audit: dict):
    out = []
    for m in audit.get("matched") or []:
        out.append({"pair": m.get("pair", NOT_STORED), "entry_id": m.get("entry_id", NOT_STORED), "formula": m.get("formula", NOT_STORED), "x": m.get("x"),
                    "e_hull": m.get("e_hull_eV_atom"), "state": "matched"})
    for a in audit.get("absent") or []:
        out.append({"pair": a.get("pair", NOT_STORED), "entry_id": "absent", "formula": "-", "x": a.get("x_center"), "e_hull": None, "state": "absent"})
    return out


def flags_of(prefixes, flags):
    return [f for f in (flags or []) if f.startswith(prefixes)]


def build_card(cid: str, cand_entry: dict, cand_path: Path, runs_dir: Path, phase2: Path, generator_sha: str, report_text: str) -> dict:
    """One card as a plain data structure (the markdown and HTML renderers read only this)."""
    cls_path = runs_dir / f"classify_{cid}.json"
    where = cls_path.name
    cls = load_json(cls_path, f"classify_{cid}.json")
    if need(cls, "candidate", where) != cid:
        raise CardStop(f"{where} is for candidate {cls.get('candidate')}, not {cid}")
    rows = verify_inputs(cls, cid, phase2, cand_path, where, cand_entry)
    prim = need(cls, "primary", where)
    res = need(cls, "primary.result", where)
    verdict, confidence = need(cls, "primary.result.target_verdict", where), need(cls, "primary.result.confidence", where)
    gcal = gcal_text(cls, where)
    env = need(cls, "environment", where)
    if need(cls, "formula", where) != cand_entry.get("formula"):
        raise CardStop(f"{where} formula {cls['formula']} differs from the candidate file's {cand_entry.get('formula')}")
    flags = res.get("flags") if "flags" in res else None
    blocking = res.get("blocking_flags") if "blocking_flags" in res else None
    reached = gcal["passed"]
    comp = cand_entry.get("comp")
    label = str(get(env, "label"))
    of_record = "environment of record" in label and "not the environment of record" not in label
    card = {"id": cid, "status": "ok", "stop_reasons": [], "system": need(cls, "system", where), "formula": cls["formula"],
            "composition": ", ".join(f"{k} {num(v, 4)}" for k, v in comp.items()) if isinstance(comp, dict) else NOT_STORED,
            "route": cand_entry.get("route", NOT_STORED), "scope": get(cls, "inputs.scope"), "mp_id": get(cls, "mp_id"), "mp_release": get(cls, "mp_release"),
            "experimental_status": cand_entry.get("status", NOT_STORED),
            "env_line": (f"Environment of record: {label.split(' (')[0]} ({env_text(env)})" if of_record else f"Environment: {label} ({env_text(env)})"),
            "env_label": label, "platform": get(env, "platform"), "gcal": gcal["short"], "gcal_passed": gcal["passed"], "reached": reached,
            "verdict": verdict, "confidence": confidence,
            "flags": flags if flags is not None else NOT_STORED, "blocking_flags": blocking if blocking is not None else NOT_STORED, "hashes": rows,
            "banner": BANNER, "rag": RAG_LINE, "trackb": TRACKB_LINE, "limitations": list(LIMITATIONS), "replicate": None, "temps": [],
            "hull_rows": [], "gates": []}
    fl = flags or []
    unchecked = [f for f in fl if f.endswith("_unchecked")]
    card["unchecked_flags"] = unchecked
    card["sentence"] = (f"Result: {verdict} ({confidence}). Unchecked: " + (join(unchecked) if reached and flags is not None else
                                                                            ("all gates after G_CAL (not reached)" if not reached else NOT_STORED)) + ".")
    # --- the gate chain
    g = gcal
    lin = g["g2"].get("surviving_lineages_per_edge")
    lin_txt = "; ".join(f"{e}: {join(v)}" for e, v in lin.items()) if isinstance(lin, dict) else NOT_STORED
    gcal_num = (f"survival {g['g1']['survived']}/{g['g1']['total']} (min required {get(g['g1'], 'min_required')}); "
                f"lineages per edge {lin_txt}" + ("" if g["passed"] else f"; stop reason: {verdict}"))
    ens = rows.get("ensemble_report")
    gates = [{"gate": "G_CAL (ensemble calibration, G1/G2)", "result": g["short"], "number": gcal_num,
              "hash": f"{ens['sha12']} {ens['file']} ({ens['status']})" if ens else NOT_STORED}]
    hull_audit = None
    hflags = flags_of(("dft_hull", "hull_"), fl)
    sflags = flags_of(("slope_",), fl)
    oflags = flags_of(("offset_",), fl)
    if reached:
        audit_path = runs_dir / f"hull_audit_{cid}.json"
        hull_audit = load_json(audit_path, f"hull_audit_{cid}.json")
        pm = need(hull_audit, "primary_manifest", audit_path.name)
        if pm is None:
            raise CardStop(f"key missing: primary_manifest has no audit in {audit_path.name}")
        gi = need(cls, "primary.gate_inputs", where)
        if need(hull_audit, "primary_manifest.max_binary_hull_err_kj", audit_path.name) != need(cls, "primary.gate_inputs.max_binary_hull_err_kj", where):
            raise CardStop(f"{audit_path.name} and {where} disagree on max_binary_hull_err_kj")
        card["hull_rows"] = hull_rows(pm)
        hrow = {"label": "hull audit", "file": audit_path.name, "sha12": short(sha256_file(audit_path)), "status": "read"}
        rows["hull_audit"] = hrow
        slope = need(cls, "primary.ols_slope_J_per_K", where)
        mask = need(cls, "primary.mask_K", where)
        miss = gi.get("missing_equilibrium_binaries")
        gates += [
            {"gate": "structure scope", "result": str(get(cls, "inputs.scope")), "number": f"outcome: {get(cls, 'inputs.outcome')}",
             "hash": (f"{rows['screen_file']['sha12']} {rows['screen_file']['file']} ({rows['screen_file']['status']})" if "screen_file" in rows else NOT_STORED)},
            {"gate": "G_DFT hull fidelity", "result": join(hflags) if hflags else "no hull flag stored",
             "number": (f"audit value {num(gi['max_binary_hull_err_kj'])} kJ/mol-atom; threshold: {NOT_STORED}; "
                        f"absent compounds: {join(miss) if miss is not None else NOT_STORED}"),
             "hash": f"{hrow['sha12']} {hrow['file']}; manifest {rows['manifest_primary']['sha12']} {rows['manifest_primary']['file']} ({rows['manifest_primary']['status']})"},
            {"gate": "slope drift", "result": join(sflags) if sflags else "no slope flag stored",
             "number": f"OLS slope {num(slope, 3, True)} J/mol-atom/K; mask {join(int(t) if float(t) == int(t) else t for t in mask)} K",
             "hash": f"{short(sha256_file(cls_path))} {cls_path.name}"},
            {"gate": "offset gate", "result": "unchecked" if "offset_unchecked" in fl else (join(oflags) if oflags else "no offset flag stored"),
             "number": f"g_comp: {get(gi, 'g_comp')}", "hash": "-"},
        ]
        card["temps"] = [{"T": p.get("T_K"), "f_L": p.get("f_L"), "g": p.get("g"), "p05": p.get("p05"), "p50": p.get("p50"), "p95": p.get("p95"),
                          "d_band": p.get("d_band"), "verdict": p.get("verdict") or NOT_STORED, "in_mask": p.get("in_solid_mask")}
                         for p in need(cls, "primary.per_temperature", where)]
    else:
        for name in ("structure scope", "G_DFT hull fidelity", "slope drift", "offset gate"):
            gates.append({"gate": name, "result": NOT_REACHED, "number": "-", "hash": "-"})
    gates += [{"gate": "Track B / ledger (funnel_predictions)", "result": TRACKB_LINE, "number": "-", "hash": "-"},
              {"gate": "RAG advisor", "result": "optional, not wired into this funnel", "number": "-", "hash": "-"}]
    card["gates"] = gates
    m = re.search(r"Phase 2 candidates freeze \(tag `([^`]+)`, commit ([0-9a-f]{7,40})", report_text)
    am = re.search(r"manifest amendment \(desktop manifest primary, commit ([0-9a-f]{7,40})", report_text)
    card["provenance"] = {
        "contract": f"Contract v2.1 Phase 1 (tag {cand_entry_meta(cand_path, 'contract_tag')}, commit {cand_entry_meta(cand_path, 'contract_commit')}); "
                    f"Phase 1b addendum (tag {cand_entry_meta(cand_path, 'phase1b_tag')}, commit {cand_entry_meta(cand_path, 'phase1b_commit')})",
        "freeze": f"Phase 2 candidates freeze (tag {m.group(1)}, commit {m.group(2)})" if m else f"Phase 2 candidates freeze (tag and commit: {NOT_STORED})",
        "amendment": f"manifest amendment (desktop manifest primary, commit {am.group(1)})" if am else f"manifest amendment (commit: {NOT_STORED})",
        "run_commit": NOT_STORED, "generator_sha256": generator_sha, "mp_release": card["mp_release"]}
    return card


def cand_entry_meta(cand_path: Path, key: str) -> str:
    try:
        return str(json.loads(Path(cand_path).read_text(encoding="utf-8")).get(key, NOT_STORED))
    except ValueError:
        return NOT_STORED


def stopped_card(cid: str, reason: str, entry: dict | None, generator_sha: str) -> dict:
    entry = entry or {}
    return {"id": cid, "status": "stopped", "stop_reasons": [reason], "system": entry.get("system", NOT_STORED), "formula": entry.get("formula", NOT_STORED),
            "gcal": "card stopped", "gcal_passed": None, "reached": False, "verdict": "card stopped", "confidence": "card stopped", "flags": NOT_STORED,
            "blocking_flags": NOT_STORED, "banner": BANNER, "rag": RAG_LINE, "trackb": TRACKB_LINE, "limitations": list(LIMITATIONS), "gates": [], "temps": [],
            "hull_rows": [], "hashes": {}, "replicate": None, "unchecked_flags": [], "sentence": f"Card stopped: {reason}", "env_line": f"Environment: {NOT_STORED}",
            "platform": NOT_STORED, "composition": NOT_STORED, "route": NOT_STORED, "scope": NOT_STORED, "mp_id": NOT_STORED, "mp_release": NOT_STORED,
            "experimental_status": NOT_STORED,
            "provenance": {"contract": NOT_STORED, "freeze": NOT_STORED, "amendment": NOT_STORED, "run_commit": NOT_STORED, "generator_sha256": generator_sha, "mp_release": NOT_STORED}}


def replicate_line(cid: str, card: dict, rep_dir: Path, phase2: Path, cand_path: Path, cand_entry=None) -> dict:
    """The one labelled Mac replicate line of a card; it never feeds a primary line."""
    path = rep_dir / f"classify_{cid}.json"
    try:
        cls = load_json(path, f"replicate classify_{cid}.json")
        verify_inputs(cls, cid, phase2, cand_path, path.name, cand_entry)
        g = gcal_text(cls, path.name)
        env = need(cls, "environment", path.name)
        res = need(cls, "primary.result", path.name)
        out = {"ok": True, "label": str(get(env, "platform")), "env_label": str(get(env, "label")), "gcal": g["short"], "verdict": need(cls, "primary.result.target_verdict", path.name),
               "confidence": need(cls, "primary.result.confidence", path.name), "flags": res.get("flags", NOT_STORED), "differs": (g["passed"] != card["gcal_passed"]) if card["status"] == "ok" else None}
        out["text"] = f"Mac replicate ({out['label']}): {out['gcal']}, {out['verdict']}, {out['confidence']}"
        out["sentence"] = ENV_DEPENDENT if out["differs"] else None
    except CardStop as e:
        out = {"ok": False, "differs": None, "text": f"Mac replicate: {NOT_STORED} ({e})", "sentence": None, "gcal": NOT_STORED, "verdict": NOT_STORED, "confidence": NOT_STORED,
               "flags": NOT_STORED}
    return out


def build_overview(cards: list, rep_dir) -> dict:
    n = len(cards)
    ok = [c for c in cards if c["status"] == "ok"]
    stop = [c for c in ok if not c["gcal_passed"]]
    passed = [c for c in ok if c["gcal_passed"]]
    envs = sorted({c["platform"] for c in ok})
    verdicts = {}
    for c in ok:
        verdicts[c["verdict"]] = verdicts.get(c["verdict"], 0) + 1
    sentence = (f"On the desktop ({', '.join(envs) if envs else NOT_STORED}): {len(stop)} of {n} stopped at G_CAL; {len(passed)} of {n} passed G_CAL"
                + (f"; {n - len(ok)} of {n} could not be built" if len(ok) != n else "") + ". Verdict values as stored: "
                + ", ".join(f"{k} {v}" for k, v in sorted(verdicts.items())) + ".")
    rep = None
    if rep_dir:
        diff = [c["id"] for c in ok if c["replicate"] and c["replicate"].get("differs")]
        missing = [c["id"] for c in ok if c["replicate"] and not c["replicate"]["ok"]]
        rep = ("Mac replicate: G_CAL result differs from the desktop for " + (join(diff) if diff else "no candidate read") + "."
               + (f" Replicate not readable for: {join(missing)}." if missing else ""))
    rows = []
    for c in cards:
        fl = c["flags"] if isinstance(c["flags"], list) else None
        if c["status"] != "ok":
            rows.append({"id": c["id"], "formula": c["formula"], "gcal": c["gcal"], "hull": "-", "slope": "-", "offset": "-", "verdict": c["verdict"], "confidence": c["confidence"]})
        elif not c["reached"]:
            rows.append({"id": c["id"], "formula": c["formula"], "gcal": c["gcal"], "hull": NOT_REACHED, "slope": NOT_REACHED, "offset": NOT_REACHED, "verdict": c["verdict"],
                         "confidence": c["confidence"]})
        else:
            h, s = flags_of(("dft_hull", "hull_"), fl), flags_of(("slope_",), fl)
            rows.append({"id": c["id"], "formula": c["formula"], "gcal": c["gcal"], "hull": join(h) if h else "no hull flag stored", "slope": join(s) if s else "no slope flag stored",
                         "offset": "unchecked" if "offset_unchecked" in (fl or []) else "no offset_unchecked flag stored", "verdict": c["verdict"], "confidence": c["confidence"]})
    return {"rows": rows, "sentence": sentence, "replicate_sentence": rep}


# ------------------------------------------------------------------------------------------------ renderers (both read only the data structure)
def md_cell(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render_markdown(cards: list, overview: dict) -> str:
    L = ["# Funnel cards, Phase 2 candidates", "", f"> {BANNER}", "", "## Overview", "",
         "| Candidate | G_CAL | Hull flag | Slope flag | Offset gate | Verdict | Confidence |", "|---|---|---|---|---|---|---|"]
    for r in overview["rows"]:
        L.append("| " + " | ".join(md_cell(x) for x in (f"{r['id']} {r['formula']}", r["gcal"], r["hull"], r["slope"], r["offset"], r["verdict"], r["confidence"])) + " |")
    L += ["", overview["sentence"]]
    if overview["replicate_sentence"]:
        L += ["", overview["replicate_sentence"]]
    for c in cards:
        L += ["", "---", "", f"## {c['id']}: {c['formula']} ({c['system']})", ""]
        if c["status"] != "ok":
            L += [f"**Card stopped:** {c['stop_reasons'][0]}", ""]
        else:
            L += [f"- Composition: {c['composition']}; route: {c['route']}; scope: {c['scope']}", f"- {c['env_line']}; MP release {c['mp_release']}",
                  f"- Experimental status (context only, not an input): {c['experimental_status']}", "", f"> {c['banner']}", "", "### Gate chain", "",
                  "| Gate | Result | Key number | Hash |", "|---|---|---|---|"]
            for g in c["gates"]:
                L.append("| " + " | ".join(md_cell(g[k]) for k in ("gate", "result", "number", "hash")) + " |")
            if c["hull_rows"]:
                L += ["", "Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):", "", "| Pair | Entry | Formula | x | E_hull |", "|---|---|---|---|---|"]
                for h in c["hull_rows"]:
                    L.append(f"| {md_cell(h['pair'])} | {md_cell(h['entry_id'])} | {md_cell(h['formula'])} | {num(h['x'], 4)} | {num(h['e_hull'], 5) if h['state'] == 'matched' else 'absent'} |")
            L += ["", "### Verdict", "", f"Verdict: {c['verdict']}; confidence: {c['confidence']}; flags: {join(c['flags']) if isinstance(c['flags'], list) else c['flags']}; "
                  f"blocking flags: {join(c['blocking_flags']) if isinstance(c['blocking_flags'], list) else c['blocking_flags']}", "", c["sentence"]]
            if c["temps"]:
                L += ["", "### Per temperature", "", "| T (K) | f_L | g (raw) | p05 | p50 | p95 | d_band | Verdict | In solid mask |", "|---|---|---|---|---|---|---|---|---|"]
                for t in c["temps"]:
                    L.append("| " + " | ".join(md_cell(x) for x in (num(t["T"], 0), num(t["f_L"], 4), num(t["g"], 4), num(t["p05"], 4), num(t["p50"], 4), num(t["p95"], 4), num(t["d_band"], 4), t["verdict"],
                                                                   "yes" if t["in_mask"] else "no (masked)")) + " |")
            if c["replicate"]:
                L += ["", f"Replicate line: {c['replicate']['text']}"] + ([c["replicate"]["sentence"]] if c["replicate"]["sentence"] else [])
            L += ["", "### Limitations", ""] + [f"- {x}" for x in c["limitations"]]
            p = c["provenance"]
            L += ["", "### Provenance", "", f"- {p['contract']}", f"- {p['freeze']}; {p['amendment']}", f"- Run commit as stored: {p['run_commit']}",
                  f"- Card generator `funnel_card.py` sha256 `{p['generator_sha256']}`"]
    return "\n".join(L) + "\n"


CSS = """:root{--bg:#fafafa;--fg:#1d2330;--mut:#5b6475;--line:#c9ced8;--acc:#3b5b8c;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#161a22;--fg:#e4e7ee;--mut:#9aa3b5;--line:#343b4a;--acc:#8fb0e6;--card:#1d222c}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1100px;padding:16px}
section.card{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--acc);padding:12px 16px;margin:18px 0;border-radius:4px}
section.card.stopped{border-left-style:dashed}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:13px}th,td{border:1px solid var(--line);padding:4px 6px;text-align:left;vertical-align:top}
th{color:var(--mut)}.banner{border:1px solid var(--line);padding:6px 10px;color:var(--mut)}code{font-size:12px}h1,h2,h3{margin:.6em 0 .3em}"""


def render_html(cards: list, overview: dict) -> str:
    e = html.escape

    def table(head, rows):
        return "<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(x))}</td>" for x in r) + "</tr>" for r in rows) + "</table>"

    H = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Funnel cards</title>'
         f"<style>{CSS}</style></head><body>", "<h1>Funnel cards, Phase 2 candidates</h1>", f'<p class="banner">{e(BANNER)}</p>', "<h2>Overview</h2>",
         table(["Candidate", "G_CAL", "Hull flag", "Slope flag", "Offset gate", "Verdict", "Confidence"],
               [(f"{r['id']} {r['formula']}", r["gcal"], r["hull"], r["slope"], r["offset"], r["verdict"], r["confidence"]) for r in overview["rows"]]),
         f"<p>{e(overview['sentence'])}</p>"]
    if overview["replicate_sentence"]:
        H.append(f"<p>{e(overview['replicate_sentence'])}</p>")
    for c in cards:
        H.append(f'<section class="card {"stopped" if c["status"] != "ok" else ""}" id="{e(c["id"])}"><h2>{e(c["id"])}: {e(c["formula"])} ({e(c["system"])})</h2>')
        if c["status"] != "ok":
            H.append(f"<p><b>Card stopped:</b> {e(c['stop_reasons'][0])}</p></section>")
            continue
        H += [f"<p>Composition: {e(c['composition'])}; route: {e(c['route'])}; scope: {e(str(c['scope']))}<br>{e(c['env_line'])}; MP release {e(str(c['mp_release']))}<br>"
              f"Experimental status (context only, not an input): {e(str(c['experimental_status']))}</p>", f'<p class="banner">{e(c["banner"])}</p>', "<h3>Gate chain</h3>",
              table(["Gate", "Result", "Key number", "Hash"], [(g["gate"], g["result"], g["number"], g["hash"]) for g in c["gates"]])]
        if c["hull_rows"]:
            H += ["<p>Hull audit compounds (primary manifest; entry id, x, E_hull in eV/atom as stored):</p>",
                  table(["Pair", "Entry", "Formula", "x", "E_hull"], [(h["pair"], h["entry_id"], h["formula"], num(h["x"], 4), num(h["e_hull"], 5) if h["state"] == "matched" else "absent") for h in c["hull_rows"]])]
        H += ["<h3>Verdict</h3>", f"<p>Verdict: {e(c['verdict'])}; confidence: {e(c['confidence'])}; flags: {e(join(c['flags']) if isinstance(c['flags'], list) else c['flags'])}; "
              f"blocking flags: {e(join(c['blocking_flags']) if isinstance(c['blocking_flags'], list) else c['blocking_flags'])}</p>", f"<p>{e(c['sentence'])}</p>"]
        if c["temps"]:
            H += ["<h3>Per temperature</h3>", table(["T (K)", "f_L", "g (raw)", "p05", "p50", "p95", "d_band", "Verdict", "In solid mask"],
                                                    [(num(t["T"], 0), num(t["f_L"], 4), num(t["g"], 4), num(t["p05"], 4), num(t["p50"], 4), num(t["p95"], 4), num(t["d_band"], 4), t["verdict"],
                                                      "yes" if t["in_mask"] else "no (masked)") for t in c["temps"]])]
        if c["replicate"]:
            H.append(f"<p>Replicate line: {e(c['replicate']['text'])}" + (f"<br>{e(c['replicate']['sentence'])}" if c["replicate"]["sentence"] else "") + "</p>")
        p = c["provenance"]
        H += ["<h3>Limitations</h3><ul>" + "".join(f"<li>{e(x)}</li>" for x in c["limitations"]) + "</ul>", "<h3>Provenance</h3>",
              f"<ul><li>{e(p['contract'])}</li><li>{e(p['freeze'])}; {e(p['amendment'])}</li><li>Run commit as stored: {e(p['run_commit'])}</li>"
              f"<li>Card generator <code>funnel_card.py</code> sha256 <code>{e(p['generator_sha256'])}</code></li></ul></section>"]
    H.append("</body></html>")
    return "\n".join(H) + "\n"


# ------------------------------------------------------------------------------------------------ the run
def scrub_check(text: str, where: str):
    for pat in LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            raise CardStop(f"output {where} contains a forbidden string ({pat.pattern!r}); nothing is written")


def repo_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / ".git").exists():
            return p
    return start


def check_out_dir(out_dir: Path, allow_outside: bool) -> Path:
    out = out_dir.resolve()
    root = repo_root(HERE).resolve()
    if not allow_outside and root not in (out, *out.parents):
        raise CardStop("the out-dir is outside the repository folder; refused (use --allow-scratch-out-dir for a scratch directory)")
    return out


def run(runs_dir: Path, cand_path: Path, out_dir: Path, replicate_dir=None, only=None, allow_outside=False) -> tuple:
    """Build the cards and write the two files. Returns (cards, exit_code)."""
    out = check_out_dir(Path(out_dir), allow_outside)
    cand_path = Path(cand_path)
    cand = load_json(cand_path, cand_path.name)
    entries = {e["id"]: e for e in need(cand, "candidates", cand_path.name)}
    ids = list(entries) if not only else list(only)
    unknown = [i for i in ids if i not in entries]
    if unknown:
        raise CardStop(f"unknown candidate id(s) {join(unknown)}")
    phase2 = cand_path.resolve().parent
    gen_sha = sha256_file(Path(__file__).resolve())
    report = Path(runs_dir) / "PHASE2_CAMPAIGN_REPORT.md"
    report_text = report.read_text(encoding="utf-8") if report.is_file() else ""
    cards = []
    for cid in ids:
        try:
            card = build_card(cid, entries[cid], cand_path.resolve(), Path(runs_dir), phase2, gen_sha, report_text)
        except CardStop as e:
            card = stopped_card(cid, str(e), entries[cid], gen_sha)
        if replicate_dir and card["status"] == "ok":
            card["replicate"] = replicate_line(cid, card, Path(replicate_dir), phase2, cand_path.resolve(), entries[cid])
        cards.append(card)
    overview = build_overview(cards, replicate_dir)
    md, hh = render_markdown(cards, overview), render_html(cards, overview)
    scrub_check(md, "funnel_cards.md")
    scrub_check(hh, "funnel_cards.html")
    out.mkdir(parents=True, exist_ok=True)
    (out / "funnel_cards.md").write_text(md, encoding="utf-8")
    (out / "funnel_cards.html").write_text(hh, encoding="utf-8")
    return cards, (3 if any(c["status"] != "ok" for c in cards) else 0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs-dir", required=True)
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--replicate-dir")
    ap.add_argument("--only", help="comma separated candidate ids, e.g. C1,C5")
    ap.add_argument("--out-dir", default=str(HERE / "out"))
    ap.add_argument("--allow-scratch-out-dir", action="store_true", help="allow an out-dir outside the repository (a scratch directory)")
    a = ap.parse_args(argv)
    try:
        cards, code = run(Path(a.runs_dir), Path(a.candidates), Path(a.out_dir), a.replicate_dir, [s.strip() for s in a.only.split(",")] if a.only else None, a.allow_scratch_out_dir)
    except CardStop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 2
    for c in cards:
        print(f"{c['id']}: {c['gcal']}; {c['verdict']}; {c['confidence']}")
        if c["status"] != "ok":
            print(f"   stopped: {c['stop_reasons'][0]}", file=sys.stderr)
    print(f"wrote funnel_cards.md and funnel_cards.html into the out-dir ({sum(1 for c in cards if c['status'] == 'ok')} of {len(cards)} cards built)")
    return code


if __name__ == "__main__":
    sys.exit(main())
