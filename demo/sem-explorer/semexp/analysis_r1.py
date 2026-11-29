"""FROZEN: the round-1 analysis, byte-identical to semexp/analysis.py at commit c943769 except for this header. Used by
`tools/run_grid.py --analysis r1` to reproduce results/grid_v1.* (the record of round 1). Do not edit; improvements go into
semexp/analysis.py.

Note: the original module docstring reproduced below was not updated when the pipeline changed during development: it still
describes an earlier draft (Sato filter, hysteresis boundary mask, distance-transform markers). The code that produced grid_v1 is
the oriented line-filter bank with h-minima seeds and a seeded watershed on the smoothed ridge landscape."""
# ---- original module docstring of round 1 ----
# """
# Scale-aware grain analysis of a BSE micrograph with a bright boundary phase.
# 
# Every length that the user or the instrument decides is given in **nm** and converted with the pixel size; nothing is a fixed
# number of pixels except the unavoidable floor of the line scale (a boundary line cannot be narrower than about one pixel).
# 
# Pipeline (scikit-image / SciPy building blocks):
#   1. flatten the slow shading (Gaussian background, scale = a few grains);
#   2. ridge response for bright lines (Sato filter, scale = the boundary line width: beam resolution, at least 1 px);
#   3. robust z-score of the ridge response (median / MAD: most pixels are grain interior), boundary mask by hysteresis;
#   4. markers = grain interiors (distance transform of the complement of the boundary mask, h-maxima with h relative to the
#      grain size of a first pass: the data set their own scale, no prior size is used for the segmentation);
#   5. watershed on the ridge response: the boundaries run along the ridge crests, so the grain areas are not eroded by the
#      thickness of the boundary mask;
#   6. per grain: area, major and minor axis, orientation (second moments); the statistics of `stats.grain_stats`;
#   7. a second statistic of the final segmentation: the mean linear intercept length along test lines at several angles (the idea of
#      ASTM E112 / E1382) and its anisotropy. It is not an independent measurement (it uses the same boundaries) and is not part of
#      the status;
#   8. an honest status: "determined", "low_confidence" (the numbers are given but a check failed) or "not_determined"
#      (no numbers), with the reasons. The checks: pixels per grain (before and after the measurement), number of grains, and the
#      evidence for the drawn boundaries in the image (ridge z-score along them, and the share of them with z >= z_lo).
# """
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional

import numpy as np
from scipy import ndimage as ndi
from skimage.filters import gaussian
from skimage.measure import label as cc_label
from skimage.morphology import h_minima, skeletonize
from skimage.segmentation import watershed
from skimage.transform import rotate

from .regions import grain_table
from .stats import grain_stats


@dataclass(frozen=True)
class Settings:
    # what the user knows or wants (nm)
    expected_grain_nm: float = 300.0   # prior: used for the resolvability pre-check and the shading scale only
    target_nm: float = 300.0           # grains at or below this size count as "in range"
    window_nm: Optional[tuple[float, float]] = None
    min_grain_nm: float = 60.0         # objects smaller than this are not counted as grains
    resolution_nm: float = 10.0        # FWHM of the beam / detector response = the width of a boundary line
    # decisions of the status
    min_px_per_grain: float = 10.0     # grains must be at least this many pixels across (placeholder, set before the grid run)
    min_grains: int = 30
    min_boundary_snr: float = 2.0      # median ridge z-score along the final boundaries
    min_boundary_support: float = 0.6   # share of the drawn boundary with ridge evidence (z >= z_lo)
    exclude_border: bool = True
    # segmentation (dimensionless, tuned on development images only)
    z_lo: float = 2.0                  # a boundary pixel 'has ridge evidence' when its z-score is at least this
    h_frac: float = 0.25               # h of the h-minima as a fraction of the ridge contrast (97th minus 20th percentile of the z-score)
    line_frac: float = 0.2             # length scale of the oriented line filter along the boundary, in grain diameters
    smooth_frac: float = 0.1           # smoothing of the ridge landscape before the seeds, in grain diameters
    intercept_angles: int = 12


