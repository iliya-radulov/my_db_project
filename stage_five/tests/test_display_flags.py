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


FOOTER_STARTS = ("nearest_prototype rows:", "‡ band", "† magnetic:")      # the three printed footers that are wrapped at 100 characters


def reflow(lines):
    """The printed footers are wrapped (continuation lines indented by two spaces); join each back into one element, so that the
    goldens and the checks below compare the re-flowed text, character for character the old unwrapped footer."""
    out, footer = [], False
    for line in lines:
        if line.startswith(FOOTER_STARTS):
            footer = True
            out.append(line)
        elif footer and line.startswith("  ") and line.strip():
            out[-1] += " " + line.strip()
        else:
            footer = False
            out.append(line)
    return out


def raw_table(rows):
    return _load("dft_sisso_predictor").format_comparison_table(rows)


def table(rows):
    return reflow(raw_table(rows))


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

# Step A, item 4: a table that shows Margin(ref) gets exactly ONE more line, directly after the Margin(ref) footnote.
# The goldens above stay exactly as captured; for the three tables that carry Margin(ref) (exact_ref, mixed and the
# frozen LaFe9Si4 export) the expected text is built from the old golden plus that line, so the test itself shows that
# nothing else differs. The other goldens (no Margin(ref)) are compared as they are.
MARGIN_REF_CAVEAT_LINE = (
    "Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a "
    "compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was "
    "mainly an offset, already present at 800 K (CoSi -10.9 kJ)."
)
WITH_MARGIN_REF = ("exact_ref", "mixed")


def with_caveat(old_golden):
    lines = list(old_golden)
    at = [i for i, line in enumerate(lines) if line.startswith("Margin(ref):")]
    assert len(at) == 1
    return lines[:at[0] + 1] + [MARGIN_REF_CAVEAT_LINE] + lines[at[0] + 1:]


def expected(name):
    return with_caveat(GOLDEN[name]) if name in WITH_MARGIN_REF else GOLDEN[name]


# ------------------------------------------------------------------------------------------ tests 1 and 4
@pytest.mark.parametrize("name", ["exact_ref", "exact_noref", "proto", "mixed", "unreliable"])
def test_rows_without_new_keys_give_the_golden_table(name):
    rows = _fixtures()[name]
    assert all("magnetic_flag" not in r and "mag_per_atom_muB" not in r for r in rows)
    assert table(rows) == expected(name)


def test_frozen_lafe9si4_export_table_is_unchanged():
    assert hashlib.sha256(FROZEN_SCREEN.read_bytes()).hexdigest() == FROZEN_SCREEN_SHA256     # the fixture is the frozen file
    rows = frozen_rows()
    assert all("magnetic_flag" not in r for r in rows)
    out = table(rows)
    assert out == with_caveat(FROZEN_GOLDEN)
    assert not any("†" in line for line in out)


# ------------------------------------------------------------------------------------------ helpers
NEW_KEYS = ("mag_per_atom_muB", "magnetic_flag")
FOOTNOTE = ("† magnetic: SISSO may read differently (hypothesis, not validated). Flag = Materials Project total "
            "magnetization per atom > 0.1 µB (display default, not a finding). In the 27 Nov calibration the two "
            "magnetic compounds had slopes of about +10 to +12 J/mol-atom/K, the seven non-magnetic ones averaged "
            "-1.2 (post-hoc, 2 vs 7); no correction is applied.")
UNAVAILABLE = "magnetic flag: not available for this run (use Force recompute)."


def flags():
    return _load("display_flags")


def _candidate(**extra):
    cand = {"material_id": "mp-5182-GGA", "formula": "Nd2Fe14B", "match_type": "exact_match",
            "prototype_formula": "Nd2Fe14B", "delta_x": 0.0, "delta_x_euclid": 0.0, "matches_target_composition": True,
            "composition_fractions": {"Nd": 0.117647, "Fe": 0.823529, "B": 0.058824},
            "e_above_hull_0K_eV_atom": 0.0, "dGf_sisso_kJ_mol_atom": {"800.0": -3.0052, "1600.0": 8.905},
            "spacegroup": "P4_2/mnm"}
    cand.update(extra)
    return cand


