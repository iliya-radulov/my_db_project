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
   are enough lines and chords.
5. ``make_record`` / ``save_record``: everything is stored (image hash, pixel size and its source, the lines, the candidates, the
   confirmed edges, the operator, the settings) so that the result can be reproduced and audited.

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

TOOL_VERSION = "0.1.0"
RECORD_SCHEMA = "sem-thickness-record/1"
MIN_LINES = 8          # fewer lines: the result is preliminary
MIN_CHORDS = 30        # fewer chords: the result is preliminary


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


def sampling_lines(shape: tuple, pixel_nm: float, axis_deg: float, n: int = 16, length_nm: float = 1500.0, seed: int = 0, margin_px: int = 10) -> list:
    """n lines across the platelets on a stratified random grid. ``axis_deg``: platelet axis from +x counter-clockwise with y up
    (the convention of ``fracture.py``); the lines run perpendicular to it. Each line is {id, p0, p1, origin: 'sampling'}."""
    h, w = shape[:2]
    rng = np.random.default_rng(seed)
    a = math.radians(axis_deg)
    # normal to the platelets in image coordinates (x right, y down): the platelet axis is (cos a, -sin a)
    nx, ny = math.sin(a), math.cos(a)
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
        if t * pixel_nm < 150.0:     # too short to contain several platelets: move the centre inwards
            cx, cy = w / 2.0 + (cx - w / 2.0) * 0.5, h / 2.0 + (cy - h / 2.0) * 0.5
            t = min(half, 0.45 * min(w, h))
        lines.append({"id": len(lines) + 1, "p0": [cx - t * nx, cy - t * ny], "p1": [cx + t * nx, cy + t * ny], "origin": "sampling"})
    return lines


# --------------------------------------------------------------------------------------------------
# summary
# --------------------------------------------------------------------------------------------------
def summarize(chords_by_line: Sequence[Sequence[float]], target_nm: float = 300.0, n_boot: int = 2000, seed: int = 0) -> dict:
    """Distribution of the confirmed chords with a bootstrap interval that resamples lines. 'preliminary' until MIN_LINES lines with
    chords and MIN_CHORDS chords exist."""
    lines = [np.asarray(c, dtype=float) for c in chords_by_line if len(c) > 0]
    allc = np.concatenate(lines) if lines else np.array([])
    out = {"n_lines": len(lines), "n_chords": int(len(allc)), "target_nm": target_nm,
           "status": "preliminary" if (len(lines) < MIN_LINES or len(allc) < MIN_CHORDS) else "sufficient"}
    if len(allc) == 0:
        return out
    out.update(median_nm=float(np.median(allc)), mean_nm=float(allc.mean()), d10_nm=float(np.quantile(allc, 0.1)), d90_nm=float(np.quantile(allc, 0.9)),
               share_le_target=float(np.mean(allc <= target_nm)))
    if len(lines) >= 2:
        rng = np.random.default_rng(seed)
        med, sh = [], []
        for _ in range(n_boot):
            pick = rng.integers(0, len(lines), len(lines))
            c = np.concatenate([lines[i] for i in pick])
            med.append(np.median(c))
            sh.append(np.mean(c <= target_nm))
        out["median_ci90_nm"] = [float(np.quantile(med, 0.05)), float(np.quantile(med, 0.95))]
        out["share_ci90"] = [float(np.quantile(sh, 0.05)), float(np.quantile(sh, 0.95))]
    edges = np.array([25, 50, 75, 100, 150, 200, 250, 300, 400, 500, 750, 1000, 1e9], dtype=float)
    cnt, _ = np.histogram(allc, bins=np.r_[0, edges])
    out["histogram"] = {"bin_edges_nm": [0] + [float(e) for e in edges[:-1]] + [None], "counts": [int(x) for x in cnt]}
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
                settings: dict, lines: list, operator: str, target_nm: float) -> dict:
    """The record of a session. Each line: {id, p0, p1, origin, candidates_nm, confirmed_nm, done}."""
    chords = [chords_from_edges(l.get("confirmed_nm", [])) for l in lines if l.get("done")]
    return {
        "schema": RECORD_SCHEMA, "tool_version": TOOL_VERSION, "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "operator": operator,
        "image": {"file": Path(image_path).name, "sha256": file_sha256(image_path), "height": int(image_shape[0]), "width": int(image_shape[1]), "crop_rows": int(crop_rows)},
        "pixel": {"nm": float(pixel_nm), "source": pixel_source, "kind": pixel_kind, "overridden_by_operator": bool(pixel_overridden)},
        "orientation": {"axis_deg_suggested": axis_deg_suggested, "note": line_angle_note},
        "settings": settings,
        "lines": lines,
        "summary": {**summarize(chords, target_nm), "review": review_stats(lines)},
        "note": "apparent thickness = distance between neighbouring edges confirmed by the operator along lines across the platelets; a projection on a surface of unknown tilt",
    }


def save_record(record: dict, path) -> None:
    p = Path(path)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(record, indent=1))
    tmp.replace(p)
