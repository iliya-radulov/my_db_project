"""stage_five/display_flags.py

Display-only flags for Stage 5 rows (Step A, item 1: magnetic badge).

Nothing here enters an energy, band, margin, class or verdict, and nothing here is a result: the flag is a
note that SISSO may read differently for a magnetic Materials Project entry (hypothesis, not validated;
the finding is post-hoc, 2 magnetic vs 7 non-magnetic compounds of the 27 Nov calibration). Pure Python:
no Materials Project call, no pymatgen import (a structure is read by duck typing).

Rule:  m = abs(total_magnetization) / nsites  (muB per atom);  flag if m > MAG_THRESHOLD_MUB (strictly).
Missing, non-numeric, non-finite or non-positive input gives NO FLAG, which never means "non-magnetic".
A net moment of zero (an ideal antiferromagnet) is therefore not flagged (known limitation, kept on purpose).
"""
from __future__ import annotations

import math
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


def net_magnetization(structure):
    """(sum of the site 'magmom' values in muB, number of sites) read from a structure's site_properties,
    or None if the structure has no usable 'magmom' (absent, a None entry, a vector, a length mismatch)."""
    try:
        magmom = structure.site_properties.get("magmom")
        nsites = len(structure)
        if magmom is None or len(magmom) != nsites:
            return None
        total = 0.0
        for value in magmom:
            x = _finite(value)
            if x is None:
                return None
            total += x
        return total, nsites
    except Exception:
        return None


def candidate_fields(entry) -> dict:
    """The two optional candidate keys for a fresh run: {'mag_per_atom_muB', 'magnetic_flag'}, or {} when the
    entry carries no usable magmom (then nothing is stored and nothing is claimed)."""
    got = net_magnetization(getattr(entry, "structure", None))
    if got is None:
        return {}
    total, nsites = got
    m = mag_per_atom(total, nsites)
    if m is None:
        return {}
    return {"mag_per_atom_muB": round(m, 4), "magnetic_flag": magnetic_flag(total, nsites)}
