#!/usr/bin/env python3
"""Why does the legacy analyzer measure grains that are far too small? On a clean synthetic image (no noise, no shading), compare
the regions of its watershed with the true grains for two values of its dist_thresh and with / without its pixel-based minimum
area (min_area_px).

  python tools/diagnose_markers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402

from semexp.baseline import _module  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure, render, truth_summary  # noqa: E402


def main() -> None:
    sga = _module()
    px = 11.0
    ms = Microstructure(mean_grain_nm=300, boundary_nm=20)
    acq = Acquisition(pixel_nm=px, width_px=512, height_px=352, noise=0, shading=0, grain_to_grain=0, psf_fwhm_nm=0)
    r = render(ms, acq)
    t = truth_summary(r)
    true_area = float(np.median(r.truth_table["area_nm2"][~r.truth_table["touches_border"]]) / px**2)
    print(f"clean synthetic image, 300 nm grains at {px:g} nm/px: {t['n']} complete grains, median area {true_area:.0f} px^2 "
          f"(diameter {t['ecd_median_nm']:.0f} nm = {t['ecd_median_nm'] / px:.1f} px)")
    print("legacy detect_grains, regions after the watershed:")
    for dt in (0.5, 0.15):
        for ma in (50, 0):
            _, areas = sga.detect_grains(r.micrograph, dist_thresh=dt, min_area_px=ma)
            a = np.asarray(areas, float)
            print(f"  dist_thresh={dt:<4} min_area_px={ma:<3} regions {len(a):4d}  median area {np.median(a):5.0f} px^2 "
                  f"-> diameter {np.sqrt(4 * np.median(a) / np.pi) * px:5.1f} nm" + (f"   {100 * np.mean(a < 50):.0f} % of regions are below 50 px^2" if ma == 0 else ""))
    print("The default (dist_thresh 0.5, min_area_px 50 as pixels) keeps the largest cores of the grains, not the grains.")


if __name__ == "__main__":
    main()
