#!/usr/bin/env python3
"""Validation of the region map (``classify_regions`` in ``semexp/alignmap.py``) on synthetic fracture images with an exact four-class truth.
Criteria: results/acceptance_region_map_v1.md.

  python tools/validate_region_map.py --set dev   --out /tmp/dev                    (development images, seeds 1900-1909; ``--tau`` sweeps the texture threshold)
  python tools/validate_region_map.py --set fresh --out results/region_map_validation_v1   (fresh images, seeds 3000-3017)

Images: platelets of the real size (families R1 and R3 of ``validate_modes_real_size.py``) with, on a fixed physical domain (so the same microstructure at any pixel size),
non-lamellar domains of one of three kinds ('equiaxed': isotropic cells of 250 to 500 nm, the polygonal patches seen on the fracture surfaces; 'random': platelets in random
directions; 'rotated': the platelet directions turned by 60 degrees) and smooth blocks without texture ('no_texture'). Each is rendered under five acquisition conditions
(pixel size, noise level, noise correlation).
Truth: the share of the **valid area** (the frame without the border of the measurement window) in each class, from the fine label map and the flags of the generator:
aligned = the aligned population, other_direction = the rotated population, isotropic = equiaxed or random-direction platelets, no_texture = smooth blocks.
When the rotated population is the larger one, the two names are swapped (the measure is relative to the dominant direction found in the image).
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

from semexp.alignmap import RegionMapSettings, classify_regions  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

_spec = importlib.util.spec_from_file_location("vm", ROOT / "tools" / "validate_modes_real_size.py")
vm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vm)

FAMILIES = {k: v for k, v in vm.FAMILIES.items() if k in ("R1", "R3")}      # (mean cell size, aspect ratio, abnormal fraction)
ROT = 60.0
CLASSES = ("aligned", "other_direction", "isotropic", "no_texture")
# acquisition conditions: pixel size (nm), noise (fraction of full scale), noise correlation length (px)
CONDITIONS = {"A": (5.55, 0.02, 0.6), "B": (13.87, 0.02, 0.6), "C": (13.87, 0.04, 0.6), "D": (13.87, 0.03, 0.0), "E": (13.87, 0.03, 1.2)}
COARSE = (27.03, 0.02, 0.6)                                                  # not resolved: the resolution rule must refuse
# microstructures: (seed, family, kind, nominal fraction of the non-lamellar domains, scale of the equiaxed cells (nm) or None, smooth blocks fraction, scatter, orientation)
FRESH_MS = [(3000, "R1", "none", 0.0, None, 0.0, 12, 20), (3001, "R3", "none", 0.0, None, 0.0, 8, -35),
            (3002, "R1", "equiaxed", 0.3, 250, 0.0, 12, 60), (3003, "R1", "equiaxed", 0.5, 350, 0.15, 12, 5), (3004, "R3", "equiaxed", 0.7, 500, 0.0, 8, -15),
            (3005, "R3", "equiaxed", 0.5, 300, 0.3, 16, 40), (3006, "R1", "equiaxed", 0.3, 400, 0.15, 12, -50),
            (3007, "R1", "random", 0.3, None, 0.0, 12, 25), (3008, "R3", "random", 0.6, None, 0.2, 12, -20), (3009, "R1", "random", 0.5, None, 0.0, 8, 50),
            (3010, "R1", "rotated", 0.3, None, 0.0, 12, 10), (3011, "R3", "rotated", 0.5, None, 0.2, 12, -60), (3012, "R1", "rotated", 0.7, None, 0.0, 16, 30),
            (3013, "R3", "none", 0.0, None, 0.2, 12, -10), (3014, "R1", "none", 0.0, None, 0.4, 8, 45), (3015, "R3", "equiaxed", 0.3, 250, 0.4, 12, 70),
            (3016, "R1", "random", 0.3, None, 0.4, 16, -45), (3017, "R3", "rotated", 0.3, None, 0.3, 8, 15)]
DEV_MS = [(1900, "R1", "none", 0.0, None, 0.0, 12, 20), (1901, "R1", "equiaxed", 0.5, 300, 0.0, 12, -35), (1902, "R3", "equiaxed", 0.4, 400, 0.2, 12, 40),
          (1903, "R1", "random", 0.5, None, 0.15, 16, 5), (1904, "R3", "rotated", 0.5, None, 0.0, 12, -50), (1905, "R1", "none", 0.0, None, 0.3, 8, 60),
          (1906, "R3", "equiaxed", 0.6, 500, 0.3, 12, 15), (1907, "R1", "rotated", 0.3, None, 0.2, 12, -20)]
COARSE_FRESH = [3003, 3011]                                                   # microstructures also imaged at 27 nm/px
NOISE_ONLY_FRESH = [3000, 3003]                                               # microstructures rendered at contrast 0.05 (texture far below the noise): the image must not be called measurable
SETS = {"fresh": (FRESH_MS, COARSE_FRESH, NOISE_ONLY_FRESH), "dev": (DEV_MS, [1902], [1900])}


def _make(ms_spec, cond, contrast=1.0):
    seed, fam, kind, f, eq, fb, scatter, ori = ms_spec
    px, noise, corr = cond
    D, asp, _ = FAMILIES[fam]
    kw = dict(mean_grain_nm=D, aspect_ratio=asp, orientation_deg=ori, orientation_scatter_deg=scatter, size_spread=0.25, jitter=0.25, seed=seed, block_area_fraction=fb)
    if kind != "none":
        kw.update(misaligned_area_fraction=f, misaligned_mode=kind, misaligned_rotation_deg=ROT)
    if kind == "equiaxed":
        kw.update(equiaxed_grain_nm=float(eq))
    ms = Microstructure(**kw)
    acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, noise=noise, noise_corr_px=corr, contrast=contrast, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000)
    return render_fracture(ms, acq), acq


def truth_shares(r, acq, settings: RegionMapSettings):
    """Class shares over the valid box (the frame without the border of the measurement window), with the swap when the rotated population dominates."""
    ss = acq.supersample
    h, w = r.micrograph.shape
    cls = r.region_class_label[r.labels][ss // 2::ss, ss // 2::ss][:h, :w]
    sw = max(3.0, settings.window_sigma_nm / acq.pixel_nm)
    b = int(math.ceil(settings.border_sigmas * sw))
    box = cls[b:h - b, b:w - b]
    if box.size < 100:
        box = cls
    n = float(box.size)
    pop0, pop1, iso, none = (float((box == k).sum() / n) for k in (0, 1, 2, 3))
    if pop1 > pop0:
        return {"aligned": pop1, "other_direction": pop0, "isotropic": iso, "no_texture": none}, True
    return {"aligned": pop0, "other_direction": pop1, "isotropic": iso, "no_texture": none}, False


def run_one(args):
    """Render one image and classify it with every texture threshold in ``taus`` (one row per threshold)."""
    ms_spec, cond, taus, contrast = args
    seed, fam, kind, f, eq, fb, scatter, ori = ms_spec
    r, acq = _make(ms_spec, cond, contrast)
    rows = []
    for tau, kappa in taus:
        s = RegionMapSettings(texture_ratio=tau, relative_texture=kappa)
        truth, swapped = truth_shares(r, acq, s)
        m = classify_regions(r.micrograph, cond[0], s)
        axis_true = ori + (ROT if swapped else 0.0)
        axis_err = None if m.axis_deg is None else float(abs(((m.axis_deg - axis_true + 90.0) % 180.0) - 90.0))
        rows.append({"seed": seed, "family": fam, "kind": kind, "nominal_f": f, "equiaxed_nm": eq, "block_fraction": fb, "scatter": scatter, "orientation": ori,
                     "pixel_nm": cond[0], "noise": cond[1], "noise_corr_px": cond[2], "contrast": contrast, "tau": tau, "kappa": kappa,
                     "truth": truth, "truth_axis_deg": axis_true, "status": m.status, "reasons": m.reasons, "measured": m.shares, "axis_deg": m.axis_deg, "axis_error_deg": axis_err,
                     "signal_to_noise": m.signal_to_noise, "second_share": m.second_share})
    return rows


def jobs_for(set_name, taus):
    mss, coarse_seeds, noise_only = SETS[set_name]
    jobs = [(m, c, taus, 1.0) for m in mss for c in CONDITIONS.values()]
    jobs += [(m, COARSE, taus, 1.0) for m in mss if m[0] in coarse_seeds]
    jobs += [(m, CONDITIONS["B"], taus, 0.05) for m in mss if m[0] in noise_only]
    return jobs


CRIT = {"R0_determined": 0.70, "R1_abs": 0.10, "R1_fraction": 0.85, "R2_bias": 0.05, "R3_control_aligned": 0.90, "R3_control_other": 0.10, "R4_axis_deg": 5.0, "R4_fraction": 0.95,
        "R4_min_truth": 0.3, "R5_noise_only_max_share": 0.5, "R6_refused": 1.00, "R7_fraction": 0.80, "R8_pearson": 0.90, "R8_min_images": 8}


def verdict(rows):
    ok_rows = [r for r in rows if r["contrast"] == 1.0 and r["pixel_nm"] != COARSE[0]]
    det = [r for r in ok_rows if r["status"] in ("determined", "low_confidence") and r["measured"] is not None]
    err = _errs(det)
    out = {"images": len(ok_rows), "determined_or_low_confidence": len(det), "refused": int(sum(r["status"] == "not_determined" for r in ok_rows)),
           "low_confidence": int(sum(r["status"] == "low_confidence" for r in ok_rows))}
    out["R0"] = {"pass": bool(len(det) >= CRIT["R0_determined"] * len(ok_rows)), "fraction": len(det) / max(len(ok_rows), 1)}
    out["R1"] = {c: {"within_0.10": float(np.mean(np.abs(err[c]) <= CRIT["R1_abs"])), "max_abs_error": float(np.abs(err[c]).max()), "mean_abs_error": float(np.abs(err[c]).mean())} for c in CLASSES}
    out["R1"]["pass"] = bool(all(out["R1"][c]["within_0.10"] >= CRIT["R1_fraction"] for c in CLASSES))
    out["R2"] = {c: float(err[c].mean()) for c in CLASSES}
    out["R2"]["pass"] = bool(all(abs(out["R2"][c]) <= CRIT["R2_bias"] for c in CLASSES))
    ctrl = [r for r in det if r["kind"] == "none" and r["block_fraction"] == 0.0]
    out["R3"] = {"control_images": len(ctrl), "lowest_aligned": float(min(r["measured"]["aligned"] for r in ctrl)) if ctrl else None,
                 "highest_other": float(max(1.0 - r["measured"]["aligned"] for r in ctrl)) if ctrl else None}
    out["R3"]["pass"] = bool(ctrl and out["R3"]["lowest_aligned"] >= CRIT["R3_control_aligned"])
    ax = [r for r in det if r["truth"]["aligned"] >= CRIT["R4_min_truth"] and r["axis_error_deg"] is not None]
    ax_ok = [r["axis_error_deg"] <= CRIT["R4_axis_deg"] for r in ax]
    out["R4"] = {"pass": bool(ax_ok and np.mean(ax_ok) >= CRIT["R4_fraction"]), "within_5deg": float(np.mean(ax_ok)) if ax_ok else None, "images": len(ax),
                 "max_error_deg": float(max(r["axis_error_deg"] for r in ax)) if ax else None}
    low = [r for r in rows if r["contrast"] != 1.0]
    out["R5"] = {"images": len(low), "refused": int(sum(r["status"] == "not_determined" for r in low)),
                 "max_textured_share_if_measured": float(max([1.0 - r["measured"]["no_texture"] for r in low if r["measured"]] or [0.0]))}
    out["R5"]["pass"] = bool(low and all(r["status"] == "not_determined" or (1.0 - r["measured"]["no_texture"]) <= CRIT["R5_noise_only_max_share"] for r in low))
    coarse = [r for r in rows if r["pixel_nm"] == COARSE[0]]
    out["R6"] = {"images": len(coarse), "refused": int(sum(r["status"] == "not_determined" for r in coarse)), "pass": bool(coarse and all(r["status"] == "not_determined" for r in coarse))}
    strata = {}
    for corr in sorted({r["noise_corr_px"] for r in det}):
        sel = [r for r in det if r["noise_corr_px"] == corr]
        e = _errs(sel)
        strata[str(corr)] = {"images": len(sel), **{c: float(np.mean(np.abs(e[c]) <= CRIT["R1_abs"])) for c in CLASSES}}
    out["R7"] = {"strata": strata, "pass": bool(all(strata[k][c] >= CRIT["R7_fraction"] for k in strata for c in CLASSES))}
    pear = {}
    for c in CLASSES:
        t = np.array([r["truth"][c] for r in det])
        m = np.array([r["measured"][c] for r in det])
        pear[c] = float(np.corrcoef(t, m)[0, 1]) if (t > 0.1).sum() >= CRIT["R8_min_images"] and t.std() > 0 and m.std() > 0 else None
    out["R8"] = {"pearson": pear, "pass": bool(all(v is None or v >= CRIT["R8_pearson"] for v in pear.values()))}
    return out


def informational(rows):
    det = [r for r in rows if r["contrast"] == 1.0 and r["pixel_nm"] != COARSE[0] and r["measured"] is not None]
    out = {}
    def block(name, sel):
        if sel:
            e = _errs(sel)
            out[name] = {"images": len(sel), **{c: {"bias": float(e[c].mean()), "mean_abs_error": float(np.abs(e[c]).mean())} for c in CLASSES}}
    for kind in ("none", "equiaxed", "random", "rotated"):
        block(f"kind={kind}", [r for r in det if r["kind"] == kind])
    for fam in ("R1", "R3"):
        block(f"family={fam}", [r for r in det if r["family"] == fam])
    for px in (5.55, 13.87):
        block(f"pixel={px}", [r for r in det if r["pixel_nm"] == px])
    for nz in (0.02, 0.03, 0.04):
        block(f"noise={nz}", [r for r in det if r["noise"] == nz])
    for corr in (0.0, 0.6, 1.2):
        block(f"noise_corr={corr}", [r for r in det if r["noise_corr_px"] == corr])
    block("with smooth blocks", [r for r in det if r["block_fraction"] > 0])
    block("without smooth blocks", [r for r in det if r["block_fraction"] == 0])
    return out


def _eq(r):
    return "" if not r["equiaxed_nm"] else " (%g nm)" % r["equiaxed_nm"]


def _errs(rows):
    return {c: np.array([r["measured"][c] - r["truth"][c] for r in rows]) for c in CLASSES}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tau", type=float, nargs="+", default=[RegionMapSettings().texture_ratio], help="noise floor factors (several: a sweep, for development only)")
    ap.add_argument("--kappa", type=float, nargs="+", default=[RegionMapSettings().relative_texture], help="relative thresholds (several: a sweep, for development only)")
    a = ap.parse_args()
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = [r for part in ex.map(run_one, jobs_for(a.set, [(t, k) for t in a.tau for k in a.kappa])) for r in part]
    for t, k in [(t, k) for t in a.tau for k in a.kappa]:
        sel = [r for r in rows if r["tau"] == t and r["kappa"] == k and r["measured"] is not None and r["contrast"] == 1.0 and r["pixel_nm"] != COARSE[0]]
        e = _errs(sel)
        print(f"tau {t} kappa {k}: images {len(sel)}  " + "  ".join(f"{c}: bias {e[c].mean():+.3f} mean|err| {np.abs(e[c]).mean():.3f} within0.10 {np.mean(np.abs(e[c]) <= 0.10):.2f}" for c in CLASSES), flush=True)
    out = Path(a.out)
    if len(a.tau) == 1 and len(a.kappa) == 1:
        v, info = verdict(rows), informational(rows)
        print(json.dumps({"verdict": v, "informational": info}, indent=1))
        out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "settings": RegionMapSettings().__dict__, "verdict": v, "informational": info, "rows": rows}, indent=1, default=float))
        fmt = lambda x: "–" if x is None else "/".join(f"{x[c]:.2f}" for c in CLASSES)
        md = ["| microstructure | pixel size (nm/px), noise, noise correlation (px), contrast | truth: aligned / other direction / isotropic / no texture | measured | status | signal-to-noise | axis error (deg) |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            md.append(f"| seed {r['seed']}, {r['family']}, {r['kind']} {r['nominal_f']:.2f}{_eq(r)}, blocks {r['block_fraction']:.2f}, scatter {r['scatter']}° | "
                      f"{r['pixel_nm']:g}, {r['noise']:.2f}, {r['noise_corr_px']:g}, {r['contrast']:g} | {fmt(r['truth'])} | {fmt(r['measured'])} | {r['status']} | "
                      f"{('%.2f' % r['signal_to_noise']) if r['signal_to_noise'] is not None else '–'} | {('%.1f' % r['axis_error_deg']) if r['axis_error_deg'] is not None else '–'} |")
        out.with_suffix(".md").write_text("\n".join(md) + "\n")
        print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))
    else:
        out.with_suffix(".json").write_text(json.dumps({"settings": RegionMapSettings().__dict__, "rows": rows}, indent=1, default=float))
        print("wrote", out.with_suffix(".json"))


if __name__ == "__main__":
    main()
