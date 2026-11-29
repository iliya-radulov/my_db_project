#!/usr/bin/env python3
"""Aligned area fraction of one image, drawn over the image.

  python tools/align_map_overlay.py IMAGE.tif [--pixel-nm 5.55] [--out OUT.png] [--json OUT.json] [--regions]

Green = aligned (oriented and within the tolerance of the dominant axis), magenta = oriented along another direction, no tint = not oriented
(isotropic or unresolved); the line is the dominant axis. With ``--regions`` the four-class region map is drawn instead: green = aligned, magenta = other direction,
amber = isotropic (textured, no common direction), blue-grey = no texture; the border that the window cannot see is darkened. The pixel size comes from the file when it can be read. Images of real samples and the
outputs made from them are not to be committed to the public repository.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cv2  # noqa: E402
import numpy as np  # noqa: E402

from semexp.alignmap import AlignMapSettings, RegionMapSettings, classify_regions, measure_aligned_area  # noqa: E402
from semexp.metadata import read_metadata  # noqa: E402
from semexp.thickness_server import load_gray8  # noqa: E402


def overlay(img: np.ndarray, maps: dict, measurement) -> np.ndarray:
    rgb = np.dstack([img] * 3).astype(np.float32)
    tint = np.zeros_like(rgb)
    valid = maps["valid"]
    aligned = maps.get("aligned", np.zeros_like(valid))
    other = maps["oriented"] & ~aligned
    tint[aligned] = (40, 210, 90)
    tint[other] = (210, 60, 190)
    a = np.where((aligned | other) & valid, 0.38, 0.0)[..., None]
    out = rgb * (1 - a) + tint * a
    out[~valid] *= 0.55
    out = np.clip(out, 0, 255).astype(np.uint8)
    h, w = img.shape
    if measurement.axis_deg is not None:
        t = np.radians(measurement.axis_deg)
        cx, cy, L = w / 2, h / 2, 0.22 * min(w, h)
        p0, p1 = (int(cx - L * np.cos(t)), int(cy + L * np.sin(t))), (int(cx + L * np.cos(t)), int(cy - L * np.sin(t)))
        cv2.line(out, p0, p1, (255, 255, 255), 3, cv2.LINE_AA)
        cv2.line(out, p0, p1, (20, 20, 20), 1, cv2.LINE_AA)
    txt = (f"aligned {100 * measurement.aligned_fraction:.0f} %" if measurement.aligned_fraction is not None else "not determined") + f" ({measurement.status})"
    cv2.rectangle(out, (0, 0), (min(w, 12 + 9 * len(txt)), 26), (0, 0, 0), -1)
    cv2.putText(out, txt, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return out


REGION_COLOURS = {"aligned": (40, 210, 90), "other_direction": (210, 60, 190), "isotropic": (240, 170, 30), "no_texture": (70, 110, 200)}
REGION_LABELS = {"aligned": "aligned", "other_direction": "other direction", "isotropic": "isotropic", "no_texture": "no texture"}


def overlay_regions(img: np.ndarray, maps: dict, measurement) -> np.ndarray:
    rgb = np.dstack([img] * 3).astype(np.float32)
    tint = np.zeros_like(rgb)
    alpha = np.zeros(img.shape, np.float32)
    for k, col in REGION_COLOURS.items():
        sel = maps[k] & maps["valid"]
        tint[sel] = col
        alpha[sel] = 0.45
    out = rgb * (1 - alpha[..., None]) + tint * alpha[..., None]
    out[~maps["valid"]] *= 0.55
    out = np.clip(out, 0, 255).astype(np.uint8)
    h, w = img.shape
    if measurement.axis_deg is not None:
        t = np.radians(measurement.axis_deg)
        cx, cy, L = w / 2, h / 2, 0.22 * min(w, h)
        p0, p1 = (int(cx - L * np.cos(t)), int(cy + L * np.sin(t))), (int(cx + L * np.cos(t)), int(cy - L * np.sin(t)))
        cv2.line(out, p0, p1, (255, 255, 255), 3, cv2.LINE_AA)
        cv2.line(out, p0, p1, (20, 20, 20), 1, cv2.LINE_AA)
    cv2.rectangle(out, (0, 0), (min(w, 400), 26 if measurement.shares is None else 26 + 18 * 5), (0, 0, 0), -1)
    if measurement.shares is None:
        cv2.putText(out, f"not determined ({measurement.status})", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    else:
        cv2.putText(out, f"status: {measurement.status}", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        for i, (k, col) in enumerate(REGION_COLOURS.items()):
            y = 34 + 18 * i
            cv2.rectangle(out, (8, y - 10), (22, y + 2), col, -1)
            cv2.putText(out, f"{REGION_LABELS[k]} {100 * measurement.shares[k]:.0f} %", (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(out, f"(isotropic + no texture = non-lamellar {100 * measurement.non_lamellar:.0f} %)", (8, 34 + 18 * 4), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1, cv2.LINE_AA)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--pixel-nm", type=float)
    ap.add_argument("--out", help="PNG with the overlay (default: IMAGE.aligned.png)")
    ap.add_argument("--json", help="write the measurement as JSON")
    ap.add_argument("--regions", action="store_true", help="the four-class region map (aligned / other direction / isotropic / no texture) instead of the aligned area fraction")
    a = ap.parse_args()
    img, crop = load_gray8(a.image)
    px = a.pixel_nm or read_metadata(a.image)["pixel_nm"]
    if not px:
        sys.exit("no pixel size in the file: give --pixel-nm")
    if a.regions:
        m, maps = classify_regions(img, px, RegionMapSettings(), return_maps=True)
        print(f"{Path(a.image).name}: {img.shape[1]} x {img.shape[0]} px, {px:g} nm/px, status {m.status}", end="")
        if m.shares is not None:
            print(", shares " + ", ".join(f"{REGION_LABELS[k]} {v:.3f}" for k, v in m.shares.items()) + f", non-lamellar (isotropic + no texture) {m.non_lamellar:.3f}, dominant axis {m.axis_deg if m.axis_deg is None else round(m.axis_deg, 1)} deg, signal-to-noise {m.signal_to_noise:.2f} (noise {m.noise["sigma"]:.1f} grey levels, {m.noise["method"]})")
        else:
            print()
        for r in m.reasons:
            print("  -", r)
        if maps is not None:
            out = a.out or str(Path(a.image).with_suffix(".regions.png"))
            cv2.imwrite(out, cv2.cvtColor(overlay_regions(img, maps, m), cv2.COLOR_RGB2BGR))
            print("wrote", out)
        if a.json:
            Path(a.json).write_text(json.dumps({k: v for k, v in m.__dict__.items()}, indent=1, default=float))
        return
    m, maps = measure_aligned_area(img, px, AlignMapSettings(), return_maps=True)
    print(f"{Path(a.image).name}: {img.shape[1]} x {img.shape[0]} px, {px:g} nm/px, status {m.status}", end="")
    if m.aligned_fraction is not None:
        print(f", aligned area fraction {m.aligned_fraction:.3f} (tolerance +-{m.settings['tolerance_deg']:g} deg; by tolerance {m.fractions_by_tolerance}), oriented {m.oriented_fraction:.3f}, "
              f"dominant axis {m.axis_deg if m.axis_deg is None else round(m.axis_deg, 1)} deg")
    else:
        print()
    for r in m.reasons:
        print("  -", r)
    if maps is not None:
        out = a.out or str(Path(a.image).with_suffix(".aligned.png"))
        cv2.imwrite(out, cv2.cvtColor(overlay(img, maps, m), cv2.COLOR_RGB2BGR))
        print("wrote", out)
    if a.json:
        d = {k: v for k, v in m.__dict__.items()}
        Path(a.json).write_text(json.dumps(d, indent=1, default=float))


if __name__ == "__main__":
    main()
