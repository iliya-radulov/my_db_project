#!/usr/bin/env python3
"""The fresh grid of results/acceptance_fracture_v1.md: synthetic fracture images (5 microstructure families x 5 pixel sizes x
3 noise levels) with known truth; the alignment measurement of semexp/fracture.py against it; criteria G1-G8.

  python tools/run_fracture_grid.py --out results/fracture_grid_v1          (about 10 min)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from semexp.fracture import analyze_fracture  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

FAMILIES = {   # (cell size nm, aspect, mean direction deg, scatter deg)
    "A1 aligned platelets": (700, 5, 25, 8),
    "A2 weaker alignment": (700, 3, -40, 25),
    "A3 poor alignment": (700, 3, 70, 45),
    "A4 thick platelets": (1100, 5, -10, 10),
    "N1 round grains (negative control)": (500, 1, 0, 0),
}
PIXEL_NM = (5.55, 13.87, 27.0, 55.0, 110.0)
NOISE = (0.01, 0.03, 0.05)
MICRO_SEED, ACQ_SEED = 300, 400
CRIT = {"G1_axis_deg": 5.0, "G1_min_S_true": 0.5, "G1_fraction": 0.95, "G2_S": 0.20, "G2_fraction": 0.95, "G3_S_true_max": 0.2, "G3_S_meas_max": 0.3,
        "G3_fraction": 0.95, "G4_rho": 0.9, "G5_unresolved_px": 2.5, "G6_S_spread": 0.15, "G6_axis_deg": 3.0, "G8_noise_max": 0.03, "G8_min_px": 4.0,
        "G8_coverage": 0.80}


def angdiff(a, b):
    return abs((a - b + 90.0) % 180.0 - 90.0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows, excluded = [], []
    for fi, (fam, (ecd, asp, ori, sc)) in enumerate(FAMILIES.items()):
        ms = Microstructure(mean_grain_nm=ecd, aspect_ratio=asp, orientation_deg=ori, orientation_scatter_deg=sc, size_spread=0.25, jitter=0.25, seed=MICRO_SEED + fi)
        for noise in NOISE:
            for px in PIXEL_NM:
                t0 = time.time()
                acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, noise=noise, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=ACQ_SEED + fi)
                r = render_fracture(ms, acq)
                t1 = time.time()
                m = analyze_fracture(r.micrograph, px)
                t = r.truth
                if t["alignment_S"] is None:   # no complete platelet in the frame: the truth of the alignment is undefined (see the addendum of the criteria file)
                    excluded.append(f"{fam[:2]} noise {noise} {px}: fewer than 5 complete platelets in the frame")
                    print(f"{fam[:2]} noise {noise:.2f} {px:6.2f} nm/px  EXCLUDED: truth undefined (fewer than 5 complete platelets in the frame)", flush=True)
                    continue
                row = {"family": fam, "pixel_nm": px, "noise": noise, "truth": {"S": t["alignment_S"], "axis_deg": t["axis_direction_deg"], "chord_median_nm": t["chord_median_nm"]},
                       "chord_px": t["chord_median_nm"] / px, "status": m.status, "reasons": m.reasons, "S": m.alignment.get("S"), "axis_deg": m.alignment.get("axis_deg"),
                       "display": m.display, "seconds": round(time.time() - t1, 2)}
                rows.append(row)
                print(f"{fam[:2]} noise {noise:.2f} {px:6.2f} nm/px  {row['chord_px']:5.1f} px thick  {m.status:14s} S {('%.2f' % m.alignment['S']) if m.alignment else '  - ':>5s} (true {t['alignment_S']:.2f})  ({time.time() - t0:.0f} s)", flush=True)
    det = [r for r in rows if r["status"] == "determined"]
    # G1 direction
    g1p = [r for r in det if r["truth"]["S"] >= CRIT["G1_min_S_true"] and r["display"]["direction"] == "result"]
    g1bad = [f"{r['family'][:2]} {r['noise']} {r['pixel_nm']}: axis error {angdiff(r['axis_deg'], r['truth']['axis_deg']):.1f}" for r in g1p if angdiff(r["axis_deg"], r["truth"]["axis_deg"]) > CRIT["G1_axis_deg"]]
    g1f = 1 - len(g1bad) / len(g1p) if g1p else float("nan")
    # G2 order parameter
    g2bad = [f"{r['family'][:2]} {r['noise']} {r['pixel_nm']}: S {r['S']:.2f} vs {r['truth']['S']:.2f}" for r in det if abs(r["S"] - r["truth"]["S"]) > CRIT["G2_S"]]
    g2f = 1 - len(g2bad) / len(det) if det else float("nan")
    # G3 no false alignment
    iso = [r for r in det if r["truth"]["S"] < CRIT["G3_S_true_max"]]
    g3bad = [f"{r['family'][:2]} {r['noise']} {r['pixel_nm']}: S {r['S']:.2f}" for r in iso if r["S"] >= CRIT["G3_S_meas_max"]]
    g3f = 1 - len(g3bad) / len(iso) if iso else float("nan")
    # G4 rank correlation
    rho = float(spearmanr([r["S"] for r in det], [r["truth"]["S"] for r in det])[0]) if len(det) > 3 else float("nan")
    # G5 honesty
    g5bad = [f"{r['family'][:2]} {r['noise']} {r['pixel_nm']}: {r['status']} (chord {r['chord_px']:.1f} px)" for r in rows if r["chord_px"] < CRIT["G5_unresolved_px"] and r["status"] != "not_determined"]
    # G6 pixel-size independence
    g6, g6bad = [], []
    for key in sorted({(r["family"], r["noise"]) for r in det}):
        g = [r for r in det if (r["family"], r["noise"]) == key]
        if len(g) >= 2:
            sp = max(r["S"] for r in g) - min(r["S"] for r in g)
            ar = max(angdiff(x["axis_deg"], y["axis_deg"]) for x in g for y in g) if all(r["truth"]["S"] >= CRIT["G1_min_S_true"] for r in g) else 0.0
            g6.append({"group": f"{key[0][:2]} noise {key[1]}", "S_spread": sp, "axis_range_deg": ar})
            if sp > CRIT["G6_S_spread"] or ar > CRIT["G6_axis_deg"]:
                g6bad.append(f"{key[0][:2]} noise {key[1]}: S spread {sp:.2f}, axis range {ar:.1f}")
    # G7 display
    g7bad = [f"{r['family'][:2]} {r['noise']} {r['pixel_nm']}: {r['status']} but display {r['display']}" for r in rows if r["status"] != "determined" and (r["display"]["alignment"] != "hidden" or r["display"]["direction"] != "hidden")]
    # G8 coverage
    pool = [r for r in rows if r["noise"] <= CRIT["G8_noise_max"] and r["chord_px"] >= CRIT["G8_min_px"]]
    g8 = sum(r["status"] == "determined" for r in pool) / len(pool) if pool else float("nan")
    verdict = {
        "G1": {"pass": g1f >= CRIT["G1_fraction"], "fraction_ok": g1f, "n": len(g1p), "exceptions": g1bad},
        "G2": {"pass": g2f >= CRIT["G2_fraction"], "fraction_ok": g2f, "n": len(det), "exceptions": g2bad},
        "G3": {"pass": g3f >= CRIT["G3_fraction"], "fraction_ok": g3f, "n": len(iso), "exceptions": g3bad},
        "G4": {"pass": rho >= CRIT["G4_rho"], "spearman": rho, "n": len(det)},
        "G5": {"pass": not g5bad, "exceptions": g5bad},
        "G6": {"pass": not g6bad, "groups": g6, "exceptions": g6bad},
        "G7": {"pass": not g7bad, "exceptions": g7bad},
        "G8": {"pass": g8 >= CRIT["G8_coverage"], "coverage": g8, "n": len(pool)},
    }
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "verdict": verdict, "excluded": excluded, "rows": rows}, indent=1, default=float))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("pass", "fraction_ok", "spearman", "coverage", "n")} for k, v in verdict.items()}, indent=1))
    f = lambda v, d=2: "–" if v is None else f"{v:.{d}f}"
    md = ["| family | noise | nm/px | chord (px) | status | S measured | S true | axis error (°) | display |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        ae = angdiff(r["axis_deg"], r["truth"]["axis_deg"]) if r["axis_deg"] is not None and r["truth"]["axis_deg"] is not None else None
        md.append(f"| {r['family'][:2]} | {r['noise']:.2f} | {r['pixel_nm']:g} | {r['chord_px']:.1f} | {r['status']} | {f(r['S'])} | {f(r['truth']['S'])} | {f(ae, 1)} | {r['display']['alignment']}/{r['display']['direction']} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(5.2, 4.4), dpi=150)
    for status, kw in (("low_confidence", dict(facecolors="none", edgecolors="tab:orange", marker="o", s=28)), ("determined", dict(color="tab:green", marker="o", s=22))):
        sel = [r for r in rows if r["status"] == status and r["S"] is not None]
        ax.scatter([r["truth"]["S"] for r in sel], [r["S"] for r in sel], label=f"{status.replace('_', ' ')} ({len(sel)})", **kw)
    ax.plot([0, 1], [0, 1], "k-", lw=0.8)
    ax.fill_between([0, 1], [-0.2, 0.8], [0.2, 1.2], color="tab:green", alpha=0.07)
    ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02)
    ax.set_xlabel("order parameter of the platelets (truth)"); ax.set_ylabel("measured (structure tensor)")
    ax.set_title(f"Fracture-surface alignment on {len(rows)} synthetic images", fontsize=9); ax.legend(fontsize=7); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(out.with_suffix(".png"))
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"), out.with_suffix(".png"))


if __name__ == "__main__":
    main()
