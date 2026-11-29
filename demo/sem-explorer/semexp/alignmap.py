"""
Aligned area fraction: how much of an image is covered by platelets that are parallel to the dominant direction.

One order parameter per image (``fracture.analyze_fracture``) cannot describe a sample whose alignment varies from place to place: in
the images of hot-deformed magnets the platelets are parallel in one part of a field and not in another (poor compaction, slow
deformation, extrusion-like flow at the edge), and an image can have S = 0.8 or S = 0.2 on the same sample. This module measures the
**fraction of the area that is aligned**, with the same structure tensor (the same gradient scale and conventions) but evaluated locally.

Method
------
1. Structure tensor from the gradients (scale ``gradient_nm``), integrated with a Gaussian window of ``window_sigma_nm``: the local axis of
   the platelets and the local coherence (0 = no preferred direction, 1 = one direction) at every pixel. The window is scaled in nm, so
   that it holds a similar number of platelets at every pixel size.
2. A pixel is **oriented** if its coherence is at least ``min_coherence``.
3. The **dominant axis** is the circular mean of the oriented pixels, re-estimated three times from the pixels within ``trim_deg`` of the
   previous estimate (a trimmed mean: a rotated or random region does not drag it away).
4. A pixel is **aligned** if it is oriented and its axis is within ``tolerance_deg`` of the dominant axis. The aligned area fraction is the
   share of the valid area (a border of two window sigmas is left out) that is aligned. The fractions for two other tolerances, the oriented
   fraction (what is not oriented is isotropic or unresolved) and the share of the oriented area along the dominant axis are given too.
5. Status: ``not_determined`` when the platelets are too thin for the pixel size (the same rule as ``analyze_fracture``); ``low_confidence``
   when a second direction takes almost as much area as the first (which one is dominant is then ambiguous); otherwise ``determined``.
   An image with less than ``min_oriented_fraction`` of oriented area has no common direction: its aligned fraction is 0 and the status is
   ``determined`` (it is a result: not aligned).

Like the other measurements the value is a result only when the status is ``determined`` (``display_policy``).
The quantity is relative to the **dominant direction found in the image**, not to a pressing direction.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional

import numpy as np
from scipy import ndimage as ndi

from .fracture import display_policy


@dataclass(frozen=True)
class AlignMapSettings:
    expected_thickness_nm: float = 75.0    # prior: only for the resolvability pre-check
    min_px_per_platelet: float = 3.0
    gradient_nm: float = 12.0
    window_sigma_nm: float = 150.0         # Gaussian integration window of the local structure tensor
    min_coherence: float = 0.4
    tolerance_deg: float = 20.0
    extra_tolerances_deg: tuple = (10.0, 30.0)
    trim_deg: float = 30.0
    min_oriented_fraction: float = 0.05
    border_sigmas: float = 2.0
    two_direction_ratio: float = 0.8
    min_signal_to_noise: float = 0.9       # image-level guard (see ``signal_to_noise``): the floor of the lowest ratio of the validation images (0.97 to 3.96)


@dataclass
class AlignedAreaMeasurement:
    status: str
    reasons: list
    aligned_fraction: Optional[float]
    fractions_by_tolerance: dict
    oriented_fraction: Optional[float]
    aligned_given_oriented: Optional[float]
    axis_deg: Optional[float]
    second_axis_deg: Optional[float]
    second_fraction: Optional[float]
    display: dict
    settings: dict = field(default_factory=dict)
    signal_to_noise: Optional[float] = None


def signal_to_noise(image_u8: np.ndarray, pixel_nm: float, gradient_nm: float = 12.0, scale_nm: float = 45.0) -> float:
    """Platelet-scale texture over noise: the standard deviation of the band-pass (Gaussian of the gradient scale minus Gaussian of ``scale_nm``)
    divided by the white-noise sigma estimated from neighbouring-pixel differences (median absolute deviation). An image whose platelet-scale
    texture is as weak as its noise (ratio about 1 or less) gives windows whose coherence is dominated by noise: the aligned fraction cannot be read."""
    a = image_u8.astype(np.float64)
    d = (a[:, 1:] - a[:, :-1]).ravel()
    noise = 1.4826 * np.median(np.abs(d - np.median(d))) / math.sqrt(2.0) + 1e-9
    lo = max(1.0, gradient_nm / pixel_nm)
    hi = max(2.0 * lo + 1.0, scale_nm / pixel_nm)
    bp = ndi.gaussian_filter(a, lo) - ndi.gaussian_filter(a, hi)
    return float(bp.std() / noise)


def orientation_field(img: np.ndarray, pixel_nm: float, s: AlignMapSettings) -> dict:
    """Local platelet axis (radians, from +x counter-clockwise, y up), coherence and gradient energy at every pixel."""
    a = img.astype(np.float32)
    sg = max(1.0, s.gradient_nm / pixel_nm)
    sw = max(3.0, s.window_sigma_nm / pixel_nm)
    gx = ndi.gaussian_filter(a, sg, order=(0, 1))
    gy = ndi.gaussian_filter(a, sg, order=(1, 0))
    jxx, jyy, jxy = (ndi.gaussian_filter(v, sw) for v in (gx * gx, gy * gy, gx * gy))
    th_n = 0.5 * np.arctan2(2 * jxy, jxx - jyy)                      # gradient direction, image coordinates (y down)
    tr = jxx + jyy
    coh = np.sqrt((jxx - jyy) ** 2 + 4 * jxy**2) / (tr + 1e-12)
    th = -(th_n + np.pi / 2)                                          # platelet axis, y up (the convention of fracture.py)
    return {"theta": th, "coherence": coh, "energy": tr, "window_sigma_px": sw}


def _axis_diff(theta: np.ndarray, axis: float) -> np.ndarray:
    """Absolute difference of two axes (mod pi), in radians, 0 to pi/2."""
    d = np.abs((theta - axis + np.pi / 2) % np.pi - np.pi / 2)
    return d


def _weighted_median(x: np.ndarray, w: np.ndarray) -> float:
    o = np.argsort(x)
    x, w = x[o], w[o]
    c = np.cumsum(w)
    return float(x[min(int(np.searchsorted(c, 0.5 * c[-1])), len(x) - 1)])


def _dominant_axis(theta: np.ndarray, weight: np.ndarray, trim: float, n_iter: int = 3) -> Optional[float]:
    if weight.sum() <= 0:
        return None
    z = (weight * np.exp(2j * theta)).sum()
    if abs(z) < 1e-12:
        return None
    axis = 0.5 * np.angle(z)
    for _ in range(n_iter):
        keep = _axis_diff(theta, axis) <= trim
        if not keep.any():
            break
        z = (weight[keep] * np.exp(2j * theta[keep])).sum()
        if abs(z) < 1e-12:
            break
        axis = 0.5 * np.angle(z)
    return float(axis)


def measure_aligned_area(image_u8: np.ndarray, pixel_nm: float, settings: AlignMapSettings = AlignMapSettings(), return_maps: bool = False):
    """Aligned area fraction of an 8 bit image. With ``return_maps`` a dict of the local axis, coherence and masks is returned as well."""
    s = settings
    sd = asdict(s)
    reasons: list = []
    if s.expected_thickness_nm / pixel_nm < s.min_px_per_platelet:
        reasons.append(f"platelets of {s.expected_thickness_nm:g} nm are only {s.expected_thickness_nm / pixel_nm:.1f} px thick at {pixel_nm:g} nm/px; "
                       f"at least {s.min_px_per_platelet:g} px are needed (pixel size of at most {s.expected_thickness_nm / s.min_px_per_platelet:.0f} nm)")
        m = AlignedAreaMeasurement("not_determined", reasons, None, {}, None, None, None, None, None, display_policy("not_determined"), sd)
        return (m, None) if return_maps else m
    snr = signal_to_noise(image_u8, pixel_nm, s.gradient_nm)
    if snr < s.min_signal_to_noise:
        reasons.append(f"the platelet-scale texture is only {snr:.2f} times the noise; the measure was validated on images with at least {s.min_signal_to_noise:g}: "
                       "the local alignment cannot be read from such an image (a flat result is then 'not measurable', not 'not aligned')")
        m = AlignedAreaMeasurement("not_determined", reasons, None, {}, None, None, None, None, None, display_policy("not_determined"), sd, snr)
        return (m, None) if return_maps else m
    img = image_u8.astype(np.float32) / 255.0
    f = orientation_field(img, pixel_nm, s)
    th, coh = f["theta"], f["coherence"]
    h, w = th.shape
    b = int(math.ceil(s.border_sigmas * f["window_sigma_px"]))
    valid = np.zeros((h, w), bool)
    valid[b:h - b, b:w - b] = True
    if valid.sum() < 100:
        valid[:] = True
    oriented = (coh >= s.min_coherence) & valid
    n_valid = float(valid.sum())
    oriented_fraction = float(oriented.sum() / n_valid)
    maps = {"theta": th, "coherence": coh, "valid": valid, "oriented": oriented}
    if oriented_fraction < s.min_oriented_fraction:
        reasons.append(f"only {100 * oriented_fraction:.1f} % of the area is oriented (coherence of at least {s.min_coherence:g}): no common direction")
        m = AlignedAreaMeasurement("determined", reasons, 0.0, {f"{t:g}": 0.0 for t in (s.tolerance_deg,) + tuple(s.extra_tolerances_deg)}, oriented_fraction, 0.0, None, None, None,
                                   {"alignment": "result", "direction": "hidden"}, sd, snr)
        return (m, maps) if return_maps else m
    thv, wv = th[oriented], coh[oriented]
    axis = _dominant_axis(thv, wv, math.radians(s.trim_deg))
    diff = _axis_diff(th, axis)
    fr = {}
    for t in (s.tolerance_deg,) + tuple(s.extra_tolerances_deg):
        fr[f"{t:g}"] = float(((diff <= math.radians(t)) & oriented).sum() / n_valid)
    aligned = (diff <= math.radians(s.tolerance_deg)) & oriented
    aligned_fraction = float(aligned.sum() / n_valid)
    # a second direction among the oriented pixels that are not along the first
    rest = oriented & (diff > math.radians(s.trim_deg))
    second_axis = second_fraction = None
    if rest.sum() > 0.02 * n_valid:
        second_axis = _dominant_axis(th[rest], coh[rest], math.radians(s.trim_deg))
        if second_axis is not None:
            d2 = _axis_diff(th, second_axis)
            second_fraction = float(((d2 <= math.radians(s.tolerance_deg)) & oriented).sum() / n_valid)
    status = "determined"
    if second_fraction is not None and aligned_fraction > 0 and second_fraction >= s.two_direction_ratio * aligned_fraction:
        status = "low_confidence"
        reasons.append(f"a second direction ({math.degrees(second_axis):.0f} deg) covers {100 * second_fraction:.0f} % of the area, almost as much as the first "
                       f"({100 * aligned_fraction:.0f} %): which one is dominant is ambiguous")
    maps.update({"aligned": aligned, "axis": axis, "signal_to_noise": snr})
    m = AlignedAreaMeasurement(status, reasons, aligned_fraction, fr, oriented_fraction, float(aligned.sum() / max(oriented.sum(), 1)), float(math.degrees(axis)),
                               None if second_axis is None else float(math.degrees(second_axis)), second_fraction,
                               {"alignment": "result" if status == "determined" else "hidden", "direction": "result" if status == "determined" else "hidden"}, sd, snr)
    return (m, maps) if return_maps else m


# --------------------------------------------------------------------------------------------------
# region map: four classes instead of one fraction
# --------------------------------------------------------------------------------------------------
REGION_CLASSES = ("aligned", "other_direction", "isotropic", "no_texture")


@dataclass(frozen=True)
class RegionMapSettings(AlignMapSettings):
    """Settings of ``classify_regions``: those of the aligned area fraction plus the texture test."""
    texture_ratio: float = 1.0              # a pixel is textured only when its local platelet-scale energy is at least this many times the noise-only expectation (a floor)
    relative_texture: float = 0.35          # ... and at least this fraction of the energy of the textured part of the image (the 85th percentile of the local energy)
    reference_percentile: float = 85.0
    lamellar_band_deg: float = 45.0         # the lamellar areas for the orientation scatter: oriented pixels within this angle of the dominant axis
    min_lamellar_fraction: float = 0.15     # no scatter is given when they cover less than this share of the valid area (granular images have 5 to 9 % oriented pixels by chance)
    max_no_texture_fraction: float = 0.8    # more of the area without texture than this: the image is not measurable
    min_signal_to_noise: float = 1.5        # below this the platelet-scale texture is too weak against the noise for the texture test (development images: errors up to 0.18 below 1.5)


@dataclass
class RegionMapMeasurement:
    status: str
    reasons: list
    shares: Optional[dict]                  # share of the valid area in each class (they add up to 1)
    axis_deg: Optional[float]
    second_axis_deg: Optional[float]
    second_share: Optional[float]
    display: dict
    settings: dict = field(default_factory=dict)
    signal_to_noise: Optional[float] = None
    noise: Optional[dict] = None            # the noise estimate that the texture floor and the signal-to-noise guard use: sigma (grey levels), correlation length (px), method
    lamellar_scatter_deg: Optional[float] = None    # robust scatter (1.4826 x the coherence-weighted median of the absolute deviation) of the local orientation from the dominant axis, over the oriented pixels within 45 deg of it
    lamellar_fraction: Optional[float] = None       # share of the valid area that these pixels cover

    @property
    def non_lamellar(self) -> Optional[float]:
        """Share of the area that is not lamellar and aligned or along another direction: isotropic + no texture. The two are not validated separately (coarse equiaxed grains
        and smooth areas are confused where the grains are large), their sum is."""
        return None if self.shares is None else float(self.shares["isotropic"] + self.shares["no_texture"])


_SECOND_DIFFERENCE = np.array([[1.0, -2.0, 1.0], [-2.0, 4.0, -2.0], [1.0, -2.0, 1.0]])
SATURATED_LAG_RATIO = 3.0         # var(lag 2) / var(lag 1) at or above this: a noise correlation of 1.1 px or more (the validated range ends at 1.2 px) cannot be told from the texture
NOISE_BLOCK_PX = 16               # the noise is read in blocks of this size ...
NOISE_BLOCK_PERCENTILE = 15.0     # ... from the smoothest blocks (the lowest variance of the lag-1 differences): the texture contributes least there


def noise_second_difference(a: np.ndarray) -> float:
    """White-noise standard deviation from a second-difference mask (it suppresses smooth texture; for white noise the response has a standard deviation of
    6 sigma). Accurate for white or weakly correlated noise; it under-estimates noise that is correlated over a pixel or more."""
    r = ndi.convolve(a, _SECOND_DIFFERENCE, mode="reflect")[1:-1, 1:-1].ravel()
    return float(1.4826 * np.median(np.abs(r - np.median(r))) / 6.0)


def noise_model(a: np.ndarray) -> tuple:
    """(total standard deviation, correlation length in pixels, method) of the pixel noise. Method ``lag``: from the differences at lag 1 and lag 2 in the smoothest
    blocks of the image (version 1 used the whole image, where the texture of the platelets inflates the differences), assuming Gaussian-correlated noise,
    rho(k) = exp(-k^2 / (4 sigma_c^2)), so that var2 / var1 = 1 + rho1 + rho1^2 + rho1^3; white noise gives sigma_c = 0. When that ratio is 3.0 or more the differences
    are dominated by the texture (version 1 returned a noise of 50 to 150 grey levels and a correlation length of 12 px on very clean images): method ``second_difference``,
    a white-noise estimate that suppresses smooth texture. Noise correlated over about 1.1 px or more cannot be told from texture and is under-estimated there."""
    d1 = a[:, 1:-1] - a[:, :-2]
    d2 = a[:, 2:] - a[:, :-2]
    h, w = d1.shape
    b = NOISE_BLOCK_PX
    ny, nx = h // b, w // b
    if ny * nx < 20:                                       # a small image: all pixels as one block
        v1, v2 = float(d1.var()) + 1e-12, float(d2.var()) + 1e-12
    else:
        V1 = d1[:ny * b, :nx * b].reshape(ny, b, nx, b).var(axis=(1, 3)).ravel()
        V2 = d2[:ny * b, :nx * b].reshape(ny, b, nx, b).var(axis=(1, 3)).ravel()
        sel = V1 <= np.percentile(V1, NOISE_BLOCK_PERCENTILE)
        v1, v2 = float(np.median(V1[sel])) + 1e-12, float(np.median(V2[sel])) + 1e-12
    if v2 / v1 >= SATURATED_LAG_RATIO:
        return noise_second_difference(a), 0.0, "second_difference"
    q = max(v2 / v1, 1.0)
    lo_r, hi_r = 0.0, 0.999
    for _ in range(40):                                   # solve 1 + r + r^2 + r^3 = q
        mid = 0.5 * (lo_r + hi_r)
        if 1 + mid + mid**2 + mid**3 < q:
            lo_r = mid
        else:
            hi_r = mid
    rho1 = 0.5 * (lo_r + hi_r)
    sigma = math.sqrt(v1 / (2.0 * (1.0 - rho1)))
    sigma_c = 0.0 if rho1 < 0.05 else 1.0 / (2.0 * math.sqrt(-math.log(rho1)))
    return float(sigma), float(sigma_c), "lag"


def _noise_energy(shape, sigma: float, sigma_c: float, lo: float, hi: float, sw: float) -> float:
    """Mean of the windowed squared band-pass of simulated noise with the fitted correlation: what pure noise gives at the platelet scale."""
    n = np.random.default_rng(12345).normal(size=shape)
    if sigma_c > 0:
        n = ndi.gaussian_filter(n, sigma_c)
    n *= sigma / (n.std() + 1e-12)
    b = ndi.gaussian_filter(n, lo) - ndi.gaussian_filter(n, hi)
    return float(ndi.gaussian_filter(b * b, sw).mean())


def classify_regions(image_u8: np.ndarray, pixel_nm: float, settings: RegionMapSettings = RegionMapSettings(), return_maps: bool = False):
    """Label every pixel of the valid area as ``aligned`` (textured, oriented, along the dominant axis), ``other_direction`` (textured, oriented, along another
    direction), ``isotropic`` (textured but without a common direction: equiaxed grains, platelets seen face-on, platelets in random directions) or
    ``no_texture`` (the local platelet-scale energy is not above the noise: smooth blocks, flat or noise-dominated regions). Returns the shares of the four classes."""
    s = settings
    sd = asdict(s)
    reasons: list = []
    if s.expected_thickness_nm / pixel_nm < s.min_px_per_platelet:
        reasons.append(f"platelets of {s.expected_thickness_nm:g} nm are only {s.expected_thickness_nm / pixel_nm:.1f} px thick at {pixel_nm:g} nm/px; "
                       f"at least {s.min_px_per_platelet:g} px are needed (pixel size of at most {s.expected_thickness_nm / s.min_px_per_platelet:.0f} nm)")
        m = RegionMapMeasurement("not_determined", reasons, None, None, None, None, display_policy("not_determined"), sd)
        return (m, None) if return_maps else m
    a = image_u8.astype(np.float64)
    sigma, sigma_c, noise_method = noise_model(a)
    lo = max(1.0, s.gradient_nm / pixel_nm)
    hi = max(2.0 * lo + 1.0, 45.0 / pixel_nm)
    sw = max(3.0, s.window_sigma_nm / pixel_nm)
    bp = ndi.gaussian_filter(a, lo) - ndi.gaussian_filter(a, hi)
    energy = ndi.gaussian_filter(bp * bp, sw)
    e_noise = _noise_energy(a.shape, sigma, sigma_c, lo, hi, sw)
    nv0 = energy.shape
    b0 = int(math.ceil(s.border_sigmas * sw))
    core = energy[b0:nv0[0] - b0, b0:nv0[1] - b0] if min(nv0) > 2 * b0 + 10 else energy
    e_ref = float(np.percentile(core, s.reference_percentile))
    threshold = max(s.texture_ratio * e_noise, s.relative_texture * e_ref)
    textured = energy >= threshold
    snr = float(math.sqrt(bp.var() / max(_noise_energy(a.shape, sigma, sigma_c, lo, hi, 1e-3), 1e-12)))      # band-pass std over the noise-only band-pass std
    if snr < s.min_signal_to_noise:
        reasons.append(f"the platelet-scale texture is too weak against the noise (signal-to-noise {snr:.2f}, at least {s.min_signal_to_noise:g} is needed): "
                       "smooth and textured regions cannot be told apart")
        m = RegionMapMeasurement("not_determined", reasons, None, None, None, None, display_policy("not_determined"), sd, snr, {"sigma": sigma, "correlation_px": sigma_c, "method": noise_method})
        return (m, None) if return_maps else m
    f = orientation_field(image_u8.astype(np.float32) / 255.0, pixel_nm, s)
    th, coh = f["theta"], f["coherence"]
    h, w = th.shape
    b = int(math.ceil(s.border_sigmas * sw))
    valid = np.zeros((h, w), bool)
    valid[b:h - b, b:w - b] = True
    if valid.sum() < 100:
        valid[:] = True
    nv = float(valid.sum())
    oriented = textured & (coh >= s.min_coherence) & valid
    no_tex = ~textured & valid
    axis = _dominant_axis(th[oriented], coh[oriented], math.radians(s.trim_deg)) if oriented.sum() > s.min_oriented_fraction * nv else None
    if axis is None:
        aligned = np.zeros_like(oriented)
    else:
        aligned = oriented & (_axis_diff(th, axis) <= math.radians(s.tolerance_deg))
    other = oriented & ~aligned
    lamellar_scatter = lamellar_fraction = None
    if axis is not None:
        lam = oriented & (_axis_diff(th, axis) <= math.radians(s.lamellar_band_deg))
        if lam.sum() > s.min_lamellar_fraction * nv:
            lamellar_scatter = float(math.degrees(1.4826 * _weighted_median(_axis_diff(th[lam], axis), coh[lam])))
            lamellar_fraction = float(lam.sum() / nv)
    iso = textured & valid & ~oriented
    shares = {"aligned": float(aligned.sum() / nv), "other_direction": float(other.sum() / nv), "isotropic": float(iso.sum() / nv), "no_texture": float(no_tex.sum() / nv)}
    status = "determined"
    if shares["no_texture"] > s.max_no_texture_fraction:
        status = "not_determined"
        reasons.append(f"{100 * shares['no_texture']:.0f} % of the area has no platelet-scale texture above the noise (signal-to-noise of the image {snr:.2f}): the image cannot be measured")
    second_axis = second_share = None
    if status == "determined" and axis is not None:
        rest = other & valid
        if rest.sum() > 0.02 * nv:
            second_axis = _dominant_axis(th[rest], coh[rest], math.radians(s.trim_deg))
            if second_axis is not None:
                second_share = float(((_axis_diff(th, second_axis) <= math.radians(s.tolerance_deg)) & oriented).sum() / nv)
                if shares["aligned"] > 0 and second_share >= s.two_direction_ratio * shares["aligned"]:
                    status = "low_confidence"
                    reasons.append(f"a second direction ({math.degrees(second_axis):.0f} deg) covers {100 * second_share:.0f} % of the area, almost as much as the first ({100 * shares['aligned']:.0f} %): "
                                   "which one is dominant is ambiguous")
    m = RegionMapMeasurement(status, reasons, shares if status != "not_determined" else None, None if axis is None else float(math.degrees(axis)),
                             None if second_axis is None else float(math.degrees(second_axis)), second_share, display_policy(status), sd, snr,
                             {"sigma": sigma, "correlation_px": sigma_c, "method": noise_method}, lamellar_scatter, lamellar_fraction)
    maps = {"aligned": aligned, "other_direction": other, "isotropic": iso, "no_texture": no_tex, "valid": valid, "theta": th, "coherence": coh, "textured": textured}
    return (m, maps) if return_maps else m
