"""Step A, item 1: magnetic badge (display only). Offline; Materials Project is never called.

Golden strings (GOLDEN, FROZEN_*) were captured from the code BEFORE the badge was added and must pass unchanged.

Loading: with pymatgen installed the stage_five modules are imported as usual. Without it, `_load` imports them
against minimal stand-ins for the few pymatgen names they need at import time (the display code does not use
pymatgen) and removes every stand-in from sys.modules again, so other test files are not affected.
"""
import copy
import hashlib
import importlib
import json
import math
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import numpy  # noqa: F401  (imported first: never first-imported inside the loader)
import pytest

STAGE5 = Path(__file__).resolve().parents[1]
FROZEN_SCREEN = STAGE5 / "results" / "screen_Fe-La-Si_La7.1Fe82.1Si10.8_sitegroup_FE-SI.json"
FROZEN_SCREEN_SHA256 = "96399c210b637749e6b272b550fa4fc6d91f02022e7ec4eab8f18ad9a4a227c8"

_CACHE: dict = {}


def _stubs() -> dict:
    class _Placeholder:
        pass

    def mod(name, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        return name, m

    items = [mod("pymatgen"), mod("pymatgen.core", Composition=_Placeholder), mod("pymatgen.analysis"),
             mod("pymatgen.analysis.phase_diagram", PhaseDiagram=_Placeholder), mod("pymatgen.entries"),
             mod("pymatgen.entries.computed_entries", GibbsComputedStructureEntry=_Placeholder),
             mod("general_ensemble", DEFAULT_TEMPS=[800.0], DEFAULT_MIN_LINEAGES_PER_EDGE=2,
                 DEFAULT_MIN_SURVIVAL_FRAC=0.25, compute_spec_sha256=lambda *a, **k: "stub",
                 rethreshold_at_composition=lambda *a, **k: None, run_binary_ensemble=lambda *a, **k: None)]
    return dict(items)


def _load(name: str):
    if name in _CACHE:
        return _CACHE[name]
    before = set(sys.modules)
    try:
        mod = importlib.import_module(name)
    except ImportError:
        stubs = _stubs()
        for k in list(sys.modules):
            if k not in before and str(getattr(sys.modules[k], "__file__", "") or "").startswith(str(STAGE5)):
                del sys.modules[k]                      # leftovers of the failed real import
        sys.modules.update({k: v for k, v in stubs.items() if k not in sys.modules})
        try:
            mod = importlib.import_module(name)
        finally:
            for k in list(sys.modules):
                if k in stubs or (k not in before and str(getattr(sys.modules[k], "__file__", "") or "").startswith(str(STAGE5))):
                    del sys.modules[k]
    _CACHE[name] = mod
    return mod


def table(rows):
    return _load("dft_sisso_predictor").format_comparison_table(rows)


# ------------------------------------------------------------------------------------------ fixtures (no new keys)
def _row(**kw):
    base = {"material_id": "mp-5182-GGA", "formula": "Nd2Fe14B", "match_type": "exact_match",
            "prototype_formula": "Nd2Fe14B", "delta_x": 0.0, "delta_x_euclid": 0.0, "spacegroup": "P4_2/mnm",
            "comparable": True, "T_K": 800.0, "dGf_sisso_kJ": -3.0052, "threshold_median_kJ": -8.7987,
            "threshold_p05_kJ": -9.2635, "threshold_p95_kJ": -8.3263, "stability_margin_kJ": 5.7935,
            "ref_correction_kJ": None, "dGf_sisso_ser_kJ": None, "margin_ser_kJ": None,
            "verdict": "metastable_above_band", "threshold_composition": None, "verdict_at_prototype": None,
            "competing_assemblage": "FE17ND2+ND2B5+NDB4_D1E"}
    base.update(kw)
    return base


def _fixtures():
    exact_ref = [_row(ref_correction_kJ=-1.6, dGf_sisso_ser_kJ=-4.6052, margin_ser_kJ=4.1935),
                 _row(T_K=1600.0, dGf_sisso_kJ=8.905, threshold_median_kJ=-9.0227, threshold_p05_kJ=-9.8626,
                      threshold_p95_kJ=-8.1018, stability_margin_kJ=17.9277, ref_correction_kJ=-0.45,
                      dGf_sisso_ser_kJ=8.455, margin_ser_kJ=17.4777, competing_assemblage="LIQUID")]
    exact_noref = [_row(), _row(T_K=1000.0, dGf_sisso_kJ=-1.6549, threshold_median_kJ=-7.8239,
                                threshold_p05_kJ=-8.2414, threshold_p95_kJ=-7.4951, stability_margin_kJ=6.169)]
    proto = _row(material_id="mp-1000000-GGA", formula="LaFe13", prototype_formula="LaFe13",
                 match_type="nearest_prototype", delta_x=0.152, delta_x_euclid=0.152, comparable=False,
                 dGf_sisso_kJ=-30.1, threshold_median_kJ=-20.5, threshold_p05_kJ=-21.4, threshold_p95_kJ=-19.6,
                 stability_margin_kJ=-9.6, verdict="prototype_indicative_only", competing_assemblage="BCC_A2+LA5SI4")
    matched = copy.deepcopy(proto)
    matched["material_id"] = "mp-662529-GGA"
    matched["formula"] = matched["prototype_formula"] = "LaFe9Si4"
    matched["threshold_composition"] = {
        "composition": {"FE": 0.642857, "SI": 0.285714, "LA": 0.071429}, "median_kJ": -33.1337, "p05_kJ": -35.0577,
        "p95_kJ": -31.2098, "n": 16, "n_in": 16, "margin_kJ": -4.548, "delta_x_euclid": 0.25163,
        "verdict": "stable_across_band"}
    matched["verdict_at_prototype"] = "stable_across_band"
    matched["dGf_sisso_kJ"] = -37.6817
    unreliable = [_row(verdict="ensemble_unreliable", threshold_p05_kJ=None, threshold_p95_kJ=None,
                       threshold_median_kJ=None, stability_margin_kJ=None, comparable=False)]
    return {"exact_ref": exact_ref, "exact_noref": exact_noref, "proto": [proto],
            "mixed": [copy.deepcopy(exact_ref[0]), matched], "unreliable": unreliable}


def frozen_rows():
    return json.loads(FROZEN_SCREEN.read_text(encoding="utf-8"))["comparison"]


# <<GOLDEN-BEGIN>>
GOLDEN: dict = {
    'exact_ref': [
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '--------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |   1600 |    +8.905 |   -9.023 |  [ -9.86,  -8.10] |  +17.928 |     +17.478 | metastable_above_band',
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
    ],
    'exact_noref': [
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Verdict',
        '------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 | metastable_above_band',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |   1000 |    -1.655 |   -7.824 |  [ -8.24,  -7.50] |   +6.169 | metastable_above_band',
    ],
    'proto': [
        'MP entry (formula, match)                           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Verdict',
        '----------------------------------------------------------------------------------------------------------------------------',
        'mp-1000000-GGA (LaFe13, nearest_prototype Δx=0.152) |    800 |   -30.100 |  -20.500 |  [-21.40, -19.60] |   -9.600 | prototype_indicative_only',
        'nearest_prototype rows: different composition from the target; energy and margin are for orientation only, not a stability verdict.',
    ],
    'mixed': [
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
    ],
    'unreliable': [
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Verdict',
        '------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |      n/a |               n/a |      n/a | ensemble_unreliable',
        'ensemble_unreliable: the binary ensemble failed its gates; the band, if shown, must not be interpreted.',
    ],
}
FROZEN_GOLDEN: list = [
    'MP entry (formula, match)                                                       |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
    '----------------------------------------------------------------------------------------------------------------------------------------------------------------------',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |    800 |   -37.682 |  -33.134 |  [-35.06, -31.21] |   -4.548 |      -5.812 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1000 |   -37.885 |  -33.146 |  [-35.14, -31.16] |   -4.738 |      -5.295 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1100 |   -37.682 |  -33.216 |  [-35.27, -31.16] |   -4.466 |      -4.784 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1200 |   -37.105 |  -33.264 |  [-35.44, -31.09] |   -3.841 |      -4.154 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1300 |   -36.340 |  -33.335 |  [-35.63, -31.04] |   -3.005 |      -3.355 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1375 |   -35.645 |  -33.401 |  [-35.79, -31.01] |   -2.244 |      -2.644 | prototype_indicative_only | at prototype: borderline_within_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1450 |   -34.882 |  -33.478 |  [-35.96, -31.00] |   -1.405 |      -1.837 | prototype_indicative_only | at prototype: borderline_within_band',
    'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.001 (grouped), Euclid 0.252) ‡  |   1600 |   -33.146 |  -34.979 |  [-37.24, -32.37] |   +1.833 |      +1.382 | prototype_indicative_only | at prototype: borderline_within_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |    800 |   -41.922 |  -36.381 |  [-38.50, -34.27] |   -5.541 |      -6.666 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1000 |   -42.285 |  -36.324 |  [-38.67, -33.98] |   -5.961 |      -6.459 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1100 |   -42.183 |  -36.339 |  [-38.80, -33.92] |   -5.844 |      -6.131 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1200 |   -41.733 |  -36.461 |  [-38.94, -33.92] |   -5.272 |      -5.559 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1300 |   -41.100 |  -36.626 |  [-39.11, -33.94] |   -4.473 |      -4.801 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1375 |   -40.507 |  -36.771 |  [-39.32, -33.96] |   -3.736 |      -4.116 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1450 |   -39.848 |  -36.945 |  [-39.60, -34.03] |   -2.903 |      -3.319 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1211378-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1600 |   -38.325 |  -38.975 |  [-41.51, -35.85] |   +0.650 |      +0.209 | prototype_indicative_only | at prototype: borderline_within_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |    800 |   -41.039 |  -36.381 |  [-38.50, -34.27] |   -4.658 |      -5.784 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1000 |   -41.386 |  -36.324 |  [-38.67, -33.98] |   -5.061 |      -5.559 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1100 |   -41.275 |  -36.339 |  [-38.80, -33.92] |   -4.936 |      -5.223 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1200 |   -40.817 |  -36.461 |  [-38.94, -33.92] |   -4.356 |      -4.642 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1300 |   -40.175 |  -36.626 |  [-39.11, -33.94] |   -3.549 |      -3.877 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1375 |   -39.576 |  -36.771 |  [-39.32, -33.96] |   -2.805 |      -3.185 | prototype_indicative_only | at prototype: stable_across_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1450 |   -38.911 |  -36.945 |  [-39.60, -34.03] |   -1.966 |      -2.382 | prototype_indicative_only | at prototype: borderline_within_band',
    'mp-1223067-GGA (LaFe8Si5, nearest_prototype Δx=0.001 (grouped), Euclid 0.353) ‡ |   1600 |   -37.376 |  -38.975 |  [-41.51, -35.85] |   +1.599 |      +1.158 | prototype_indicative_only | at prototype: borderline_within_band',
    'nearest_prototype rows: different composition from the target; energy and margin are for orientation only, not a stability verdict.',
    "‡ band, margin and class refer to the prototype's own composition, not the experimental target composition.",
    '',
    "Composition-matched check (band recomputed at the prototype's own composition; the row stays indicative):",
    '  mp-662529-GGA   800 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.06, -31.21] median -33.13  margin -4.55  -> stable_across_band  (n=16/16)',
    '  mp-662529-GGA  1000 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.14, -31.16] median -33.15  margin -4.74  -> stable_across_band  (n=16/16)',
    '  mp-662529-GGA  1100 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.27, -31.16] median -33.22  margin -4.47  -> stable_across_band  (n=16/16)',
    '  mp-662529-GGA  1200 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.44, -31.09] median -33.26  margin -3.84  -> stable_across_band  (n=16/16)',
    '  mp-662529-GGA  1300 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.63, -31.04] median -33.34  margin -3.00  -> stable_across_band  (n=16/16)',
    '  mp-662529-GGA  1375 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.79, -31.01] median -33.40  margin -2.24  -> borderline_within_band  (n=16/16)',
    '  mp-662529-GGA  1450 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.96, -31.00] median -33.48  margin -1.40  -> borderline_within_band  (n=16/16)',
    '  mp-662529-GGA  1600 K  [FE 0.643 SI 0.286 LA 0.071]  band [-37.24, -32.37] median -34.98  margin +1.83  -> borderline_within_band  (n=16/16)',
    '  mp-1211378-GGA   800 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.50, -34.27] median -36.38  margin -5.54  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1000 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.67, -33.98] median -36.32  margin -5.96  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1100 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.80, -33.92] median -36.34  margin -5.84  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1200 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.94, -33.92] median -36.46  margin -5.27  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1300 K  [FE 0.571 SI 0.357 LA 0.071]  band [-39.11, -33.94] median -36.63  margin -4.47  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1375 K  [FE 0.571 SI 0.357 LA 0.071]  band [-39.32, -33.96] median -36.77  margin -3.74  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1450 K  [FE 0.571 SI 0.357 LA 0.071]  band [-39.60, -34.03] median -36.95  margin -2.90  -> stable_across_band  (n=16/16)',
    '  mp-1211378-GGA  1600 K  [FE 0.571 SI 0.357 LA 0.071]  band [-41.51, -35.85] median -38.98  margin +0.65  -> borderline_within_band  (n=16/16)',
    '  mp-1223067-GGA   800 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.50, -34.27] median -36.38  margin -4.66  -> stable_across_band  (n=16/16)',
    '  mp-1223067-GGA  1000 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.67, -33.98] median -36.32  margin -5.06  -> stable_across_band  (n=16/16)',
    '  mp-1223067-GGA  1100 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.80, -33.92] median -36.34  margin -4.94  -> stable_across_band  (n=16/16)',
    '  mp-1223067-GGA  1200 K  [FE 0.571 SI 0.357 LA 0.071]  band [-38.94, -33.92] median -36.46  margin -4.36  -> stable_across_band  (n=16/16)',
    '  mp-1223067-GGA  1300 K  [FE 0.571 SI 0.357 LA 0.071]  band [-39.11, -33.94] median -36.63  margin -3.55  -> stable_across_band  (n=16/16)',
    '  mp-1223067-GGA  1375 K  [FE 0.571 SI 0.357 LA 0.071]  band [-39.32, -33.96] median -36.77  margin -2.80  -> stable_across_band  (n=16/16)',
    '  mp-1223067-GGA  1450 K  [FE 0.571 SI 0.357 LA 0.071]  band [-39.60, -34.03] median -36.95  margin -1.97  -> borderline_within_band  (n=16/16)',
    '  mp-1223067-GGA  1600 K  [FE 0.571 SI 0.357 LA 0.071]  band [-41.51, -35.85] median -38.98  margin +1.60  -> borderline_within_band  (n=16/16)',
    "Class and margin refer to the prototype's own composition, not the experimental target composition.",
    'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
]
# <<GOLDEN-END>>


# ------------------------------------------------------------------------------------------ tests 1 and 4
@pytest.mark.parametrize("name", ["exact_ref", "exact_noref", "proto", "mixed", "unreliable"])
def test_rows_without_new_keys_give_the_golden_table(name):
    rows = _fixtures()[name]
    assert all("magnetic_flag" not in r and "mag_per_atom_muB" not in r for r in rows)
    assert table(rows) == GOLDEN[name]


def test_frozen_lafe9si4_export_table_is_unchanged():
    assert hashlib.sha256(FROZEN_SCREEN.read_bytes()).hexdigest() == FROZEN_SCREEN_SHA256     # the fixture is the frozen file
    rows = frozen_rows()
    assert all("magnetic_flag" not in r for r in rows)
    out = table(rows)
    assert out == FROZEN_GOLDEN
    assert not any("†" in line for line in out)