@dataclass
class Measurement:
    status: str                        # determined | low_confidence | not_determined
    reasons: list[str]
    stats: dict                        # grain_stats of the grains (empty numbers when not_determined)
    flags: dict                        # the individual checks
    params_px: dict                    # every length of the analysis in pixels, for transparency
    intercept: dict
    labels: Optional[np.ndarray] = field(default=None, repr=False)
    table: Optional[dict] = field(default=None, repr=False)
    settings: dict = field(default_factory=dict)


def px_per_grain(expected_grain_nm: float, pixel_nm: float) -> float:
    return expected_grain_nm / pixel_nm


def max_pixel_nm(expected_grain_nm: float, min_px_per_grain: float = 10.0) -> float:
    """Largest pixel size at which grains of the expected size can still be resolved."""
    return expected_grain_nm / min_px_per_grain


def flatten(image_u8: np.ndarray, pixel_nm: float, s: Settings) -> np.ndarray:
    """Image in [0, 1] with the slow shading removed (Gaussian background, scale = a few expected grains)."""
    img = image_u8.astype(np.float32) / 255.0
    sigma_bg = float(np.clip(3.0 * s.expected_grain_nm / pixel_nm, 15.0, min(img.shape) / 6.0))
    return img - gaussian(img, sigma_bg, mode="reflect")