def _reports(**cand_extra):
    sisso = {"formula": "Nd2Fe14B", "candidates": [_candidate(**cand_extra)]}
    dist = {"800.0": {"median_kJ": -8.7987, "p05_kJ": -9.2635, "p95_kJ": -8.3263, "q25_kJ": -8.9, "q75_kJ": -8.7,
                      "eta2_by_edge": {}, "n": 52, "dominant_competing_assemblage": "FE17ND2+ND2B5+NDB4_D1E"},
            "1600.0": {"median_kJ": -9.0227, "p05_kJ": -9.8626, "p95_kJ": -8.1018, "q25_kJ": -9.3, "q75_kJ": -8.8,
                       "eta2_by_edge": {}, "n": 52, "dominant_competing_assemblage": "LIQUID"}}
    ensemble = {"system": "B-FE-ND", "target_composition": {"FE": 0.823529, "ND": 0.117647, "B": 0.058824},
                "spec_sha256": "x" * 64, "pycalphad_version": "0.11.2", "audit_log": [],
                "gates": {"gate_passed": True, "G1_survival": {"survived": 52, "total": 84, "min_required": 21, "pass": True}},
                "threshold_distribution": dist}
    return sisso, ensemble


def _compare(**cand_extra):
    sisso, ensemble = _reports(**cand_extra)
    return sisso, ensemble, _load("dft_sisso_predictor").compare_with_calphad_ensemble(sisso, ensemble)


# ------------------------------------------------------------------------------------------ test 2: mark and footnote
def test_flagged_row_shows_mark_and_one_footnote():
    rows = _fixtures()["exact_noref"]
    rows[0].update(mag_per_atom_muB=1.8414, magnetic_flag=True)
    out = table(rows)
    assert out[2].split(" | ")[0] == "mp-5182-GGA (Nd2Fe14B, exact_match) †"
    assert "†" not in out[3]                                # the other row has no mark
    assert out.count(FOOTNOTE) == 1 and out[-1] == FOOTNOTE
    assert sum("†" in line for line in out) == 2            # the flagged row and the footnote, nothing else


def test_footnote_follows_the_other_row_notes_and_marks_a_matched_row_after_the_double_dagger():
    rows = _fixtures()["mixed"]
    rows[1].update(mag_per_atom_muB=0.9, magnetic_flag=True)
    out = table(rows)
    assert out[3].split(" | ")[0].endswith("‡ †")
    assert out.index(FOOTNOTE) > next(i for i, l in enumerate(out) if l.startswith("‡ band"))


@pytest.mark.parametrize("name", ["exact_ref", "exact_noref", "proto", "mixed", "unreliable"])
def test_unflagged_table_has_neither_mark_nor_footnote_even_with_the_keys_present(name):
    rows = _fixtures()[name]
    for r in rows:
        r.update(mag_per_atom_muB=0.02, magnetic_flag=False)       # data present, below the threshold: no mark
    out = table(rows)
    assert out == expected(name)                                    # not even a byte differs
    assert not any("†" in line or "magnetic:" in line for line in out)


@pytest.mark.parametrize("value", [None, 1, "True", 0])
def test_only_a_real_true_marks_a_row(value):
    rows = _fixtures()["exact_noref"]
    rows[0]["magnetic_flag"] = value
    assert table(rows) == GOLDEN["exact_noref"]


# ------------------------------------------------------------------------------------------ test 3: rule edges
@pytest.mark.parametrize("total, nsites, expected", [
    (1.0, 10, False),                    # 0.1 exactly: not flagged (strict)
    (0.1, 1, False),
    (0.1000001, 1, True),                # just above
    (1.0000001, 10, True),
    (-1.0000001, 10, True),              # abs
    (-1.0, 10, False),                   # abs, exactly 0.1
    (125.217, 68, True),                 # mp-5182 from the probe: 1.84 muB/atom
    (0.0, 68, False),                    # zero net moment (ideal antiferromagnet): not flagged, by design
    (None, 68, False), (125.217, None, False),
    (125.217, 0, False), (125.217, -68, False), (125.217, 0.0, False),
    (float("nan"), 68, False), (125.217, float("nan"), False),
    (float("inf"), 68, False), (125.217, float("inf"), False),
    ("125.217", 68, False), (125.217, "68", False), ([1.0, 2.0], 68, False), (True, 1, False),
    (numpy.float64(125.217), numpy.int64(68), True),
])
def test_rule_edges(total, nsites, expected):
    assert flags().magnetic_flag(total, nsites) is expected


