#!/usr/bin/env python3
"""Validation of the region map, version 2 (``semexp/alignmap.py``: noise estimate with a second-difference fallback, ``non_lamellar`` share).
Criteria: results/acceptance_region_map_v2.md. Same synthetic images and truth as ``validate_region_map.py`` (version 1), plus very clean conditions
(noise of 1 to 2.6 grey levels, as on the real fracture images), low-contrast images, and the **oracle signal-to-noise** computed from the true noise.

  python tools/validate_region_map_v2.py --set dev   --out /tmp/dev                         (development: seeds 1900-1907)
  python tools/validate_region_map_v2.py --set fresh --out results/region_map_validation_v2 (fresh: seeds 4000-4017 and 4100-4105)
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
from scipy import ndimage as ndi  # noqa: E402

from semexp.alignmap import RegionMapSettings, _noise_energy, classify_regions  # noqa: E402

_spec = importlib.util.spec_from_file_location("vr1", ROOT / "tools" / "validate_region_map.py")
vr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vr)

CLASSES, COARSE, ROT = vr.CLASSES, vr.COARSE, vr.ROT
OLD = list(vr.CONDITIONS.values())                                                                    # conditions A-E of version 1
NEW = [(5.55, 0.004, 0.6), (13.87, 0.004, 0.6), (13.87, 0.01, 0.0), (5.55, 0.01, 1.2)]                # F-I: clean images (noise 1 to 2.6 grey levels)
# microstructures: (seed, family, kind, nominal fraction, equiaxed cell (nm), smooth blocks fraction, scatter, orientation); the design of version 1's fresh set with new seeds
FRESH_MS = [(4000 + i, f, k, fr, eq, bl, sc, ((o + 23 + 7 * i + 90) % 180) - 90) for i, (_, f, k, fr, eq, bl, sc, o) in enumerate(vr.FRESH_MS)]
DEV_MS = vr.DEV_MS
LOWC = [4000, 4003, 4005, 4008, 4011, 4014]                                                           # microstructures also rendered at low contrast
DEV_LOWC = [1901, 1903, 1905]
COARSE_SEEDS = [4003, 4011]
SETS = {"fresh": (FRESH_MS, LOWC, COARSE_SEEDS), "dev": (DEV_MS, DEV_LOWC, [1902])}
CRIT = {"V1_clean_oracle": 2.0, "V1_false_refusal_max": 0.05, "V2_noise_oracle": 1.3, "V2_refused_min": 0.90, "V2_min_images": 8, "V3_aligned_fraction": 0.90, "V3_other_fraction": 0.95,
        "V3_nonlamellar_fraction": 0.85, "V3_abs": 0.10, "V4_axis_deg": 5.0, "V4_fraction": 0.95, "V4_min_truth": 0.3, "V5_control_aligned": 0.90, "V6_refused": 1.0, "V7_fraction": 0.80}


def oracle_snr(img, px, noise, corr):
    a = img.astype(np.float64)
    s = RegionMapSettings()
    lo = max(1.0, s.gradient_nm / px)
    hi = max(2.0 * lo + 1.0, 45.0 / px)
    bp = ndi.gaussian_filter(a, lo) - ndi.gaussian_filter(a, hi)
    return float(math.sqrt(bp.var() / max(_noise_energy(a.shape, noise * 255.0, corr, lo, hi, 1e-3), 1e-12)))


def run_one(args):
    ms_spec, cond, contrast = args
    seed, fam, kind, f, eq, fb, scatter, ori = ms_spec
    r, acq = vr._make(ms_spec, cond, contrast)
    s = RegionMapSettings()
    truth, swapped = vr.truth_shares(r, acq, s)
    m = classify_regions(r.micrograph, cond[0], s)
    axis_true = ori + (ROT if swapped else 0.0)
    axis_err = None if m.axis_deg is None else float(abs(((m.axis_deg - axis_true + 90.0) % 180.0) - 90.0))
    return {"seed": seed, "family": fam, "kind": kind, "nominal_f": f, "equiaxed_nm": eq, "block_fraction": fb, "scatter": scatter, "orientation": ori,
            "pixel_nm": cond[0], "noise": cond[1], "noise_corr_px": cond[2], "contrast": contrast, "truth": truth, "truth_axis_deg": axis_true,
            "status": m.status, "reasons": m.reasons, "measured": m.shares, "non_lamellar": m.non_lamellar, "axis_deg": m.axis_deg, "axis_error_deg": axis_err,
            "signal_to_noise": m.signal_to_noise, "noise_estimate": m.noise, "snr_oracle": oracle_snr(r.micrograph, cond[0], cond[1], cond[2])}


def jobs_for(set_name):
    mss, lowc, coarse = SETS[set_name]
    jobs = [(m, c, 1.0) for m in mss for c in OLD + NEW]
    jobs += [(m, COARSE, 1.0) for m in mss if m[0] in coarse]
    for m in mss:
        if m[0] in lowc:
            for contrast in (0.05, 0.1, 0.2):
                jobs += [(m, (5.55, 0.03, 0.6), contrast), (m, (13.87, 0.03, 0.6), contrast), (m, (13.87, 0.02, 0.0), contrast)]
    return jobs


def _truth_nl(r):
    return r["truth"]["isotropic"] + r["truth"]["no_texture"]


def verdict(rows):
    normal = [r for r in rows if r["contrast"] == 1.0 and r["pixel_nm"] != COARSE[0]]
    meas = [r for r in normal if r["status"] in ("determined", "low_confidence") and r["measured"] is not None]
    out = {"images": len(rows), "normal_images": len(normal), "measured": len(meas), "refused": int(sum(r["status"] == "not_determined" for r in normal)),
           "low_confidence": int(sum(r["status"] == "low_confidence" for r in normal))}
    # V1 false refusals: an oracle signal-to-noise of at least 2 and the image is refused for the noise (not for resolution)
    clean = [r for r in rows if r["pixel_nm"] != COARSE[0] and r["snr_oracle"] >= CRIT["V1_clean_oracle"]]
    fr = [r for r in clean if r["status"] == "not_determined"]
    out["V1"] = {"images_with_oracle_snr_at_least_2": len(clean), "refused": len(fr), "false_refusal_rate": len(fr) / max(len(clean), 1),
                 "pass": bool(len(fr) / max(len(clean), 1) <= CRIT["V1_false_refusal_max"]),
                 "refused_list": [(r["seed"], r["pixel_nm"], r["noise"], r["noise_corr_px"], r["contrast"], round(r["snr_oracle"], 2), None if r["signal_to_noise"] is None else round(r["signal_to_noise"], 2)) for r in fr]}
    noisy = [r for r in rows if r["pixel_nm"] != COARSE[0] and r["snr_oracle"] <= CRIT["V2_noise_oracle"] and r["noise_corr_px"] <= 0.6]
    refused = [r for r in noisy if r["status"] == "not_determined"]
    out["V2"] = {"images_with_oracle_snr_at_most_1.3": len(noisy), "refused": len(refused), "refused_fraction": len(refused) / max(len(noisy), 1),
                 "pass": bool(len(noisy) >= CRIT["V2_min_images"] and len(refused) / max(len(noisy), 1) >= CRIT["V2_refused_min"]),
                 "not_refused_list": [(r["seed"], r["pixel_nm"], r["noise"], r["noise_corr_px"], r["contrast"], round(r["snr_oracle"], 2), None if r["signal_to_noise"] is None else round(r["signal_to_noise"], 2), r["status"]) for r in noisy if r["status"] != "not_determined"]}
    def within(sel, getm, gett):
        e = np.array([getm(r) - gett(r) for r in sel])
        return float(np.mean(np.abs(e) <= CRIT["V3_abs"])), float(e.mean()), float(np.abs(e).max())
    v3 = {}
    for name, gm, gt, lim in (("aligned", lambda r: r["measured"]["aligned"], lambda r: r["truth"]["aligned"], CRIT["V3_aligned_fraction"]),
                              ("other_direction", lambda r: r["measured"]["other_direction"], lambda r: r["truth"]["other_direction"], CRIT["V3_other_fraction"]),
                              ("non_lamellar", lambda r: r["non_lamellar"], _truth_nl, CRIT["V3_nonlamellar_fraction"]),
                              ("isotropic (informational)", lambda r: r["measured"]["isotropic"], lambda r: r["truth"]["isotropic"], None),
                              ("no_texture (informational)", lambda r: r["measured"]["no_texture"], lambda r: r["truth"]["no_texture"], None)):
        w, b, mx = within(meas, gm, gt)
        v3[name] = {"within_0.10": w, "bias": b, "max_abs_error": mx, "limit": lim, "pass": None if lim is None else bool(w >= lim)}
    v3["pass"] = bool(all(v["pass"] for v in v3.values() if v["pass"] is not None))
    out["V3"] = v3
    ax = [r for r in meas if r["truth"]["aligned"] >= CRIT["V4_min_truth"] and r["axis_error_deg"] is not None]
    okax = [r["axis_error_deg"] <= CRIT["V4_axis_deg"] for r in ax]
    out["V4"] = {"within_5deg": float(np.mean(okax)) if okax else None, "images": len(ax), "max_error_deg": float(max(r["axis_error_deg"] for r in ax)) if ax else None,
                 "pass": bool(okax and np.mean(okax) >= CRIT["V4_fraction"])}
    ctrl = [r for r in meas if r["kind"] == "none" and r["block_fraction"] == 0.0]
    out["V5"] = {"control_images": len(ctrl), "lowest_aligned": float(min(r["measured"]["aligned"] for r in ctrl)) if ctrl else None,
                 "pass": bool(ctrl and min(r["measured"]["aligned"] for r in ctrl) >= CRIT["V5_control_aligned"])}
    coarse = [r for r in rows if r["pixel_nm"] == COARSE[0]]
    out["V6"] = {"images": len(coarse), "refused": int(sum(r["status"] == "not_determined" for r in coarse)), "pass": bool(coarse and all(r["status"] == "not_determined" for r in coarse))}
    strata = {}
    for corr in sorted({r["noise_corr_px"] for r in meas}):
        sel = [r for r in meas if r["noise_corr_px"] == corr]
        strata[str(corr)] = {"images": len(sel), "aligned": within(sel, lambda r: r["measured"]["aligned"], lambda r: r["truth"]["aligned"])[0],
                             "non_lamellar": within(sel, lambda r: r["non_lamellar"], _truth_nl)[0]}
    out["V7"] = {"strata": strata, "pass": bool(all(v["aligned"] >= CRIT["V7_fraction"] and v["non_lamellar"] >= CRIT["V7_fraction"] for v in strata.values()))}
    # informational: method of the noise estimate, by condition
    meth = {}
    for r in normal:
        key = f"{r['pixel_nm']:g} nm/px, noise {r['noise']:g}, corr {r['noise_corr_px']:g}"
        meth.setdefault(key, {"lag": 0, "second_difference": 0, "n": 0})
        meth[key]["n"] += 1
        if r["noise_estimate"]:
            meth[key][r["noise_estimate"]["method"]] += 1
    out["noise_method_by_condition"] = meth
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(run_one, jobs_for(a.set)))
    v = verdict(rows)
    print(json.dumps(v, indent=1, default=float))
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "settings": RegionMapSettings().__dict__, "verdict": v, "rows": rows}, indent=1, default=float))
    fmt = lambda x: "–" if x is None else "/".join(f"{x[c]:.2f}" for c in CLASSES)
    md = ["| microstructure | pixel size (nm/px), noise, correlation (px), contrast | oracle signal-to-noise | truth: aligned / other / isotropic / no texture | measured | status | signal-to-noise (method) | axis error (deg) |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        eq = "" if not r["equiaxed_nm"] else " (%g nm)" % r["equiaxed_nm"]
        ne = r["noise_estimate"]
        md.append(f"| seed {r['seed']}, {r['family']}, {r['kind']} {r['nominal_f']:.2f}{eq}, blocks {r['block_fraction']:.2f}, scatter {r['scatter']}° | {r['pixel_nm']:g}, {r['noise']:g}, {r['noise_corr_px']:g}, {r['contrast']:g} | {r['snr_oracle']:.1f} | "
                  f"{fmt(r['truth'])} | {fmt(r['measured'])} | {r['status']} | {('%.1f' % r['signal_to_noise']) if r['signal_to_noise'] is not None else '–'}{(' (' + ne['method'] + ')') if ne else ''} | {('%.1f' % r['axis_error_deg']) if r['axis_error_deg'] is not None else '–'} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
