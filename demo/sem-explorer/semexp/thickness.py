"""
Operator-confirmed apparent thickness of platelets on a fracture surface.

Automatic thickness measurement on fracture surfaces is not reliable (see ``fracture.py`` and
``results/fracture_thickness_experiment.txt``). This module is the computation core of an **interactive** tool in which the operator
decides which edges are platelet edges:

1. ``sampling_lines``: lines across the platelets (perpendicular to the measured axis) on a **stratified random grid**, so that the
   regions to be measured are not chosen by the operator (no selection bias); the seed is stored.
2. ``sample_line`` / ``candidate_edges``: the intensity profile along a line, averaged over a small width along the platelets, and
   **proposed** edges (peaks of the detail of the profile); they are proposals only.
3. The operator confirms, removes and adds edges. ``chords_from_edges``: the distances between neighbouring confirmed edges along a
   line are the chords (the apparent thickness: a projection on a surface of unknown tilt).
4. ``summarize``: the distribution of the confirmed chords (median, mean, D10/D90, share at or below the target) with a bootstrap
   interval that resamples **lines** (the chords of one line are not independent), and an honest status: "preliminary" until there
   are enough lines and chords. A line of finite length only contains the chords that fit inside it, so short chords are
   over-represented (a chord of length l is inside a randomly placed line of length L with probability proportional to L - l). The
   numbers are therefore **edge-corrected**: each chord is weighted by 1 / (L - l) (``MIN_WINDOW_FRACTION`` limits the weight of
   chords that take up most of the line); the plain, unweighted numbers are stored beside them.
5. ``make_record`` / ``save_record``: everything is stored (image hash, pixel size and its source, the lines, the candidates, the
   confirmed edges, the operator, the settings) so that the result can be reproduced and audited.

Two directions (``mode``): **across** the platelets (perpendicular to the measured axis: the apparent thickness) and **along** them
(parallel to the axis: the apparent length, the dimension the 300 nm target of hot-deformed magnets refers to). The same workflow,
statistics and record serve both.

Two shares at or below the target are given: **by number** (every chord counts once) and **by length** (chords count in proportion to
their length: the fraction of the line that lies in chords at or below the target). They are line-based proxies for the share of
grains by number and by area, not the same thing: a random line meets a platelet with a probability that grows with its extent
across the line.

Lengths are in nm along the lines; pixel coordinates are (x, y) of the image array (x to the right, y downwards).
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from scipy import ndimage as ndi
from scipy.signal import find_peaks

from .stats import _wquantile

TOOL_VERSION = "0.3.0"
RECORD_SCHEMA = "sem-thickness-record/1"
MIN_LINES = 8          # fewer lines: the result is preliminary
MIN_CHORDS = 30        # fewer chords: the result is preliminary
MIN_WINDOW_FRACTION = 0.2   # edge correction: a chord longer than 80 % of its line is weighted as if it were 80 % long
RESOLUTION_WARN_PX = 6.0    # a median chord of fewer pixels than this: edges closer than about 3 px cannot be told apart, the numbers are biased upward
MODES = ("along", "across")


def mode_defaults(mode: str, pixel_nm: float) -> dict:
    """Default line length and profile width. Across the platelets the profile is averaged over 7 px along them (the structure does
    not change in that direction). Along them the averaging runs across the platelets, which are staggered, so it stays narrow
    (about 25 nm) or the ends of the platelets are washed out."""
    if mode == "across":
        return {"length_nm": 1500.0, "width_px": 7}
    return {"length_nm": 2400.0, "width_px": int(min(7, max(1, round(25.0 / float(pixel_nm)))))}


# --------------------------------------------------------------------------------------------------
# lines and profiles
# --------------------------------------------------------------------------------------------------
def sample_line(img: np.ndarray, p0: Sequence[float], p1: Sequence[float], pixel_nm: float, width_px: float = 7.0, step_px: float = 0.5) -> tuple:
    """Profile along the segment p0 -> p1: (s_nm, values). Averaged over ``width_px`` samples across the line (along the platelets)."""
    x0, y0 = float(p0[0]), float(p0[1])
    x1, y1 = float(p1[0]), float(p1[1])
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 2.0:
        raise ValueError("the line is too short")
    n = int(length / step_px) + 1
    t = np.linspace(0.0, 1.0, n)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    k = max(1, int(round(width_px)))
    offs = np.linspace(-(k - 1) / 2.0, (k - 1) / 2.0, k)
    xs = x0 + t * dx
    ys = y0 + t * dy
    vals = np.zeros(n)
    for o in offs:
        vals += ndi.map_coordinates(img.astype(np.float32), [ys + o * ny, xs + o * nx], order=1, mode="nearest")
    return t * length * pixel_nm, vals / k


def candidate_edges(s_nm: np.ndarray, values: np.ndarray, smooth_nm: float = 12.0, prominence: float = 2.0, min_gap_nm: float = 20.0) -> tuple:
    """Proposed platelet edges along a profile: peaks of the detail (profile minus a slow baseline). Returns (positions_nm, strengths)
    where the strength is the prominence in units of the noise (MAD) of the detail."""
    step = float(s_nm[1] - s_nm[0])
    sg = max(1.0, smooth_nm / step)
    sm = ndi.gaussian_filter1d(values, sg)
    base = ndi.gaussian_filter1d(values, 3.0 * sg + 2.0)
    det = sm - base
    mad = 1.4826 * np.median(np.abs(det - np.median(det))) + 1e-9
    pk, pr = find_peaks(det, prominence=prominence * mad, distance=max(1, int(min_gap_nm / step)))
    return s_nm[pk], pr["prominences"] / mad


def chords_from_edges(edges_nm: Sequence[float]) -> np.ndarray:
    """Distances between neighbouring edges (nm) along one line."""
    e = np.sort(np.asarray(list(edges_nm), dtype=float))
    return np.diff(e) if len(e) >= 2 else np.array([])


def autocrop_databar(a8: np.ndarray) -> int:
    """Number of image rows above a databar at the bottom (the largest jump of the row mean in the bottom fifth), else all rows."""
    rm = a8.astype(float).mean(1)
    lo = int(len(rm) * 0.8)
    d = np.abs(np.diff(rm[lo:]))
    return lo + int(d.argmax()) + 1 if len(d) and d.max() > 25 else len(rm)


def sampling_lines(shape: tuple, pixel_nm: float, axis_deg: float, n: int = 16, length_nm: float = 1500.0, seed: int = 0, margin_px: int = 10,
                   mode: str = "across") -> list:
    """n lines on a stratified random grid. ``axis_deg``: platelet axis from +x counter-clockwise with y up (the convention of
    ``fracture.py``); the lines run perpendicular to it (``mode`` 'across': the thickness) or parallel to it ('along': the length).
    Each line is {id, p0, p1, origin: 'sampling'}."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    h, w = shape[:2]
    rng = np.random.default_rng(seed)
    a = math.radians(axis_deg)
    # image coordinates (x right, y down): the platelet axis is (cos a, -sin a), the normal to the platelets (sin a, cos a)
    nx, ny = (math.sin(a), math.cos(a)) if mode == "across" else (math.cos(a), -math.sin(a))
    min_len_nm = 150.0 if mode == "across" else 600.0   # a line must hold several platelets
    half = 0.5 * length_nm / pixel_nm
    rows = int(math.ceil(math.sqrt(n * h / w)))
    cols = int(math.ceil(n / rows))
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    rng.shuffle(cells)
    lines = []
    for r, c in cells[:n]:
        cx = (c + rng.random()) * (w / cols)
        cy = (r + rng.random()) * (h / rows)
        # shorten the line symmetrically so that it stays inside the frame
        t = half
        for sign in (1, -1):
            for tt in np.linspace(0, half, 200):
                x, y = cx + sign * tt * nx, cy + sign * tt * ny
                if not (margin_px <= x <= w - 1 - margin_px and margin_px <= y <= h - 1 - margin_px):
                    t = min(t, max(tt - 1.0, 0.0))
                    break
        if t * pixel_nm < min_len_nm:     # too short to contain several platelets: move the centre inwards
            cx, cy = w / 2.0 + (cx - w / 2.0) * 0.5, h / 2.0 + (cy - h / 2.0) * 0.5
            t = min(half, 0.45 * min(w, h))
        lines.append({"id": len(lines) + 1, "p0": [cx - t * nx, cy - t * ny], "p1": [cx + t * nx, cy + t * ny], "origin": "sampling"})
    return lines


