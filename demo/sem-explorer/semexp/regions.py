"""Per-region measures from a label map (second moments), shared by the ground truth and by the measurement."""
from __future__ import annotations

import numpy as np


def grain_table(labels: np.ndarray, pixel_fine_nm: float) -> dict:
    """Per-grain size, axes, orientation of the labelled regions (second moments), and whether they touch the frame."""
    hf, wf = labels.shape
    n = int(labels.max()) + 1
    lab = labels.ravel()
    xs = (np.arange(wf) + 0.5) * pixel_fine_nm
    ys = (hf - np.arange(hf) - 0.5) * pixel_fine_nm
    X = np.broadcast_to(xs[None, :], labels.shape).ravel()
    Y = np.broadcast_to(ys[:, None], labels.shape).ravel()
    cnt = np.bincount(lab, minlength=n).astype(float)
    sx = np.bincount(lab, X, n) / cnt
    sy = np.bincount(lab, Y, n) / cnt
    cxx = np.bincount(lab, X * X, n) / cnt - sx**2
    cyy = np.bincount(lab, Y * Y, n) / cnt - sy**2
    cxy = np.bincount(lab, X * Y, n) / cnt - sx * sy
    # a pixel has its own variance pf^2/12 per axis: add it so that single-pixel regions have a defined size
    cxx += pixel_fine_nm**2 / 12.0
    cyy += pixel_fine_nm**2 / 12.0
    tr = cxx + cyy
    det = np.sqrt(np.maximum(((cxx - cyy) / 2.0) ** 2 + cxy**2, 0.0))
    l1 = np.maximum(tr / 2.0 + det, 1e-12)
    l2 = np.maximum(tr / 2.0 - det, 1e-12)
    border = np.zeros(n, bool)
    for e in (labels[0], labels[-1], labels[:, 0], labels[:, -1]):
        border[np.unique(e)] = True
    return {
        "area_nm2": cnt * pixel_fine_nm**2,
        "major_nm": 4.0 * np.sqrt(l1),
        "minor_nm": 4.0 * np.sqrt(l2),
        "theta_rad": 0.5 * np.arctan2(2.0 * cxy, cxx - cyy),
        "touches_border": border,
        "cx_nm": sx,
        "cy_nm": sy,
    }
