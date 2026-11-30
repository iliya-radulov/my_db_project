"""Step A, item 5: full-ternary-TDB lookup, REPORT ONLY (stage_five/ternary_lookup.py). Offline.

Synthetic TDB texts are written into pytest's temp directory; no TDB of the repository is read. The goldens of the
desktop summary (GOLDEN) were captured from the code BEFORE the lookup was added and must pass unchanged.
Fixtures and the stand-in loader come from test_display_flags.py (they let the hook load without pymatgen).
"""
import copy

import pytest

from test_display_flags import _fixtures, _load


# ---------------------------------------------------------------------------------------------- desktop summary fixtures
def summary_cases():
    fx = _fixtures()
    base = {"run_id": 5, "formula": "Nd2Fe14B", "system": "B-FE-ND", "gate_passed": True, "n_survivors": 52,
            "n_total": 84, "prototype_filter_known": False}
    band_only = {"T_K": 800.0, "threshold_median_kJ": -8.79, "threshold_p05_kJ": -9.2, "threshold_p95_kJ": -8.4,
                 "competing_assemblage": "A+B", "material_id": "NO_MP_ENTRY", "verdict": "sisso_unavailable"}
    return {
        "fresh": {**base, "cached": False, "rows": fx["exact_ref"]},
        "cached": {**base, "cached": True, "rows": fx["exact_ref"]},
        "fresh_mixed": {**base, "cached": False, "rows": fx["mixed"]},
        "gate_failed": {**base, "cached": False, "gate_passed": False, "rows": fx["unreliable"]},
        "no_rows": {**base, "cached": False, "rows": []},
        "sisso_unavailable": {**base, "cached": False, "rows": [band_only],
                              "sisso_error": "RuntimeError: MP_API_KEY not found"},
        "no_dft_entry": {**base, "cached": True, "rows": [dict(band_only, verdict="no_dft_entry")]},
    }


def summary(result):
    return _load("desktop_screening_hook").format_screening_summary(result).split("\n")


# <<GOLDEN-BEGIN>>
GOLDEN: dict = {
    'fresh': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '--------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |   1600 |    +8.905 |   -9.023 |  [ -9.86,  -8.10] |  +17.928 |     +17.478 | metastable_above_band',
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
        'Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was mainly an offset, already present at 800 K (CoSi -10.9 kJ).',
        '',
        'Stability window of mp-5182-GGA (grid of 2 temperatures):',
        '  most negative margin +5.79 kJ/mol-atom at 800 K',
        '  not above the band (ΔG_f ≤ p95): nowhere on the grid',
        '  clearly below the band (ΔG_f < p05): nowhere on the grid',
        '  class does not change with temperature (metastable_above_band)',
    ],
    'cached': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [CACHED DB run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '--------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |   1600 |    +8.905 |   -9.023 |  [ -9.86,  -8.10] |  +17.928 |     +17.478 | metastable_above_band',
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
        'Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was mainly an offset, already present at 800 K (CoSi -10.9 kJ).',
        'magnetic flag: not available for this run (use Force recompute).',
        '',
        'Stability window of mp-5182-GGA (grid of 2 temperatures):',
        '  most negative margin +5.79 kJ/mol-atom at 800 K',
        '  not above the band (ΔG_f ≤ p95): nowhere on the grid',
        '  clearly below the band (ΔG_f < p05): nowhere on the grid',
        '  class does not change with temperature (metastable_above_band)',
    ],
    'fresh_mixed': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'MP entry (formula, match)                              |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '---------------------------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match)                    |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.152) ‡ |    800 |   -37.682 |  -33.134 |  [-35.06, -31.21] |   -4.548 |         n/a | prototype_indicative_only | at prototype: stable_across_band',
        'nearest_prototype rows: different composition from the target; energy and margin are for orientation only, not a stability verdict.',
        "‡ band, margin and class refer to the prototype's own composition, not the experimental target composition.",
        '',
        "Composition-matched check (band recomputed at the prototype's own composition; the row stays indicative):",
        '  mp-662529-GGA   800 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.06, -31.21] median -33.13  margin -4.55  -> stable_across_band  (n=16/16)',
        "Class and margin refer to the prototype's own composition, not the experimental target composition.",
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
        'Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was mainly an offset, already present at 800 K (CoSi -10.9 kJ).',
        '',
        'Stability window of mp-5182-GGA (grid of 1 temperatures):',
        '  most negative margin +5.79 kJ/mol-atom at 800 K',
        '  not above the band (ΔG_f ≤ p95): nowhere on the grid',
        '  clearly below the band (ΔG_f < p05): nowhere on the grid',
        '  class does not change with temperature (metastable_above_band)',
    ],
    'gate_failed': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: FAIL  (Survivors: 52/84)',
        '',
        'ensemble_unreliable: the competing-binary ensemble failed its gates (G1/G2); the margin is not interpreted.',
        '',
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Verdict',
        '------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |      n/a |               n/a |      n/a | ensemble_unreliable',
        'ensemble_unreliable: the binary ensemble failed its gates; the band, if shown, must not be interpreted.',
    ],
    'no_rows': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'No comparison rows recorded.',
    ],
    'sisso_unavailable': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        '[sisso_unavailable] The Materials Project / SISSO step did not run: RuntimeError: MP_API_KEY not found',
        "Competing binary threshold band (the CALPHAD part is complete; fix the key / network and use 'Force recompute' to add the SISSO part):",
        '  T (K) |   Median |    [5%, 95%] Band | Competing Assemblage',
        '--------------------------------------------------------------------',
        '    800 |   -8.790 | [ -9.20,  -8.40] | A+B',
    ],
    'no_dft_entry': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [CACHED DB run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        '[no_dft_entry] No MP entry at the target composition or within the prototype filter. Competing binary threshold band:',
        '  T (K) |   Median |    [5%, 95%] Band | Competing Assemblage',
        '--------------------------------------------------------------------',
        '    800 |   -8.790 | [ -9.20,  -8.40] | A+B',
    ],
}
# <<GOLDEN-END>>


@pytest.mark.parametrize("name", ["fresh", "cached", "fresh_mixed", "gate_failed", "no_rows", "sisso_unavailable", "no_dft_entry"])
def test_the_desktop_summary_is_unchanged(name):
    result = summary_cases()[name]
    before = copy.deepcopy(result)
    assert summary(result) == GOLDEN[name]
    assert result == before