# --------------------------------------------------------------------------------------------------
# summary
# --------------------------------------------------------------------------------------------------
def line_length_nm(line: dict, pixel_nm: float) -> float:
    """Length of a line {p0, p1} in nm."""
    (x0, y0), (x1, y1) = line["p0"], line["p1"]
    return math.hypot(x1 - x0, y1 - y0) * float(pixel_nm)


def edge_weights(chords, line_length: float) -> np.ndarray:
    """Weight 1 / (L - l) of chords of one line of length L (nm): the chance that a randomly placed line contains a chord of length l
    in full is proportional to L - l. Limited at ``MIN_WINDOW_FRACTION`` * L so that one very long chord cannot dominate."""
    c = np.asarray(chords, dtype=float)
    return 1.0 / np.maximum(float(line_length) - c, MIN_WINDOW_FRACTION * float(line_length))


def _share_by_length(x: np.ndarray, w: np.ndarray, target_nm: float) -> float:
    """Fraction of the (weighted) line length that lies in chords at or below the target."""
    m = x <= target_nm
    return float(np.sum(w[m] * x[m]) / np.sum(w * x))


def _wstats(x: np.ndarray, w: np.ndarray, target_nm: float) -> tuple:
    return (float(_wquantile(x, w, 0.5)), float(np.sum(w * x) / np.sum(w)), float(_wquantile(x, w, 0.1)), float(_wquantile(x, w, 0.9)),
            float(np.sum(w[x <= target_nm]) / np.sum(w)), _share_by_length(x, w, target_nm))


