"""Step A, item 4: the reference-axis caveat line under the Margin(ref) footnote (text only). Offline.

The line is printed only when the table shows Margin(ref), directly after the existing Margin(ref) footnote.
Fixtures, the loader and the goldens (captured before the badge of item 1 and unchanged) come from test_display_flags.py.
"""
import copy

import pytest

from test_display_flags import (FOOTNOTE, FROZEN_GOLDEN, GOLDEN, MARGIN_REF_CAVEAT_LINE, WITH_MARGIN_REF, _fixtures,
                                _load, frozen_rows, table, with_caveat)

# character for character as in the scope ("Proposal: text only"), independent of the copies in the code and in test_display_flags
SCOPE_LINE = ("Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a "
              "compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was "
              "mainly an offset, already present at 800 K (CoSi -10.9 kJ).")
OLD_FOOTNOTE = ("Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band "
                "and the plain margin only.")


def pred():
    return _load("dft_sisso_predictor")


def _everything():
    """Rows that switch on every footnote: Margin(ref), nearest prototype, composition-matched, magnetic, unreliable."""
    fx = _fixtures()
    exact = fx["exact_ref"][0]
    matched = copy.deepcopy(fx["mixed"][1])
    flagged = copy.deepcopy(fx["exact_ref"][1])
    flagged.update(mag_per_atom_muB=1.84, magnetic_flag=True)
    unreliable = copy.deepcopy(fx["unreliable"][0])
    return [exact, matched, flagged, unreliable]


# ---------------------------------------------------------------------------------------------- the text itself (test 5)
def test_the_line_is_the_scope_line_in_the_code_and_in_the_golden_helper():
    assert pred().MARGIN_REF_CAVEAT == SCOPE_LINE == MARGIN_REF_CAVEAT_LINE
    assert "\n" not in SCOPE_LINE and SCOPE_LINE.isascii()


def test_the_line_contains_the_facts():
    for fact in ("Fe about -1.9 kJ at 800 K", "not a compound-specific offset", "27 Nov calibration", "nine compounds",
                 "against CALPHAD", "mainly an offset", "already present at 800 K", "CoSi -10.9 kJ"):
        assert fact in SCOPE_LINE, fact


@pytest.mark.parametrize("word", ["noise", "anchor", "eliminates", "0.00"])
def test_the_line_does_not_contain_the_dropped_words(word):
    assert word not in SCOPE_LINE.lower()
    assert word not in pred().MARGIN_REF_CAVEAT.lower()


# ---------------------------------------------------------------------------------------------- tables without Margin(ref) (test 1)
@pytest.mark.parametrize("name", ["exact_noref", "proto", "unreliable"])
def test_tables_without_margin_ref_are_identical_to_their_goldens(name):
    out = table(_fixtures()[name])
    assert out == GOLDEN[name]
    assert SCOPE_LINE not in out and not any(line.startswith("Margin(ref)") for line in out)


def test_exactly_three_goldens_carry_margin_ref():
    with_ref = {k for k, g in GOLDEN.items() if any(line.startswith("Margin(ref):") for line in g)}
    assert with_ref == set(WITH_MARGIN_REF)                                     # exact_ref and mixed
    assert any(line.startswith("Margin(ref):") for line in FROZEN_GOLDEN)        # and the frozen export: three in all
    assert not any(line == SCOPE_LINE for g in list(GOLDEN.values()) + [FROZEN_GOLDEN] for line in g)   # goldens are the old ones


@pytest.mark.parametrize("flagged", [False, True])
def test_no_line_when_the_table_shows_no_margin_ref_even_with_the_other_footnotes(flagged):
    rows = [copy.deepcopy(r) for r in _fixtures()["proto"] + _fixtures()["unreliable"] + _fixtures()["exact_noref"]]
    if flagged:
        rows[0].update(mag_per_atom_muB=1.84, magnetic_flag=True)
    out = table(rows)
    assert SCOPE_LINE not in out and not any("Margin(ref)" in line for line in out)
    assert any(line.startswith("nearest_prototype rows:") for line in out) and any(line.startswith("ensemble_unreliable:") for line in out)


