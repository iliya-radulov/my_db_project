"""Stage 5 screening contract v2.1 (DRAFT): reference implementation.

Self-contained: no imports from stage_five/, no file or network access.
Units: kJ/mol-atom for energies, J/mol-atom/K for slopes, K for temperatures.
"""
from dataclasses import dataclass, field
from enum import Enum
import hashlib
import json
from typing import Literal, Optional, Sequence

CONTRACT_VERSION = "2.1-draft"

Route = Literal[
    "equilibrium_anneal",
    "rapid_solidification",
    "mechanical_alloying",
    "thin_film_epitaxy",
]
# thin_film_epitaxy has a kinetic ceiling but no processing window in this
# contract, so it is not part of the first campaign.
CAMPAIGN_ROUTES = ("equilibrium_anneal", "rapid_solidification", "mechanical_alloying")

DELTA_G_KIN: dict = {
    "equilibrium_anneal": 0.0,
    "rapid_solidification": 3.0,
    "mechanical_alloying": 4.0,
    "thin_film_epitaxy": 7.0,
}

SIGMA_SISSO_KJ = 3.7          # mean absolute error of the 27 Nov calibration (an error scale, not an SD)
TAU_HULL_FIDELITY_KJ = 1.0    # ~10 meV/atom (Ejeka 2026, hull-fidelity tolerance)
TAU_OFFSET_KJ = 3.0           # cross-engine offset limit (set after the calibration)
TAU_SLOPE_DRIFT_J = 8.0       # J/(mol-atom K) (set after seeing Nd2Fe14B)
TAU_DISCRIM_KJ = 1.0          # ~10 meV/atom
MIN_CONTIGUOUS_PTS = 2
MAX_SOLID_LIQUID_FRAC = 0.50
SLOPE_MIN_POINTS = 3
MECH_ALLOY_WINDOW_K = (800.0, 1100.0)
RAPID_RETENTION_WINDOW_K = (800.0, 1000.0)
BAND_COLLAPSE_KJ = 0.05

FROZEN_PARAMETER_TABLE = {
    "contract_version": CONTRACT_VERSION,
    "DELTA_G_KIN": DELTA_G_KIN,
    "SIGMA_SISSO_KJ": SIGMA_SISSO_KJ,
    "TAU_HULL_FIDELITY_KJ": TAU_HULL_FIDELITY_KJ,
    "TAU_OFFSET_KJ": TAU_OFFSET_KJ,
    "TAU_SLOPE_DRIFT_J": TAU_SLOPE_DRIFT_J,
    "TAU_DISCRIM_KJ": TAU_DISCRIM_KJ,
    "MIN_CONTIGUOUS_PTS": MIN_CONTIGUOUS_PTS,
    "MAX_SOLID_LIQUID_FRAC": MAX_SOLID_LIQUID_FRAC,
    "SLOPE_MIN_POINTS": SLOPE_MIN_POINTS,
    "MECH_ALLOY_WINDOW_K": list(MECH_ALLOY_WINDOW_K),
    "RAPID_RETENTION_WINDOW_K": list(RAPID_RETENTION_WINDOW_K),
    "BAND_COLLAPSE_KJ": BAND_COLLAPSE_KJ,
    "CAMPAIGN_ROUTES": list(CAMPAIGN_ROUTES),
}