def summarize(chords_by_line: Sequence[Sequence[float]], target_nm: float = 300.0, n_boot: int = 2000, seed: int = 0,
              line_lengths_nm: Optional[Sequence[float]] = None, pixel_nm: Optional[float] = None) -> dict:
    """Distribution of the confirmed chords with a bootstrap interval that resamples lines. 'preliminary' until MIN_LINES lines with
    chords and MIN_CHORDS chords exist. With ``line_lengths_nm`` (one per entry of ``chords_by_line``, nm) the numbers are edge-corrected
    (weights 1 / (L - l), see the module text) and the plain numbers are given as ``unweighted``; without them they are plain.
    ``share_le_target`` is by number of chords, ``share_le_target_by_length`` by length. With ``pixel_nm`` the median chord in pixels is
    given and a warning is added when it is below ``RESOLUTION_WARN_PX``."""
    lens = [None] * len(chords_by_line) if line_lengths_nm is None else list(line_lengths_nm)
    if len(lens) != len(chords_by_line):
        raise ValueError("line_lengths_nm must have one entry per line")
    kept = [(np.asarray(c, dtype=float), L) for c, L in zip(chords_by_line, lens) if len(c) > 0]
    xs = [c for c, _ in kept]
    ws = [np.ones_like(c) if L is None else edge_weights(c, L) for c, L in kept]
    corrected = line_lengths_nm is not None
    allx = np.concatenate(xs) if xs else np.array([])
    allw = np.concatenate(ws) if ws else np.array([])
    out = {"n_lines": len(xs), "n_chords": int(len(allx)), "target_nm": target_nm, "estimator": "edge-corrected" if corrected else "plain",
           "status": "preliminary" if (len(xs) < MIN_LINES or len(allx) < MIN_CHORDS) else "sufficient"}
    if len(allx) == 0:
        return out
    med, mean, d10, d90, share, share_len = _wstats(allx, allw, target_nm)
    out.update(median_nm=med, mean_nm=mean, d10_nm=d10, d90_nm=d90, share_le_target=share, share_le_target_by_length=share_len)
    if pixel_nm:
        out["median_px"] = med / float(pixel_nm)
        if out["median_px"] < RESOLUTION_WARN_PX:
            out["resolution_warning"] = (f"the median chord is only {out['median_px']:.1f} pixels: edges closer than about 3 pixels cannot be told apart, "
                                         "so short chords are lost and the numbers are biased upward; use a finer pixel size")
    if corrected:
        out["unweighted"] = {"median_nm": float(np.median(allx)), "mean_nm": float(allx.mean()), "share_le_target": float(np.mean(allx <= target_nm)),
                             "share_le_target_by_length": float(allx[allx <= target_nm].sum() / allx.sum())}
    if len(xs) >= 2 and n_boot > 0:
        rng = np.random.default_rng(seed)
        bm, bs, bl = [], [], []
        for _ in range(n_boot):
            pick = rng.integers(0, len(xs), len(xs))
            x = np.concatenate([xs[i] for i in pick])
            w = np.concatenate([ws[i] for i in pick])
            if len(x) == 0:
                continue
            bm.append(_wquantile(x, w, 0.5))
            bs.append(np.sum(w[x <= target_nm]) / np.sum(w))
            bl.append(_share_by_length(x, w, target_nm))
        out["median_ci90_nm"] = [float(np.quantile(bm, 0.05)), float(np.quantile(bm, 0.95))]
        out["share_ci90"] = [float(np.quantile(bs, 0.05)), float(np.quantile(bs, 0.95))]
        out["share_by_length_ci90"] = [float(np.quantile(bl, 0.05)), float(np.quantile(bl, 0.95))]
    edges = np.array([25, 50, 75, 100, 150, 200, 250, 300, 400, 500, 750, 1000, 1e9], dtype=float)
    cnt, _ = np.histogram(allx, bins=np.r_[0, edges])
    out["histogram"] = {"bin_edges_nm": [0] + [float(e) for e in edges[:-1]] + [None], "counts": [int(x) for x in cnt],
                        "note": "raw counts of the confirmed chords (not edge-corrected)"}
    return out


