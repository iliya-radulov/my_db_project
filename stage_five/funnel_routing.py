"""Gate 3 routing for the funnel (Step B3a): which composition, if any, goes to the ternary CALPHAD gate.

``route_gate3(composition)`` is a pure function of the composition (standard library only: no pandas, no pycalphad, no database, no
Stage 1). The rule is the frozen text ``funnel_routing_rule_v1.md`` (rule_version ``funnel_routing_rule_v1``); the numbers 0.03 and
0.05 are engineering defaults written before use, never tuned on results.

Summary: fractions x_k = amount_k / total rounded to 9 decimals, only amounts > 0 count. Host: x >= 0.03 (exactly 0.03 is a host);
dopant: below 0.03. Four or more hosts: not applicable. Three hosts: an exact ternary, or, with dopants summing to less than 0.05, a
doped ternary whose parent is the three hosts renormalised to 1; dopants summing to 0.05 or more are not applicable. Two hosts with a
dopant: ``doped_binary``. Otherwise ``binary_or_fewer``. An invalid input is ``invalid_composition`` and never raises.

Gate 4 is NOT routed by this module: it always receives the FULL original composition, never ``parent_ternary_composition``.
The Gate 2 tier is not used here and never blocks anything.
"""
from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping
from numbers import Real
from pathlib import Path

RULE_VERSION = "funnel_routing_rule_v1"
RULE_FILE = Path(__file__).with_name("funnel_routing_rule_v1.md")
DECIMALS = 9
DOPANT_BELOW = 0.03                  # an element with fraction below this is a dopant; exactly this is a host
TOTAL_DOPANT_BELOW = 0.05            # removed dopants summing to this or more: Gate 3 is not applicable
MODE_EXACT, MODE_DOPED, MODE_NA = "exact_ternary", "parent_ternary_doped", "not_applicable"
MODES = (MODE_EXACT, MODE_DOPED, MODE_NA)
INVALID, QUATERNARY, TOTAL_EXCEEDS, DOPED_BINARY, BINARY_OR_FEWER = (
    "invalid_composition", "quaternary_or_higher", "total_dopant_exceeds_limit", "doped_binary", "binary_or_fewer")
REASONS = (INVALID, QUATERNARY, TOTAL_EXCEEDS, DOPED_BINARY, BINARY_OR_FEWER)
LIMITS = {"dopant_below": DOPANT_BELOW, "total_dopant_below": TOTAL_DOPANT_BELOW}


def rule_text_sha256():
    """Hex sha256 of the bytes of ``funnel_routing_rule_v1.md`` (provenance of an output), or None if the file does not exist.
    It is not part of the dict returned by ``route_gate3``."""
    try:
        return hashlib.sha256(RULE_FILE.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def _result(mode, reason=None, parent=None, removed=None, total_dopant=0.0, hosts=0):
    return {"rule_version": RULE_VERSION, "gate3_mode": mode, "reason": reason, "parent_ternary_composition": parent,
            "removed_dopants": removed if removed is not None else {}, "total_dopant_at_frac": total_dopant, "host_count": hosts,
            "limits": dict(LIMITS)}


def _amounts(composition):
    """(element (stripped) -> summed amount of atoms (> 0 only), total), or None if the input is invalid."""
    if not isinstance(composition, Mapping) or not composition:
        return None
    amounts = {}
    for element, value in composition.items():
        name = element.strip() if isinstance(element, str) else ""
        if not name or isinstance(value, bool) or not isinstance(value, Real):
            return None
        try:
            value = float(value)
        except (OverflowError, ValueError, TypeError):
            return None
        if math.isnan(value) or math.isinf(value) or value < 0:
            return None
        if value > 0:
            amounts[name] = amounts.get(name, 0.0) + value
    if not amounts:
        return None
    try:
        total = math.fsum(amounts.values())
    except OverflowError:
        return None
    if not (0 < total < math.inf):
        return None
    return amounts, total


def route_gate3(composition) -> dict:
    """The routing decision for one composition (see the module docstring and the rule file). Never raises on bad input."""
    checked = _amounts(composition)
    if checked is None:
        return _result(MODE_NA, INVALID)
    amounts, total = checked
    fractions = {name: round(amount / total, DECIMALS) for name, amount in sorted(amounts.items())}
    hosts = {n: x for n, x in fractions.items() if x >= DOPANT_BELOW}
    dopants = {n: x for n, x in fractions.items() if x < DOPANT_BELOW}
    n_host, n_dop = len(hosts), len(dopants)
    total_dopant = round(math.fsum(dopants.values()), DECIMALS)
    if n_host >= 4:
        return _result(MODE_NA, QUATERNARY, hosts=n_host)
    if n_host == 3 and n_dop == 0:
        s = math.fsum(hosts.values())
        return _result(MODE_EXACT, None, {n: x / s for n, x in hosts.items()}, {}, 0.0, n_host)
    if n_host == 3:
        if total_dopant >= TOTAL_DOPANT_BELOW:
            return _result(MODE_NA, TOTAL_EXCEEDS, None, dopants, total_dopant, n_host)
        s = math.fsum(hosts.values())
        return _result(MODE_DOPED, None, {n: x / s for n, x in hosts.items()}, dopants, total_dopant, n_host)
    if n_host == 2 and n_dop >= 1:
        return _result(MODE_NA, DOPED_BINARY, None, dopants, total_dopant, n_host)
    return _result(MODE_NA, BINARY_OR_FEWER, hosts=n_host)