def test_rule_numbers():
    f = flags()
    assert 1.0 / 10 == 0.1                                           # the premise of the 'exactly 0.1' case
    assert f.MAG_THRESHOLD_MUB == 0.1
    assert f.mag_per_atom(125.217, 68) == pytest.approx(1.8414, abs=1e-4)
    assert f.mag_per_atom(-3.4, 68) == pytest.approx(0.05)
    assert f.mag_per_atom(None, 68) is None and f.mag_per_atom(1.0, 0) is None


# ------------------------------------------------------------------------------------------ test 7: the one summary call (mocked)
class _Summary:
    def __init__(self, docs=None, error=None):
        self.docs, self.error, self.calls = docs, error, []

    def search(self, material_ids=None, fields=None):
        self.calls.append({"material_ids": material_ids, "fields": fields})
        if self.error is not None:
            raise self.error
        return self.docs


def _mpr(docs=None, error=None):
    summary = _Summary(docs, error)
    return SimpleNamespace(materials=SimpleNamespace(summary=summary)), summary


class _MPID:                                    # the real client returns an id object, not a plain str
    def __init__(self, text):
        self.text = text

    def __str__(self):
        return self.text


# modelled on the author's source check (B-Fe-Nd): mp-5182 1.84, Fe 2.80, Nd5(FeB3)2 0.168 flagged; Fe2B7 0.05 not
SUMMARY = {"mp-5182": (125.2173787, 68), "mp-1271198": (2.804, 1), "mp-8793": (4.368, 26), "mp-1194531": (0.45, 9)}
IDS = ["mp-5182-GGA", "mp-1271198-GGA", "mp-8793-GGA+U", "mp-1194531-GGA"]      # entry ids carry a functional suffix


def _docs(skip=(), **overrides):
    out = []
    for mid, (total, n) in SUMMARY.items():
        if mid in skip:
            continue
        total, n = overrides.get(mid, (total, n))
        out.append(SimpleNamespace(material_id=_MPID(mid), total_magnetization=total, nsites=n))
    return out


def _cands(ids=IDS):
    return [{"material_id": i, "formula": "x", "dGf_sisso_kJ_mol_atom": {"800.0": -1.0}} for i in ids]


def test_values_are_attached_to_the_right_candidates_by_material_id_in_one_call():
    mpr, summary = _mpr(list(reversed(_docs())))                    # the order of the answer does not matter
    cands = _cands()
    before = copy.deepcopy(cands)
    flags().attach_magnetic_flags(cands, mpr)
    assert summary.calls == [{"material_ids": ["mp-5182", "mp-1271198", "mp-8793", "mp-1194531"],
                              "fields": ["material_id", "total_magnetization", "nsites"]}]      # ONE call
    assert {c["material_id"]: (c["magnetic_flag"], c["mag_per_atom_muB"]) for c in cands} == {
        "mp-5182-GGA": (True, 1.8414), "mp-1271198-GGA": (True, 2.804), "mp-8793-GGA+U": (True, 0.168),
        "mp-1194531-GGA": (False, 0.05)}
    for c, b in zip(cands, before):
        assert {k: v for k, v in c.items() if k not in NEW_KEYS} == b                 # nothing else touched


def test_plain_dict_documents_and_two_entries_of_one_material():
    docs = [{"material_id": "mp-5182", "total_magnetization": 125.2173787, "nsites": 68}]
    mpr, summary = _mpr(docs)
    cands = _cands(["mp-5182-GGA", "mp-5182-GGA+U", "mp-5182"])
    flags().attach_magnetic_flags(cands, mpr)
    assert summary.calls[0]["material_ids"] == ["mp-5182"]                            # asked for once
    assert all(c["magnetic_flag"] is True and c["mag_per_atom_muB"] == 1.8414 for c in cands)


@pytest.mark.parametrize("mpr", [
    _mpr(error=RuntimeError("503 from the API"))[0], _mpr(error=ValueError("bad id"))[0],
    _mpr(error=ConnectionError("down"))[0], _mpr(None)[0], _mpr(5)[0], SimpleNamespace(), None,
])
def test_a_failed_call_gives_no_keys_and_raises_nothing(mpr):
    cands = _cands()
    before = copy.deepcopy(cands)
    flags().attach_magnetic_flags(cands, mpr)
    assert cands == before


