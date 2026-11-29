#!/usr/bin/env python3
"""Validation of the aligned area fraction (``semexp/alignmap.py``) on synthetic fracture images with misaligned domains and an exact truth.
Criteria: results/acceptance_aligned_area_v1.md.

  python tools/validate_aligned_area.py --set dev   --out /tmp/dev                          (development images, seeds 1900-1905)
  python tools/validate_aligned_area.py --set fresh --out results/aligned_area_validation_v1 (fresh images, seeds 2000-2015)

Images: platelets of the real size (families R1 and R3 of ``validate_modes_real_size.py``), a part of the area in misaligned domains
('random': random platelet directions; 'rotated': the directions turned by 60 degrees), rendered under several conditions (pixel size, noise).
Plus **split composites** (left part one aligned image, right part another aligned image turned by 60 degrees, a known ratio) for the two-direction flag.
Truth: the area share of the **largest direction-consistent population** in the frame, from the label map and the flags of the generator:
for random domains the aligned population (the random platelets have no direction), for rotated domains the larger of the aligned and the
rotated population (the measurement is relative to the dominant direction found in the image). The true dominant axis is that population's.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from semexp.alignmap import AlignMapSettings, measure_aligned_area, signal_to_noise  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

_spec = importlib.util.spec_from_file_location("vm", ROOT / "tools" / "validate_modes_real_size.py")
vm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vm)

FAMILIES = {k: v for k, v in vm.FAMILIES.items() if k in ("R1", "R3")}      # (mean cell size, aspect ratio, abnormal fraction)
ROT = 60.0
CONDITIONS = {"A": (5.55, 0.02), "B": (13.87, 0.02), "C": (13.87, 0.05)}     # pixel size (nm), noise
COARSE = (27.03, 0.02)                                                        # not resolved: the resolution rule must refuse
# microstructures: (seed, family, mode, nominal misaligned fraction, scatter of the platelet directions, orientation)
FRESH_MS = [(2000, "R1", "random", 0.0, 12, 20), (2001, "R1", "random", 0.25, 12, -35), (2002, "R1", "random", 0.5, 8, 60), (2003, "R1", "random", 0.75, 16, 5),
            (2004, "R1", "random", 1.0, 12, -15), (2005, "R1", "rotated", 0.3, 12, 40), (2006, "R1", "rotated", 0.5, 12, -50), (2007, "R1", "rotated", 0.7, 16, 25),
            (2008, "R3", "random", 0.0, 8, -20), (2009, "R3", "random", 0.25, 16, 50), (2010, "R3", "random", 0.5, 12, 10), (2011, "R3", "random", 0.75, 12, -60),
            (2012, "R3", "random", 1.0, 8, 30), (2013, "R3", "rotated", 0.3, 16, -10), (2014, "R3", "rotated", 0.5, 12, 70), (2015, "R3", "rotated", 0.7, 8, -45)]
DEV_MS = [(1900, "R1", "random", 0.0, 12, 20), (1901, "R1", "random", 0.5, 12, -35), (1902, "R1", "rotated", 0.5, 12, 40), (1903, "R3", "random", 0.75, 16, 5),
          (1904, "R3", "rotated", 0.3, 12, -50), (1905, "R3", "random", 0.25, 8, 60)]
COARSE_FRESH = [2000, 2002, 2006, 2010]       # microstructures also imaged at 27 nm/px
# split composites: (seed of the aligned left image, seed of the rotated right image, family, share of the left image, orientation of the left image)
FRESH_SPLIT = [(2100, 2101, "R1", 0.5, 15), (2102, 2103, "R1", 0.5, -40), (2104, 2105, "R3", 0.5, 55), (2106, 2107, "R3", 0.5, -10),
               (2108, 2109, "R1", 0.35, 30), (2110, 2111, "R3", 0.35, -55), (2112, 2113, "R1", 0.25, 5), (2114, 2115, "R3", 0.25, 45)]
DEV_SPLIT = [(1950, 1951, "R1", 0.5, 20), (1952, 1953, "R3", 0.5, -30), (1954, 1955, "R1", 0.35, 40)]
SPLIT_CONDITIONS = (CONDITIONS["A"], CONDITIONS["B"])
SETS = {"fresh": (FRESH_MS, COARSE_FRESH, FRESH_SPLIT), "dev": (DEV_MS, [1901], DEV_SPLIT)}
CRIT = {"A1_abs": 0.10, "A1_fraction": 0.90, "A2_bias": 0.04, "A3_pearson": 0.97, "A4_axis_deg": 5.0, "A4_fraction": 0.95, "A4_min_truth": 0.3, "A5_control": 0.90,
        "A6_ratio_high": 0.85, "A6_ratio_low": 0.60, "A6_flag_min": 0.70, "A6_noflag_min": 0.90, "A6_min_images": 3, "A7_refused": 1.00}


def run_one(args):
    (seed, fam, mode, f, scatter, ori), cond = args
    px, noise = cond
    D, asp, _ = FAMILIES[fam]
    ms = Microstructure(mean_grain_nm=D, aspect_ratio=asp, orientation_deg=ori, orientation_scatter_deg=scatter, size_spread=0.25, jitter=0.25, seed=seed,
                        misaligned_area_fraction=f, misaligned_mode=mode, misaligned_rotation_deg=ROT)
    r = render_fracture(ms, Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, noise=noise, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000))
    fa = float(r.truth["aligned_area_fraction"])
    if mode == "rotated" and (1.0 - fa) > fa:
        truth, axis_true, ratio = 1.0 - fa, ori + ROT, fa / max(1.0 - fa, 1e-9)
    else:
        truth, axis_true = fa, float(ori)
        ratio = (min(fa, 1.0 - fa) / max(fa, 1.0 - fa, 1e-9)) if mode == "rotated" else None
    m = measure_aligned_area(r.micrograph, px, AlignMapSettings())
    axis_err = None if m.axis_deg is None else float(abs(((m.axis_deg - axis_true + 90.0) % 180.0) - 90.0))
    return {"signal_to_noise": float(signal_to_noise(r.micrograph, px)), "seed": seed, "family": fam, "mode": mode, "nominal_f": f, "scatter": scatter, "orientation": ori, "pixel_nm": px, "noise": noise,
            "truth_aligned_population": fa, "truth": truth, "truth_axis_deg": axis_true, "truth_ratio_minor_major": ratio,
            "status": m.status, "reasons": m.reasons, "measured": m.aligned_fraction, "oriented_fraction": m.oriented_fraction,
            "fractions_by_tolerance": m.fractions_by_tolerance, "axis_deg": m.axis_deg, "axis_error_deg": axis_err, "second_fraction": m.second_fraction}


def run_split(args):
    (seed_a, seed_b, fam, r_left, ori), cond = args
    px, noise = cond
    D, asp, _ = FAMILIES[fam]
    imgs = []
    for sd, o in ((seed_a, ori), (seed_b, ori + ROT)):
        ms = Microstructure(mean_grain_nm=D, aspect_ratio=asp, orientation_deg=o, orientation_scatter_deg=12, size_spread=0.25, jitter=0.25, seed=sd)
        imgs.append(render_fracture(ms, Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, noise=noise, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=sd + 1000)).micrograph)
    wl = int(round(r_left * 768))
    img = np.hstack([imgs[0][:, :wl], imgs[1][:, wl:]])
    truth, axis_true = (r_left, float(ori)) if r_left >= 0.5 else (1.0 - r_left, ori + ROT)
    ratio = min(r_left, 1.0 - r_left) / max(r_left, 1.0 - r_left)
    m = measure_aligned_area(img, px, AlignMapSettings())
    axis_err = None if m.axis_deg is None else float(abs(((m.axis_deg - axis_true + 90.0) % 180.0) - 90.0))
    return {"signal_to_noise": float(signal_to_noise(img, px)), "seed": seed_a, "family": fam, "mode": "split", "nominal_f": 1.0 - r_left, "scatter": 12, "orientation": ori, "pixel_nm": px, "noise": noise,
            "truth_aligned_population": r_left, "truth": truth, "truth_axis_deg": axis_true, "truth_ratio_minor_major": ratio,
            "status": m.status, "reasons": m.reasons, "measured": m.aligned_fraction, "oriented_fraction": m.oriented_fraction,
            "fractions_by_tolerance": m.fractions_by_tolerance, "axis_deg": m.axis_deg, "axis_error_deg": axis_err, "second_fraction": m.second_fraction}


def _job(job):
    kind, args = job
    return run_one(args) if kind == "blob" else run_split(args)


def verdict(rows):
    res = [r for r in rows if r["pixel_nm"] != COARSE[0]]
    coarse = [r for r in rows if r["pixel_nm"] == COARSE[0]]
    det = [r for r in res if r["status"] == "determined" and r["measured"] is not None]      # a value is a result only when determined (the display policy)
    err = np.array([r["measured"] - r["truth"] for r in det])
    ok = np.abs(err) <= CRIT["A1_abs"]
    a3 = float(np.corrcoef([r["measured"] for r in det], [r["truth"] for r in det])[0, 1]) if len(det) > 2 else float("nan")
    ax = [r for r in det if r["truth"] >= CRIT["A4_min_truth"] and r["axis_error_deg"] is not None]
    ax_ok = [r["axis_error_deg"] <= CRIT["A4_axis_deg"] for r in ax]
    ctrl = [r["measured"] for r in det if r["nominal_f"] == 0.0]
    split = [r for r in res if r["mode"] == "split"]
    hi = [r for r in split if r["truth_ratio_minor_major"] >= CRIT["A6_ratio_high"]]
    lo = [r for r in split if r["truth_ratio_minor_major"] <= CRIT["A6_ratio_low"]]
    nonrot = [r for r in res if r["mode"] == "random"]
    a6 = {"images_near_equal": len(hi), "flagged_near_equal": float(np.mean([r["status"] == "low_confidence" for r in hi])) if hi else None,
          "images_dominated": len(lo), "unflagged_dominated": float(np.mean([r["status"] == "determined" for r in lo])) if lo else None,
          "unflagged_random_or_aligned": float(np.mean([r["status"] == "determined" for r in nonrot])) if nonrot else None}
    a6["testable"] = len(hi) >= CRIT["A6_min_images"]
    a6["pass"] = (a6["testable"] and a6["flagged_near_equal"] >= CRIT["A6_flag_min"]) and (not lo or a6["unflagged_dominated"] >= CRIT["A6_noflag_min"]) and a6["unflagged_random_or_aligned"] >= CRIT["A6_noflag_min"]
    return {"images": len(res), "determined": len(det), "low_confidence": int(sum(r["status"] == "low_confidence" for r in res)),
            "A1": {"pass": bool(ok.mean() >= CRIT["A1_fraction"]), "within_0.10": float(ok.mean()), "max_abs_error": float(np.abs(err).max()), "mean_abs_error": float(np.abs(err).mean())},
            "A2": {"pass": bool(abs(err.mean()) <= CRIT["A2_bias"]), "bias": float(err.mean())},
            "A3": {"pass": bool(a3 >= CRIT["A3_pearson"]), "pearson": a3},
            "A4": {"pass": bool(ax_ok and np.mean(ax_ok) >= CRIT["A4_fraction"]), "within_5deg": float(np.mean(ax_ok)) if ax_ok else None, "images": len(ax), "max_error_deg": float(max(r["axis_error_deg"] for r in ax)) if ax else None},
            "A5": {"pass": bool(ctrl and min(ctrl) >= CRIT["A5_control"]), "control_images": len(ctrl), "lowest_control_value": float(min(ctrl)) if ctrl else None},
            "A6": a6, "A7": {"pass": bool(coarse and all(r["status"] == "not_determined" for r in coarse)), "coarse_images": len(coarse), "refused": int(sum(r["status"] == "not_determined" for r in coarse))}}


def informational(rows):
    det = [r for r in rows if r["pixel_nm"] != COARSE[0] and r["measured"] is not None]
    out = {}
    def block(name, sel):
        sel = [r for r in sel]
        if sel:
            e = np.array([r["measured"] - r["truth"] for r in sel])
            out[name] = {"images": len(sel), "bias": float(e.mean()), "mean_abs_error": float(np.abs(e).mean()), "max_abs_error": float(np.abs(e).max())}
    for mode in ("random", "rotated", "split"):
        block(f"mode={mode}", [r for r in det if r["mode"] == mode and r["nominal_f"] > 0])
    block("aligned only", [r for r in det if r["nominal_f"] == 0])
    for fam in ("R1", "R3"):
        block(f"family={fam}", [r for r in det if r["family"] == fam])
    for px in (5.55, 13.87):
        block(f"pixel={px}", [r for r in det if r["pixel_nm"] == px])
    for nz in (0.02, 0.05):
        block(f"noise={nz}", [r for r in det if r["noise"] == nz])
    for sc in (8, 12, 16):
        block(f"scatter={sc}", [r for r in det if r["scatter"] == sc])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    mss, coarse_seeds, splits = SETS[a.set]
    jobs = [("blob", (m, c)) for m in mss for c in CONDITIONS.values()] + [("blob", (m, COARSE)) for m in mss if m[0] in coarse_seeds] + [("split", (sp, c)) for sp in splits for c in SPLIT_CONDITIONS]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(_job, jobs))
    for r in rows:
        print(f"seed {r['seed']} {r['family']} {r['mode']:7s} f{r['nominal_f']:.2f} sc{r['scatter']:2d} {r['pixel_nm']:5.2f} nm/px noise {r['noise']:.2f} | truth {r['truth']:.2f} (aligned pop. {r['truth_aligned_population']:.2f}) "
              f"measured {('%.2f' % r['measured']) if r['measured'] is not None else '  - '} {r['status']:14s} axis err {('%.1f' % r['axis_error_deg']) if r['axis_error_deg'] is not None else '-'}", flush=True)
    v, info = verdict(rows), informational(rows)
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "settings": AlignMapSettings().__dict__, "verdict": v, "informational": info, "rows": rows}, indent=1, default=float))
    print(json.dumps({"verdict": v, "informational": info}, indent=1))
    md = ["| microstructure | pixel size (nm/px), noise | truth (dominant population) | aligned population | measured | status | axis error (deg) |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| seed {r['seed']}, {r['family']}, {r['mode']} {r['nominal_f']:.2f}{' (share of the rotated part)' if r['mode'] == 'split' else ''}, scatter {r['scatter']}° | {r['pixel_nm']:g}, {r['noise']:.2f} | {r['truth']:.2f} | {r['truth_aligned_population']:.2f} | "
                  f"{('%.2f' % r['measured']) if r['measured'] is not None else '–'} | {r['status']} | {('%.1f' % r['axis_error_deg']) if r['axis_error_deg'] is not None else '–'} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
