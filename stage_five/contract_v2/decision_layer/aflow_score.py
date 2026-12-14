"""AFLOW re-check helper, stage 3 of 3: binary hull and scoring from the saved raw files (no network).

Decision layer v0.1, unblock track. Frozen note: docs/decision_layer/Decision_Layer_Unblock_PreReg_v0_1_20261214.md
(sha256 d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2, ledger L016). Section numbers below refer to that note.

Pipeline
  1. Pre-flight (exit 2, nothing written): the frozen note hash matches; <run>/manifest.json is JSON with complete == true and
     lists all five binaries; every raw file named in the manifest exists inside the run folder and its sha256 and byte count
     equal the manifest's. The bytes that were hashed are the bytes that are parsed.
  2. Load: a page is a JSON list, or an object whose values are the entries. Per entry compound and enthalpy_formation_atom
     (eV/atom). x2 = reduce_formula(compound).x2, an exact Fraction. An entry without a numeric enthalpy is not used for the hull
     and is counted per binary, never imputed (it still counts as an entry at its composition). An entry whose compound cannot
     be parsed, or whose elements are not the binary's two elements, is counted per binary and used for nothing.
     JSON decimals are read as exact Fractions, so every comparison below is exact.
  3. Hull per binary: lower convex hull of all (x2, Hf) points plus the endpoints (0, 0) and (1, 0); E_hull = Hf - hull(x2).
  4. Five scored phases (section 4 of the note). Per phase: entries at the centre (at_centre, tol 1e-4); none -> inconclusive;
     entries but none with an energy -> inconclusive; else the lowest-Hf entry there (ties: lowest auid, then compound, then
     position), E_hull in eV and in kJ/mol-atom (x 96.485); stands if > 1.0 kJ, clears if <= 1.0 kJ. Against the prediction:
     correct / wrong / inconclusive.
  5. Candidate level (rule set in the stage 3 brief, before any result; the note defines no outcome rule, see the PR text):
     the flag stands if ANY scored phase stands; clears only if ALL scored phases clear; otherwise inconclusive.
  6. Exploratory (section 4, last paragraph of the table notes): the lowest-energy entry at x2 = 4/23 (Al19Mn4) in Al-Mn with
     its E_hull, reported on its own and outside every tally.
  7. Output to <run>/scoring/ (refused if it exists): scoring_result.json, scoring_table.md, hull_vertices_<A>-<B>.json.
     Deterministic: no clock, no absolute path.

Standard library only; no network import. Usage:  python aflow_score.py [--run-dir DIR]
Exit codes: 0 done; 1 other error (scoring/ exists, unreadable or malformed page); 2 pre-flight refusal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aflow_formula as af  # noqa: E402

FROZEN_NOTE_RELPATH = "docs/decision_layer/Decision_Layer_Unblock_PreReg_v0_1_20261214.md"
FROZEN_NOTE_SHA256 = "d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2"
REPO_ROOT = Path(__file__).resolve().parents[3]
FROZEN_NOTE_PATH = REPO_ROOT / FROZEN_NOTE_RELPATH
DEFAULT_RUN_DIR = Path(__file__).resolve().parent / "runs_aflow_20261214"

KJ_PER_EV = Fraction("96.485")      # note section 5
TAU_KJ = Fraction(1)                # note section 1: 1.0 kJ/mol-atom (tau_fid)
CENTRE_TOL = 1e-4                   # note section 3, match type "exact"
BINARIES = (("Fe", "Nd"), ("Al", "Mn"), ("Mn", "Si"), ("Mn", "Ni"), ("Mn", "P"))

# (candidate, phase label, binary, centre, predicted flag) - note section 4, table; "Five phases are scored".
SCORED_PHASES = (
    ("C2", "Nd2Fe17", "Fe-Nd", af.CENTRE_FE_ND, "stands"),
    ("C4", "Al4Mn", "Al-Mn", af.CENTRE_AL_MN, "clears"),
    ("C5", "Mn5Si3", "Mn-Si", af.CENTRE_MN_SI, "stands"),
    ("C5", "MnNi", "Mn-Ni", af.CENTRE_MN_NI, "stands"),
    ("C7", "Mn3P", "Mn-P", af.CENTRE_MN_P, "stands"),
)
# Note section 4: only C4 is predicted to clear (every scored phase predicted to clear), C2, C5, C7 stand.
CANDIDATE_PREDICTIONS = {"C2": "stands", "C4": "clears", "C5": "stands", "C7": "stands"}
# Exploratory item (note section 4): AFLOW's value for the flagged neighbour Mn4Al19 = Al19Mn4, x2 = 4/23.
EXPLORATORY = ("Al19Mn4", "Al-Mn", af.NEIGHBOUR_AL19MN4)

OUTCOMES = ("stands", "clears", "inconclusive")
RESULTS = ("correct", "wrong", "inconclusive")


class ScoreError(Exception):
    """Pre-flight or load problem; `code` is the exit status."""

    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---- hull ---------------------------------------------------------------------------------------

def lower_hull(points):
    """Vertices (x, y) of the lower convex hull, left to right, strictly convex (collinear points are not vertices).
    Of several points with the same x only the lowest counts. Exact if x and y are Fractions."""
    lowest = {}
    for x, y in points:
        if x not in lowest or y < lowest[x]:
            lowest[x] = y
    pts = sorted(lowest.items())
    hull = []
    for p in pts:
        while len(hull) >= 2:
            (x1, y1), (x2, y2) = hull[-2], hull[-1]
            if (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1) <= 0:  # not a left turn: hull[-1] lies on or above the chord
                hull.pop()
            else:
                break
        hull.append(p)
    return hull


def hull_value(vertices, x):
    """Height of the hull at x (linear between neighbouring vertices); x must lie within [first, last] vertex."""
    if not vertices[0][0] <= x <= vertices[-1][0]:
        raise ValueError(f"x = {x} is outside the hull")
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:]):
        if x1 <= x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return vertices[0][1]  # a single-vertex hull (not reachable with both endpoints present)


def e_hull(vertices, x, hf):
    return hf - hull_value(vertices, x)


# ---- classification rules ------------------------------------------------------------------------

def classify_kj(e_hull_ev: Fraction) -> str:
    """stands if E_hull > 1.0 kJ/mol-atom, clears if <= 1.0 (exact arithmetic)."""
    return "stands" if e_hull_ev * KJ_PER_EV > TAU_KJ else "clears"


def compare_prediction(predicted: str, outcome: str) -> str:
    if outcome == "inconclusive":
        return "inconclusive"
    return "correct" if outcome == predicted else "wrong"


def candidate_outcome(phase_outcomes) -> str:
    """The flag stands if ANY scored phase stands; clears only if ALL clear; otherwise inconclusive."""
    outcomes = list(phase_outcomes)
    if any(o == "stands" for o in outcomes):
        return "stands"
    if outcomes and all(o == "clears" for o in outcomes):
        return "clears"
    return "inconclusive"


def tally(results):
    counts = {r: 0 for r in RESULTS}
    for r in results:
        counts[r] += 1
    return counts


# ---- loading -------------------------------------------------------------------------------------

def _plain(v):
    """JSON-serialisable copy of a parsed value (exact decimals become int or float)."""
    if isinstance(v, Fraction):
        return int(v) if v.denominator == 1 else float(v)
    if isinstance(v, list):
        return [_plain(i) for i in v]
    if isinstance(v, dict):
        return {k: _plain(i) for k, i in v.items()}
    return v


def _loads_exact(data: bytes):
    return json.loads(data.decode("utf-8"), parse_float=Fraction, parse_constant=lambda c: None)


def _entries_of(parsed, where):
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        return list(parsed.values())
    raise ScoreError(f"{where}: page is neither a JSON list nor an object")


def _enthalpy(entry):
    v = entry.get("enthalpy_formation_atom") if isinstance(entry, dict) else None
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        return None
    return Fraction(v)


def load_binary(name, page_blobs):
    """page_blobs: [(file, bytes)] in manifest order. Returns (entries, counts); entries are dicts with x2 (Fraction)
    and hf (Fraction or None), in deterministic order."""
    a, b = name.split("-")
    entries = []
    counts = {"entries_total": 0, "skipped_bad_compound": 0, "skipped_wrong_elements": 0,
              "skipped_no_numeric_enthalpy": 0, "used_in_hull": 0}
    for file, data in page_blobs:
        try:
            parsed = _loads_exact(data)
        except ValueError as err:
            raise ScoreError(f"{file}: not valid JSON ({err})") from err
        for index, raw in enumerate(_entries_of(parsed, file)):
            counts["entries_total"] += 1
            compound = raw.get("compound") if isinstance(raw, dict) else None
            try:
                x2 = af.reduce_formula(compound).x2
                elements = set(af.parse_cell_formula(compound))
            except ValueError:
                counts["skipped_bad_compound"] += 1
                continue
            if elements != {a, b}:
                counts["skipped_wrong_elements"] += 1
                continue
            hf = _enthalpy(raw)
            if hf is None:
                counts["skipped_no_numeric_enthalpy"] += 1
            else:
                counts["used_in_hull"] += 1
            auid = raw.get("auid")
            entries.append({
                "auid": auid if isinstance(auid, str) else None,
                "compound": compound,
                "reduced_formula": af.reduce_formula(compound).formula,
                "pearson": _plain(raw.get("Pearson_symbol_relax")),
                "spacegroup": _plain(raw.get("spacegroup_relax")),
                "x2": x2,
                "hf": hf,
                "source": {"file": file, "index": index},
            })
    return entries, counts


def _entry_key(e):
    return (e["hf"], e["auid"] or "", e["compound"], e["source"]["file"], e["source"]["index"])


def binary_hull(entries, name):
    """Lower hull of the energy-bearing entries plus the endpoints, and the entry defining each non-endpoint vertex."""
    pts = [(Fraction(0), Fraction(0)), (Fraction(1), Fraction(0))]
    pts += [(e["x2"], e["hf"]) for e in entries if e["hf"] is not None]
    vertices = lower_hull(pts)
    defining = {}
    for e in sorted((e for e in entries if e["hf"] is not None), key=_entry_key):
        defining.setdefault((e["x2"], e["hf"]), e)
    return vertices, defining


# ---- scoring -------------------------------------------------------------------------------------

def _frac_text(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def describe_entry(e, vertices):
    eh = e_hull(vertices, e["x2"], e["hf"])
    kj = eh * KJ_PER_EV
    return {
        "auid": e["auid"],
        "compound": e["compound"],
        "reduced_formula": e["reduced_formula"],
        "pearson_symbol": e["pearson"],
        "spacegroup": e["spacegroup"],
        "x2": _frac_text(e["x2"]),
        "hf_eV_per_atom": float(e["hf"]),
        "e_hull_eV_per_atom": float(eh),
        "e_hull_kJ_per_mol_atom": float(kj),
        "e_hull_kJ_per_mol_atom_exact": _frac_text(kj),
        "source": e["source"],
    }


def _at_centre_entries(entries, centre):
    return [e for e in entries if af.at_centre(e["x2"], centre, CENTRE_TOL)]


def score_phase(candidate, label, binary, centre, predicted, entries, vertices):
    here = _at_centre_entries(entries, centre)
    with_energy = [e for e in here if e["hf"] is not None]
    rec = {
        "candidate": candidate, "phase": label, "binary": binary,
        "centre": _frac_text(centre), "centre_float": float(centre), "predicted": predicted,
        "n_entries_at_centre": len(here),
        "n_entries_at_centre_with_energy": len(with_energy),
        "n_distinct_auid_at_centre": len({e["auid"] for e in here if e["auid"] is not None}),
        "chosen": None,
    }
    if not here:
        rec.update(outcome="inconclusive", reason="no entry at the centre composition")
    elif not with_energy:
        rec.update(outcome="inconclusive", reason="entries at the centre composition, none with a numeric enthalpy")
    else:
        best = min(with_energy, key=_entry_key)
        chosen = describe_entry(best, vertices)
        outcome = classify_kj(e_hull(vertices, best["x2"], best["hf"]))
        rec.update(outcome=outcome, chosen=chosen,
                   reason=f"lowest-Hf entry at the centre has E_hull {chosen['e_hull_kJ_per_mol_atom']:.4f} kJ/mol-atom "
                          f"({'above' if outcome == 'stands' else 'at or below'} {float(TAU_KJ)})")
    rec["result"] = compare_prediction(predicted, rec["outcome"])
    return rec


def score_exploratory(entries, vertices):
    label, binary, centre = EXPLORATORY
    here = _at_centre_entries(entries, centre)
    with_energy = [e for e in here if e["hf"] is not None]
    rec = {"phase": label, "binary": binary, "centre": _frac_text(centre), "centre_float": float(centre),
           "note": "no prediction; reported for information only and outside every tally",
           "n_entries_at_centre": len(here), "n_entries_at_centre_with_energy": len(with_energy), "lowest_entry": None}
    if not here:
        rec["status"] = "no entry"
    elif not with_energy:
        rec["status"] = "entries without a numeric enthalpy"
    else:
        rec["status"] = "entry found"
        rec["lowest_entry"] = describe_entry(min(with_energy, key=_entry_key), vertices)
    return rec


# ---- pre-flight ----------------------------------------------------------------------------------

def preflight(run_dir: Path):
    """Returns (manifest, manifest_bytes, frozen_sha, blobs) with blobs = {binary: [(file, bytes)]}; raises ScoreError(code 2)."""
    try:
        note_bytes = Path(FROZEN_NOTE_PATH).read_bytes()
    except OSError as err:
        raise ScoreError(f"frozen note cannot be read ({FROZEN_NOTE_RELPATH}): {err}", 2) from err
    frozen_sha = sha256_bytes(note_bytes)
    if frozen_sha != FROZEN_NOTE_SHA256:
        raise ScoreError(f"frozen note sha256 mismatch: expected {FROZEN_NOTE_SHA256}, got {frozen_sha}", 2)
    try:
        manifest_bytes = (run_dir / "manifest.json").read_bytes()
    except OSError as err:
        raise ScoreError(f"manifest.json cannot be read in {run_dir.name}: {err}", 2) from err
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except ValueError as err:
        raise ScoreError(f"manifest.json is not valid JSON: {err}", 2) from err
    if not isinstance(manifest, dict) or manifest.get("complete") is not True:
        raise ScoreError("manifest.json does not have complete == true", 2)
    by_name = {}
    for block in manifest.get("binaries") or []:
        if isinstance(block, dict) and isinstance(block.get("binary"), str):
            by_name[block["binary"]] = block
    blobs = {}
    root = run_dir.resolve()
    for a, b in BINARIES:
        name = f"{a}-{b}"
        block = by_name.get(name)
        if block is None or not block.get("pages"):
            raise ScoreError(f"manifest.json has no pages for {name}", 2)
        blobs[name] = []
        for page in block["pages"]:
            file = page.get("file") if isinstance(page, dict) else None
            if not isinstance(file, str):
                raise ScoreError(f"{name}: a page record has no file name", 2)
            path = (run_dir / file).resolve()
            if root not in path.parents:
                raise ScoreError(f"{name}: {file} points outside the run folder", 2)
            try:
                data = path.read_bytes()
            except OSError as err:
                raise ScoreError(f"{file}: raw file cannot be read: {err}", 2) from err
            if len(data) != page.get("bytes"):
                raise ScoreError(f"{file}: byte count {len(data)} differs from the manifest's {page.get('bytes')}", 2)
            if sha256_bytes(data) != page.get("sha256"):
                raise ScoreError(f"{file}: sha256 differs from the manifest's", 2)
            blobs[name].append((file, data))
    return manifest, manifest_bytes, frozen_sha, blobs


# ---- output --------------------------------------------------------------------------------------

def _dump(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=False, ensure_ascii=True) + "\n").encode("utf-8")


def hull_file(name, entries, vertices, defining):
    out = []
    for x, y in vertices:
        e = defining.get((x, y))
        out.append({
            "x2": _frac_text(x), "x2_float": float(x), "hf_eV_per_atom": float(y), "hf_eV_per_atom_exact": _frac_text(y),
            "kind": "endpoint" if e is None else "entry",
            "entry": None if e is None else {k: e[k] for k in ("auid", "compound", "reduced_formula", "pearson", "spacegroup", "source")},
        })
    return {"binary": name, "n_points_used": sum(1 for e in entries if e["hf"] is not None) + 2,
            "n_vertices": len(vertices), "vertices": out}


def render_table(result) -> str:
    L = ["# AFLOW re-check: scoring table (decision layer v0.1, ledger L016)", "",
         "Stands = E_hull above 1.0 kJ/mol-atom; clears = at or below; inconclusive = no entry or no comparable energy. "
         "Two databases' own hulls are compared; this is not a recomputation of the original audit.", "",
         "## Scored phases", "",
         "| Cand. | Phase | Binary | Predicted | Outcome | Result | Entries at centre (with energy) | Chosen auid | Compound | Pearson | Space group | E_hull (eV) | E_hull (kJ/mol-atom) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in result["phases"]:
        c = p["chosen"]
        tail = ("n/a | n/a | n/a | n/a | n/a | n/a" if c is None else
                f"{c['auid']} | {c['compound']} | {c['pearson_symbol']} | {c['spacegroup']} | "
                f"{c['e_hull_eV_per_atom']:.6f} | {c['e_hull_kJ_per_mol_atom']:.4f}")
        L.append(f"| {p['candidate']} | {p['phase']} | {p['binary']} | {p['predicted']} | {p['outcome']} | {p['result']} | "
                 f"{p['n_entries_at_centre']} ({p['n_entries_at_centre_with_energy']}) | {tail} |")
    L += ["", "## Candidates", "", "Rule: the flag stands if any scored phase stands; clears only if all scored phases clear; otherwise inconclusive.", "",
          "| Cand. | Phases | Predicted | Outcome | Result |", "|---|---|---|---|---|"]
    for c in result["candidates"]:
        L.append(f"| {c['candidate']} | {', '.join(c['phases'])} | {c['predicted']} | {c['outcome']} | {c['result']} |")
    t = result["tallies"]
    L += ["", "## Counts", "", "| | correct | wrong | inconclusive |", "|---|---|---|---|",
          f"| per phase (5) | {t['phases']['correct']} | {t['phases']['wrong']} | {t['phases']['inconclusive']} |",
          f"| per candidate (4) | {t['candidates']['correct']} | {t['candidates']['wrong']} | {t['candidates']['inconclusive']} |",
          "", "## Exploratory (no prediction, outside every tally)", ""]
    x = result["exploratory"]
    if x["lowest_entry"] is None:
        L.append(f"{x['phase']} in {x['binary']} (x2 = {x['centre']}): {x['status']}; entries at that composition: {x['n_entries_at_centre']}.")
    else:
        e = x["lowest_entry"]
        L.append(f"{x['phase']} in {x['binary']} (x2 = {x['centre']}): lowest-energy entry {e['auid']} ({e['compound']}, {e['pearson_symbol']}, "
                 f"space group {e['spacegroup']}), E_hull {e['e_hull_eV_per_atom']:.6f} eV = {e['e_hull_kJ_per_mol_atom']:.4f} kJ/mol-atom; "
                 f"entries at that composition: {x['n_entries_at_centre']}.")
    L += ["", "## Binaries", "", "| Binary | Entries | Used in hull | No numeric enthalpy | Bad compound | Wrong elements | Hull vertices |", "|---|---|---|---|---|---|---|"]
    for name, b in result["binaries"].items():
        L.append(f"| {name} | {b['entries_total']} | {b['used_in_hull']} | {b['skipped_no_numeric_enthalpy']} | "
                 f"{b['skipped_bad_compound']} | {b['skipped_wrong_elements']} | {b['n_hull_vertices']} |")
    pr = result["provenance"]
    L += ["", "## Provenance", "", f"- aflow_score.py sha256: {pr['script_sha256']}", f"- manifest.json sha256: {pr['manifest_sha256']}",
          f"- frozen note sha256: {pr['frozen_note_sha256']}", ""]
    return "\n".join(L)


def build_outputs(run_dir: Path):
    """Pre-flight, load, score. Returns {filename: bytes}; writes nothing."""
    manifest, manifest_bytes, frozen_sha, blobs = preflight(run_dir)
    files = {}
    binaries, loaded = {}, {}
    for a, b in BINARIES:
        name = f"{a}-{b}"
        entries, counts = load_binary(name, blobs[name])
        vertices, defining = binary_hull(entries, name)
        hull = hull_file(name, entries, vertices, defining)
        fname = f"hull_vertices_{name}.json"
        files[fname] = _dump(hull)
        binaries[name] = dict(counts, n_hull_vertices=len(vertices), hull_file=fname, hull_file_sha256=sha256_bytes(files[fname]))
        loaded[name] = (entries, vertices)

    phases = [score_phase(c, lab, bn, ce, pred, *loaded[bn]) for c, lab, bn, ce, pred in SCORED_PHASES]
    candidates = []
    for cand, predicted in CANDIDATE_PREDICTIONS.items():
        mine = [p for p in phases if p["candidate"] == cand]
        outcome = candidate_outcome(p["outcome"] for p in mine)
        candidates.append({"candidate": cand, "phases": [p["phase"] for p in mine], "predicted": predicted,
                           "outcome": outcome, "result": compare_prediction(predicted, outcome)})
    result = {
        "tool": "aflow_score.py",
        "rules": {"tau_kJ_per_mol_atom": "1.0", "kJ_per_eV": "96.485", "centre_tolerance": CENTRE_TOL,
                  "candidate_rule": "stands if any scored phase stands; clears only if all scored phases clear; otherwise inconclusive"},
        "provenance": {"script_sha256": sha256_bytes(Path(__file__).read_bytes()), "manifest_sha256": sha256_bytes(manifest_bytes),
                       "frozen_note_path": FROZEN_NOTE_RELPATH, "frozen_note_sha256": frozen_sha,
                       "run_folder": run_dir.name, "manifest_run_date_utc": manifest.get("run_date_utc")},
        "binaries": binaries,
        "phases": phases,
        "candidates": candidates,
        "tallies": {"phases": tally(p["result"] for p in phases), "candidates": tally(c["result"] for c in candidates)},
        "exploratory": score_exploratory(*loaded[EXPLORATORY[1]]),
    }
    files["scoring_result.json"] = _dump(result)
    files["scoring_table.md"] = render_table(result).encode("utf-8")
    return files


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Hull and scoring from the saved AFLOW raw files (stage 3 of 3; no network).")
    parser.add_argument("--run-dir", default=str(DEFAULT_RUN_DIR), help="the runs_aflow_YYYYMMDD folder (default: runs_aflow_20261214 next to this script)")
    args = parser.parse_args(argv)
    run_dir = Path(args.run_dir)
    out_dir = run_dir / "scoring"
    try:
        if out_dir.exists():
            raise ScoreError(f"{out_dir.name}/ already exists in {run_dir.name}; move it away first (nothing is overwritten)")
        files = build_outputs(run_dir)
        out_dir.mkdir()
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    except ScoreError as err:
        print(f"{'REFUSED' if err.code == 2 else 'ERROR'}: {err}", file=sys.stderr)
        return err.code
    except OSError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(f"done: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