@pytest.mark.parametrize("error", [RuntimeError("503"), ValueError("x"), ConnectionError("down"), KeyError("y")])
def test_the_fetch_itself_never_raises_and_returns_nothing_on_failure(error):
    mpr, summary = _mpr(error=error)
    assert flags().magnetization_fields(mpr, IDS) == {} and len(summary.calls) == 1
    assert flags().magnetization_fields(_mpr(_docs())[0], IDS) == {
        "mp-5182-GGA": {"mag_per_atom_muB": 1.8414, "magnetic_flag": True},
        "mp-1271198-GGA": {"mag_per_atom_muB": 2.804, "magnetic_flag": True},
        "mp-8793-GGA+U": {"mag_per_atom_muB": 0.168, "magnetic_flag": True},
        "mp-1194531-GGA": {"mag_per_atom_muB": 0.05, "magnetic_flag": False}}


def test_failed_call_is_not_retried_and_no_call_without_a_client():
    mpr, summary = _mpr(error=RuntimeError("503"))
    flags().attach_magnetic_flags(_cands(), mpr)
    assert len(summary.calls) == 1                                                    # no retry
    mpr2, summary2 = _mpr(_docs())
    flags().attach_magnetic_flags(_cands(["NO_MP_ENTRY", "", None]), mpr2)           # nothing to ask for: no call
    assert summary2.calls == []


def test_a_missing_id_gives_no_keys_to_that_candidate_only():
    mpr, _ = _mpr(_docs(skip=("mp-1271198",)))
    cands = _cands()
    flags().attach_magnetic_flags(cands, mpr)
    assert [("magnetic_flag" in c) for c in cands] == [True, False, True, True]


@pytest.mark.parametrize("bad", [(None, 68), (125.2, None), (None, None), (125.2, 0), (125.2, -1), (float("nan"), 68),
                                 ("125.2", 68), (125.2, "68")])
def test_a_none_or_unusable_field_gives_no_keys(bad):
    mpr, _ = _mpr(_docs(**{"mp-5182": bad}))
    cands = _cands()
    flags().attach_magnetic_flags(cands, mpr)
    assert "magnetic_flag" not in cands[0] and "mag_per_atom_muB" not in cands[0]
    assert all(c["magnetic_flag"] in (True, False) for c in cands[1:])               # the others are unaffected


def test_a_missing_field_or_a_document_without_an_id_gives_no_keys():
    docs = [SimpleNamespace(material_id="mp-5182", total_magnetization=125.2),                        # no nsites
            {"material_id": "mp-1271198", "nsites": 1},                                               # no total
            SimpleNamespace(material_id=None, total_magnetization=1.0, nsites=1),                     # no id
            {"material_id": "mp-1194531", "total_magnetization": 0.45, "nsites": 9}]
    mpr, _ = _mpr(docs)
    cands = _cands()
    flags().attach_magnetic_flags(cands, mpr)
    assert [("magnetic_flag" in c) for c in cands] == [False, False, False, True]


@pytest.mark.parametrize("entry_id, base", [
    ("mp-5182-GGA", "mp-5182"), ("mp-5182-GGA+U", "mp-5182"), ("mp-5182", "mp-5182"), ("mvc-123-GGA", "mvc-123"),
    ("NO_MP_ENTRY", None), ("", None), (None, None), ("mp-", None), ("mp-12x", None),
])
def test_entry_id_to_summary_id(entry_id, base):
    assert flags().mp_base_id(entry_id) == base


@pytest.mark.parametrize("name", ["display_flags", "dft_sisso_predictor", "desktop_screening_hook"])
def test_the_site_moments_are_never_read(name):
    src = Path(_load(name).__file__).read_text(encoding="utf-8")
    assert "site_properties" not in src and "magmom" not in src.lower()


def test_display_flags_imports_nothing_from_mp_or_pymatgen():
    src = Path(flags().__file__).read_text(encoding="utf-8")
    assert not any(w in src for w in ("import pymatgen", "from pymatgen", "mp_api", "import requests"))


# ------------------------------------------------------------------------------------------ the run itself is unchanged
class _FakeComposition:
    def __init__(self, formula):
        self.reduced_formula, self.elements = formula, ["Nd", "Fe", "B"]


