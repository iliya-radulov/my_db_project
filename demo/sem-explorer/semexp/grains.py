"""
Grain-by-grain measurement of platelets on a fracture surface: the operator marks each platelet from tip to tip.

The line modes of ``thickness.py`` measure intercepts along or across the platelets. A line along the mean axis meets a platelet at
some offset from its own axis and at an angle, so the intercept is shorter than the platelet (0.56 to 0.71 of it in the model, see
the README), and its shares at or below a size are not the shares of platelets. This module measures the platelets themselves.

Design (stereology, point sampling)
-----------------------------------
1. ``sample_points``: points on a **stratified random grid** (the operator does not choose which platelets are measured; the seed is
   stored). A uniform random point lies in a platelet with a probability proportional to the platelet's **area**.
2. For the platelet under each point the operator marks the two **tips** (length = distance between the marks, along the
   platelet's own axis, not along the mean axis) and the two **sides** (thickness = distance between the marks projected on the
   normal to the length segment). A platelet that is cut by the frame, or whose ends cannot be seen, is **skipped** and the reason
   recorded. Nothing is proposed or measured automatically.
3. ``summarize``: the **share of platelets at or below the target by area** is the plain fraction of the measured points (area
   weighting comes from the sampling); the **share by number** weights each point by 1 / area, with the area estimated from the
   marks as pi/4 * length * thickness (ellipse). Medians likewise. 90 % intervals come from a bootstrap over points. The number
   share needs the thickness marks and rests on few points when the weights vary: an effective sample size is checked.

Targets of the estimates: the **complete** platelets of the frame (those cut by the frame are skipped, which conditions the sample on
completeness). Lengths are in nm; image coordinates are (x, y) of the array (x to the right, y downwards).
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from .stats import _wquantile
from .thickness import file_sha256, save_record  # noqa: F401  (re-exported: the record is stored in the same way)

TOOL_VERSION = "0.1.0"
RECORD_SCHEMA = "sem-grain-record/1"
MIN_MEASURED = 60          # fewer measured platelets: the result is preliminary
SKIP_WARN_SHARE = 0.25     # more skipped points than this share of the points done: warning
MIN_DONE_FOR_SKIP_WARN = 10
MIN_THICKNESS_PX = 6.0     # measured median thickness (by area) below this many pixels: platelets under about 3 px cannot be marked and are skipped, so the
                           # measured platelets are biased towards thick ones (on the development images the measured median is 4.2 px when the true one is 3.2 px)
MIN_LENGTH_PX = 8.0
MIN_EFFECTIVE_N = 30.0     # effective sample size of the 1/area weights below which the share by number is flagged
ELLIPSE = math.pi / 4.0
SKIP_REASONS = ("cut by the frame", "ends not visible", "other")


def sample_points(shape: tuple, pixel_nm: float, n: int = 100, seed: int = 0, margin_px: int = 10) -> list:
    """n points on a stratified random grid (one random point in each of n grid cells chosen at random). Each point is
    {id, x, y, origin: 'sampling', status: 'open', length_ends: None, thickness_ends: None, skip_reason: None}."""
    h, w = shape[:2]
    rng = np.random.default_rng(seed)
    rows = max(1, int(math.ceil(math.sqrt(n * h / w))))
    cols = max(1, int(math.ceil(n / rows)))
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    rng.shuffle(cells)
    pts = []
    for r, c in cells[:n]:
        x = margin_px + (c + rng.random()) * ((w - 2 * margin_px) / cols)
        y = margin_px + (r + rng.random()) * ((h - 2 * margin_px) / rows)
        pts.append({"id": len(pts) + 1, "x": float(x), "y": float(y), "origin": "sampling", "status": "open",
                    "length_ends": None, "thickness_ends": None, "skip_reason": None})
    return pts


def point_values(pt: dict, pixel_nm: float) -> dict:
    """Length and thickness (nm) of one point from the operator's marks. length = distance between the two tips; thickness = the
    distance between the two sides projected on the normal to the length segment (None when the sides were not marked)."""
    out = {"id": pt.get("id"), "status": pt.get("status", "open"), "length_nm": None, "thickness_nm": None}
    le = pt.get("length_ends")
    if out["status"] == "measured" and le:
        (ax, ay), (bx, by) = le
        d = math.hypot(bx - ax, by - ay)
        out["length_nm"] = d * float(pixel_nm)
        te = pt.get("thickness_ends")
        if te and d > 0:
            (cx, cy), (ex, ey) = te
            nx, ny = -(by - ay) / d, (bx - ax) / d
            out["thickness_nm"] = abs((ex - cx) * nx + (ey - cy) * ny) * float(pixel_nm)
    return out


def _wshare(L: np.ndarray, W: np.ndarray, target: float) -> np.ndarray:
    """Weighted share of L <= target for each row of resampled L and W."""
    return (W * (L <= target)).sum(-1) / np.maximum(W.sum(-1), 1e-300)


def summarize_values(values: Sequence[dict], target_nm: float = 300.0, n_boot: int = 2000, seed: int = 0, pixel_nm: Optional[float] = None) -> dict:
    """Statistics of the measured platelets. ``values``: dicts {status: 'measured'|'skipped'|'open', length_nm, thickness_nm}.
    Area share and area-weighted median come directly from the (area-proportional) sample; the number share and number-weighted
    median weight each platelet by 1 / (pi/4 * length * thickness)."""
    done = [v for v in values if v["status"] in ("measured", "skipped")]
    meas = [v for v in values if v["status"] == "measured" and v.get("length_nm") and v["length_nm"] > 0]
    skipped = [v for v in values if v["status"] == "skipped"]
    out = {"n_points": len(values), "n_done": len(done), "n_measured": len(meas), "n_skipped": len(skipped), "target_nm": target_nm,
           "skip_share": (len(skipped) / len(done)) if done else 0.0,
           "status": "sufficient" if len(meas) >= MIN_MEASURED else "preliminary"}
    if out["skip_share"] > SKIP_WARN_SHARE and len(done) >= MIN_DONE_FOR_SKIP_WARN:
        out["skip_warning"] = (f"{len(skipped)} of {len(done)} points were skipped (cut by the frame or ends not visible): the result describes only the "
                               "platelets that could be measured, which are not a random sample of all platelets")
    if not meas:
        return out
    L = np.array([v["length_nm"] for v in meas], dtype=float)
    T = np.array([v["thickness_nm"] if v.get("thickness_nm") else np.nan for v in meas], dtype=float)
    has_t = np.isfinite(T) & (T > 0)
    n = len(L)
    out.update(share_by_area=float(np.mean(L <= target_nm)), median_length_area_nm=float(np.median(L)), mean_length_area_nm=float(L.mean()),
               d10_length_area_nm=float(np.quantile(L, 0.1)), d90_length_area_nm=float(np.quantile(L, 0.9)), n_with_thickness=int(has_t.sum()))
    W = np.zeros(n)
    if has_t.sum() >= 2:
        W[has_t] = 1.0 / (ELLIPSE * L[has_t] * T[has_t])
        w = W[has_t]
        out.update(share_by_number=float(np.sum(w * (L[has_t] <= target_nm)) / w.sum()), median_length_number_nm=float(_wquantile(L[has_t], w, 0.5)),
                   median_thickness_area_nm=float(np.median(T[has_t])), median_thickness_number_nm=float(_wquantile(T[has_t], w, 0.5)),
                   median_aspect_area=float(np.median(L[has_t] / T[has_t])), effective_n_number=float(w.sum() ** 2 / np.sum(w**2)))
        if out["effective_n_number"] < MIN_EFFECTIVE_N:
            out["number_warning"] = (f"the share by number rests on few points (effective sample size {out['effective_n_number']:.0f}): "
                                     "mark the thickness of more platelets")
    if n >= 2 and n_boot > 0:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, n, (n_boot, n))
        Lr = L[idx]
        q = lambda a: [float(np.quantile(a, 0.05)), float(np.quantile(a, 0.95))]
        out["share_by_area_ci90"] = q((Lr <= target_nm).mean(1))
        out["median_length_area_ci90_nm"] = q(np.median(Lr, axis=1))
        if has_t.sum() >= 2:
            Wr = W[idx]
            out["share_by_number_ci90"] = q(_wshare(Lr, Wr, target_nm))
            med = []
            for i in range(n_boot):
                m = Wr[i] > 0
                med.append(_wquantile(Lr[i][m], Wr[i][m], 0.5) if m.sum() >= 1 else np.nan)
            out["median_length_number_ci90_nm"] = q(np.array(med)[np.isfinite(med)])
    edges = np.array([100, 150, 200, 250, 300, 350, 400, 500, 750, 1000, 1500, 1e9], dtype=float)
    cnt, _ = np.histogram(L, bins=np.r_[0, edges])
    out["histogram"] = {"bin_edges_nm": [0] + [float(e) for e in edges[:-1]] + [None], "counts": [int(c) for c in cnt],
                        "note": "lengths of the measured points (area-proportional sample)"}
    if pixel_nm:
        mlp = out["median_length_area_nm"] / float(pixel_nm)
        out["median_length_px"] = mlp
        warn = []
        if mlp < MIN_LENGTH_PX:
            warn.append(f"the median length is only {mlp:.1f} pixels")
        if "median_thickness_area_nm" in out:
            mtp = out["median_thickness_area_nm"] / float(pixel_nm)
            out["median_thickness_px"] = mtp
            if mtp < MIN_THICKNESS_PX:
                warn.append(f"the median thickness of the measured platelets is only {mtp:.1f} pixels")
        if warn:
            out["resolution_warning"] = ("; ".join(warn) + ": platelets thinner than about 3 pixels cannot be marked and are skipped, so the measured ones are biased towards "
                                         "thick (and long) platelets and the shares towards too low; use a finer pixel size")
    return out


def summarize(points: Sequence[dict], pixel_nm: float, target_nm: float = 300.0, n_boot: int = 2000, seed: int = 0) -> dict:
    return summarize_values([point_values(p, pixel_nm) for p in points], target_nm, n_boot, seed, pixel_nm)


def make_record(*, image_path, image_shape, crop_rows, pixel_nm, pixel_source, pixel_kind, pixel_overridden, axis_deg_suggested,
                settings: dict, points: list, operator: str, target_nm: float) -> dict:
    """The record of a session: image hash, pixel size and its source, every point with its marks, the operator, the settings."""
    return {
        "schema": RECORD_SCHEMA, "tool_version": TOOL_VERSION, "mode": "grains", "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "operator": operator,
        "image": {"file": Path(image_path).name, "sha256": file_sha256(image_path), "height": int(image_shape[0]), "width": int(image_shape[1]), "crop_rows": int(crop_rows)},
        "pixel": {"nm": float(pixel_nm), "source": pixel_source, "kind": pixel_kind, "overridden_by_operator": bool(pixel_overridden)},
        "orientation": {"axis_deg_suggested": axis_deg_suggested},
        "settings": settings,
        "points": points,
        "summary": summarize(points, pixel_nm, target_nm),
        "note": ("each point: the platelet under it, marked tip to tip (length) and side to side (thickness) by the operator; skipped points carry the reason; "
                 "the area share is the fraction of measured points, the number share weights each platelet by 1 / (pi/4 * length * thickness); "
                 "a projection on a surface of unknown tilt"),
    }