# ---------------------------------------------------------------------------------------------- tables with Margin(ref) (test 2)
@pytest.mark.parametrize("name", ["exact_ref", "mixed"])
def test_old_golden_plus_exactly_one_line_directly_after_the_existing_footnote(name):
    old, new = GOLDEN[name], table(_fixtures()[name])
    k = old.index(OLD_FOOTNOTE)
    assert new[:k + 1] == old[:k + 1] and new[k + 1] == SCOPE_LINE and new[k + 2:] == old[k + 1:]
    assert len(new) == len(old) + 1 and new == with_caveat(old)


def test_the_frozen_lafe9si4_table_gets_the_one_line_and_nothing_else():
    old, new = FROZEN_GOLDEN, table(frozen_rows())
    k = old.index(OLD_FOOTNOTE)
    assert new[:k + 1] == old[:k + 1] and new[k + 1] == SCOPE_LINE and new[k + 2:] == old[k + 1:]
    assert len(new) == len(old) + 1 and [line for line in new if line != SCOPE_LINE] == old


# ---------------------------------------------------------------------------------------------- once, and the footer order (test 3)
def test_the_line_appears_exactly_once_also_with_several_rows():
    rows = [copy.deepcopy(r) for r in _fixtures()["exact_ref"] * 4 + _fixtures()["mixed"]]        # 10 rows, all with Margin(ref)
    out = table(rows)
    assert len(rows) == 10 and out.count(SCOPE_LINE) == 1 and sum(line.startswith("Margin(ref):") for line in out) == 1


def test_the_footer_order_with_every_other_note_present():
    out = table(_everything())
    markers = [("nearest_prototype", lambda l: l.startswith("nearest_prototype rows:")),
               ("double dagger", lambda l: l.startswith("‡ band, margin and class")),
               ("magnetic", lambda l: l == FOOTNOTE),
               ("matched block", lambda l: l.startswith("Composition-matched check")),
               ("matched end", lambda l: l.startswith("Class and margin refer to the prototype")),
               ("Margin(ref)", lambda l: l == OLD_FOOTNOTE),
               ("caveat", lambda l: l == SCOPE_LINE),
               ("unreliable", lambda l: l.startswith("ensemble_unreliable:"))]
    at = {name: [i for i, line in enumerate(out) if test(line)] for name, test in markers}
    assert all(len(v) == 1 for v in at.values()), at                                        # every note present, each once
    order = [at[name][0] for name, _ in markers]
    assert order == sorted(order)                                                           # the fixed order of the footer
    assert at["caveat"][0] == at["Margin(ref)"][0] + 1 and at["unreliable"][0] == at["caveat"][0] + 1 == len(out) - 1
    assert out.count(SCOPE_LINE) == 1


def test_the_caveat_is_not_affected_by_a_magnetic_flag_and_the_flag_not_by_the_caveat():
    plain = table(_fixtures()["exact_ref"])
    rows = _fixtures()["exact_ref"]
    rows[0].update(mag_per_atom_muB=1.84, magnetic_flag=True)
    flagged = table(rows)
    assert plain.count(SCOPE_LINE) == flagged.count(SCOPE_LINE) == 1
    assert flagged.index(FOOTNOTE) < flagged.index(OLD_FOOTNOTE) < flagged.index(SCOPE_LINE)


# ---------------------------------------------------------------------------------------------- numbers unchanged (test 4)
@pytest.mark.parametrize("name", ["exact_ref", "exact_noref", "proto", "mixed", "unreliable"])
def test_no_row_changes_and_every_number_of_the_table_is_the_old_one(name):
    rows = _fixtures()[name]
    before = copy.deepcopy(rows)
    out = table(rows)
    assert rows == before                                                                   # the formatter changes no row
    assert [line for line in out if line != SCOPE_LINE] == GOLDEN[name]                      # every table line, every number: as captured


def test_numbers_of_the_frozen_rows_are_unchanged():
    rows = frozen_rows()
    before = copy.deepcopy(rows)
    out = table(rows)
    assert rows == before and [line for line in out if line != SCOPE_LINE] == FROZEN_GOLDEN


def test_the_caveat_reaches_the_desktop_summary_once():
    hook = _load("desktop_screening_hook")
    result = {"cached": False, "run_id": 5, "formula": "Nd2Fe14B", "system": "B-FE-ND", "gate_passed": True,
              "n_survivors": 52, "n_total": 84, "prototype_filter_known": False, "rows": _fixtures()["exact_ref"]}
    assert hook.format_screening_summary(result).splitlines().count(SCOPE_LINE) == 1