def review_stats(lines: Sequence[dict], warn_share: float = 0.8, min_lines: int = 3) -> dict:
    """How many of the finished lines were accepted unchanged ('accepted_all', no later edit) rather than reviewed. If most were, the
    numbers are essentially the automatic proposals, which are not reliable on fracture surfaces: a warning is raised."""
    done = [l for l in lines if l.get("done")]
    unchanged = [l for l in done if l.get("review") == "accepted_all"]
    share = len(unchanged) / len(done) if done else 0.0
    out = {"n_done": len(done), "n_unchanged": len(unchanged), "unchanged_share": share, "warning": None}
    if len(done) >= min_lines and share >= warn_share:
        out["warning"] = ("most lines were accepted unchanged: the numbers are then essentially the automatic proposals, which are not reliable "
                          "on fracture surfaces; check the edges on the profiles")
    return out


# --------------------------------------------------------------------------------------------------
# the record
# --------------------------------------------------------------------------------------------------
def file_sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_record(*, image_path, image_shape, crop_rows, pixel_nm, pixel_source, pixel_kind, pixel_overridden, axis_deg_suggested, line_angle_note,
                settings: dict, lines: list, operator: str, target_nm: float, mode: str = "across") -> dict:
    """The record of a session. Each line: {id, p0, p1, origin, candidates_nm, confirmed_nm, done}."""
    done = [l for l in lines if l.get("done")]
    chords = [chords_from_edges(l.get("confirmed_nm", [])) for l in done]
    lengths = [line_length_nm(l, pixel_nm) for l in done] if all("p0" in l and "p1" in l for l in done) else None
    return {
        "schema": RECORD_SCHEMA, "tool_version": TOOL_VERSION, "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "operator": operator, "mode": mode,
        "image": {"file": Path(image_path).name, "sha256": file_sha256(image_path), "height": int(image_shape[0]), "width": int(image_shape[1]), "crop_rows": int(crop_rows)},
        "pixel": {"nm": float(pixel_nm), "source": pixel_source, "kind": pixel_kind, "overridden_by_operator": bool(pixel_overridden)},
        "orientation": {"axis_deg_suggested": axis_deg_suggested, "note": line_angle_note},
        "settings": settings,
        "lines": lines,
        "summary": {**summarize(chords, target_nm, line_lengths_nm=lengths, pixel_nm=pixel_nm), "review": review_stats(lines)},
        "note": ("apparent intercept length = distance between neighbouring edges confirmed by the operator along lines parallel to the platelets (shorter than the platelets themselves)"
                 if mode == "along" else
                 "apparent thickness = distance between neighbouring edges confirmed by the operator along lines across the platelets")
                + "; a projection on a surface of unknown tilt",
    }


def save_record(record: dict, path) -> None:
    p = Path(path)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(record, indent=1))
    tmp.replace(p)
