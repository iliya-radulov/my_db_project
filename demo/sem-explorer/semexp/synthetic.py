"""
Synthetic BSE-like micrographs of a polycrystal with a bright boundary phase, with exact ground truth.

Model (2-D section, deliberately simple; see README for what it does not cover)
-----------------------------------------------------------------------------
* Grains: a multiplicatively weighted, anisotropic Voronoi tessellation. Seeds come from a (jittered) hexagonal lattice, or a
  Poisson process, drawn in an isotropic "grain frame" and mapped to the image by a stretch along the mean grain direction
  (area preserving, so ``mean_grain_nm`` is the equivalent circular diameter of the mean grain for any aspect ratio).
  Each grain has its own orientation (mean + Gaussian scatter) and a lognormal size weight.
* The microstructure is a function of the physical position (nm), not of the pixel: the same ``Microstructure`` can be imaged at
  any pixel size. Rendering and truth use a grid ``supersample`` times finer than the image pixels.
* BSE contrast: grain interiors at one grey level (plus a small per-grain offset: orientation contrast), a bright boundary phase
  of a given thickness; the beam/interaction volume is a Gaussian blur (``psf_fwhm_nm``); then block averaging to the pixel
  size, slow shading, correlated Gaussian noise, 8 bit. A databar footer with text and a scale bar is appended, as on the
  instrument images (the legacy footer detection must find it).
* Ground truth = the connected regions of the fine label map, measured with the second moments of each region.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Optional

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import label as cc_label

from .regions import grain_table  # noqa: F401  (re-exported: the truth and a measurement use the same code)

K_CANDIDATES = 16  # nearest seeds (Euclidean) examined per point; checked against brute force in the tests


@dataclass(frozen=True)
class Microstructure:
    mean_grain_nm: float = 300.0       # equivalent circular diameter of the mean grain
    aspect_ratio: float = 1.0          # long/short axis of the grains (platelets: > 1)
    orientation_deg: float = 0.0       # mean direction of the long axis, from +x counter-clockwise (y up)
    orientation_scatter_deg: float = 0.0  # std of the per-grain orientation (misalignment)
    size_spread: float = 0.15          # sigma of the lognormal cell weight (0 = equal weights)
    jitter: Optional[float] = 0.2      # seed jitter in units of the lattice spacing; None = Poisson seeds
    boundary_nm: float = 4.0           # thickness of the bright boundary phase
    seed: int = 0
    # abnormal grains: a minority of much larger grains (ellipses with the platelet aspect ratio, laid over the tessellation); 0 = none.
    # They are defined in physical coordinates on a fixed 70 x 50 um domain (the same microstructure at any pixel size and frame).
    abnormal_area_fraction: float = 0.0   # nominal share of the area (overlaps and the frame edge make the covered share a little smaller)
    abnormal_length_nm: float = 2500.0    # mean length of an abnormal grain (lognormal, sigma 0.25)
    # misaligned domains: regions (ellipses of about ``misaligned_scale_nm``, on the same fixed domain) in which the platelet directions are not those of the rest:
    # 'random' = every platelet has a random direction (porous or unconsolidated regions), 'rotated' = the mean direction is turned by ``misaligned_rotation_deg``
    # (the platelets of a flowing, extruded region). 0 = none. The grains of these domains are flagged, which gives the exact truth of the aligned area fraction.
    misaligned_area_fraction: float = 0.0
    misaligned_mode: str = "random"
    misaligned_rotation_deg: float = 60.0
    misaligned_scale_nm: float = 3000.0
    # misaligned_mode 'equiaxed': the seeds in the domains are replaced by isotropic ones (equiaxed grains of the same area, no common direction).
    # smooth blocks: large grains (ellipses of about ``block_diameter_nm``, aspect 1 to 1.5) laid over the tessellation, without internal texture:
    # the truth of "no texture" regions. Defined in physical coordinates on the same fixed domain; 0 = none.
    block_area_fraction: float = 0.0
    block_diameter_nm: float = 1500.0
    equiaxed_grain_nm: Optional[float] = None      # equivalent circular diameter of the equiaxed grains (None: the cell area of the platelets)


@dataclass(frozen=True)
class Acquisition:
    pixel_nm: float = 11.0
    width_px: int = 1024
    height_px: int = 704               # micrograph area; the footer is added below
    footer_px: int = 64
    supersample: int = 4
    psf_fwhm_nm: float = 10.0          # beam / interaction volume (Gaussian)
    grain_level: float = 0.45          # grey level of the grain interior (fraction of full scale)
    boundary_level: float = 0.80       # grey level of the boundary phase
    contrast: float = 1.0              # scales all grey-level differences around grain_level (low contrast: 0.2)
    grain_to_grain: float = 0.02       # sigma of the per-grain grey-level offset
    noise: float = 0.04                # sigma of the pixel noise (fraction of full scale)
    noise_corr_px: float = 0.6         # correlation length of the noise (pixels)
    shading: float = 0.06              # amplitude of the slow multiplicative shading
    seed: int = 1


@dataclass
class Seeds:
    xy: np.ndarray
    cos: np.ndarray
    sin: np.ndarray
    w2: np.ndarray
    su: float
    sv: float
    tree: cKDTree
    abn: Optional[np.ndarray] = None   # abnormal grains: rows (cx, cy, cos, sin, a_long, a_short) in nm
    misaligned: Optional[np.ndarray] = None   # per seed: lies in a misaligned domain
    blocks: Optional[np.ndarray] = None       # smooth blocks: rows (cx, cy, cos, sin, a, b) in nm


def make_seeds(ms: Microstructure, width_nm: float, height_nm: float) -> Seeds:
    rng = np.random.default_rng(ms.seed)
    su = math.sqrt(ms.aspect_ratio)
    sv = 1.0 / su
    th0 = math.radians(ms.orientation_deg)
    c0, s0 = math.cos(th0), math.sin(th0)
    area = math.pi / 4.0 * ms.mean_grain_nm**2
    pad = 3.0 * ms.mean_grain_nm * max(su, 1.0 / sv, 1.0)
    corners = [(-pad, -pad), (width_nm + pad, -pad), (width_nm + pad, height_nm + pad), (-pad, height_nm + pad)]
    pts = np.array([((c0 * x + s0 * y) / su, (-s0 * x + c0 * y) / sv) for x, y in corners])
    lo, hi = pts.min(0), pts.max(0)
    if ms.jitter is None:
        n = rng.poisson((hi[0] - lo[0]) * (hi[1] - lo[1]) / area)
        g = rng.uniform(lo, hi, size=(n, 2))
    else:
        spacing = math.sqrt(2.0 * area / math.sqrt(3.0))
        dy = spacing * math.sqrt(3.0) / 2.0
        rows = int(math.ceil((hi[1] - lo[1]) / dy)) + 1
        cols = int(math.ceil((hi[0] - lo[0]) / spacing)) + 1
        gx, gy = np.meshgrid(np.arange(cols) * spacing, np.arange(rows) * dy)
        gx = gx + (np.arange(rows)[:, None] % 2) * spacing / 2.0
        g = np.c_[gx.ravel() + lo[0], gy.ravel() + lo[1]]
        g += rng.normal(0.0, ms.jitter * spacing, size=g.shape)
    n = len(g)
    # grain frame -> image: x = R0 diag(su, sv) g
    xy = np.c_[c0 * su * g[:, 0] - s0 * sv * g[:, 1], s0 * su * g[:, 0] + c0 * sv * g[:, 1]]
    th = th0 + math.radians(ms.orientation_scatter_deg) * rng.normal(size=n)
    w = np.exp(ms.size_spread * rng.normal(size=n))
    mis = None
    doms = _misaligned_domains(ms, width_nm, height_nm)
    if doms is not None:
        mis = _in_ellipses(xy, doms)
        rng2 = np.random.default_rng([ms.seed, 4421])          # own stream: the tessellation and the other seeds' draws do not change
        k = int(mis.sum())
        if ms.misaligned_mode == "random":
            th[mis] = rng2.uniform(0.0, math.pi, k)
        elif ms.misaligned_mode == "rotated":
            th[mis] = th0 + math.radians(ms.misaligned_rotation_deg) + math.radians(ms.orientation_scatter_deg) * rng2.normal(size=k)
        elif ms.misaligned_mode == "equiaxed":
            # replace the stretched-lattice seeds of the domains by an isotropic jittered hexagonal lattice of the same cell area, with an isotropic metric
            keep = ~mis
            area2 = area if ms.equiaxed_grain_nm is None else math.pi / 4.0 * ms.equiaxed_grain_nm**2
            sp = math.sqrt(2.0 * area2 / math.sqrt(3.0))
            dy2 = sp * math.sqrt(3.0) / 2.0
            x0, x1, y0, y1 = -pad, width_nm + pad, -pad, height_nm + pad
            rows2, cols2 = int(math.ceil((y1 - y0) / dy2)) + 1, int(math.ceil((x1 - x0) / sp)) + 1
            gx2, gy2 = np.meshgrid(np.arange(cols2) * sp, np.arange(rows2) * dy2)
            gx2 = gx2 + (np.arange(rows2)[:, None] % 2) * sp / 2.0
            g2 = np.c_[gx2.ravel() + x0, gy2.ravel() + y0]
            g2 = g2 + rng2.normal(0.0, (0.25 if ms.jitter is None else ms.jitter) * sp, size=g2.shape)
            g2 = g2[_in_ellipses(g2, doms)]
            n2 = len(g2)
            xy = np.vstack([xy[keep], g2])
            th = np.concatenate([th[keep], rng2.uniform(0.0, math.pi, n2)])
            w = np.concatenate([w[keep], np.exp(ms.size_spread * rng2.normal(size=n2))])
            su = np.concatenate([np.full(int(keep.sum()), su), np.ones(n2)])
            sv = np.concatenate([np.full(int(keep.sum()), sv), np.ones(n2)])
            mis = np.concatenate([np.zeros(int(keep.sum()), bool), np.ones(n2, bool)])
        else:
            raise ValueError("misaligned_mode must be 'random', 'rotated' or 'equiaxed'")
    return Seeds(xy, np.cos(th), np.sin(th), w * w, su, sv, cKDTree(xy), _abnormal_grains(ms, width_nm, height_nm), mis, _smooth_blocks(ms, width_nm, height_nm))


ABN_DOMAIN_NM = (-5000.0, 65000.0, -5000.0, 45000.0)   # x0, x1, y0, y1 of the fixed domain the abnormal grains are drawn on


def _misaligned_domains(ms: Microstructure, width_nm: float, height_nm: float) -> Optional[np.ndarray]:
    """Misaligned domains as ellipses (own random stream), drawn on the fixed physical domain and reduced to those near the frame:
    rows (cx, cy, cos, sin, a, b) in nm. The same ``Microstructure`` gives the same domains at any pixel size and frame."""
    if ms.misaligned_area_fraction <= 0.0:
        return None
    rng = np.random.default_rng([ms.seed, 5527])
    x0, x1, y0, y1 = ABN_DOMAIN_NM
    a_mean = 0.5 * ms.misaligned_scale_nm
    area_mean = math.pi * a_mean * a_mean * 0.75 * math.exp(2 * 0.3**2)
    n = rng.poisson(ms.misaligned_area_fraction * (x1 - x0) * (y1 - y0) / area_mean)
    cx, cy = rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)
    a = a_mean * np.exp(0.3 * rng.normal(size=n))
    b = a * rng.uniform(0.5, 1.0, n)
    th = rng.uniform(0.0, math.pi, n)
    e = np.c_[cx, cy, np.cos(th), np.sin(th), a, b]
    pad = 3.0 * ms.mean_grain_nm * max(math.sqrt(ms.aspect_ratio), 1.0)
    near = (e[:, 0] > -e[:, 4] - pad) & (e[:, 0] < width_nm + e[:, 4] + pad) & (e[:, 1] > -e[:, 4] - pad) & (e[:, 1] < height_nm + e[:, 4] + pad)
    return e[near] if near.any() else None


def _in_ellipses(xy: np.ndarray, e: np.ndarray) -> np.ndarray:
    inside = np.zeros(len(xy), bool)
    for cx, cy, c, s, a, b in e:
        dx, dy = xy[:, 0] - cx, xy[:, 1] - cy
        u, v = c * dx + s * dy, -s * dx + c * dy
        inside |= (u / a) ** 2 + (v / b) ** 2 <= 1.0
    return inside


def _smooth_blocks(ms: Microstructure, width_nm: float, height_nm: float) -> Optional[np.ndarray]:
    """Smooth blocks: large elliptical grains laid over the tessellation (own random stream, fixed physical domain, reduced to those that touch the frame)."""
    if ms.block_area_fraction <= 0.0:
        return None
    rng = np.random.default_rng([ms.seed, 6133])
    x0, x1, y0, y1 = ABN_DOMAIN_NM
    a_mean = 0.5 * ms.block_diameter_nm
    area_mean = math.pi * a_mean * a_mean * 0.8 * math.exp(2 * 0.25**2)
    n = rng.poisson(ms.block_area_fraction * (x1 - x0) * (y1 - y0) / area_mean)
    cx, cy = rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)
    a = a_mean * np.exp(0.25 * rng.normal(size=n))
    b = a / rng.uniform(1.0, 1.5, n)
    th = rng.uniform(0.0, math.pi, n)
    e = np.c_[cx, cy, np.cos(th), np.sin(th), a, b]
    near = (e[:, 0] > -e[:, 4]) & (e[:, 0] < width_nm + e[:, 4]) & (e[:, 1] > -e[:, 4]) & (e[:, 1] < height_nm + e[:, 4])
    return e[near] if near.any() else None


def _abnormal_grains(ms: Microstructure, width_nm: float, height_nm: float) -> Optional[np.ndarray]:
    """Abnormal grains as ellipses (own random stream, so the tessellation does not change): drawn on a fixed physical domain and
    reduced to those that touch the frame, so the same ``Microstructure`` gives the same grains at any pixel size and frame."""
    if ms.abnormal_area_fraction <= 0.0:
        return None
    rng = np.random.default_rng([ms.seed, 7919])
    x0, x1, y0, y1 = ABN_DOMAIN_NM
    a_mean = 0.5 * ms.abnormal_length_nm
    area_mean = math.pi * a_mean * (a_mean / ms.aspect_ratio) * math.exp(2 * 0.25**2)
    n = rng.poisson(ms.abnormal_area_fraction * (x1 - x0) * (y1 - y0) / area_mean)
    cx, cy = rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)
    a = a_mean * np.exp(0.25 * rng.normal(size=n))
    th = math.radians(ms.orientation_deg) + math.radians(ms.orientation_scatter_deg) * rng.normal(size=n)
    e = np.c_[cx, cy, np.cos(th), np.sin(th), a, a / ms.aspect_ratio]
    near = (e[:, 0] > -e[:, 4]) & (e[:, 0] < width_nm + e[:, 4]) & (e[:, 1] > -e[:, 4]) & (e[:, 1] < height_nm + e[:, 4])
    return e[near] if near.any() else None


def _apply_abnormal(seeds: Seeds, x: np.ndarray, y: np.ndarray, lab: np.ndarray) -> np.ndarray:
    """Give the points inside an abnormal ellipse a label of their own (later ellipses overwrite earlier ones)."""
    base = len(seeds.xy)
    n_abn = 0 if seeds.abn is None else len(seeds.abn)
    for off, rows in ((0, seeds.abn), (n_abn, seeds.blocks)):          # abnormal grains first, then the smooth blocks over them
        if rows is None:
            continue
        for k, (cx, cy, c, s, a, b) in enumerate(rows):
            dx, dy = x - cx, y - cy
            u, v = c * dx + s * dy, -s * dx + c * dy
            lab[(u / a) ** 2 + (v / b) ** 2 <= 1.0] = base + off + k
    return lab

def label_points(seeds: Seeds, x: np.ndarray, y: np.ndarray, k: int = K_CANDIDATES, workers: int = -1) -> np.ndarray:
    """Index of the owning seed for each point: minimum of the weighted anisotropic distance among the k nearest seeds."""
    k = min(k, len(seeds.xy))
    _, idx = seeds.tree.query(np.c_[x, y], k=k, workers=workers)
    idx = idx.reshape(len(x), k)
    dx = x[:, None] - seeds.xy[idx, 0]
    dy = y[:, None] - seeds.xy[idx, 1]
    c, s = seeds.cos[idx], seeds.sin[idx]
    u = c * dx + s * dy
    v = -s * dx + c * dy
    su = seeds.su[idx] if np.ndim(seeds.su) else seeds.su        # per-seed grain shape (equiaxed domains) or one value
    sv = seeds.sv[idx] if np.ndim(seeds.sv) else seeds.sv
    d2 = ((u / su) ** 2 + (v / sv) ** 2) / seeds.w2[idx]
    return idx[np.arange(len(x)), d2.argmin(1)]


def fine_labels(seeds: Seeds, width_px: int, height_px: int, pixel_nm: float, supersample: int, block_rows: int = 48, return_seed_ids: bool = False):
    """Connected-grain label map on the fine grid (rows downward, 0-based labels). Physical y points up. With ``return_seed_ids`` also the seed
    (or abnormal-grain index, from len(seeds.xy) on) that every label came from."""
    ss = supersample
    hf, wf = height_px * ss, width_px * ss
    pf = pixel_nm / ss
    xs = (np.arange(wf) + 0.5) * pf
    out = np.empty((hf, wf), dtype=np.int32)
    for r0 in range(0, hf, block_rows):
        r1 = min(hf, r0 + block_rows)
        ys = (hf - np.arange(r0, r1) - 0.5) * pf
        X, Y = np.meshgrid(xs, ys)
        out[r0:r1] = _apply_abnormal(seeds, X.ravel(), Y.ravel(), label_points(seeds, X.ravel(), Y.ravel())).reshape(r1 - r0, wf)
    return _one_region_per_seed(out, return_seed_ids)


def _one_region_per_seed(seed_map: np.ndarray, return_seed_ids: bool = False):
    """A grain is one connected region. The weighted anisotropic metric can cut a cell into pieces: keep the largest piece of each
    seed and give the other (small) pieces to the grain they lie in (nearest kept pixel). Returns 0-based labels."""
    lab = cc_label(seed_map, background=-1, connectivity=1).astype(np.int32)  # 1-based pieces
    n = int(lab.max())
    sizes = np.bincount(lab.ravel(), minlength=n + 1)
    seed_of = np.zeros(n + 1, np.int64)
    seed_of[lab.ravel()] = seed_map.ravel()
    biggest = np.zeros(int(seed_map.max()) + 1, np.int64)
    np.maximum.at(biggest, seed_of[1:], sizes[1:])
    frag = np.zeros(n + 1, bool)
    frag[1:] = sizes[1:] < biggest[seed_of[1:]]
    if frag.any():
        boxes = ndimage.find_objects(lab)
        for c in np.flatnonzero(frag):
            sl = boxes[c - 1]
            pad = 2
            while True:
                r0, r1 = max(sl[0].start - pad, 0), min(sl[0].stop + pad, lab.shape[0])
                c0, c1 = max(sl[1].start - pad, 0), min(sl[1].stop + pad, lab.shape[1])
                crop = lab[r0:r1, c0:c1]
                void = frag[crop]
                if not void.all():
                    break
                pad *= 2
            ir, ic = ndimage.distance_transform_edt(void, return_distances=False, return_indices=True)
            crop[void] = crop[ir[void], ic[void]]
    keep = np.flatnonzero(np.bincount(lab.ravel(), minlength=n + 1) > 0)
    remap = np.zeros(n + 1, np.int32)
    remap[keep] = np.arange(len(keep), dtype=np.int32)
    if return_seed_ids:
        return remap[lab], seed_of[keep]
    return remap[lab]


def _scale_bar_nm(pixel_nm: float, width_px: int) -> float:
    for nm in (50000, 20000, 10000, 5000, 2000, 1000, 500, 200, 100, 50, 20, 10):
        if nm / pixel_nm <= 0.25 * width_px:
            return float(nm)
    return 10.0


def add_footer(img: np.ndarray, acq: Acquisition, text: str) -> np.ndarray:
    import cv2

    foot = np.zeros((acq.footer_px, acq.width_px), np.uint8)
    cv2.putText(foot, text, (12, acq.footer_px // 2 + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 255, 1, cv2.LINE_AA)
    bar_nm = _scale_bar_nm(acq.pixel_nm, acq.width_px)
    bar_px = int(round(bar_nm / acq.pixel_nm))
    x1 = acq.width_px - 20
    y = acq.footer_px // 2
    foot[y - 1 : y + 2, x1 - bar_px : x1] = 255
    foot[y - 6 : y + 7, x1 - bar_px : x1 - bar_px + 2] = 255
    foot[y - 6 : y + 7, x1 - 2 : x1] = 255
    lab = f"{bar_nm / 1000:g} um" if bar_nm >= 1000 else f"{bar_nm:g} nm"
    cv2.putText(foot, lab, (x1 - bar_px, y + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.4, 255, 1, cv2.LINE_AA)
    foot[:3] = 0  # a clean dark top edge, as the databar has
    return np.vstack([img, foot])


@dataclass
class Rendered:
    image: np.ndarray            # uint8, with footer
    micrograph: np.ndarray       # uint8, without footer
    truth_table: dict            # per-grain truth (fine labels), see grain_table
    boundary_fraction: float     # rendered boundary-phase area fraction
    spec: dict


def render(ms: Microstructure, acq: Acquisition) -> Rendered:
    ss = acq.supersample
    width_nm, height_nm = acq.width_px * acq.pixel_nm, acq.height_px * acq.pixel_nm
    seeds = make_seeds(ms, width_nm, height_nm)
    lab = fine_labels(seeds, acq.width_px, acq.height_px, acq.pixel_nm, ss)
    pf = acq.pixel_nm / ss
    table = grain_table(lab, pf)

    rng = np.random.default_rng(acq.seed)
    # boundary phase: 1 fine pixel wide line where the label changes; thicker ones by a distance band
    bnd = np.zeros(lab.shape, bool)
    bnd[:, :-1] |= lab[:, :-1] != lab[:, 1:]
    bnd[:-1, :] |= lab[:-1, :] != lab[1:, :]
    t = ms.boundary_nm
    if t <= pf:
        b = bnd.astype(np.float32) * np.float32(t / pf)
    else:
        d = ndimage.distance_transform_edt(~bnd, sampling=pf)
        b = (d <= (t - pf) / 2.0).astype(np.float32)
    g_off = acq.grain_to_grain * rng.normal(size=int(lab.max()) + 1).astype(np.float32)
    grain = np.float32(acq.grain_level) + g_off[lab]
    fine = (1.0 - b) * grain + b * np.float32(acq.boundary_level)
    fine = np.float32(acq.grain_level) + np.float32(acq.contrast) * (fine - np.float32(acq.grain_level))
    sigma = acq.psf_fwhm_nm / 2.355 / pf
    if sigma > 0.05:
        fine = ndimage.gaussian_filter(fine, sigma, mode="nearest")
    img = fine.reshape(acq.height_px, ss, acq.width_px, ss).mean(axis=(1, 3)).astype(np.float64)

    # slow shading
    coarse = rng.normal(size=(5, 7))
    field = ndimage.zoom(coarse, (acq.height_px / 5, acq.width_px / 7), order=3, mode="nearest")[: acq.height_px, : acq.width_px]
    field = (field - field.mean()) / (field.std() + 1e-12)
    img *= 1.0 + acq.shading * field
    # correlated noise
    nz = rng.normal(size=img.shape)
    if acq.noise_corr_px > 0:
        nz = ndimage.gaussian_filter(nz, acq.noise_corr_px)
        nz /= nz.std() + 1e-12
    img += acq.noise * nz
    micro = np.clip(np.rint(img * 255.0), 0, 255).astype(np.uint8)
    text = f"BSE  15.0 kV  WD 8.0 mm  synthetic  {acq.pixel_nm:g} nm/px"
    full = add_footer(micro, acq, text)
    return Rendered(full, micro, table, float(b.mean()), {"microstructure": asdict(ms), "acquisition": asdict(acq)})


def truth_summary(r: Rendered, *, target_nm: float = 300.0, window_nm=None, complete_only: bool = True) -> dict:
    """Ground-truth statistics of the grains of a rendered image (grains cut by the frame are left out by default)."""
    from .stats import grain_stats

    t = r.truth_table
    m = ~t["touches_border"] if complete_only else np.ones_like(t["touches_border"])
    return grain_stats(
        t["area_nm2"][m], t["major_nm"][m], t["minor_nm"][m], t["theta_rad"][m], target_nm=target_nm, window_nm=window_nm
    )
