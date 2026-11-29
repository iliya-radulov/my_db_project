"""
Measurement of the alignment of platelets seen edge-on on a fracture surface (SE-like images with topographic contrast), without any
segmentation; and an experimental chord (apparent thickness) detector that is NOT offered as a result.

**Alignment** (validated on synthetic images, see the README): the gradient structure tensor (the method of the OrientationJ plugin).
Per pixel the dominant gradient direction (normal to the platelets) from tensors averaged over a window of a few tens of nm; the
platelet axis is the normal rotated by 90 degrees. The order parameter S = |sum w exp(2 i theta)| / sum w (w = gradient energy), the mean
axis direction and the angular spread use the definitions of ``stats.py``. Note that this S is a property of the *texture*: on the
synthetic images it runs about 0.1 below the order parameter of the individual platelets (a definition difference, consistent in sign
and size); the direction is accurate to about 2 degrees.

**Status and display** as for the grain analysis: not determined (with the reason) when the platelets are too fine in pixels; low
confidence when the alignment differs between the four quarters of the image (the texture is not uniform or too noisy: a global number
is then an average of different things); the alignment is shown as a result only when the status is "determined", the direction only
when S is at least ``min_alignment`` (below that there is no common direction).

**Apparent thickness** (chord across the platelets, ``detect_chords``): edge detection along profiles across the rotated image.
On synthetic images with known truth it is **not reliable**: the median chord came out between 0.6 and 2.5 times the true one depending
on the thickness (thin platelets are over-estimated, noise splits thick ones, no setting of the smoothing scales or of the prominence
fixes it), and a spectral estimate (centroid across the platelets) is dominated by the width of the bright rims. It is kept only so that
this finding can be reproduced; ``analyze_fracture`` does not report it.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional

import numpy as np
from scipy import ndimage as ndi
from scipy.signal import find_peaks


@dataclass(frozen=True)
class FractureSettings:
    expected_thickness_nm: float = 200.0   # prior: only for the resolvability pre-check
    min_px_per_platelet: float = 3.0       # platelets must be at least this many pixels thick (set before the grid run)
    gradient_nm: float = 12.0          # scale of the gradient (about the beam resolution), at least 1 px
    window_nm: float = 60.0            # averaging window of the structure tensor
    min_alignment: float = 0.3         # below this order parameter there is no common direction
    max_quadrant_deviation_deg: float = 10.0   # the axes of the four quarters must lie within this of the global axis
    min_quadrant_S: float = 0.3
    # experimental chord detector (not used by analyze_fracture)
    target_nm: float = 300.0
    along_nm: float = 60.0
    across_nm: float = 12.0
    prominence: float = 3.0


@dataclass
class FractureMeasurement:
    status: str
    reasons: list
    alignment: dict
    flags: dict
    display: dict
    settings: dict = field(default_factory=dict)


def structure_tensor_orientation(img: np.ndarray, pixel_nm: float, s: FractureSettings) -> dict:
    a = img.astype(np.float32)
    sg = max(1.0, s.gradient_nm / pixel_nm)
    sw = max(3.0, s.window_nm / pixel_nm)
    gx = ndi.gaussian_filter(a, sg, order=(0, 1))
    gy = ndi.gaussian_filter(a, sg, order=(1, 0))
    jxx, jyy, jxy = (ndi.gaussian_filter(v, sw) for v in (gx * gx, gy * gy, gx * gy))
    th_n = 0.5 * np.arctan2(2 * jxy, jxx - jyy)            # gradient direction, image coordinates (y down)
    tr = jxx + jyy
    coh = np.sqrt((jxx - jyy) ** 2 + 4 * jxy**2) / (tr + 1e-12)
    th = -(th_n + np.pi / 2)                               # platelet axis from +x, counter-clockwise, y up
    w = tr / (tr.sum() + 1e-12)
    zc = (w * np.exp(2j * th)).sum()
    S = float(min(abs(zc), 1.0))
    return {
        "S": S,
        "axis_deg": float(math.degrees(0.5 * np.angle(zc))),
        "angular_spread_deg": float(math.degrees(0.5 * math.sqrt(-2.0 * math.log(max(S, 1e-12))))),
        "coherence_median": float(np.median(coh)),
    }


def _rotate(a: np.ndarray, axis_deg: float) -> np.ndarray:
    import cv2

    h, w = a.shape
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), -axis_deg, 1.0)
    return cv2.warpAffine(a, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def detect_chords(img: np.ndarray, pixel_nm: float, axis_deg: float, s: FractureSettings, margin: float = 0.25) -> tuple:
    """Chords (nm) across the platelets and the median prominence/noise ratio of the detected edges."""
    a = img.astype(np.float32)
    a = a - ndi.gaussian_filter(a, min(a.shape) / 8.0)
    r = _rotate(a, axis_deg)
    h, w = r.shape
    y0, y1, x0, x1 = int(h * margin), int(h * (1 - margin)), int(w * margin), int(w * (1 - margin))
    sub = r[y0:y1, x0:x1]
    sx = max(1.0, s.along_nm / pixel_nm)
    sy = max(1.0, s.across_nm / pixel_nm)
    sm = ndi.gaussian_filter(sub, (sy, sx))
    base = ndi.gaussian_filter(sub, (3.0 * sy + 2.0, sx))
    det = sm - base                                         # rims = peaks of the detail across the platelets
    mad = 1.4826 * np.median(np.abs(det - np.median(det))) + 1e-9
    chords, prom = [], []
    step = max(1, int(round(sx)))                           # columns closer than the smoothing length are not independent
    for c in range(0, det.shape[1], step):
        pk, pr = find_peaks(det[:, c], prominence=s.prominence * mad)
        if len(pk) >= 2:
            chords.append(np.diff(pk) * pixel_nm)
            prom.append(pr["prominences"] / mad)
    if not chords:
        return np.array([]), 0.0
    return np.concatenate(chords), float(np.median(np.concatenate(prom)))


def display_policy(status: str, S: Optional[float] = None, min_alignment: float = 0.3) -> dict:
    """Alignment: a result only when the status is determined; the direction only when there is a common direction."""
    if status == "determined":
        return {"alignment": "result", "direction": "result" if (S is not None and S >= min_alignment) else "hidden"}
    if status == "low_confidence":
        return {"alignment": "hidden", "direction": "hidden"}
    return {"alignment": "hidden", "direction": "hidden"}


def _quadrants(img: np.ndarray, pixel_nm: float, s: FractureSettings) -> list:
    h, w = img.shape
    out = []
    for ys, xs in ((slice(0, h // 2), slice(0, w // 2)), (slice(0, h // 2), slice(w // 2, w)),
                   (slice(h // 2, h), slice(0, w // 2)), (slice(h // 2, h), slice(w // 2, w))):
        out.append(structure_tensor_orientation(img[ys, xs], pixel_nm, s))
    return out


def analyze_fracture(image_u8: np.ndarray, pixel_nm: float, settings: FractureSettings = FractureSettings()) -> FractureMeasurement:
    s = settings
    sd = asdict(s)
    reasons: list = []
    flags: dict = {"expected_px_per_platelet": s.expected_thickness_nm / pixel_nm}
    if s.expected_thickness_nm / pixel_nm < s.min_px_per_platelet:
        reasons.append(
            f"platelets of {s.expected_thickness_nm:g} nm are only {s.expected_thickness_nm / pixel_nm:.1f} px thick at {pixel_nm:g} nm/px; "
            f"at least {s.min_px_per_platelet:g} px are needed (pixel size of at most {s.expected_thickness_nm / s.min_px_per_platelet:.0f} nm)"
        )
        return FractureMeasurement("not_determined", reasons, {}, flags, display_policy("not_determined"), sd)
    img = image_u8.astype(np.float32) / 255.0
    al = structure_tensor_orientation(img, pixel_nm, s)
    quads = _quadrants(img, pixel_nm, s)
    dev = [abs((q["axis_deg"] - al["axis_deg"] + 90.0) % 180.0 - 90.0) for q in quads]
    flags.update(S=al["S"], coherence_median=al["coherence_median"], quadrant_S=[q["S"] for q in quads], quadrant_deviation_deg=dev)
    status = "determined"
    if al["S"] >= s.min_alignment:      # a direction exists: it must be the same in all parts of the image
        if min(q["S"] for q in quads) < s.min_quadrant_S or max(dev) > s.max_quadrant_deviation_deg:
            status = "low_confidence"
            reasons.append(
                f"the alignment differs between the four quarters of the image (axis deviations up to {max(dev):.0f} deg, order parameter "
                f"{min(q['S'] for q in quads):.2f} to {max(q['S'] for q in quads):.2f}): the global value is an average of different things or noise"
            )
    alignment = {"S": al["S"], "axis_deg": al["axis_deg"], "angular_spread_deg": al["angular_spread_deg"], "has_direction": al["S"] >= s.min_alignment}
    return FractureMeasurement(status, reasons, alignment, flags, display_policy(status, al["S"], s.min_alignment), sd)