def _report(monkeypatch, mpr):
    """sisso_report_from_entries with the heavy pymatgen parts replaced; only the candidate dicts are real."""
    pred = _load("dft_sisso_predictor")
    built = {"mp-5182-GGA": _candidate(material_id="mp-5182-GGA"),
             "mp-1271198-GGA": _candidate(material_id="mp-1271198-GGA", formula="Fe")}
    monkeypatch.setattr(pred, "Composition", _FakeComposition)
    monkeypatch.setattr(pred, "PhaseDiagram", lambda entries: object())
    monkeypatch.setattr(pred, "build_candidates", lambda *a, **k: copy.deepcopy(built))
    monkeypatch.setattr(pred, "attach_sisso_energies", lambda pd0, candidates, temperatures: None)
    monkeypatch.setattr(pred, "rank_candidates", lambda cands: list(cands))
    monkeypatch.setattr(pred, "cap_prototypes", lambda ranked, n: ranked)
    monkeypatch.setattr(pred, "_spacegroup", lambda entry: "Fm-3c")
    entries = [SimpleNamespace(entry_id=i) for i in built]
    return pred.sisso_report_from_entries("Nd2Fe14B", entries, [800.0], False, None, mpr=mpr)


def test_a_working_call_adds_only_the_two_keys_to_the_report(monkeypatch):
    plain = _report(monkeypatch, None)
    mpr, summary = _mpr(_docs())
    with_flags = _report(monkeypatch, mpr)
    assert len(summary.calls) == 1 and not any(k in c for c in plain["candidates"] for k in NEW_KEYS)
    assert [c["magnetic_flag"] for c in with_flags["candidates"]] == [True, True]
    stripped = copy.deepcopy(with_flags)
    for c in stripped["candidates"]:
        for k in NEW_KEYS:
            del c[k]
    assert stripped == plain                                         # every other key, number and the match type


@pytest.mark.parametrize("error", [RuntimeError("503"), ValueError("x"), ConnectionError("down")])
def test_a_failing_call_leaves_the_report_exactly_as_it_is_without_the_call(monkeypatch, error):
    assert _report(monkeypatch, _mpr(error=error)[0]) == _report(monkeypatch, None)


def test_the_open_client_is_passed_on_by_predict_sisso_formation_gibbs(monkeypatch):
    pred = _load("dft_sisso_predictor")
    seen = {}

    class FakeMPRester:
        def __init__(self, key):
            seen["key"], self.closed = key, False

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.closed = True
            return False

        def get_entries_in_chemsys(self, elements, additional_criteria=None):
            seen["call"] = (elements, additional_criteria)
            return ["entry"]

    client = types.ModuleType("mp_api.client")
    client.MPRester = FakeMPRester
    monkeypatch.setitem(sys.modules, "mp_api", types.ModuleType("mp_api"))
    monkeypatch.setitem(sys.modules, "mp_api.client", client)
    monkeypatch.setattr(pred, "Composition", _FakeComposition)
    monkeypatch.setattr(pred, "_resolve_mp_api_key", lambda key=None: "KEY")

    def fake_report(formula, entries, temperatures, include_subsystems, flt, mpr=None):
        seen["mpr_is_open_client"] = isinstance(mpr, FakeMPRester) and not mpr.closed
        seen["entries"] = entries
        return {"report": True}

    monkeypatch.setattr(pred, "sisso_report_from_entries", fake_report)
    assert pred.predict_sisso_formation_gibbs("Nd2Fe14B", [800.0]) == {"report": True}
    assert seen["mpr_is_open_client"] is True and seen["entries"] == ["entry"] and seen["key"] == "KEY"
    assert seen["call"] == (["B", "Fe", "Nd"], {"thermo_types": ["GGA_GGA+U"]})


# ------------------------------------------------------------------------------------------ test 5: nothing else changes
def test_a_flagged_row_equals_the_unflagged_copy_in_every_other_field():
    _, _, plain = _compare()
    _, _, flagged = _compare(mag_per_atom_muB=1.8414, magnetic_flag=True)
    assert len(plain) == len(flagged) == 2
    for p, f in zip(plain, flagged):
        assert not any(k in p for k in NEW_KEYS)
        assert f["magnetic_flag"] is True and f["mag_per_atom_muB"] == 1.8414
        assert {k: v for k, v in f.items() if k not in NEW_KEYS} == p          # every field, numbers and verdict
        for k in ("dGf_sisso_kJ", "threshold_median_kJ", "threshold_p05_kJ", "threshold_p95_kJ", "stability_margin_kJ",
                  "verdict", "comparable", "verdict_at_prototype"):
            assert f[k] == p[k]
    assert [r["verdict"] for r in flagged] == ["metastable_above_band"] * 2