def oriented_ridge(f: np.ndarray, sigma_r: float, sigma_l: float, n_orient: int = 12) -> np.ndarray:
    """Bright-line response: the maximum over n_orient orientations of a second-derivative-of-Gaussian across the line
    (scale sigma_r = the line width) times a Gaussian along it (scale sigma_l): averaging along the boundary raises the
    signal-to-noise ratio roughly by sqrt(2 sqrt(pi) sigma_l / 1 px) over an isotropic filter."""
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
    The mask is rotated and counted row by row inside the inscribed disc. Angle convention: direction of the test lines from +x,
    counter-clockwise, y up. Returns the mean over all lines, and the per-angle values."""
    h, w = mask.shape
    yy, xx = np.mgrid[:h, :w]
    rad = min(h, w) / 2.0 - 2.0
    disc = (yy - (h - 1) / 2.0) ** 2 + (xx - (w - 1) / 2.0) ** 2 <= rad**2
    # one-pixel lines break up when rotated and count the grid directions differently: thicken by 1 px and interpolate linearly
    m0 = (ndi.binary_dilation(mask, structure=_DISK1) & disc).astype(np.float32)
    lengths, crossings, per = 0, 0, {}
    pair = disc[:, 1:] & disc[:, :-1]
    for k in range(n_angles):
        ang = 180.0 * k / n_angles
        # rotating the image by -ang makes the lines at +ang from +x horizontal (skimage rotates counter-clockwise as displayed)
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
        # anisotropy of the intercept lengths: the long axis of elongated grains lies along the longest intercepts
        a = np.radians(list(finite.keys()))
        v = np.array(list(finite.values()))
        z = (v * np.exp(2j * a)).sum() / v.sum()
        out["anisotropy"] = float(abs(z))
        out["axis_direction_deg"] = float(math.degrees(0.5 * np.angle(z)))
        out["max_over_min"] = float(v.max() / v.min())
    return out


def _labels_to_boundary_mask(lab: np.ndarray) -> np.ndarray:
    b = np.zeros(lab.shape, bool)
    b[:, :-1] |= lab[:, :-1] != lab[:, 1:]
    b[:-1, :] |= lab[:-1, :] != lab[1:, :]
    return b


def analyze(image_u8: np.ndarray, pixel_nm: float, settings: Settings = Settings(), keep_labels: bool = True) -> Measurement:
    """Measure the grains of a micrograph (8-bit, databar footer already removed)."""
    s = settings
    reasons: list[str] = []
    flags: dict = {}
    params_px = {
        "pixel_nm": pixel_nm,
        "expected_grain_px": s.expected_grain_nm / pixel_nm,
        "min_grain_px": s.min_grain_nm / pixel_nm,
    }
    base = dict(settings={k: v for k, v in asdict(s).items()}, params_px=params_px)

    # 0. pre-check: can grains of the expected size be resolved at this pixel size at all?
    flags["px_per_expected_grain"] = s.expected_grain_nm / pixel_nm
    if s.expected_grain_nm / pixel_nm < s.min_px_per_grain:
        reasons.append(
            f"grains of {s.expected_grain_nm:g} nm are only {s.expected_grain_nm / pixel_nm:.1f} px across at {pixel_nm:g} nm/px; "
            f"at least {s.min_px_per_grain:g} px are needed (pixel size of at most {max_pixel_nm(s.expected_grain_nm, s.min_px_per_grain):.0f} nm)"
        )
        return Measurement("not_determined", reasons, {"determined": False, "n": 0, "reason": reasons[0]}, flags, params_px, {}, None, None, base["settings"])

    # 1. flatten; 2-5. oriented ridge response and seeded watershed; the grain scale of the second pass is the one measured in the first
    f = flatten(image_u8, pixel_nm, s)
    sigma_r = max(1.0, s.resolution_nm / 2.355 / pixel_nm)
    params_px["ridge_sigma_px"] = sigma_r
    min_area_px = math.pi / 4.0 * (s.min_grain_nm / pixel_nm) ** 2
    d_px = s.expected_grain_nm / pixel_nm
    for it in range(2):
        sigma_l = max(sigma_r, s.line_frac * d_px)
        r = oriented_ridge(f, sigma_r, sigma_l)
        z = zscore(r)
        lab, ez, info = _segment(r, d_px, s.h_frac, s.smooth_frac, min_area_px)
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
    # 6. statistics of the complete grains of at least the minimum size
    keep = tab["area_nm2"] >= math.pi / 4.0 * s.min_grain_nm**2
    if s.exclude_border:
        keep &= ~tab["touches_border"]
    st = grain_stats(
        tab["area_nm2"][keep], tab["major_nm"][keep], tab["minor_nm"][keep], tab["theta_rad"][keep],
        target_nm=s.target_nm, window_nm=s.window_nm, min_grains=s.min_grains,
    )
    # 7. intercepts of the final segmentation: a second statistic (mean intercept length and its anisotropy)
    on_b = _labels_to_boundary_mask(lab)
    intercept = {"from_segmentation": line_intercepts(on_b, pixel_nm, s.intercept_angles)}

    # 8. status
    flags["n_grains"] = int(st["n"])
    flags["boundary_snr"] = float(np.median(z[on_b])) if on_b.any() else 0.0          # ridge evidence on the drawn boundaries
    flags["boundary_support"] = float((z[on_b] >= s.z_lo).mean()) if on_b.any() else 0.0  # share of the boundary with evidence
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
    if status == "not_determined":
        st = {"determined": False, "n": st["n"], "reason": "; ".join(reasons)}
    return Measurement(status, reasons, st, flags, params_px, intercept, lab if keep_labels else None, tab if keep_labels else None, base["settings"])


def _segment(r: np.ndarray, d_px: float, h_frac: float, smooth_frac: float, min_area_px: float):
    """Seeded watershed on the smoothed ridge landscape. Seeds = h-minima (h relative to the ridge contrast); seeds whose basin is
    smaller than the minimum grain are removed and the watershed is repeated (their pixels go to the neighbours)."""
    sig_e = max(1.0, smooth_frac * d_px)
    e = gaussian(r, sig_e)
    med = float(np.median(e))
    mad = float(1.4826 * np.median(np.abs(e - med))) + 1e-12
    ez = (e - med) / mad
    contrast = float(np.percentile(ez, 97) - np.percentile(ez, 20))
    h = h_frac * contrast
    seeds = cc_label(h_minima(ez, h), connectivity=1)
    lab = watershed(ez, seeds)
    areas = np.bincount(lab.ravel(), minlength=int(seeds.max()) + 1)
    small = areas < min_area_px
    small[0] = False
    if small.any():
        seeds[small[seeds]] = 0
        lab = watershed(ez, seeds)
    u, inv = np.unique(lab, return_inverse=True)
    lab = inv.reshape(lab.shape).astype(np.int32)
    return lab, ez, {"seed_smoothing_px": sig_e, "h_ez": h, "n_regions": int(lab.max()) + 1}


def analyze_file(path, pixel_nm: float, settings: Settings = Settings()) -> Measurement:
    """Read an image file, cut the databar footer (legacy detection) and analyze the micrograph."""
    import cv2

    from .baseline import _module

    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"cannot read {path}")
    img, _found, _row = _module().crop_databar_footer(img)
    return analyze(img, pixel_nm, settings)
