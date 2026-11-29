#!/usr/bin/env python3
"""Reproduces the finding that the edge-chord estimate of the apparent platelet thickness is NOT reliable: on synthetic fracture
images with known truth, the median chord of semexp.fracture.detect_chords against the true median chord, for several settings.

  python tools/fracture_thickness_check.py > results/fracture_thickness_experiment.txt
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402

from semexp.fracture import FractureSettings, detect_chords, structure_tensor_orientation  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

# development images (microstructure seeds 200+): mean cell size (nm), aspect, orientation, scatter, pixel size, noise
CASES = [("F1", 200, 900, 5, 30, 8, 13.87, 0.01), ("F2", 201, 600, 5, -20, 8, 13.87, 0.02), ("F3", 202, 450, 5, 60, 15, 13.87, 0.02),
         ("F4", 203, 900, 5, 10, 25, 13.87, 0.02), ("F6", 205, 700, 5, 90, 8, 27.0, 0.02), ("F7", 206, 1000, 4, -45, 12, 13.87, 0.03),
         ("F8", 207, 500, 6, 0, 8, 13.87, 0.01)]
SETTINGS = {"default (across 12 nm, along 60 nm, prominence 3)": {}, "prominence 2": {"prominence": 2.0},
            "prominence 1.5, along 30, across 8": {"prominence": 1.5, "along_nm": 30.0, "across_nm": 8.0},
            "across 20 nm, prominence 2": {"across_nm": 20.0, "prominence": 2.0}}


def main() -> None:
    print("measured median chord / true median chord (edge-chord detector) on synthetic fracture images with known truth\n")
    imgs = []
    for name, seed, ecd, asp, ori, sc, px, noise in CASES:
        ms = Microstructure(mean_grain_nm=ecd, aspect_ratio=asp, orientation_deg=ori, orientation_scatter_deg=sc, size_spread=0.25, jitter=0.25, seed=seed)
        acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, noise=noise, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1)
        imgs.append((name, px, render_fracture(ms, acq)))
    print(f"{'setting':50s} " + " ".join(f"{n:>9s}" for n, _, _ in imgs))
    print(f"{'true median chord (nm)':50s} " + " ".join(f"{r.truth['chord_median_nm']:9.0f}" for _, _, r in imgs))
    print(f"{'... in pixels':50s} " + " ".join(f"{r.truth['chord_median_nm'] / px:9.1f}" for _, px, r in imgs))
    for label, kw in SETTINGS.items():
        s = dataclasses.replace(FractureSettings(), **kw)
        row = []
        for _, px, r in imgs:
            al = structure_tensor_orientation(r.micrograph.astype(np.float32) / 255.0, px, s)
            ch, _ = detect_chords(r.micrograph.astype(np.float32) / 255.0, px, al["axis_deg"], s)
            row.append(f"{np.median(ch) / r.truth['chord_median_nm']:9.2f}" if len(ch) else f"{'none':>9s}")
        print(f"{label:50s} " + " ".join(row))
    print("\nA reliable estimator would give about 1.00 everywhere; the ratio runs from about 0.6 to 2.5 depending on the thickness.")


if __name__ == "__main__":
    main()
