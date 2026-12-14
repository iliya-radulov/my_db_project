"""AFLOW re-check helper, stage 1 of 3: formula reduction (no network, no AFLOW data).

Decision layer v0.1, unblock track (frozen): docs/decision_layer/Decision_Layer_Unblock_PreReg_v0_1_20261214.md
(sha256 d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2, ledger L016). This module only parses and reduces formula strings
and compares an atomic fraction with a centre; it decides nothing and reads no data. Standard library only; no network import.

    parse_cell_formula("Mn28Si46") -> {"Mn": 28, "Si": 46}
    reduce_formula("Mn28Si46")     -> ReducedFormula(formula="Mn14Si23", x2=Fraction(23, 37), x2_float=0.6216...)
    at_centre(x, centre, tol=1e-4) -> abs(x - centre) <= tol

Anything that is not exactly two different elements, each with a positive integer count, raises ValueError (no guessing, no defaults).
Element symbols are checked for the shape (one capital letter, optionally one lower-case letter) but not against the periodic table.
"""
from __future__ import annotations

import re
from fractions import Fraction
from math import gcd
from typing import NamedTuple

# One element token: capital letter, optional lower-case letter, then the count (digits are required, an AFLOW cell formula always has them).
_TOKEN = re.compile(r"([A-Z][a-z]?)([0-9]+)")
_WHOLE = re.compile(r"(?:[A-Z][a-z]?[0-9]+)+")


class ReducedFormula(NamedTuple):
    formula: str        # reduced formula, elements in alphabetical order, counts of 1 omitted ("MnSi", "Mn5Si3")
    x2: Fraction        # atomic fraction of the alphabetically second element (exact)
    x2_float: float     # the same as a float


def parse_cell_formula(s: str) -> dict[str, int]:
    """Parse an AFLOW cell formula ("Mn28Si46", "Mn2Si2", "Mn1Si2") into {element: count}.

    Exactly two different elements, each with a positive integer count written out. Everything else raises ValueError.
    """
    if not isinstance(s, str):
        raise ValueError(f"formula must be a string, got {type(s).__name__}")
    if not _WHOLE.fullmatch(s):
        raise ValueError(f"not a cell formula of the form <Element><count>...: {s!r}")
    counts: dict[str, int] = {}
    for el, n in _TOKEN.findall(s):
        if el in counts:
            raise ValueError(f"element {el!r} appears twice in {s!r}")
        c = int(n)
        if c <= 0:
            raise ValueError(f"count of {el!r} is not positive in {s!r}")
        counts[el] = c
    if len(counts) != 2:
        raise ValueError(f"exactly two elements are required, found {len(counts)} in {s!r}")
    return counts


def reduce_formula(s: str) -> ReducedFormula:
    """Divide the counts by their gcd; elements in alphabetical order, counts of 1 omitted; x2 = fraction of the second element."""
    counts = parse_cell_formula(s)
    g = gcd(*counts.values())
    (e1, n1), (e2, n2) = sorted((el, n // g) for el, n in counts.items())
    formula = "".join(el if n == 1 else f"{el}{n}" for el, n in ((e1, n1), (e2, n2)))
    x2 = Fraction(n2, n1 + n2)
    return ReducedFormula(formula, x2, float(x2))


def at_centre(x, centre, tol: float = 1e-4) -> bool:
    """True if abs(x - centre) <= tol: the frozen definition of "exact" (entry composition equals the manifest centre to 1e-4)."""
    return abs(x - centre) <= tol


# Scored centres: atomic fraction x2 of the alphabetically second element of each edge. Source: the frozen note (see the module docstring),
# table of the scored candidates (C2 Fe-Nd, C4 Al-Mn, C5 Mn-Si and Mn-Ni, C7 Mn-P). The decimals are the values printed in the note.
CENTRE_FE_ND = Fraction(2, 19)      # 0.105263  (Fe17Nd2)
CENTRE_AL_MN = Fraction(1, 5)       # 0.2000    (Al4Mn)
CENTRE_MN_SI = Fraction(3, 8)       # 0.3750    (Mn5Si3)
CENTRE_MN_NI = Fraction(1, 2)       # 0.5000    (MnNi)
CENTRE_MN_P = Fraction(1, 4)        # 0.2500    (Mn3P)
# Exploratory neighbour of C4 (not a scored centre): Al19Mn4, x2 = 4/23 = 0.1739.
NEIGHBOUR_AL19MN4 = Fraction(4, 23)

CENTRES = {
    ("Fe", "Nd"): CENTRE_FE_ND,
    ("Al", "Mn"): CENTRE_AL_MN,
    ("Mn", "Si"): CENTRE_MN_SI,
    ("Mn", "Ni"): CENTRE_MN_NI,
    ("Mn", "P"): CENTRE_MN_P,
}
