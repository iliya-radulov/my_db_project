"""Synthetic tests for the Stage 5 contract v2.1 reference implementation.

No real data. Run: python -I -m pytest test_contract_v2_1.py   (or python test_contract_v2_1.py)
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("c", os.path.join(HERE, "stage5_contract_v2_1_ref.py"))
c = importlib.util.module_from_spec(_spec)
sys.modules["c"] = c
_spec.loader.exec_module(c)
V = c.Verdict

GRID = [800, 1000, 1100, 1200, 1300, 1375, 1450, 1600]
FL = {800: 0, 1000: 0, 1100: 0, 1200: 0.1, 1300: 0.3, 1375: 0.45, 1450: 0.8, 1600: 1.0}
OPEN = c.GateInputs(True, True, "target", True, 0.2, None)   # hull audit passed, no competing family


NO_COMP = object()


def pts(g, fl=None, p05=-1.0, p50=0.0, p95=1.0, comp=-0.5, ts=0.0, grid=GRID):
    """comp: binary-only DFT+SISSO hull value (default -0.5: small offset); NO_COMP = not computed."""
    fl = fl or FL
    out = []
    for t in grid:
        gv = g[t] if isinstance(g, dict) else g
        cv = None if comp is NO_COMP else (comp[t] if isinstance(comp, dict) else comp)
        out.append(c.TempPoint(t, p05, p50, p95, fl[t], gv, cv, ts))
    return out


def test_hash_changes_with_parameters():
    h = c.parameter_table_sha256()
    assert len(h) == 64
    old = c.FROZEN_PARAMETER_TABLE["TAU_SLOPE_DRIFT_J"]
    c.FROZEN_PARAMETER_TABLE["TAU_SLOPE_DRIFT_J"] = old + 1
    try:
        assert c.parameter_table_sha256() != h
    finally:
        c.FROZEN_PARAMETER_TABLE["TAU_SLOPE_DRIFT_J"] = old
    assert c.parameter_table_sha256() == h


def test_layer1_stops():
    p = pts(-5)
    assert c.classify_candidate(p, c.GateInputs(False, True, "target"))["target_verdict"] == V.ENSEMBLE_UNRELIABLE
    assert c.classify_candidate(p, c.GateInputs(True, False, "target"))["target_verdict"] == V.ENSEMBLE_UNRELIABLE
    assert c.classify_candidate(p, c.GateInputs(True, True, "none"))["target_verdict"] == V.NO_DFT_ENTRY
    assert c.classify_candidate(p, c.GateInputs(True, True, "target", False))["target_verdict"] == V.SISSO_UNAVAILABLE


def test_equilibrium_stable_high_and_liquid_points_excluded():
    r = c.classify_candidate(pts(-5), OPEN)
    assert r["target_verdict"] == V.STABLE_OUTSIDE_BAND
    assert r["confidence"] == "high"
    assert [x.T_K for x in r["per_T"]] == [800, 1000, 1100, 1200, 1300, 1375]


def test_all_liquid_gives_no_window():
    r = c.classify_candidate(pts(-5, fl={t: 0.9 for t in GRID}), OPEN)
    assert r["target_verdict"] == V.NO_VALID_WINDOW and r["confidence"] == "blocked"


def test_isolated_point_is_borderline_and_narrow():
    g = {t: 0.0 for t in GRID}
    g[800] = -3.0
    r = c.classify_candidate(pts(g), OPEN)
    assert r["target_verdict"] == V.BORDERLINE_WITHIN_BAND
    assert "narrow_window" in r["flags"] and r["confidence"] == "low_indicative"


def test_confidence_is_weakest_contributing_point_not_best():
    g = {t: -2.0 for t in GRID}
    g[800] = -5.0                       # d_band -4 < -3.7: this point alone would be "high"
    r = c.classify_candidate(pts(g), OPEN)
    assert r["target_verdict"] == V.STABLE_OUTSIDE_BAND
    assert r["confidence"] == "moderate"
    assert r["best_d_band_kj"] == -4.0


def test_mechanical_alloying_window():
    # points outside 800-1100 K are ignored, even when solid
    assert c.classify_candidate(
        pts(-3, fl={t: 0 for t in GRID}, grid=[1200, 1300]), OPEN, "mechanical_alloying"
    )["target_verdict"] == V.NO_VALID_WINDOW
    g = {t: 3.0 for t in GRID}          # d_band 2 <= 4: metastable within window
    r = c.classify_candidate(pts(g, fl={t: 0 for t in GRID}), OPEN, "mechanical_alloying")
    assert r["target_verdict"] == V.METASTABLE_WITHIN_WINDOW
    assert [x.T_K for x in r["per_T"]] == [800, 1000, 1100]
    assert r["confidence"] == "moderate"


def test_equilibrium_never_metastable():
    r = c.classify_candidate(pts(3.0), OPEN)      # above p95 by 2, kinetic ceiling 0
    assert r["target_verdict"] == V.UNSTABLE_OUTSIDE_WINDOW


def test_rapid_solidification_freeze_and_retention():
    g = {t: -3.0 for t in GRID}
    g[1375] = 1.5                       # freeze point: d_band 0.5 <= 3 -> metastable
    r = c.classify_candidate(pts(g), OPEN, "rapid_solidification")
    assert r["target_verdict"] == V.METASTABLE_WITHIN_WINDOW
    assert [x.T_K for x in r["per_T"]] == [800, 1000, 1375]
    assert r["blocking_flags"] == []


def test_rapid_unstable_freeze_is_blocked_by_slope_and_shadow_is_kept():
    g = {t: -3.0 for t in GRID}
    g[1375] = 6.0                       # d_band 5 > 3: unstable at freeze; steep margin slope
    r = c.classify_candidate(pts(g), OPEN, "rapid_solidification")
    assert r["target_verdict"] == V.DFT_UNRELIABLE and r["confidence"] == "blocked"
    assert "slope_drift_anomaly" in r["blocking_flags"]
    assert r["shadow"]["verdict"] == V.UNSTABLE_OUTSIDE_WINDOW
    assert r["shadow"]["note"].startswith("diagnostic")


def test_slope_uses_ols_over_all_solid_points():
    # +10 J/K ramp over 800-1375 K: blocked; same ramp at 3 J/K: passes
    steep = {t: -6.0 + 0.010 * (t - 800) for t in GRID}
    mild = {t: -6.0 + 0.003 * (t - 800) for t in GRID}
    assert "slope_drift_anomaly" in c.classify_candidate(pts(steep), OPEN)["blocking_flags"]
    assert c.classify_candidate(pts(mild), OPEN)["blocking_flags"] == []


def test_slope_unchecked_caps_confidence():
    r = c.classify_candidate(pts(-5, grid=[800, 1000]), OPEN)
    assert r["target_verdict"] == V.STABLE_OUTSIDE_BAND
    assert "slope_unchecked" in r["flags"] and r["confidence"] == "low_indicative"


def test_offset_blocks_on_any_valid_point():
    comp = {t: -1.0 for t in GRID}
    comp[1100] = 4.0                    # b_sys = 4 > 3 at one temperature
    r = c.classify_candidate(pts(-5, comp=comp), OPEN)
    assert r["target_verdict"] == V.DFT_UNRELIABLE and "dft_offset_high" in r["blocking_flags"]
    assert r["shadow"]["verdict"] == V.STABLE_OUTSIDE_BAND


def test_offset_unchecked_without_binary_hull():
    r = c.classify_candidate(pts(-5, comp=NO_COMP), OPEN)
    assert "offset_unchecked" in r["flags"]
    assert r["confidence"] == "low_indicative"


def test_hull_audit_missing_is_not_a_pass():
    gates = c.GateInputs(True, True, "target", True, None, None)
    r = c.classify_candidate(pts(-5, comp=-1.0), gates)
    assert "hull_fidelity_unchecked" in r["flags"] and r["confidence"] == "low_indicative"


def test_entropy_assisted_caps_at_moderate():
    r = c.classify_candidate(pts(6.0, ts=3.0, comp=1.0), OPEN, "rapid_solidification")
    assert r["target_verdict"] == V.METASTABLE_WITHIN_WINDOW
    assert "entropy_assisted" in r["flags"] and r["confidence"] == "moderate"


def test_band_collapsed_and_scope():
    assert c.classify_candidate(pts(-5, p05=-0.01, p95=0.01, comp=-1.0), OPEN)["confidence"] == "low_indicative"
    gates = c.GateInputs(True, True, "prototype_only", True, 0.2, None)
    r = c.classify_candidate(pts(-5, comp=-1.0), gates)
    assert r["target_verdict"] == V.PROTOTYPE_INDICATIVE_ONLY
    assert r["verdict_at_eval_comp"] == V.STABLE_OUTSIDE_BAND and r["confidence"] == "low_indicative"


def test_rapid_freeze_point_is_a_single_point_no_contiguity_with_retention():
    r = c.classify_candidate(pts(-3.0), OPEN, "rapid_solidification")
    assert [x.T_K for x in r["per_T"]] == [800, 1000, 1375]
    assert r["target_verdict"] == V.STABLE_OUTSIDE_BAND   # 1000 K and 1375 K are not "consecutive"


def test_rapid_retention_needs_both_points():
    fl = dict(FL)
    fl[1000] = 0.2                       # solid but not f_L = 0: only 800 K is a retention point
    r = c.classify_candidate(pts(-3.0, fl=fl), OPEN, "rapid_solidification")
    assert [x.T_K for x in r["per_T"]] == [800, 1375]
    assert r["target_verdict"] == V.BORDERLINE_WITHIN_BAND
    assert "narrow_window" in r["flags"] and r["confidence"] == "low_indicative"
    fl[800] = 0.2                        # no retention point at all
    assert c.classify_candidate(pts(-3.0, fl=fl), OPEN, "rapid_solidification")["target_verdict"] == V.NO_VALID_WINDOW


def test_verdict_and_confidence_order():
    assert c.VERDICT_RANK[V.STABLE_OUTSIDE_BAND] > c.VERDICT_RANK[V.METASTABLE_WITHIN_WINDOW] \
        > c.VERDICT_RANK[V.BORDERLINE_WITHIN_BAND] > c.VERDICT_RANK[V.UNSTABLE_OUTSIDE_WINDOW]
    assert c.CONF_RANK["blocked"] < c.CONF_RANK["low_indicative"] < c.CONF_RANK["moderate"] < c.CONF_RANK["high"]


def test_missing_equilibrium_binary_is_non_blocking_and_caps_confidence():
    gates = c.GateInputs(True, True, "target", True, 0.2, None, ("SmFe3",))   # present entries pass
    r = c.classify_candidate(pts(-5), gates)
    assert r["target_verdict"] == V.STABLE_OUTSIDE_BAND
    assert "hull_fidelity_missing_phase" in r["flags"] and r["confidence"] == "low_indicative"
    # a failing present entry still blocks
    bad = c.GateInputs(True, True, "target", True, 2.0, None, ("SmFe3",))
    assert c.classify_candidate(pts(-5), bad)["target_verdict"] == V.DFT_UNRELIABLE
    # nothing present at all: not a pass
    none = c.GateInputs(True, True, "target", True, None, None, ("SmFe3", "SmFe2", "Sm2Fe17"))
    assert "hull_fidelity_unchecked" in c.classify_candidate(pts(-5), none)["flags"]


def test_thin_film_has_no_window():
    try:
        c.classify_candidate(pts(-5), OPEN, "thin_film_epitaxy")
    except ValueError:
        return
    raise AssertionError("thin_film_epitaxy must raise")


def test_ejeka_2026_gate_replay():
    """Acceptance test C2: numbers from Ejeka (2026) Tables III and V, meV/atom -> kJ/mol-atom."""
    kj = 0.096485
    table = {  # max E_hull of Sm2Fe17 / SmFe2 (equilibrium compounds), spread across 3 phases
        "MP": (max(22.9, 22.8), 4.4),
        "OQMD": (max(20.0, 23.0), 3.9),
        "Alexandria": (max(19.4, 22.9), 3.8),
        "JARVIS": (max(51.9, 1.2), 208.9),
    }
    for name, (hull, spread) in table.items():
        missing = ("SmFe3",) if name == "JARVIS" else ()      # Table III: JARVIS-DFT has no SmFe3 entry
        flags = c.dft_gate_flags(hull * kj, spread * kj, missing)
        assert "dft_hull_fidelity_fail" in flags, name
        assert ("dft_flat_landscape" in flags) == (name != "JARVIS"), name
        assert ("hull_fidelity_missing_phase" in flags) == (name == "JARVIS"), name


def test_v1_1_overlay_numbers():
    """LaFe9Si4 at 800 K (Stage 5 note v1.1, Table 3): d_band = g - p05 = -2.62."""
    assert round(c.signed_band_distance(-37.68, -35.06, -31.21), 2) == -2.62


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(n, "tests passed; param hash", c.parameter_table_sha256())
