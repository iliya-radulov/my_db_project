#!/usr/bin/env python3
"""Validation of the orientation scatter inside the lamellar areas (``lamellar_scatter_deg`` of ``classify_regions``). Criteria: results/acceptance_lamellar_scatter_v1.md.

  python tools/validate_lamellar_scatter.py --set dev   --out /tmp/dev
  python tools/validate_lamellar_scatter.py --set fresh --out results/lamellar_scatter_validation_v1

Synthetic fracture images with a known scatter of the platelet directions (``orientation_scatter_deg``: 5, 8, 12, 16, 20, 26 degrees), a part of the area in non-lamellar (equiaxed) domains
(0, 0.3, 0.6) so that the quantity can be checked to be independent of the non-lamellar share, three acquisition conditions, and fully equiaxed controls (no lamellar area: no value).
The measured quantity is a window-scale scatter (the window of 150 nm averages a few platelets), a fraction of the platelet scatter; it is judged by rank, order and independence, not as an absolute angle.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from semexp.alignmap import RegionMapSettings, classify_regions  # noqa: E402

_spec = importlib.util.spec_from_file_location("vr1", ROOT / "tools" / "validate_region_map.py")
vr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vr)

LEVELS = (5, 8, 12, 16, 20, 26)
FRACTIONS = (0.0, 0.0, 0.3, 0.6)
CONDITIONS = {"A": (5.55, 0.02, 0.6), "B": (13.87, 0.02, 0.6), "C": (13.87, 0.004, 0.6)}
CRIT = {"S1_spearman": 0.90, "S2_gap_deg": 8, "S2_concordance": 0.90, "S3_median_shift_deg": 1.0, "S3_max_shift_deg": 2.5, "S4_ratio_low": 0.70, "S4_ratio_high": 1.40, "S4_fraction": 0.80,
        "S5_no_value": 1.0}


def micro(seed0):
    """24 microstructures: 6 scatter levels x 4 non-lamellar fractions; family and orientation vary."""
    out = []
    for i, sc in enumerate(LEVELS):
        for j, fr in enumerate(FRACTIONS):
            k = i * 4 + j
            out.append((seed0 + k, "R1" if k % 2 == 0 else "R3", "equiaxed" if fr > 0 else "none", fr, 300 if fr > 0 else None, 0.0, sc, ((20 + 17 * k + 90) % 180) - 90))
    return out


FRESH_MS = micro(5000)
DEV_MS = micro(1900)[::2][:12]
CONTROLS_FRESH = [(5100, "R1", "granular", 1.0, 350, 0.0, 0, 20), (5101, "R3", "granular", 1.0, 300, 0.0, 0, -30)]      # granular: equiaxed grains everywhere (aspect ratio 1), no lamellar area
CONTROLS_DEV = [(1990, "R1", "granular", 1.0, 350, 0.0, 0, 20)]
SETS = {"fresh": (FRESH_MS, CONTROLS_FRESH), "dev": (DEV_MS, CONTROLS_DEV)}


def run_one(args):
    ms, cond = args
    seed, fam, kind, fr, eq, fb, sc, ori = ms
    if kind == "granular":
        from semexp.fracture_synth import render_fracture
        from semexp.synthetic import Acquisition, Microstructure
        px, noise, corr = cond
        r = render_fracture(Microstructure(mean_grain_nm=float(eq), aspect_ratio=1.0, orientation_deg=ori, orientation_scatter_deg=0.0, size_spread=0.25, jitter=0.25, seed=seed),
                            Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, noise=noise, noise_corr_px=corr, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000))
        truth = None
    else:
        r, acq = vr._make(ms, cond, 1.0)
        truth, _ = vr.truth_shares(r, acq, RegionMapSettings())
    m = classify_regions(r.micrograph, cond[0], RegionMapSettings())
    return {"seed": seed, "family": fam, "kind": kind, "nominal_fraction": fr, "true_scatter": sc, "pixel_nm": cond[0], "noise": cond[1], "noise_corr_px": cond[2], "status": m.status,
            "measured": m.lamellar_scatter_deg, "lamellar_fraction": m.lamellar_fraction, "truth": truth, "non_lamellar": m.non_lamellar}


def verdict(rows):
    reg = [r for r in rows if r["kind"] != "granular"]
    det = [r for r in reg if r["status"] in ("determined", "low_confidence") and r["measured"] is not None]
    out = {"images": len(rows), "regular_images": len(reg), "with_value": len(det)}
    rho = float(spearmanr([r["true_scatter"] for r in det], [r["measured"] for r in det])[0])
    out["S1"] = {"spearman": rho, "images": len(det), "pass": bool(rho >= CRIT["S1_spearman"])}
    conc = []
    for cond in CONDITIONS.values():
        sel = [r for r in det if (r["pixel_nm"], r["noise"], r["noise_corr_px"]) == cond]
        for a in range(len(sel)):
            for b in range(a + 1, len(sel)):
                if abs(sel[a]["true_scatter"] - sel[b]["true_scatter"]) >= CRIT["S2_gap_deg"]:
                    hi, lo = (sel[a], sel[b]) if sel[a]["true_scatter"] > sel[b]["true_scatter"] else (sel[b], sel[a])
                    conc.append(hi["measured"] > lo["measured"])
    out["S2"] = {"pairs": len(conc), "concordant": float(np.mean(conc)) if conc else None, "pass": bool(conc and np.mean(conc) >= CRIT["S2_concordance"])}
    shifts = []
    for cond in CONDITIONS.values():
        for sc in LEVELS:
            base = [r["measured"] for r in det if r["true_scatter"] == sc and r["nominal_fraction"] == 0.0 and (r["pixel_nm"], r["noise"], r["noise_corr_px"]) == cond]
            dom = [r["measured"] for r in det if r["true_scatter"] == sc and r["nominal_fraction"] > 0.0 and (r["pixel_nm"], r["noise"], r["noise_corr_px"]) == cond]
            if base and dom:
                shifts.append(float(np.median(dom) - np.median(base)))
    out["S3"] = {"cells": len(shifts), "median_shift_deg": float(np.median(shifts)) if shifts else None, "max_abs_shift_deg": float(np.max(np.abs(shifts))) if shifts else None,
                 "pass": bool(shifts and abs(np.median(shifts)) <= CRIT["S3_median_shift_deg"] and np.max(np.abs(shifts)) <= CRIT["S3_max_shift_deg"])}
    ratios = []
    for r in det:
        if r["pixel_nm"] == 5.55:
            o = [x for x in det if x["seed"] == r["seed"] and x["pixel_nm"] == 13.87 and x["noise"] == 0.02]
            if o:
                ratios.append(o[0]["measured"] / r["measured"])
    ok = [CRIT["S4_ratio_low"] <= x <= CRIT["S4_ratio_high"] for x in ratios]
    out["S4"] = {"pairs": len(ratios), "within": float(np.mean(ok)) if ok else None, "median_ratio": float(np.median(ratios)) if ratios else None, "pass": bool(ok and np.mean(ok) >= CRIT["S4_fraction"])}
    ctl = [r for r in rows if r["kind"] == "granular" and r["status"] in ("determined", "low_confidence")]
    out["S5"] = {"control_images": len(ctl), "no_value": int(sum(r["measured"] is None for r in ctl)), "pass": bool(ctl and all(r["measured"] is None for r in ctl))}
    by = {}
    for r in det:
        by.setdefault(r["true_scatter"], []).append(r["measured"])
    out["informational"] = {"median_measured_by_true_scatter": {str(k): float(np.median(v)) for k, v in sorted(by.items())},
                            "iqr_measured_by_true_scatter": {str(k): [float(np.percentile(v, 25)), float(np.percentile(v, 75))] for k, v in sorted(by.items())}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    mss, controls = SETS[a.set]
    jobs = [(m, c) for m in mss for c in CONDITIONS.values()] + [(m, CONDITIONS["A"]) for m in controls] + [(m, CONDITIONS["B"]) for m in controls]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(run_one, jobs))
    v = verdict(rows)
    print(json.dumps(v, indent=1, default=float))
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "verdict": v, "rows": rows}, indent=1, default=float))
    md = ["| microstructure | true platelet scatter (deg) | non-lamellar fraction (nominal) | pixel size (nm/px), noise | status | measured scatter (deg) | lamellar fraction |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| seed {r['seed']}, {r['family']}, {r['kind']} | {r['true_scatter']} | {r['nominal_fraction']:.1f} | {r['pixel_nm']:g}, {r['noise']:g} | {r['status']} | "
                  f"{('%.1f' % r['measured']) if r['measured'] is not None else '–'} | {('%.2f' % r['lamellar_fraction']) if r['lamellar_fraction'] is not None else '–'} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
