"""
Grain statistics: the same definitions are used for the ground truth of a synthetic image and (later) for any measured result,
so the two can be compared number by number.

Conventions
-----------
* Sizes in nm. ``ecd`` is the equivalent circular diameter sqrt(4 A / pi).
* Orientation ``theta`` of a grain is the direction of its major axis (second moments), in radians, measured from the +x axis
  counter-clockwise with y pointing UP (the image row axis points down, so rows are flipped before the moments are taken).
  It is an axis, not a direction: theta and theta + pi are the same.
* Alignment (working definition, for review): with weights w = 1 - minor/major (a round grain has no defined direction)
      S = | sum w exp(2 i theta) | / sum w        0 = no preferred axis, 1 = all long axes parallel
  mean axis direction = arg(sum w exp(2 i theta)) / 2; angular spread = circular standard deviation of the doubled angle
  sqrt(-2 ln S) / 2 (radians, reported in degrees). When the grains are nearly round (mean w < ``min_elongation``) the alignment
  is reported as not determined.
* Every statistic is "not determined" (None, with a reason) when there are fewer than ``min_grains`` grains.
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np

MIN_GRAINS = 30
MIN_ELONGATION = 0.1


def _wquantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    o = np.argsort(x)
    x, w = x[o], w[o]
    c = np.cumsum(w) - 0.5 * w
    c /= w.sum()
    return float(np.interp(q, c, x))


def grain_stats(
    area_nm2: np.ndarray,
    major_nm: Optional[np.ndarray] = None,
    minor_nm: Optional[np.ndarray] = None,
    theta_rad: Optional[np.ndarray] = None,
    *,
    target_nm: float = 300.0,
    window_nm: Optional[tuple[float, float]] = None,
    min_grains: int = MIN_GRAINS,
    min_elongation: float = MIN_ELONGATION,
) -> dict:
    """Summary of a set of grains. ``major_nm``, ``minor_nm`` and ``theta_rad`` are optional (shape and alignment are
    then reported as not determined)."""
    area = np.asarray(area_nm2, dtype=float)
    n = int(area.size)
    out: dict = {"n": n, "target_nm": target_nm, "window_nm": list(window_nm) if window_nm else None, "min_grains": min_grains}
    if n < min_grains:
        out["determined"] = False
        out["reason"] = f"only {n} grains (at least {min_grains} needed for a statistic)"
        return out
    out["determined"] = True
    ecd = np.sqrt(4.0 * area / math.pi)
    out.update(
        ecd_median_nm=float(np.median(ecd)),
        ecd_mean_nm=float(ecd.mean()),
        ecd_d10_nm=float(np.quantile(ecd, 0.10)),
        ecd_d90_nm=float(np.quantile(ecd, 0.90)),
        ecd_cv=float(ecd.std() / ecd.mean()),
        ecd_median_area_weighted_nm=_wquantile(ecd, area, 0.5),
        share_le_target_number=float(np.mean(ecd <= target_nm)),
        share_le_target_area=float(area[ecd <= target_nm].sum() / area.sum()),
    )
    if window_nm is not None:
        lo, hi = window_nm
        m = (ecd >= lo) & (ecd <= hi)
        out["share_in_window_number"] = float(m.mean())
        out["share_in_window_area"] = float(area[m].sum() / area.sum())
    if major_nm is None or minor_nm is None:
        out["shape_determined"] = False
        return out
    major = np.asarray(major_nm, dtype=float)
    minor = np.asarray(minor_nm, dtype=float)
    aspect = major / np.maximum(minor, 1e-9)
    w = np.clip(1.0 - minor / np.maximum(major, 1e-9), 0.0, 1.0)
    out.update(aspect_median=float(np.median(aspect)), elongation_mean=float(w.mean()), shape_determined=True)
    if theta_rad is None:
        out["alignment_determined"] = False
        return out
    if w.mean() < min_elongation:
        out["alignment_determined"] = False
        out["alignment_reason"] = f"grains nearly round (mean elongation {w.mean():.2f} < {min_elongation}): no axis defined"
        return out
    z = (w * np.exp(2j * np.asarray(theta_rad, dtype=float))).sum() / w.sum()
    s = min(float(abs(z)), 1.0)  # rounding can push |z| a hair above 1
    out.update(
        alignment_determined=True,
        alignment_S=s,
        axis_direction_deg=float(math.degrees(0.5 * np.angle(z))),
        angular_spread_deg=float(math.degrees(0.5 * math.sqrt(-2.0 * math.log(max(s, 1e-12))))),
    )
    return out