def test_the_table_of_a_flagged_run_differs_from_the_plain_one_only_by_the_mark_and_the_footnote():
    _, _, plain = _compare()
    _, _, flagged = _compare(mag_per_atom_muB=1.8414, magnetic_flag=True)
    a, b = table(plain), table(flagged)
    assert b[-1] == FOOTNOTE and len(b) == len(a) + 1
    def strip(line):                                                       # the mark widens the first column by two characters
        line = " ".join(line.replace("†", "").split())
        return "-" if set(line) == {"-"} else line
    assert [strip(x) for x in b[:-1]] == [strip(x) for x in a]


def test_a_cached_style_row_without_the_keys_gives_the_plain_table():
    _, _, plain = _compare()
    assert table(plain) == table([dict(r) for r in plain])
    assert not any("†" in line for line in table(plain))


# ------------------------------------------------------------------------------------------ test 6: the DB insert
class _Cur:
    def __init__(self, columns, log):
        self.columns, self.log, self._last = columns, log, None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))
        self._last = (sql, params)

    def fetchall(self):
        return [(c,) for c in self.columns[self._last[1][0]]]

    def fetchone(self):
        return (7,)


class _Conn:
    def __init__(self, columns):
        self.log, self.columns = [], columns

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return _Cur(self.columns, self.log)

    def close(self):
        pass


RUN_COLS = ["id", "sample_id", "formula", "system_name", "target_composition", "n_total_combos", "n_survivors",
            "gate_passed", "gate_summary", "audit_summary", "spec_sha256", "pycalphad_version", "prototype_filter"]
CMP_COLS = ["run_id", "temperature_k", "threshold_median_kj", "threshold_q25_kj", "threshold_q75_kj",
            "threshold_p05_kj", "threshold_p95_kj", "eta2_by_edge", "competing_assemblage", "mp_id", "candidate_formula",
            "e_above_hull_0k_ev", "dgf_sisso_kj", "stability_margin_kj", "verdict", "match_type", "prototype_formula",
            "delta_x", "comparable", "ref_correction_kj", "dgf_sisso_ser_kj", "margin_ser_kj", "threshold_composition",
            "verdict_at_prototype", "notes"]


def _save(monkeypatch, rows, sisso, ensemble, extra_columns=()):
    st = _load("screen_ternary")
    conn = _Conn({"calphad_ensemble_runs": RUN_COLS, "calphad_dft_comparison": CMP_COLS + list(extra_columns)})
    monkeypatch.setattr(st, "_connect_db", lambda: conn)
    st.save_screening_to_db("Nd2Fe14B", ensemble, sisso, rows, None, None)
    return [c for c in conn.log if "INSERT" in c[0]]


@pytest.mark.parametrize("extra_columns", [(), ("mag_per_atom_muB", "magnetic_flag", "mag_per_atom_mub")])
def test_db_insert_ignores_the_new_keys(monkeypatch, extra_columns):
    sisso_p, ensemble, plain = _compare()
    sisso_f, _, flagged = _compare(mag_per_atom_muB=1.8414, magnetic_flag=True)
    assert all(r["magnetic_flag"] is True for r in flagged)
    inserts_plain = _save(monkeypatch, plain, sisso_p, ensemble, extra_columns)
    inserts_flag = _save(monkeypatch, flagged, sisso_f, ensemble, extra_columns)
    assert len(inserts_flag) == len(inserts_plain) == 3                     # the run and two comparison rows
    assert inserts_flag == inserts_plain                                    # same SQL, same parameters
    assert not any("mag" in sql.lower() for sql, _ in inserts_flag)


def test_insert_helper_drops_keys_that_are_not_columns():
    st = _load("screen_ternary")
    log = []
    cur = SimpleNamespace(execute=lambda sql, vals: log.append((sql, vals)), fetchone=lambda: (1,))
    st._insert(cur, "calphad_dft_comparison", {"run_id": 1, "dgf_sisso_kj": -3.0, "mag_per_atom_muB": 1.84,
                                               "magnetic_flag": True}, {"run_id", "dgf_sisso_kj"})
    assert log == [("INSERT INTO calphad_dft_comparison (run_id, dgf_sisso_kj) VALUES (%s, %s);", [1, -3.0])]


