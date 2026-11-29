"""
Scale-aware grain analysis of a BSE micrograph with a bright boundary phase (round 2).

Every length that the user or the instrument decides is given in **nm** and converted with the pixel size; nothing is a fixed
number of pixels except the unavoidable floor of the line scale (a boundary line cannot be narrower than about one pixel).

Pipeline (scikit-image / SciPy / OpenCV building blocks):
  1. flatten the slow shading (Gaussian background, scale = a few grains);
  2. oriented line-filter bank (second derivative of a Gaussian across the boundary, Gaussian along it; the length scale along
     the boundary is a fraction of the grain size) -> ridge response, robust z-score (median / MAD);
  3. coarse segmentation (as in round 1): seeded watershed on the ridge landscape smoothed over a fraction of the grain size,
     seeds = h-minima; robust against noise, but the smoothing displaces the boundaries and merges grains smaller than about half
     the mean size;
  4. fine pass: an over-segmentation on the lightly smoothed landscape (about 1 px) puts the boundaries on the ridge crests.
     Every fine region takes the coarse region it overlaps most; fine regions of the same coarse region are merged, weakest
     boundary first, unless their shared boundary is significant (mean ridge z-score x sqrt(length / xi), xi = the correlation
     length of the line filter along the boundary) above `t_split`: a coarse region is split only where the image shows a strongly
     supported internal boundary. Fragments below the minimum grain are merged into the neighbour with the strongest boundary;
  5. per grain: area, major and minor axis, orientation (second moments); the statistics of `stats.grain_stats`;
  6. the mean linear intercept length and its anisotropy along test lines at several angles (the idea of ASTM E112 / E1382):
     a second statistic of the same segmentation, not an independent measurement, not part of the status;
  7. an honest status: "determined", "low_confidence" (numbers given, a check failed) or "not_determined" (no numbers), with the
     reasons. The checks: pixels per grain (before and after), number of grains, the evidence for the drawn boundaries (median
     ridge z-score along them, and the share of them with z >= z_lo), and the share of the strong line evidence (z >= z_strong)
     that lies away from every drawn boundary (missed boundaries, or noise);
  8. a display policy per quantity: "result" only when the status is "determined", otherwise "indicative" (size) or "hidden"
     (alignment): an alignment number from a low-confidence image must not be shown as a result.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import asdict, dataclass, field
from typing import Optional

import numpy as np
from scipy import ndimage as ndi
from skimage.filters import gaussian
from skimage.measure import label as cc_label
from skimage.morphology import h_minima
from skimage.segmentation import watershed
from skimage.transform import rotate

from .regions import grain_table
from .stats import grain_stats


@dataclass(frozen=True)
class Settings:
    # what the user knows or wants (nm)
    expected_grain_nm: float = 300.0   # prior: used for the resolvability pre-check, the shading scale and the first pass only
    target_nm: float = 300.0           # grains at or below this size count as "in range"
    window_nm: Optional[tuple[float, float]] = None
    min_grain_nm: float = 60.0         # objects smaller than this are not counted as grains
    resolution_nm: float = 10.0        # FWHM of the beam / detector response = the width of a boundary line
    # decisions of the status
    min_px_per_grain: float = 10.0     # grains must be at least this many pixels across
    min_grains: int = 30
    min_boundary_snr: float = 2.0      # median ridge z-score along the final boundaries
    min_boundary_support: float = 0.6  # share of the drawn boundary with ridge evidence (z >= z_lo)
    z_strong: float = 4.0              # a ridge pixel with at least this z-score is 'strong evidence' of a line
    max_unexplained: float = 0.03      # share of the strong ridge pixels that lie away from every drawn boundary (missed boundaries / noise)
    exclude_border: bool = True
    # segmentation (dimensionless; tuned on development images only)
    z_lo: float = 2.0                  # a boundary pixel 'has ridge evidence' when its z-score is at least this
    line_frac: float = 0.16            # length scale of the oriented line filter along the boundary, in grain diameters
    h_frac: float = 0.25               # coarse pass: h of the h-minima as a fraction of the ridge contrast
    smooth_frac: float = 0.1           # coarse pass: smoothing of the ridge landscape, in grain diameters
    h_fine: float = 0.1                # fine pass: h of the h-minima as a fraction of the ridge contrast
    t_split: float = 7.0               # fine pass: a boundary inside a coarse region splits it if its significance is at least this
    intercept_angles: int = 12


@dataclass
class Measurement:
    status: str                        # determined | low_confidence | not_determined
    reasons: list
    stats: dict                        # grain_stats of the grains (no numbers when not_determined)
    flags: dict                        # the individual checks
    params_px: dict                    # every length of the analysis in pixels, for transparency
    intercept: dict
    display: dict = field(default_factory=dict)   # per quantity: result | indicative | hidden
    labels: Optional[np.ndarray] = field(default=None, repr=False)
    table: Optional[dict] = field(default=None, repr=False)
    settings: dict = field(default_factory=dict)


def max_pixel_nm(expected_grain_nm: float, min_px_per_grain: float = 10.0) -> float:
    """Largest pixel size at which grains of the expected size can still be resolved."""
    return expected_grain_nm / min_px_per_grain


def display_policy(status: str, stats: dict) -> dict:
    """What may be shown as a result. Size statistics: result when determined, indicative (to be marked) when low confidence,
    hidden otherwise. Alignment: result only when determined (and defined), hidden in every other case."""
    if status == "determined":
        return {"size": "result", "alignment": "result" if stats.get("alignment_determined") else "hidden"}
    if status == "low_confidence":
        return {"size": "indicative", "alignment": "hidden"}
    return {"size": "hidden", "alignment": "hidden"}


def displayed_stats(m: "Measurement") -> dict:
    """The statistics that may be shown, each group marked with its display level; hidden groups are left out."""
    st, out = m.stats, {"status": m.status, "reasons": m.reasons}
    size_keys = [k for k in st if k.startswith(("ecd_", "share_", "aspect")) or k == "n"]
    align_keys = [k for k in st if k.startswith(("alignment_", "axis_", "angular_"))]
    if m.display.get("size") != "hidden":
        out["size"] = {"level": m.display["size"], **{k: st[k] for k in size_keys}}
    if m.display.get("alignment") != "hidden":
        out["alignment"] = {"level": m.display["alignment"], **{k: st[k] for k in align_keys}}
    return out


def flatten(image_u8: np.ndarray, pixel_nm: float, s: Settings) -> np.ndarray:
    """Image in [0, 1] with the slow shading removed (Gaussian background, scale = a few expected grains)."""
    img = image_u8.astype(np.float32) / 255.0
    sigma_bg = float(np.clip(3.0 * s.expected_grain_nm / pixel_nm, 15.0, min(img.shape) / 6.0))
    return img - gaussian(img, sigma_bg, mode="reflect")


def oriented_ridge(f: np.ndarray, sigma_r: float, sigma_l: float, n_orient: int = 12) -> np.ndarray:
    """Bright-line response: the maximum over n_orient orientations of a second-derivative-of-Gaussian across the line
    (scale sigma_r = the line width) times a Gaussian along it (scale sigma_l)."""
    import cv2

    half = int(math.ceil(3.0 * max(sigma_r, sigma_l)))
    y, x = np.mgrid[-half : half + 1, -half : half + 1].astype(np.float32)
    best = None
    for k in range(n_orient):
        th = math.pi * k / n_orient
        u = x * math.cos(th) + y * math.sin(th)      # along the line
        v = -x * math.sin(th) + y * math.cos(th)     # across the line
        kern = -np.exp(-(u**2) / (2 * sigma_l**2)) * (v**2 / sigma_r**4 - 1.0 / sigma_r**2) * np.exp(-(v**2) / (2 * sigma_r**2))
        kern -= kern.mean()
        kern /= np.abs(kern).sum()
        resp = cv2.filter2D(f, cv2.CV_32F, kern.astype(np.float32), borderType=cv2.BORDER_REFLECT)
        best = resp if best is None else np.maximum(best, resp)
    return best


def zscore(r: np.ndarray) -> np.ndarray:
    med = float(np.median(r))
    mad = float(1.4826 * np.median(np.abs(r - med))) + 1e-12
    return (r - med) / mad


_DISK1 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)


def line_intercepts(mask: np.ndarray, pixel_nm: float, n_angles: int = 12) -> dict:
    """Mean linear intercept length of a boundary mask along test lines at n_angles directions (ASTM E112 / E1382 idea).
    The mask is thickened by one pixel, rotated and counted row by row inside the inscribed disc. Angle convention: direction of
    the test lines from +x, counter-clockwise, y up. Returns the mean over all lines and the per-angle values."""
    h, w = mask.shape
    yy, xx = np.mgrid[:h, :w]
    rad = min(h, w) / 2.0 - 2.0
    disc = (yy - (h - 1) / 2.0) ** 2 + (xx - (w - 1) / 2.0) ** 2 <= rad**2
    m0 = (ndi.binary_dilation(mask, structure=_DISK1) & disc).astype(np.float32)
    lengths, crossings, per = 0, 0, {}
    pair = disc[:, 1:] & disc[:, :-1]
    for k in range(n_angles):
        ang = 180.0 * k / n_angles
        rot = rotate(m0, -ang, resize=False, order=1, mode="constant", cval=0.0, preserve_range=True) > 0.5
        rising = rot[:, 1:] & ~rot[:, :-1] & pair
        n_c, length = int(rising.sum()), int(pair.sum())
        per[ang] = (length / max(n_c, 1)) * pixel_nm if n_c else float("inf")
        lengths += length
        crossings += n_c
    mean = (lengths / crossings) * pixel_nm if crossings else float("inf")
    finite = {a: v for a, v in per.items() if math.isfinite(v)}
    out = {"mean_nm": mean, "per_angle_nm": {str(int(a)): v for a, v in per.items()}}
    if len(finite) >= 3:
        a = np.radians(list(finite.keys()))
        v = np.array(list(finite.values()))
        zc = (v * np.exp(2j * a)).sum() / v.sum()
        out["anisotropy"] = float(abs(zc))
        out["axis_direction_deg"] = float(math.degrees(0.5 * np.angle(zc)))
        out["max_over_min"] = float(v.max() / v.min())
    return out


def _labels_to_boundary_mask(lab: np.ndarray) -> np.ndarray:
    b = np.zeros(lab.shape, bool)
    b[:, :-1] |= lab[:, :-1] != lab[:, 1:]
    b[:-1, :] |= lab[:-1, :] != lab[1:, :]
    return b


def _edge_stats(lab: np.ndarray, z: np.ndarray):
    """Boundaries between regions: for every adjacent pair, the sum of the ridge z-score over the shared pixel pairs and their number."""
    n = int(lab.max()) + 1
    a = np.concatenate([lab[:, :-1].ravel(), lab[:-1, :].ravel()])
    b = np.concatenate([lab[:, 1:].ravel(), lab[1:, :].ravel()])
    zz = np.concatenate([((z[:, :-1] + z[:, 1:]) / 2).ravel(), ((z[:-1, :] + z[1:, :]) / 2).ravel()])
    m = a != b
    a, b, zz = a[m], b[m], zz[m].astype(np.float64)
    lo, hi = np.minimum(a, b).astype(np.int64), np.maximum(a, b).astype(np.int64)
    uk, inv = np.unique(lo * n + hi, return_inverse=True)
    return uk // n, uk % n, np.bincount(inv, zz), np.bincount(inv).astype(np.float64)


def _significance(esum, ecnt, xi: float):
    """mean z of the boundary x sqrt(its length in correlation lengths of the filter, at least 1)"""
    return (esum / np.maximum(ecnt, 1.0)) * np.sqrt(np.maximum(ecnt / xi, 1.0))


def _seeded(r: np.ndarray, sigma: float, h_frac: float):
    e = gaussian(r, sigma)
    med = float(np.median(e))
    mad = float(1.4826 * np.median(np.abs(e - med))) + 1e-12
    ez = (e - med) / mad
    contrast = float(np.percentile(ez, 97) - np.percentile(ez, 20))
    seeds = cc_label(h_minima(ez, h_frac * contrast), connectivity=1)
    return watershed(ez, seeds), ez


def _relabel(lab: np.ndarray) -> np.ndarray:
    u, inv = np.unique(lab, return_inverse=True)
    return inv.reshape(lab.shape).astype(np.int32)


def _coarse(r: np.ndarray, d_px: float, s: Settings, min_area_px: float) -> np.ndarray:
    """Round-1 segmentation: seeded watershed on the ridge landscape smoothed over a fraction of the grain size; seeds whose basin
    is smaller than the minimum grain are removed and the watershed is repeated."""
    sig = max(1.0, s.smooth_frac * d_px)
    lab, ez = _seeded(r, sig, s.h_frac)
    e = gaussian(r, sig)
    ez = (e - np.median(e)) / (1.4826 * np.median(np.abs(e - np.median(e))) + 1e-12)
    areas = np.bincount(lab.ravel())
    small = areas < min_area_px
    if small.any():
        seeds = cc_label(h_minima(ez, s.h_frac * float(np.percentile(ez, 97) - np.percentile(ez, 20))), connectivity=1)
        seeds[small[np.minimum(seeds, len(small) - 1)] & (seeds > 0)] = 0
        lab = watershed(ez, seeds)
    return _relabel(lab)


def _fine(lab1: np.ndarray, r: np.ndarray, z: np.ndarray, sigma_f: float, xi: float, s: Settings, min_area_px: float):
    """Boundaries on the ridge crests and splits where the image supports them (see the module docstring, step 4)."""
    over, _ = _seeded(r, sigma_f, s.h_fine)
    over = _relabel(over)
    n = int(over.max()) + 1
    # coarse parent of every fine region: the coarse region with the largest overlap
    k1 = int(lab1.max()) + 1
    pair = np.bincount(over.ravel().astype(np.int64) * k1 + lab1.ravel(), minlength=n * k1).reshape(n, k1)
    parent = pair.argmax(1)
    ea, eb, esum, ecnt = _edge_stats(over, z)
    area = np.bincount(over.ravel(), minlength=n).astype(np.int64)
    alive = np.ones(n, bool)
    par_of = np.arange(n)
    ver = np.zeros(n, np.int64)
    adj: list = [dict() for _ in range(n)]
    for a, b, s_, c_ in zip(ea.tolist(), eb.tolist(), esum.tolist(), ecnt.tolist()):
        e = [s_, c_]
        adj[a][b] = e
        adj[b][a] = e

    def sig(e) -> float:
        return float(_significance(e[0], e[1], xi))

    def merge(a: int, b: int) -> int:
        adj[a].pop(b, None)
        adj[b].pop(a, None)
        for c, e in adj[b].items():
            del adj[c][b]
            if c in adj[a]:
                adj[a][c][0] += e[0]
                adj[a][c][1] += e[1]
            else:
                adj[a][c] = e
                adj[c][a] = e
        adj[b] = {}
        area[a] += area[b]
        alive[b] = False
        par_of[b] = a
        ver[a] += 1
        return a

    heap = [(sig(adj[int(a)][int(b)]), int(a), int(b), 0, 0) for a, b in zip(ea, eb) if parent[a] == parent[b]]
    heapq.heapify(heap)
    while heap:
        sc, a, b, va, vb = heapq.heappop(heap)
        if not (alive[a] and alive[b]) or ver[a] != va or ver[b] != vb:
            continue
        if sc >= s.t_split:
            break
        if area[a] < area[b]:
            a, b = b, a
        a = merge(a, b)
        for c, e in adj[a].items():
            if parent[c] == parent[a]:
                heapq.heappush(heap, (sig(e), a, c, int(ver[a]), int(ver[c])))
    # fragments below the minimum grain go to the neighbour with the strongest shared boundary (any parent)
    for r_ in sorted(np.flatnonzero(alive & (area < min_area_px)).tolist(), key=lambda q: area[q]):
        if not alive[r_] or area[r_] >= min_area_px or not adj[r_]:
            continue
        merge(max(adj[r_], key=lambda k: sig(adj[r_][k])), r_)
    root = np.arange(n)
    for i in range(n):
        j = i
        while par_of[j] != j:
            j = par_of[j]
        root[i] = j
    return _relabel(root[over]), {"n_fine_regions": n}


def analyze(image_u8: np.ndarray, pixel_nm: float, settings: Settings = Settings(), keep_labels: bool = True) -> Measurement:
    """Measure the grains of a micrograph (8-bit, databar footer already removed)."""
    s = settings
    reasons: list = []
    flags: dict = {}
    params_px = {"pixel_nm": pixel_nm, "expected_grain_px": s.expected_grain_nm / pixel_nm, "min_grain_px": s.min_grain_nm / pixel_nm}
    sd = {k: v for k, v in asdict(s).items()}

    # 0. pre-check: can grains of the expected size be resolved at this pixel size at all?
    flags["px_per_expected_grain"] = s.expected_grain_nm / pixel_nm
    if s.expected_grain_nm / pixel_nm < s.min_px_per_grain:
        reasons.append(
            f"grains of {s.expected_grain_nm:g} nm are only {s.expected_grain_nm / pixel_nm:.1f} px across at {pixel_nm:g} nm/px; "
            f"at least {s.min_px_per_grain:g} px are needed (pixel size of at most {max_pixel_nm(s.expected_grain_nm, s.min_px_per_grain):.0f} nm)"
        )
        st0 = {"determined": False, "n": 0, "reason": reasons[0]}
        return Measurement("not_determined", reasons, st0, flags, params_px, {}, display_policy("not_determined", st0), None, None, sd)

    # 1-4. flatten, ridge response, over-segmentation, merging; the grain scale of the second pass is the one measured in the first
    f = flatten(image_u8, pixel_nm, s)
    sigma_r = max(1.0, s.resolution_nm / 2.355 / pixel_nm)
    params_px["ridge_sigma_px"] = sigma_r
    min_area_px = math.pi / 4.0 * (s.min_grain_nm / pixel_nm) ** 2
    d_px = s.expected_grain_nm / pixel_nm
    for it in range(2):
        sigma_l = max(sigma_r, s.line_frac * d_px)
        r = oriented_ridge(f, sigma_r, sigma_l)
        z = zscore(r)
        xi = 2.0 * math.sqrt(math.pi) * sigma_l
        lab1 = _coarse(r, d_px, s, min_area_px)
        lab, info = _fine(lab1, r, z, max(1.0, sigma_r), xi, s, min_area_px)
        info["n_coarse_regions"] = int(lab1.max()) + 1
        info["n_regions"] = int(lab.max()) + 1
        tab = grain_table(lab, pixel_nm)
        complete = ~tab["touches_border"] & (tab["area_nm2"] >= math.pi / 4.0 * s.min_grain_nm**2)
        params_px[f"pass{it + 1}_grain_px"] = d_px
        if complete.sum() < 5:
            break
        d1 = float(np.median(np.sqrt(4.0 * tab["area_nm2"][complete] / math.pi)) / pixel_nm)
        if abs(d1 / d_px - 1.0) <= 0.3:
            break
        d_px = d1
    params_px.update(info)
    params_px["line_sigma_px"] = sigma_l
    params_px["final_grain_scale_px"] = d_px

    # 5. statistics of the complete grains of at least the minimum size
    keep = tab["area_nm2"] >= math.pi / 4.0 * s.min_grain_nm**2
    if s.exclude_border:
        keep &= ~tab["touches_border"]
    st = grain_stats(
        tab["area_nm2"][keep], tab["major_nm"][keep], tab["minor_nm"][keep], tab["theta_rad"][keep],
        target_nm=s.target_nm, window_nm=s.window_nm, min_grains=s.min_grains,
    )
    # 6. second statistic
    on_b = _labels_to_boundary_mask(lab)
    intercept = {"from_segmentation": line_intercepts(on_b, pixel_nm, s.intercept_angles)}

    # 7. status
    flags["n_grains"] = int(st["n"])
    flags["boundary_snr"] = float(np.median(z[on_b])) if on_b.any() else 0.0
    flags["boundary_support"] = float((z[on_b] >= s.z_lo).mean()) if on_b.any() else 0.0
    dist = ndi.distance_transform_edt(~on_b)
    strong = z >= s.z_strong
    tol = 2.0 + 0.25 * sigma_l
    flags["unexplained_fraction"] = float((strong & (dist > tol)).sum() / max(int(strong.sum()), 1))
    status = "determined"
    if not st["determined"]:
        status = "not_determined"
        reasons.append(st["reason"])
    else:
        med_px = st["ecd_median_nm"] / pixel_nm
        flags["median_ecd_px"] = med_px
        if med_px < s.min_px_per_grain:
            status = "not_determined"
            reasons.append(f"the measured grains are only {med_px:.1f} px across (at least {s.min_px_per_grain:g} needed): not resolved")
        else:
            if flags["boundary_snr"] < s.min_boundary_snr:
                status = "low_confidence"
                reasons.append(f"weak boundaries: median ridge z-score along the boundaries is {flags['boundary_snr']:.1f} (< {s.min_boundary_snr:g})")
            if flags["boundary_support"] < s.min_boundary_support:
                status = "low_confidence" if status == "determined" else status
                reasons.append(f"only {100 * flags['boundary_support']:.0f} % of the drawn boundary has ridge evidence (< {100 * s.min_boundary_support:.0f} %)")
            if flags["unexplained_fraction"] > s.max_unexplained:
                status = "low_confidence" if status == "determined" else status
                reasons.append(
                    f"{100 * flags['unexplained_fraction']:.0f} % of the strong line evidence in the image lies away from every drawn boundary "
                    f"(> {100 * s.max_unexplained:.0f} %): boundaries may have been missed"
                )
    if status == "not_determined":
        st = {"determined": False, "n": st["n"], "reason": "; ".join(reasons)}
    return Measurement(status, reasons, st, flags, params_px, intercept, display_policy(status, st),
                       lab if keep_labels else None, tab if keep_labels else None, sd)


def analyze_file(path, pixel_nm: float, settings: Settings = Settings()) -> Measurement:
    """Read an image file, cut the databar footer (legacy detection) and analyze the micrograph."""
    import cv2

    from .baseline import _module

    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"cannot read {path}")
    img, _found, _row = _module().crop_databar_footer(img)
    return analyze(img, pixel_nm, settings)
