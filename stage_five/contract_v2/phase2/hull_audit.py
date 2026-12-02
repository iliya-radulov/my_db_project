"""Contract v2.1 Phase 2, step C7b: the hull-fidelity AUDIT (matching of manifest compounds to DFT entries). Pure functions.

The audit only supplies the numbers and the present / absent bookkeeping for the frozen reference module's G_DFT gate (`GateInputs.max_binary_hull_err_kj`,
`GateInputs.missing_equilibrium_binaries`); the threshold, the flags and their meaning (`dft_hull_fidelity_fail`, `hull_fidelity_missing_phase`,
`hull_fidelity_unchecked`) are the frozen module's. Nothing here decides a verdict, a flag or a class.

Rules (fixed in the C7b scope before any result):
* a manifest compound is a cluster of the CALPHAD 300 K lineage-consensus manifest (C6b) with an x range [x_lo, x_hi]; x is the fraction of the SECOND
  element of the pair label (the manifest states this convention; it is read from the manifest, not assumed);
* candidate DFT entries = the compound entries of that binary (from the pipeline's own Materials Project call) with x inside [x_lo - 0.02, x_hi + 0.02]
  (0.02 = the cluster join tolerance of C6b). The cluster centre is NOT used;
* the compound is PRESENT if at least one candidate entry exists; its E_hull is the LOWEST E_hull among the candidates (lenient: the audit may miss a
  failure, it cannot invent one);
* no candidate entry: the compound is ABSENT;
* audit value = max over the present compounds of E_hull, converted to kJ per mol of atoms with the pipeline's own constant (the unit of the frozen gate).

ANTI-CIRCULARITY: the manifest is built without Materials Project data; `manifest_mp_fields` finds any such field and the runner stops on it.
Materials Project access is not in this module: the entries come in as records (see `pipeline_records`, which uses the pipeline's own helpers).
"""
from __future__ import annotations

import re

MATCH_TOL = 0.02                 # the cluster join tolerance of C6b
FORBIDDEN_KEYS = ("e_above_hull", "e_hull", "ehull", "entry_id", "material_id", "mp_id", "mp-id", "energy_above_hull", "formation_energy", "mp_release")
MP_ID_RE = re.compile(r"\bmp-\d+")


def _r(x) -> float:
    return round(float(x), 9)