# ------------------------------------------------------------------------------------------ the summary line (cached runs only)
def _summary(rows, cached):
    hook = _load("desktop_screening_hook")
    result = {"cached": cached, "run_id": 5, "formula": "Nd2Fe14B", "system": "B-FE-ND", "gate_passed": True,
              "n_survivors": 52, "n_total": 84, "prototype_filter_known": False, "rows": rows}
    return reflow(hook.format_screening_summary(result).splitlines())


def test_cached_summary_says_the_flag_is_not_available_and_a_fresh_one_does_not():
    _, _, rows = _compare()
    cached, fresh = _summary(rows, True), _summary(rows, False)
    assert cached.count(UNAVAILABLE) == 1 and UNAVAILABLE not in fresh
    assert not any("†" in line for line in cached + fresh)
    assert [l for l in cached if l != UNAVAILABLE][1:] == fresh[1:]         # only the tag line and this line differ
    assert cached.index(UNAVAILABLE) == len(table(rows)) + next(i for i, l in enumerate(cached) if l.startswith("MP entry"))


def test_fresh_summary_of_a_flagged_run_shows_the_mark_and_the_footnote_and_no_unavailable_line():
    _, _, rows = _compare(mag_per_atom_muB=1.8414, magnetic_flag=True)
    fresh = _summary(rows, False)
    assert FOOTNOTE in fresh and UNAVAILABLE not in fresh and any(l.startswith("mp-5182-GGA") and "†" in l for l in fresh)


# ------------------------------------------------------------------------------------------ Step C1: § for the methods table, wrapped footers
MAGNETIC_FOOTNOTE_SHA256 = "dae3cd297cc6fbe484a1b06b2ff5b6c56fbe5fd6e68d56e088b732666c9311bd"      # the frozen text of the constant


def _ensemble_for_methods_table():
    _, ensemble = _reports()
    ensemble = copy.deepcopy(ensemble)
    ensemble["gates"]["G2_lineage_coverage"] = {"pass": True, "surviving_lineages_per_edge": {"a": ["x"], "b": ["y"]}}
    return ensemble


def _methods_table(rows):
    sisso, _ = _reports()
    return _load("methods_table").build_table([("demo", _ensemble_for_methods_table(), sisso, rows)], 800.0)


def test_a_methods_table_row_with_a_nearest_prototype_shows_the_section_sign_and_never_the_dagger():
    md, rows = _methods_table(_fixtures()["proto"])
    margin = rows[0]["Margin kJ/mol-atom"]
    assert margin.endswith("§") and "†" not in margin and "‡" not in margin
    assert "†" not in md and "§" in md
    notes = [l for l in md.splitlines() if l.startswith("- §")]
    assert len(notes) == 1 and notes[0].startswith("- § nearest_prototype: the DFT entry is at a different composition (Δx in the entry label); ")
    assert notes[0].endswith("energy and margin are indicative, not a stability verdict.") and len(notes[0]) == 150
    assert any(l.startswith("- ‡ margin and class at the prototype's own composition") for l in md.splitlines())


def test_a_methods_table_row_with_a_matched_check_shows_section_sign_then_double_dagger():
    md, rows = _methods_table([copy.deepcopy(_fixtures()["mixed"][1])])
    assert rows[0]["Margin kJ/mol-atom"].endswith("§‡") and "†" not in rows[0]["Margin kJ/mol-atom"] and "†" not in md


def test_the_two_methods_table_notes_are_two_separate_bullets_and_absent_without_a_prototype_row():
    md, _ = _methods_table(_fixtures()["proto"])
    lines = md.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith("- § nearest_prototype"))
    assert lines[i + 1].startswith("- ‡ margin and class at the prototype's own composition (composition-matched check), not at the target.")
    assert "‡" not in lines[i] and "§" not in lines[i + 1] and len(lines[i + 1]) <= 110
    plain_md, plain_rows = _methods_table(_fixtures()["exact_noref"])
    assert "§" not in plain_md and "†" not in plain_md and "- ‡" not in plain_md and not plain_rows[0]["Margin kJ/mol-atom"].endswith(("§", "†"))


def test_a_comparison_table_magnetic_row_still_shows_the_dagger_and_no_section_sign_appears_there():
    rows = copy.deepcopy(_fixtures()["mixed"])
    rows[1].update(mag_per_atom_muB=0.9, magnetic_flag=True)
    out = raw_table(rows)
    assert out[3].split(" | ")[0].endswith("‡ †")
    assert sum("†" in line for line in out) == 2 and not any("§" in line for line in out)       # the flagged row and the footnote
    assert not any("§" in line for line in raw_table(_fixtures()["proto"]))


