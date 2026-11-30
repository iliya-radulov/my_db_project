"""stage_five/display_flags.py

Display-only flags for Stage 5 rows (Step A, item 1: magnetic badge).

Nothing here enters an energy, band, margin, class or verdict, and nothing here is a result: the flag is a
note that SISSO may read differently for a magnetic Materials Project entry (hypothesis, not validated;
the finding is post-hoc, 2 magnetic vs 7 non-magnetic compounds of the 27 Nov calibration). Pure Python:
this module imports nothing from Materials Project or pymatgen; the caller passes in the `mpr` object.

Rule:  m = abs(total_magnetization) / nsites  (muB per atom);  flag if m > MAG_THRESHOLD_MUB (strictly).
Missing, non-numeric, non-finite or non-positive input gives NO FLAG, which never means "non-magnetic".
A net moment of zero (an ideal antiferromagnet) is therefore not flagged (known limitation, kept on purpose).

Data source (revised 30 Nov, option b): the Materials Project summary endpoint, fields total_magnetization and
nsites, ONE call per fresh run for the candidate ids. The per-site moments of the structure are NOT used (they
missed a magnetic Fe entry in the acceptance check). A failed call (any exception, a missing id, a missing
field) leaves the candidate without the two keys; it never stops or changes a run and is not retried.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from numbers import Real

MAG_THRESHOLD_MUB = 0.1     # engineering default for the display, not a finding; a value above it is flagged
MAGNETIC_MARK = "†"
MAGNETIC_FOOTNOTE = (
    f"{MAGNETIC_MARK} magnetic: SISSO may read differently (hypothesis, not validated). Flag = Materials Project "
    f"total magnetization per atom > {MAG_THRESHOLD_MUB} µB (display default, not a finding). In the 27 Nov "
    "calibration the two magnetic compounds had slopes of about +10 to +12 J/mol-atom/K, the seven non-magnetic "
    "ones averaged -1.2 (post-hoc, 2 vs 7); no correction is applied."
)
# rows read back from the database carry no magnetization value
MAGNETIC_UNAVAILABLE_LINE = "magnetic flag: not available for this run (use Force recompute)."
SUMMARY_FIELDS = ("material_id", "total_magnetization", "nsites")


def _finite(x):
    """x as a float if it is a finite real number (bool, str, None, vectors, NaN, inf: None)."""
    if isinstance(x, bool) or not isinstance(x, Real):
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def mag_per_atom(total_magnetization, nsites):
    """abs(total_magnetization) / nsites in muB per atom, or None when either input is unusable."""
    total, n = _finite(total_magnetization), _finite(nsites)
    if total is None or n is None or n <= 0.0:
        return None
    return abs(total) / n


def magnetic_flag(total_magnetization, nsites) -> bool:
    """True only if abs(total_magnetization) / nsites > MAG_THRESHOLD_MUB (strictly); any unusable input: False (no flag)."""
    m = mag_per_atom(total_magnetization, nsites)
    return m is not None and m > MAG_THRESHOLD_MUB


def candidate_fields(total_magnetization, nsites) -> dict:
    """The two optional candidate keys {'mag_per_atom_muB', 'magnetic_flag'} from fetched numbers, or {} when the
    numbers are unusable (then nothing is stored and nothing is claimed). The flag uses the unrounded value."""
    m = mag_per_atom(total_magnetization, nsites)
    if m is None:
        return {}
    return {"mag_per_atom_muB": round(m, 4), "magnetic_flag": m > MAG_THRESHOLD_MUB}


def mp_base_id(entry_id):
    """'mp-5182-GGA' / 'mp-5182-GGA+U' / 'mp-5182' -> 'mp-5182' (entry ids may carry a functional suffix, the summary
    endpoint knows the plain material id); None if the id has no such form."""
    found = re.match(r"^([A-Za-z]+-\d+)(?:-|$)", str(entry_id)) if entry_id is not None else None
    return found.group(1) if found else None


def _field(doc, name):
    return doc.get(name) if isinstance(doc, Mapping) else getattr(doc, name, None)


def magnetization_fields(mpr, candidate_ids) -> dict:
    """{candidate id: {'mag_per_atom_muB', 'magnetic_flag'}} for the candidates with usable data, from ONE call
    mpr.materials.summary.search(material_ids=[...], fields=[...]). `mpr` is the caller's Materials Project client
    (None: no call). Never raises and never retries: any exception, a missing id or a missing or None field leaves
    the candidate (or all of them) out."""
    if mpr is None:
        return {}
    base_of = {}
    for cid in candidate_ids:
        base = mp_base_id(cid)
        if base is not None:
            base_of[str(cid)] = base
    ids = list(dict.fromkeys(base_of.values()))
    if not ids:
        return {}
    try:
        by_base = {}
        for doc in mpr.materials.summary.search(material_ids=ids, fields=list(SUMMARY_FIELDS)):
            base = mp_base_id(_field(doc, "material_id"))
            fields = candidate_fields(_field(doc, "total_magnetization"), _field(doc, "nsites"))
            if base is not None and fields:
                by_base.setdefault(base, fields)
    except Exception:
        return {}
    return {cid: dict(by_base[base]) for cid, base in base_of.items() if base in by_base}


def attach_magnetic_flags(candidates, mpr) -> None:
    """Add the two optional keys to the candidate dicts that have data (one summary call, see magnetization_fields).
    Never raises, so it can never stop or change a run; candidates without data stay exactly as they were."""
    try:
        got = magnetization_fields(mpr, [c.get("material_id") for c in candidates])
        for cand in candidates:
            fields = got.get(str(cand.get("material_id")))
            if fields:
                cand.update(fields)
    except Exception:
        return
