"""Tests of aflow_formula.py on strings only (no network, no AFLOW data, nothing written).

Run (from the repository root):  python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/decision_layer/tests
"""
import ast
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import aflow_formula as af  # noqa: E402

CASES = [  # (input, reduced formula, x2 as Fraction)
    ("Mn2Si2", "MnSi", Fraction(1, 2)),
    ("Mn8Si4", "Mn2Si", Fraction(1, 3)),
    ("Mn28Si46", "Mn14Si23", Fraction(23, 37)),
    ("Mn1Si2", "MnSi2", Fraction(2, 3)),
    ("Mn10Si6", "Mn5Si3", Fraction(3, 8)),
    ("Al19Mn4", "Al19Mn4", Fraction(4, 23)),
    ("Al8Mn2", "Al4Mn", Fraction(1, 5)),
    ("Fe34Nd4", "Fe17Nd2", Fraction(2, 19)),
    ("Mn6P2", "Mn3P", Fraction(1, 4)),
    ("Mn4Ni4", "MnNi", Fraction(1, 2)),
]


@pytest.mark.parametrize("s,formula,x2", CASES)
def test_reduce(s, formula, x2):
    r = af.reduce_formula(s)
    assert r.formula == formula
    assert r.x2 == x2 and isinstance(r.x2, Fraction)
    assert r.x2_float == float(x2) and isinstance(r.x2_float, float)


def test_parse():
    assert af.parse_cell_formula("Mn28Si46") == {"Mn": 28, "Si": 46}
    assert af.parse_cell_formula("Mn1Si2") == {"Mn": 1, "Si": 2}
    assert af.parse_cell_formula("Si3Mn5") == {"Si": 3, "Mn": 5}


def test_order_does_not_matter():
    assert af.reduce_formula("Si3Mn5") == af.reduce_formula("Mn5Si3")
    assert af.reduce_formula("Si3Mn5").formula == "Mn5Si3"


@pytest.mark.parametrize("s", ["Mn", "Mn2Si2Fe", "Mn0Si2", "mn2si2", "", "MnSi", "Mn2Mn2", " Mn2Si2", "Mn2Si2 ", "Mn2.5Si2", "Mn-2Si2", "Mn2Si", "2Mn2Si", "Mn2Si2\n", "Mn2", "Mn2Si2Fe3", "Mn2Si2Mn2"])
def test_errors(s):
    with pytest.raises(ValueError):
        af.parse_cell_formula(s)
    with pytest.raises(ValueError):
        af.reduce_formula(s)


@pytest.mark.parametrize("s", [None, 3, b"Mn2Si2", ["Mn2Si2"]])
def test_non_string_is_value_error(s):
    with pytest.raises(ValueError):
        af.parse_cell_formula(s)


def test_at_centre_scored_cases():
    # the exact entries of the frozen note's table
    assert af.at_centre(af.reduce_formula("Fe34Nd4").x2, af.CENTRE_FE_ND)
    assert af.at_centre(af.reduce_formula("Mn10Si6").x2, af.CENTRE_MN_SI)
    assert af.at_centre(af.reduce_formula("Mn4Ni4").x2, af.CENTRE_MN_NI)
    assert af.at_centre(af.reduce_formula("Mn6P2").x2, af.CENTRE_MN_P)
    assert af.at_centre(af.reduce_formula("Al8Mn2").x2, af.CENTRE_AL_MN)
    # the neighbour is not at the Al-Mn centre
    assert not af.at_centre(af.reduce_formula("Al19Mn4").x2, af.CENTRE_AL_MN)
    assert af.at_centre(af.reduce_formula("Al19Mn4").x2, af.NEIGHBOUR_AL19MN4)


def test_at_centre_tolerance():
    c = Fraction(1, 2)
    assert af.at_centre(c, c)
    assert af.at_centre(c + Fraction(1, 10000), c, tol=Fraction(1, 10000))  # exactly the tolerance: inside (<=), exact arithmetic
    assert not af.at_centre(c + Fraction(1, 10000) + Fraction(1, 10**9), c, tol=Fraction(1, 10000))
    assert af.at_centre(c + Fraction(1, 20000), c)              # inside the default 1e-4
    assert not af.at_centre(c + Fraction(10001, 100000000), c)  # just outside
    assert af.at_centre(0.105263, af.CENTRE_FE_ND)              # the printed decimal is within 1e-4 of 2/19
    assert not af.at_centre(0.1053 + 1e-3, af.CENTRE_FE_ND)
    assert af.at_centre(0.55, 0.5, tol=0.1)


def test_constants_match_the_note():
    assert float(af.CENTRE_FE_ND) == pytest.approx(0.105263, abs=5e-7)
    assert float(af.CENTRE_AL_MN) == 0.2000
    assert float(af.CENTRE_MN_SI) == 0.3750
    assert float(af.CENTRE_MN_NI) == 0.5000
    assert float(af.CENTRE_MN_P) == 0.2500
    assert float(af.NEIGHBOUR_AL19MN4) == pytest.approx(0.1739, abs=5e-5)
    assert set(af.CENTRES) == {("Fe", "Nd"), ("Al", "Mn"), ("Mn", "Si"), ("Mn", "Ni"), ("Mn", "P")}


def test_module_imports_only_the_standard_library_no_network():
    tree = ast.parse((HERE.parent / "aflow_formula.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    assert names <= {"__future__", "re", "fractions", "math", "typing"}, names