def parameter_table_sha256() -> str:
    canonical = json.dumps(FROZEN_PARAMETER_TABLE, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class Verdict(str, Enum):
    STABLE_OUTSIDE_BAND = "stable_outside_band"
    BORDERLINE_WITHIN_BAND = "borderline_within_band"
    METASTABLE_WITHIN_WINDOW = "metastable_within_window"
    UNSTABLE_OUTSIDE_WINDOW = "unstable_outside_window"
    PROTOTYPE_INDICATIVE_ONLY = "prototype_indicative_only"
    ENSEMBLE_UNRELIABLE = "ensemble_unreliable"
    DFT_UNRELIABLE = "dft_unreliable"
    SISSO_UNAVAILABLE = "sisso_unavailable"
    NO_DFT_ENTRY = "no_dft_entry"
    NO_VALID_WINDOW = "no_valid_processing_window"


V = Verdict
VERDICT_RANK = {
    V.STABLE_OUTSIDE_BAND: 3,
    V.METASTABLE_WITHIN_WINDOW: 2,
    V.BORDERLINE_WITHIN_BAND: 1,
    V.UNSTABLE_OUTSIDE_WINDOW: 0,
}
# Confidence precedence (weakest to strongest): blocked < low_indicative < moderate < high.
CONF_RANK = {"blocked": -1, "low_indicative": 0, "moderate": 1, "high": 2}
# Flags that cap the confidence at low_indicative (non-blocking).
LOW_CONF_FLAGS = {
    "band_collapsed",
    "dft_flat_landscape",
    "hull_fidelity_unchecked",
    "hull_fidelity_missing_phase",
    "slope_unchecked",
    "offset_unchecked",
}
BLOCKING_FLAGS = {"dft_hull_fidelity_fail", "dft_offset_high", "slope_drift_anomaly"}


@dataclass(frozen=True)
class TempPoint:
    T_K: float
    p05: float                          # CALPHAD competing band (kJ/mol-atom)
    p50: float
    p95: float
    liquid_frac_med: float
    g_cand: float                       # DFT + SISSO formation Gibbs energy
    g_comp_dft: Optional[float] = None  # binary-only DFT+SISSO hull at x_eval
    ts_conf_ideal: float = 0.0          # > 0 only for disordered phases


@dataclass(frozen=True)
class GateInputs:
    g1_survival_pass: bool
    g2_lineage_pass: bool
    scope: Literal["target", "prototype_only", "proxy_only", "none"]
    sisso_available: bool = True
    # max E_hull (kJ/mol-atom) over the experimentally established binaries on the
    # three edges that are stable at low/room temperature (not high-temperature-only
    # phases) and PRESENT in the DFT database; None = no such entry
    # (audit not possible: flag, confidence capped).
    max_binary_hull_err_kj: Optional[float] = None
    # max - min across competing structure families near x_eval; None = no
    # competing family exists (not applicable).
    polymorph_spread_kj: Optional[float] = None
    # established binaries absent from the DFT database (e.g. SmFe3 in JARVIS-DFT)
    missing_equilibrium_binaries: tuple = ()


@dataclass
class TempClassification:
    T_K: float
    verdict: Verdict
    confidence: str
    d_band: float
    d_band_conf: float
    margin_med: float
    margin_rel: Optional[float]
    b_sys: Optional[float]
    flags: list = field(default_factory=list)


def signed_band_distance(g: float, p05: float, p95: float) -> float:
    if g < p05:
        return g - p05
    if g > p95:
        return g - p95
    return 0.0


def ols_slope(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    n = len(xs)
    if n < 2:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0.0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def solid_points(points: Sequence[TempPoint]) -> list:
    return sorted(
        (p for p in points if p.liquid_frac_med <= MAX_SOLID_LIQUID_FRAC),
        key=lambda p: p.T_K,
    )


def _retention_points(solid: Sequence[TempPoint]) -> list:
    lo, hi = RAPID_RETENTION_WINDOW_K
    return [p for p in solid if lo <= p.T_K <= hi and p.liquid_frac_med <= 1e-12]


def valid_points(points: Sequence[TempPoint], route: str) -> list:
    """Layer 4 temperature mask (sorted by T)."""
    if route not in CAMPAIGN_ROUTES:
        raise ValueError(f"route {route!r} has no processing window in contract {CONTRACT_VERSION}")
    solid = solid_points(points)
    if route == "equilibrium_anneal":
        return solid
    if route == "mechanical_alloying":
        lo, hi = MECH_ALLOY_WINDOW_K
        return [p for p in solid if lo <= p.T_K <= hi and p.liquid_frac_med <= 1e-12]
    # rapid_solidification: the freeze point plus the post-anneal retention window
    if not solid:
        return []
    keep = {p.T_K: p for p in _retention_points(solid)}
    keep[solid[-1].T_K] = solid[-1]
    return [keep[k] for k in sorted(keep)]


def dft_gate_flags(
    max_hull_err_kj: Optional[float],
    polymorph_spread_kj: Optional[float],
    missing_equilibrium_binaries: Sequence[str] = (),
) -> list:
    flags = []
    if max_hull_err_kj is None:
        flags.append("hull_fidelity_unchecked")
    elif max_hull_err_kj > TAU_HULL_FIDELITY_KJ:
        flags.append("dft_hull_fidelity_fail")          # blocking
    if missing_equilibrium_binaries:
        flags.append("hull_fidelity_missing_phase")     # non-blocking, caps confidence
    if polymorph_spread_kj is not None and polymorph_spread_kj < TAU_DISCRIM_KJ:
        flags.append("dft_flat_landscape")
    return flags


def candidate_flags(points: Sequence[TempPoint], valid: Sequence[TempPoint], gates: GateInputs) -> list:
    flags = dft_gate_flags(
        gates.max_binary_hull_err_kj, gates.polymorph_spread_kj, gates.missing_equilibrium_binaries
    )

    # slope: ordinary least squares of (g - p50) over ALL solid-state points
    solid = solid_points(points)
    if len(solid) >= SLOPE_MIN_POINTS:
        s = ols_slope([p.T_K for p in solid], [p.g_cand - p.p50 for p in solid])
        if s is not None and abs(1000.0 * s) > TAU_SLOPE_DRIFT_J:
            flags.append("slope_drift_anomaly")
    else:
        flags.append("slope_unchecked")

    # offset: any valid point with |b_sys| above the limit
    have_comp = [p for p in valid if p.g_comp_dft is not None]
    if not have_comp:
        flags.append("offset_unchecked")
    elif any(abs(p.g_comp_dft - p.p50) > TAU_OFFSET_KJ for p in have_comp):
        flags.append("dft_offset_high")
    return flags


def classify_point(
    pt: TempPoint,
    route: str,
    scope: str,
    cand_flags: Sequence[str],
    sigma_sisso: float = SIGMA_SISSO_KJ,
) -> TempClassification:
    flags = list(cand_flags)
    if (pt.p95 - pt.p05) < BAND_COLLAPSE_KJ:
        flags.append("band_collapsed")

    d_band = signed_band_distance(pt.g_cand, pt.p05, pt.p95)
    d_band_conf = signed_band_distance(pt.g_cand - pt.ts_conf_ideal, pt.p05, pt.p95)
    margin_med = pt.g_cand - pt.p50
    margin_rel = None if pt.g_comp_dft is None else (pt.g_cand - pt.g_comp_dft)
    b_sys = None if pt.g_comp_dft is None else (pt.g_comp_dft - pt.p50)

    dg_kin = DELTA_G_KIN[route]
    entropy_assisted = False
    if d_band < 0.0:
        verdict = V.STABLE_OUTSIDE_BAND
    elif d_band == 0.0:
        verdict = V.BORDERLINE_WITHIN_BAND
    elif d_band <= dg_kin:
        verdict = V.METASTABLE_WITHIN_WINDOW
    elif pt.ts_conf_ideal > 0.0 and d_band_conf <= dg_kin:
        verdict = V.METASTABLE_WITHIN_WINDOW
        entropy_assisted = True
        flags.append("entropy_assisted")
    else:
        verdict = V.UNSTABLE_OUTSIDE_WINDOW

    sign_agree = (margin_rel is None) or ((margin_med * margin_rel) > 0)
    if (
        scope != "target"
        or verdict == V.BORDERLINE_WITHIN_BAND
        or LOW_CONF_FLAGS & set(flags)
    ):
        conf = "low_indicative"
    elif (
        not entropy_assisted
        and sign_agree
        and (
            (verdict == V.STABLE_OUTSIDE_BAND and d_band < -sigma_sisso)
            or (verdict == V.UNSTABLE_OUTSIDE_WINDOW and d_band > dg_kin + sigma_sisso)
        )
    ):
        conf = "high"
    else:
        conf = "moderate"
    return TempClassification(pt.T_K, verdict, conf, d_band, d_band_conf,
                              margin_med, margin_rel, b_sys, flags)


def _group_verdict(group: Sequence[TempClassification], route: str, min_run: int):
    """Contiguous-window rule on one group of consecutive grid points."""
    def has_run(target: set) -> bool:
        run = 0
        for r in group:
            run = run + 1 if r.verdict in target else 0
            if run >= min_run:
                return True
        return False

    good = {V.STABLE_OUTSIDE_BAND, V.METASTABLE_WITHIN_WINDOW}
    if has_run({V.STABLE_OUTSIDE_BAND}):
        return V.STABLE_OUTSIDE_BAND, False
    if route != "equilibrium_anneal" and has_run(good):
        return V.METASTABLE_WITHIN_WINDOW, False
    if any(r.verdict in good | {V.BORDERLINE_WITHIN_BAND} for r in group):
        return V.BORDERLINE_WITHIN_BAND, any(r.verdict in good for r in group)
    return V.UNSTABLE_OUTSIDE_WINDOW, False


def _evaluate(valid, points, gates, route, flags, min_run):
    per_T = [classify_point(p, route, gates.scope, flags) for p in valid]
    good = {V.STABLE_OUTSIDE_BAND, V.METASTABLE_WITHIN_WINDOW}

    if route == "rapid_solidification":
        freeze = per_T[-1]
        ret_T = {p.T_K for p in _retention_points(solid_points(points))}
        retention = [r for r in per_T if r.T_K in ret_T]
        v_f = freeze.verdict
        v_r, narrow_r = _group_verdict(retention, route, min_run)
        v = v_f if VERDICT_RANK[v_f] <= VERDICT_RANK[v_r] else v_r
        narrow = narrow_r or (
            v == V.BORDERLINE_WITHIN_BAND and max(VERDICT_RANK[v_f], VERDICT_RANK[v_r]) >= 2
        )
    else:
        v, narrow = _group_verdict(per_T, route, min_run)

    contributing = [r for r in per_T if r.verdict in good] if v in good else per_T
    conf = min((r.confidence for r in contributing), key=lambda c: CONF_RANK[c])
    if narrow or v == V.BORDERLINE_WITHIN_BAND:
        conf = "low_indicative"

    all_flags = sorted({f for r in per_T for f in r.flags} | ({"narrow_window"} if narrow else set()))
    best = min(per_T, key=lambda r: r.d_band)
    target = V.PROTOTYPE_INDICATIVE_ONLY if gates.scope == "prototype_only" else v
    return {
        "target_verdict": target,
        "verdict_at_eval_comp": v,
        "confidence": conf,
        "flags": all_flags,
        "best_T_K": best.T_K,
        "best_d_band_kj": round(best.d_band, 3),
        "per_T": per_T,
    }


def classify_candidate(
    points: Sequence[TempPoint],
    gates: GateInputs,
    route: str = "equilibrium_anneal",
    min_contiguous_pts: int = MIN_CONTIGUOUS_PTS,
) -> dict:
    out = {"contract_version": CONTRACT_VERSION, "param_table_sha256": parameter_table_sha256()}

    # Layer 1 hard stops
    if not (gates.g1_survival_pass and gates.g2_lineage_pass):
        return {**out, "target_verdict": V.ENSEMBLE_UNRELIABLE, "confidence": "blocked"}
    if gates.scope == "none":
        return {**out, "target_verdict": V.NO_DFT_ENTRY, "confidence": "blocked"}
    if not gates.sisso_available:
        return {**out, "target_verdict": V.SISSO_UNAVAILABLE, "confidence": "blocked"}

    # Layer 4 mask
    valid = valid_points(points, route)
    if route == "rapid_solidification" and not _retention_points(solid_points(points)):
        valid = []
    if not valid:
        return {**out, "target_verdict": V.NO_VALID_WINDOW, "confidence": "blocked"}

    flags = candidate_flags(points, valid, gates)
    res = _evaluate(valid, points, gates, route, flags, min_contiguous_pts)
    blocking = sorted(BLOCKING_FLAGS & set(flags))
    if blocking:
        # Locked decision C2-1: hard block. The verdict that would have been
        # assigned without the block is kept as a diagnostic (shadow), never as a result.
        return {
            **out,
            "target_verdict": V.DFT_UNRELIABLE,
            "verdict_at_eval_comp": V.DFT_UNRELIABLE,
            "confidence": "blocked",
            "flags": sorted(set(flags) | {f for r in res["per_T"] for f in r.flags}),
            "blocking_flags": blocking,
            "best_T_K": res["best_T_K"],
            "best_d_band_kj": res["best_d_band_kj"],
            "per_T": res["per_T"],
            "shadow": {
                "verdict": res["target_verdict"],
                "verdict_at_eval_comp": res["verdict_at_eval_comp"],
                "confidence": res["confidence"],
                "note": "diagnostic only; not a result",
            },
        }
    return {**out, **res, "blocking_flags": [], "shadow": None}
