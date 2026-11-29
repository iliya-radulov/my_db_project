"""
Synthetic SE-like images of a fracture surface of aligned platelets seen edge-on, with an exact truth.

Geometry: the anisotropic weighted Voronoi of ``synthetic.py`` with a high aspect ratio: every cell is one platelet (thin along the
normal, long along the platelet direction), with its own orientation (scatter) and size weight.

Topographic rendering (what a fracture surface looks like in a secondary-electron image): every platelet gets a height and a small
tilt, plus a smooth surface roughness; the signal is
    I = I0 + a_edge * |grad h| (bright rims where the height steps)  +  a_shade * (d . grad h) (shading by the slope, light from d)
    + per-platelet brightness offset,
computed on the fine grid, blurred by the beam, averaged to the pixel size, with shading, noise and 8 bit as in ``synthetic.py``.

Truth: the **apparent thickness** is defined as the chord across the platelets: along the normal to the mean platelet direction, the
distances between successive changes of the platelet label. The measurement in ``fracture.py`` estimates exactly this quantity, so
truth and measurement share one definition (a fracture image shows an apparent thickness: a tilted surface changes it, and the tilt
is not known). The platelet orientation truth is the second-moment axis of each platelet, as in ``synthetic.py``.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Optional

import numpy as np
from scipy import ndimage as ndi

from .regions import grain_table
from .stats import grain_stats
from .synthetic import Acquisition, Microstructure, fine_labels, make_seeds


@dataclass(frozen=True)
class Topography:
    height_sigma_nm: float = 35.0      # height of a platelet (sigma of the random step between platelets)
    tilt_sigma: float = 0.25           # slope of a platelet along the normal (dimensionless)
    roughness_nm: float = 2.5          # smooth surface roughness (amplitude)
    roughness_corr_nm: float = 25.0
    a_edge: float = 0.9                # weight of the edge (rim) term
    a_shade: float = 0.5               # weight of the shading term
    light_deg: float = 90.0            # direction of the light in the image (from +x counter-clockwise, y up): from the top
    cell_offset: float = 0.05          # sigma of a per-platelet grey offset


def _rotate_labels(lab: np.ndarray, theta_deg: float) -> np.ndarray:
    """Rotate the label map so that platelets with a long axis at theta_deg become horizontal (nearest neighbour)."""
    import cv2

    h, w = lab.shape
    # image rows go down; a long axis at +theta (y up) must be rotated by -theta: cv2 angle positive = counter-clockwise as displayed
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), -theta_deg, 1.0)
    return cv2.warpAffine(lab.astype(np.float32), m, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=-1)


def chords_across(lab_or_edges: np.ndarray, pixel_nm: float, theta_deg: float, margin: float = 0.25) -> np.ndarray:
    """Chord lengths (nm) across the platelets along the normal to a platelet direction theta_deg, from a label map: the distance
    between successive label changes along each column of the rotated map (the first and last partial chords are dropped; only the
    central part of the rotated frame is used)."""
    r = _rotate_labels(lab_or_edges, theta_deg)
    h, w = r.shape
    y0, y1, x0, x1 = int(h * margin), int(h * (1 - margin)), int(w * margin), int(w * (1 - margin))
    sub = r[y0:y1, x0:x1]
    out = []
    for c in range(sub.shape[1]):
        col = sub[:, c]
        idx = np.flatnonzero(col[1:] != col[:-1]) + 1
        if len(idx) >= 2:
            out.append(np.diff(idx))
    return (np.concatenate(out) * pixel_nm).astype(float) if out else np.array([])


@dataclass
class FractureImage:
    micrograph: np.ndarray                 # uint8
    spec: dict
    truth: dict                            # chord statistics + alignment of the platelets
    chords_nm: np.ndarray                  # the true chords (all)
    table: dict
    labels: Optional[np.ndarray] = None     # the fine label map (platelet ids), for validations that need the true edges
    pixel_fine_nm: float = 0.0
    misaligned_label: Optional[np.ndarray] = None   # per label: the platelet belongs to a misaligned domain (truth of the aligned area fraction)
    region_class_label: Optional[np.ndarray] = None  # per label: 0 lamellar, aligned population; 1 lamellar, rotated population; 2 isotropic (random directions or equiaxed); 3 smooth block


def render_fracture(ms: Microstructure, acq: Acquisition, topo: Topography = Topography(), target_nm: float = 300.0) -> FractureImage:
    ss = acq.supersample
    width_nm, height_nm = acq.width_px * acq.pixel_nm, acq.height_px * acq.pixel_nm
    seeds = make_seeds(ms, width_nm, height_nm)
    lab, seed_ids = fine_labels(seeds, acq.width_px, acq.height_px, acq.pixel_nm, ss, return_seed_ids=True)
    pf = acq.pixel_nm / ss
    tab = grain_table(lab, pf)
    mis_label = np.zeros(int(lab.max()) + 1, bool)
    cls_label = np.zeros(int(lab.max()) + 1, np.int8)
    n_seed = len(seeds.xy)
    n_abn = 0 if seeds.abn is None else len(seeds.abn)
    regular = seed_ids < n_seed
    if seeds.misaligned is not None:
        mis_label[regular] = seeds.misaligned[seed_ids[regular]]
        cls_label[mis_label] = 1 if ms.misaligned_mode == "rotated" else 2
    cls_label[seed_ids >= n_seed + n_abn] = 3                            # smooth blocks
    n = int(lab.max()) + 1
    rng = np.random.default_rng(acq.seed)
    hf, wf = lab.shape
    # height of every platelet, tilt along the platelet normal, smooth roughness
    th0 = math.radians(ms.orientation_deg)
    nx, ny = -math.sin(th0), math.cos(th0)                       # normal to the mean platelet direction (x right, y up)
    ys = (hf - np.arange(hf) - 0.5) * pf
    xs = (np.arange(wf) + 0.5) * pf
    along_n = (xs[None, :] * nx + ys[:, None] * ny).astype(np.float32)
    h0 = rng.normal(0.0, topo.height_sigma_nm, n).astype(np.float32)
    slope = rng.normal(0.0, topo.tilt_sigma, n).astype(np.float32)
    cn = (tab["cx_nm"] * nx + tab["cy_nm"] * ny).astype(np.float32)
    height = h0[lab] + slope[lab] * (along_n - cn[lab])
    if topo.roughness_nm > 0:
        rough = ndi.gaussian_filter(rng.normal(size=(hf, wf)).astype(np.float32), topo.roughness_corr_nm / pf)
        height += topo.roughness_nm * rough / (rough.std() + 1e-9)
    # beam blur of the topography, then the SE signal
    sigma = max(acq.psf_fwhm_nm / 2.355 / pf, 0.5)
    hb = ndi.gaussian_filter(height, sigma)
    gy, gx = np.gradient(hb, pf)                                  # rows go down: gy is d/d(row); y up = -gy
    gy = -gy
    mag = np.sqrt(gx * gx + gy * gy)
    ld = math.radians(topo.light_deg)
    shade = gx * math.cos(ld) + gy * math.sin(ld)
    edge = np.minimum(mag, 3.0)
    cell_off = rng.normal(0.0, topo.cell_offset, n).astype(np.float32)
    sig = acq.grain_level + acq.contrast * (0.18 * topo.a_edge * edge + 0.18 * topo.a_shade * np.clip(shade, -2, 2) + cell_off[lab])
    img = sig.reshape(acq.height_px, ss, acq.width_px, ss).mean(axis=(1, 3)).astype(np.float64)
    # shading and noise as in synthetic.render
    coarse = rng.normal(size=(5, 7))
    field = ndi.zoom(coarse, (acq.height_px / 5, acq.width_px / 7), order=3, mode="nearest")[: acq.height_px, : acq.width_px]
    field = (field - field.mean()) / (field.std() + 1e-12)
    img *= 1.0 + acq.shading * field
    nz = rng.normal(size=img.shape)
    if acq.noise_corr_px > 0:
        nz = ndi.gaussian_filter(nz, acq.noise_corr_px)
        nz /= nz.std() + 1e-12
    img += acq.noise * nz
    micro = np.clip(np.rint(img * 255.0), 0, 255).astype(np.uint8)

    chords = chords_across(lab, pf, ms.orientation_deg)
    complete = ~tab["touches_border"]
    ts = grain_stats(tab["area_nm2"][complete], tab["major_nm"][complete], tab["minor_nm"][complete], tab["theta_rad"][complete], target_nm=target_nm, min_grains=5)
    truth = {
        "n_chords": int(len(chords)),
        "chord_median_nm": float(np.median(chords)) if len(chords) else None,
        "chord_mean_nm": float(chords.mean()) if len(chords) else None,
        "chord_d10_nm": float(np.quantile(chords, 0.1)) if len(chords) else None,
        "chord_d90_nm": float(np.quantile(chords, 0.9)) if len(chords) else None,
        "share_le_target": float(np.mean(chords <= target_nm)) if len(chords) else None,
        "alignment_S": ts.get("alignment_S"), "axis_direction_deg": ts.get("axis_direction_deg"),
        "angular_spread_deg": ts.get("angular_spread_deg"), "n_platelets": ts["n"], "target_nm": target_nm,
        "aligned_area_fraction": float(1.0 - mis_label[lab].mean()),
        "population_shares": {k: float((cls_label[lab] == i).mean()) for i, k in enumerate(("aligned_population", "rotated_population", "isotropic", "no_texture"))},
    }
    return FractureImage(micro, {"microstructure": asdict(ms), "acquisition": asdict(acq), "topography": asdict(topo)}, truth, chords, tab, lab, pf, mis_label, cls_label)