# ------------------------------------------------------------------------------------------------ the manifest
def manifest_mp_fields(obj, path="$") -> list[str]:
    """Every Materials Project field found in a manifest (a key named like an MP quantity, or a string value that looks like an MP entry id). Empty = clean."""
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower().replace(" ", "_") in FORBIDDEN_KEYS:
                found.append(f"{path}.{k}")
            found += manifest_mp_fields(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found += manifest_mp_fields(v, f"{path}[{i}]")
    elif isinstance(obj, str) and MP_ID_RE.search(obj):
        found.append(f"{path} (MP entry id {MP_ID_RE.search(obj).group(0)!r})")
    return found


def x_convention(manifest: dict) -> str:
    """The manifest's own convention for x (read, not assumed)."""
    return str(((manifest.get("meta") or {}).get("grid") or {}).get("component"))


def manifest_compounds(manifest: dict) -> dict:
    """``{(system, pair_label): [compound, ...]}`` sorted by x_center; a compound is ``{"x_lo", "x_hi", "x_center", "k", "n", "phase_names_by_lineage",
    "files"}``. Systems whose audit failed are not listed (``audit_errors`` of `manifest_problems` names them)."""
    out = {}
    for system, so in (manifest.get("systems") or {}).items():
        if so.get("audit_error"):
            continue
        for label, edge in (so.get("edges") or {}).items():
            out[(system, label)] = sorted(({"x_lo": float(m["x_min"]), "x_hi": float(m["x_max"]), "x_center": float(m["x_center"]), "k": m["k"], "n": m["n"],
                                            "phase_names_by_lineage": m.get("phase_names_by_lineage"), "files": m.get("files")} for m in edge.get("manifest", [])),
                                         key=lambda c: (c["x_center"], c["x_lo"]))
    return out


def manifest_problems(manifest: dict, label: str) -> list[str]:
    """Reasons a manifest cannot be used: a Materials Project field, a system whose audit failed, a missing x convention."""
    problems = [f"{label}: Materials Project field in the manifest: {f}" for f in manifest_mp_fields(manifest)]
    if "second element" not in x_convention(manifest):
        problems.append(f"{label}: the manifest's x convention is {x_convention(manifest)!r}, not the fraction of the second element of the pair label")
    for system, so in (manifest.get("systems") or {}).items():
        if so.get("audit_error"):
            problems.append(f"{label}: system {system} has an audit error in the manifest: {so['audit_error']}")
    return problems


def ranges_overlap(a: dict, b: dict) -> bool:
    return _r(a["x_lo"]) <= _r(b["x_hi"]) and _r(b["x_lo"]) <= _r(a["x_hi"])


def membership_differences(primary: dict, alt: dict) -> list[str]:
    """The stop rule: for some (system, pair) the number of manifest compounds differs, or the compounds sorted by x do not pair up with overlapping
    x ranges. Returns the differences (empty = the membership of the two manifests is identical)."""
    p, a = manifest_compounds(primary), manifest_compounds(alt)
    out = []
    for key in sorted(set(p) | set(a)):
        if key not in p or key not in a:
            out.append(f"{key[0]} {key[1]}: present in only one manifest")
            continue
        if len(p[key]) != len(a[key]):
            out.append(f"{key[0]} {key[1]}: {len(p[key])} compounds in the primary manifest, {len(a[key])} in the other")
            continue
        for i, (x, y) in enumerate(zip(p[key], a[key])):
            if not ranges_overlap(x, y):
                out.append(f"{key[0]} {key[1]}: compound {i + 1} (x {x['x_lo']:.4f}-{x['x_hi']:.4f}) does not overlap {y['x_lo']:.4f}-{y['x_hi']:.4f}")
    return out


# ------------------------------------------------------------------------------------------------ the DFT entries of one binary
def pipeline_records(entries, pair) -> list[dict]:
    """The compound entries of one binary as plain records ``{"material_id", "formula", "x", "e_hull_eV_atom"}``, with E_hull and composition from the
    pipeline's own helper `dft_sisso_predictor.build_candidates` (E_hull from the 0 K `PhaseDiagram` of the same entries, as in the pipeline; the
    helper falls back to the entry's own data only if the phase diagram cannot give it). `x` = fraction of the SECOND element of `pair`
    (alphabetical, upper case, as the manifest labels pairs). Elemental entries are not compounds and are not listed."""
    import dft_sisso_predictor as pred
    from pymatgen.analysis.phase_diagram import PhaseDiagram
    from pymatgen.core import Composition
    first, second = sorted(str(p).title() for p in pair)
    pd0 = PhaseDiagram(entries)
    target = Composition({first: 1, second: 1})
    cands = pred.build_candidates(entries, target, pd0, None, include_subsystems=True)
    out = []
    for eid, c in cands.items():
        fr = {str(k).title(): float(v) for k, v in c["composition_fractions"].items()}
        if set(fr) != {first, second} or c.get("e_above_hull_0K_eV_atom") is None:
            continue
        out.append({"material_id": eid, "formula": c["formula"], "x": fr[second], "e_hull_eV_atom": float(c["e_above_hull_0K_eV_atom"])})
    return sorted(out, key=lambda r: (r["x"], r["material_id"]))


# ------------------------------------------------------------------------------------------------ matching and the audit
def match_compound(compound: dict, records: list[dict], tol: float = MATCH_TOL) -> dict:
    """Candidate entries inside [x_lo - tol, x_hi + tol] (the cluster centre is not used). PRESENT if at least one; E_hull = the LOWEST among them."""
    lo, hi = _r(compound["x_lo"]) - tol, _r(compound["x_hi"]) + tol
    cands = [r for r in records if _r(lo) <= _r(r["x"]) <= _r(hi)]
    out = {"x_lo": compound["x_lo"], "x_hi": compound["x_hi"], "x_center": compound["x_center"], "k": compound["k"], "n": compound["n"],
           "window": [round(lo, 6), round(hi, 6)], "n_candidates": len(cands), "present": bool(cands)}
    if cands:
        best = min(cands, key=lambda r: (r["e_hull_eV_atom"], r["material_id"]))
        out.update(entry_id=best["material_id"], formula=best["formula"], x=best["x"], e_hull_eV_atom=best["e_hull_eV_atom"],
                   candidates=[{"material_id": r["material_id"], "x": r["x"], "e_hull_eV_atom": r["e_hull_eV_atom"]} for r in cands])
    return out


def audit_system(system: str, compounds: dict, records_by_pair: dict, ev_to_kj: float, tol: float = MATCH_TOL) -> dict:
    """The audit of one campaign system. ``compounds``: `manifest_compounds` of the manifest; ``records_by_pair``: pair label -> records (or an ``{"error"}`` dict
    for a pair whose query failed: its compounds are then NOT AUDITED, which is neither present nor absent). Returns the matched / absent lists and the two numbers
    for the frozen gate: ``max_binary_hull_err_kj`` (None if no compound is present) and ``missing_equilibrium_binaries`` (names of absent compounds)."""
    matched, absent, not_audited = [], [], []
    for (sysname, label), comps in sorted(compounds.items()):
        if sysname != system:
            continue
        recs = records_by_pair.get(label)
        for c in comps:
            if recs is None or isinstance(recs, dict):
                not_audited.append({"pair": label, "x_center": c["x_center"], "reason": (recs or {}).get("error", "no query result")})
                continue
            m = match_compound(c, recs, tol)
            m["pair"] = label
            (matched if m["present"] else absent).append(m)
    max_kj = None
    if matched:
        max_kj = max(m["e_hull_eV_atom"] for m in matched) * ev_to_kj
    return {"system": system, "matched": matched, "absent": absent, "not_audited": not_audited, "n_compounds": len(matched) + len(absent) + len(not_audited),
            "max_binary_hull_err_kj": max_kj, "ev_to_kj": ev_to_kj,
            "missing_equilibrium_binaries": tuple(f"{a['pair']}@x={a['x_center']:.3f}" for a in absent)}


def gate_numbers(audit: dict) -> tuple:
    """What goes into `GateInputs`: ``(max_binary_hull_err_kj, missing_equilibrium_binaries)``."""
    return audit["max_binary_hull_err_kj"], tuple(audit["missing_equilibrium_binaries"])