def test_no_wrapped_footer_line_is_longer_than_100_characters_and_continuations_are_indented_by_two_spaces():
    rows = copy.deepcopy(_fixtures()["mixed"])
    rows[1].update(mag_per_atom_muB=0.9, magnetic_flag=True)
    out = raw_table(rows)
    start = next(i for i, l in enumerate(out) if l.startswith("nearest_prototype rows:"))
    end = next(i for i, l in enumerate(out) if i > start and not (l.startswith(FOOTER_STARTS) or l.startswith("  ")))
    footer_lines = out[start:end]
    assert len(footer_lines) == 8 and all(len(l) <= 100 for l in footer_lines)
    assert sum(not l.startswith("  ") for l in footer_lines) == 3 and all(l.startswith("  ") and not l.startswith("   ") for l in footer_lines if l.startswith("  "))
    table_rows = out[:start]
    assert table_rows == reflow(out)[:start]                                  # the table rows and the header are never wrapped
    assert any(len(l) > 100 for l in table_rows)                              # (and some of them are longer than 100)


def test_wrapping_loses_nothing_the_reflowed_text_equals_the_old_unwrapped_footers():
    rows = copy.deepcopy(_fixtures()["mixed"])
    rows[1].update(mag_per_atom_muB=0.9, magnetic_flag=True)
    out = reflow(raw_table(rows))
    assert FOOTNOTE in out and out.count(FOOTNOTE) == 1
    assert 'nearest_prototype rows: different composition from the target; energy and margin are for orientation only, not a stability verdict.' in out
    assert "‡ band, margin and class refer to the prototype's own composition, not the experimental target composition." in out


def test_the_magnetic_footnote_is_wrapped_at_print_time_only_the_constant_is_the_frozen_text():
    flags = _load("display_flags")
    assert hashlib.sha256(flags.MAGNETIC_FOOTNOTE.encode("utf-8")).hexdigest() == MAGNETIC_FOOTNOTE_SHA256
    assert flags.MAGNETIC_FOOTNOTE == FOOTNOTE and "\n" not in flags.MAGNETIC_FOOTNOTE and len(flags.MAGNETIC_FOOTNOTE) == 350
    rows = copy.deepcopy(_fixtures()["exact_noref"])
    rows[0].update(mag_per_atom_muB=1.8, magnetic_flag=True)
    out = raw_table(rows)
    assert out[-4:] == [
        "† magnetic: SISSO may read differently (hypothesis, not validated). Flag = Materials Project total",
        "  magnetization per atom > 0.1 µB (display default, not a finding). In the 27 Nov calibration the",
        "  two magnetic compounds had slopes of about +10 to +12 J/mol-atom/K, the seven non-magnetic ones",
        "  averaged -1.2 (post-hoc, 2 vs 7); no correction is applied."]
    assert flags.MAGNETIC_MARK == "†"


def test_wrapping_never_splits_a_word_or_a_hyphenated_unit_such_as_mol_atom():
    wrap = _load("dft_sisso_predictor")._wrap_footer
    lines = wrap("x" * 93 + " mol-atom more words")                           # the boundary falls inside "mol-atom"
    assert lines == ["x" * 93, "  mol-atom more words"]
    assert wrap("short footer") == ["short footer"] and wrap("a " * 80)[0] == ("a " * 50).rstrip()
    assert all(len(l) <= 100 for l in wrap("word " * 60)) and all(l.startswith("  ") for l in wrap("word " * 60)[1:])


def test_the_not_available_line_is_not_wrapped_and_the_hook_is_untouched():
    assert len(UNAVAILABLE) < 100 and _load("display_flags").MAGNETIC_UNAVAILABLE_LINE == UNAVAILABLE
    _, _, rows = _compare()
    summary = hook_lines(rows)
    assert summary.count(UNAVAILABLE) == 1


def hook_lines(rows):
    hook = _load("desktop_screening_hook")
    result = {"cached": True, "run_id": 5, "formula": "Nd2Fe14B", "system": "B-FE-ND", "gate_passed": True,
              "n_survivors": 52, "n_total": 84, "prototype_filter_known": False, "rows": rows}
    return hook.format_screening_summary(result).splitlines()
