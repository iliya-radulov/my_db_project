#!/usr/bin/env python3
"""The grids of the scale-aware analysis: microstructures x 5 pixel sizes x 4 image qualities. For each image: the truth, the
scale-aware analysis and the existing analyzer (legacy, default settings); then the criteria.

  --grid v1 --analysis r1   the record of round 1 (results/acceptance_v1.md, results/grid_v1.*; semexp/analysis_r1.py is frozen)
  --grid v2 --analysis r2   round 2 on a FRESH grid with new seeds (results/acceptance_v2.md)

  python tools/run_grid.py --grid v2 --analysis r2 --out results/grid_v2          (about 25 min)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cv2  # noqa: E402
import numpy as np  # noqa: E402

from semexp.baseline import run_legacy  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure, render, truth_summary  # noqa: E402

def micro_families(seed: int) -> dict:
    return {
        "M1 equiaxed 300 nm": Microstructure(mean_grain_nm=300, boundary_nm=4, seed=seed),
        "M2 platelets (aspect 3, 20 deg, 10 deg scatter)": Microstructure(mean_grain_nm=300, aspect_ratio=3.0, orientation_deg=20, orientation_scatter_deg=10, boundary_nm=4, seed=seed),
        "M3 irregular (Poisson, spread 0.3)": Microstructure(mean_grain_nm=300, size_spread=0.3, jitter=None, boundary_nm=4, seed=seed),
        "M4 equiaxed 200 nm (prior 300)": Microstructure(mean_grain_nm=200, boundary_nm=4, seed=seed),
        # new in grid v2 (never used in development)
        "M5 platelets, weakly aligned (aspect 2, -35 deg, 25 deg scatter)": Microstructure(mean_grain_nm=300, aspect_ratio=2.0, orientation_deg=-35, orientation_scatter_deg=25, boundary_nm=4, seed=seed),
        "M6 equiaxed 300 nm, thick boundary phase (12 nm)": Microstructure(mean_grain_nm=300, boundary_nm=12, seed=seed),
    }


GRIDS = {
    "v1": {"micro_seed": 1, "acq_seed": 2, "families": ("M1", "M2", "M3", "M4")},
    "v2": {"micro_seed": 7, "acq_seed": 8, "families": ("M1", "M2", "M3", "M4", "M5", "M6")},
}
PIXEL_NM = (5.0, 11.0, 22.0, 44.0, 88.0)
QUALITY = {"clean": (1.0, 0.01), "good": (1.0, 0.03), "typical": (0.5, 0.05), "poor": (0.25, 0.05)}
CRITERIA = {
    "C1_median_ratio": 0.10, "C1_n_ratio": 0.15, "C1_share": 0.07, "C1_S": 0.15, "C1_axis_deg": 7.0, "C1_S_equiaxed_max": 0.3,
    "C1_min_fraction": 0.95, "C2_unresolved_px": 8.0, "C2_severe": 0.25, "C3_max_spread": 1.10,
    "C4_min_px": 14.0, "C4_coverage": 0.80, "C5_median_abs_error": 0.05,
    "C6_min_fraction": 0.95,   # grid v2 only
}


def angdiff(a, b):
    return abs((a - b + 90.0) % 180.0 - 90.0)


def meets_c1(row) -> tuple[bool, list[str]]:
    c, t, m, v = CRITERIA, row["truth"], row["new"], []
    if abs(m["median_nm"] / t["median_nm"] - 1) > c["C1_median_ratio"]: v.append("median")
    if abs(m["n"] / t["n"] - 1) > c["C1_n_ratio"]: v.append("count")
    if abs(m["share_le_target"] - t["share_le_target"]) > c["C1_share"]: v.append("share")
    st = t["S"]
    if st >= 0.5:
        if abs(m["S"] - st) > c["C1_S"]: v.append("S")
        if angdiff(m["axis_deg"], t["axis_deg"]) > c["C1_axis_deg"]: v.append("axis")
    elif st < 0.3:
        if m["S"] >= c["C1_S_equiaxed_max"]: v.append("false alignment")
    elif abs(m["S"] - st) > c["C1_S"]: v.append("S")
    return not v, v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--grid", choices=sorted(GRIDS), required=True)
    ap.add_argument("--analysis", choices=("r1", "r2"), required=True)
    ap.add_argument("--only", help="comma separated substrings of microstructure names (debugging)")
    a = ap.parse_args()
    if a.analysis == "r1":
        from semexp import analysis_r1 as an
    else:
        from semexp import analysis as an
    analyze, Settings = an.analyze, an.Settings
    cfg = GRIDS[a.grid]
    MICRO = {k: v for k, v in micro_families(cfg["micro_seed"]).items() if k[:2] in cfg["families"]}
    rows = []
    s = Settings()
    with tempfile.TemporaryDirectory() as tmp:
        for mname, ms in MICRO.items():
            if a.only and not any(k in mname for k in a.only.split(",")):
                continue
            for q, (contrast, noise) in QUALITY.items():
                for px in PIXEL_NM:
                    t0 = time.time()
                    r = render(ms, Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=3, contrast=contrast, noise=noise, seed=cfg["acq_seed"]))
                    t = truth_summary(r, target_nm=s.target_nm)
                    t0a = time.time()
                    m = analyze(r.micrograph, px, s, keep_labels=False)
                    t_an = time.time() - t0a
                    path = Path(tmp) / "x.png"
                    cv2.imwrite(str(path), r.image)
                    leg = run_legacy(path, px, target_nm=s.target_nm)["stats"]
                    ic = m.intercept.get("from_segmentation", {}) if m.intercept else {}
                    row = {
                        "micro": mname, "pixel_nm": px, "quality": q,
                        "truth": {"n": t["n"], "median_nm": t.get("ecd_median_nm"), "share_le_target": t.get("share_le_target_number"),
                                  "S": t.get("alignment_S"), "axis_deg": t.get("axis_direction_deg"), "aspect": t.get("aspect_median")},
                        "px_per_true_grain": (t["ecd_median_nm"] / px) if t.get("ecd_median_nm") else None,
                        "new": {"status": m.status, "reasons": m.reasons, "n": m.stats.get("n"), "median_nm": m.stats.get("ecd_median_nm"),
                                "share_le_target": m.stats.get("share_le_target_number"), "S": m.stats.get("alignment_S"),
                                "axis_deg": m.stats.get("axis_direction_deg"), "snr": m.flags.get("boundary_snr"),
                                "support": m.flags.get("boundary_support"), "seconds": round(t_an, 2),
                                "intercept_axis_deg": ic.get("axis_direction_deg"), "intercept_mean_nm": ic.get("mean_nm"),
                                "display": getattr(m, "display", None), "unexplained": m.flags.get("unexplained_fraction")},
                        "legacy": {"n": leg.get("n"), "median_nm": leg.get("ecd_median_nm")},
                    }
                    rows.append(row)
                    nm = row["new"]
                    print(f"{mname[:2]} {q:7s} {px:4g} nm/px  {row['px_per_true_grain'] or 0:5.1f} px/grain  new: {nm['status']:14s} "
                          f"{'' if nm['median_nm'] is None else format(nm['median_nm'] / t['ecd_median_nm'], '.2f'):>5s}  legacy: "
                          f"{'' if leg.get('ecd_median_nm') is None else format(leg['ecd_median_nm'] / t['ecd_median_nm'], '.2f'):>5s}  ({time.time() - t0:.0f} s)", flush=True)

    # ---- criteria
    det = [r for r in rows if r["new"]["status"] == "determined"]
    c1 = [(r, *meets_c1(r)) for r in det]
    c1_frac = (sum(1 for _, ok, _ in c1 if ok) / len(c1)) if c1 else float("nan")
    c1_viol = [{"case": f"{r['micro'][:2]} {r['quality']} {r['pixel_nm']:g} nm", "violations": v} for r, ok, v in c1 if not ok]
    c2a = [f"{r['micro'][:2]} {r['quality']} {r['pixel_nm']:g} nm: {r['new']['status']}" for r in rows
           if r["px_per_true_grain"] is not None and r["px_per_true_grain"] < CRITERIA["C2_unresolved_px"] and r["new"]["status"] != "not_determined"]
    c2b = [f"{r['micro'][:2]} {r['quality']} {r['pixel_nm']:g} nm: ratio {r['new']['median_nm'] / r['truth']['median_nm']:.2f}" for r in det
           if abs(r["new"]["median_nm"] / r["truth"]["median_nm"] - 1) > CRITERIA["C2_severe"]]
    c3, c3_bad = [], []
    for key in sorted({(r["micro"], r["quality"]) for r in det}):
        v = [r["new"]["median_nm"] for r in det if (r["micro"], r["quality"]) == key]
        if len(v) >= 2:
            sp = max(v) / min(v)
            c3.append({"case": f"{key[0][:2]} {key[1]}", "spread": sp})
            if sp > CRITERIA["C3_max_spread"]:
                c3_bad.append(f"{key[0][:2]} {key[1]}: {sp:.3f}")
    c4_pool = [r for r in rows if r["quality"] in ("clean", "good") and r["px_per_true_grain"] is not None and r["px_per_true_grain"] >= CRITERIA["C4_min_px"]]
    c4_frac = (sum(1 for r in c4_pool if r["new"]["status"] == "determined") / len(c4_pool)) if c4_pool else float("nan")
    errs = [abs(r["new"]["median_nm"] / r["truth"]["median_nm"] - 1) for r in det]
    c5 = float(np.median(errs)) if errs else float("nan")
    verdict = {
        "C1": {"pass": c1_frac >= CRITERIA["C1_min_fraction"], "fraction_ok": c1_frac, "n_determined": len(det), "violations": c1_viol},
        "C2a": {"pass": not c2a, "exceptions": c2a},
        "C2b": {"pass": not c2b, "exceptions": c2b},
        "C3": {"pass": not c3_bad, "groups": c3, "exceptions": c3_bad},
        "C4": {"pass": c4_frac >= CRITERIA["C4_coverage"], "coverage": c4_frac, "n_cases": len(c4_pool)},
        "C5": {"pass": c5 <= CRITERIA["C5_median_abs_error"], "median_abs_error": c5},
    }
    if a.grid == "v2":
        c6a = [f"{r['micro'][:2]} {r['quality']} {r['pixel_nm']:g} nm: {r['new']['status']}, display {r['new']['display']}" for r in rows
               if r["new"]["status"] != "determined" and (r["new"]["display"]["alignment"] != "hidden" or r["new"]["display"]["size"] == "result")]
        shown = [r for r in rows if r["new"]["display"] and r["new"]["display"]["alignment"] == "result"]
        bad = []
        for r in shown:
            t, m = r["truth"], r["new"]
            st = t["S"]
            ok = (angdiff(m["axis_deg"], t["axis_deg"]) <= CRITERIA["C1_axis_deg"] and abs(m["S"] - st) <= CRITERIA["C1_S"]) if st >= 0.5 else (
                (m["S"] < CRITERIA["C1_S_equiaxed_max"]) if st < 0.3 else abs(m["S"] - st) <= CRITERIA["C1_S"])
            if not ok:
                bad.append(f"{r['micro'][:2]} {r['quality']} {r['pixel_nm']:g} nm: S {m['S']:.2f} (true {st:.2f}), axis {m['axis_deg']:.1f} (true {t['axis_deg']:.1f})")
        frac = 1 - len(bad) / len(shown) if shown else float("nan")
        verdict["C6a"] = {"pass": not c6a, "exceptions": c6a}
        verdict["C6b"] = {"pass": frac >= CRITERIA["C6_min_fraction"], "fraction_ok": frac, "n_shown": len(shown), "exceptions": bad}
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"grid": a.grid, "analysis": a.analysis, "criteria": CRITERIA, "verdict": verdict, "rows": rows}, indent=1, default=float))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("pass", "fraction_ok", "coverage", "median_abs_error", "n_determined", "n_cases")} for k, v in verdict.items()}, indent=1))
    # ---- tables and figure
    md = ["| micro | quality | nm/px | true px/grain | status | n new / true | median ratio new | median ratio legacy | share new / true | S new / true | reasons |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda v, d=2: "–" if v is None else f"{v:.{d}f}"
    for r in rows:
        t, n, l = r["truth"], r["new"], r["legacy"]
        md.append(f"| {r['micro'][:2]} | {r['quality']} | {r['pixel_nm']:g} | {f(r['px_per_true_grain'], 1)} | {n['status']} | {n['n'] if n['n'] is not None else '–'} / {t['n']} | "
                  f"{f(n['median_nm'] / t['median_nm'] if n['median_nm'] else None)} | {f(l['median_nm'] / t['median_nm'] if l['median_nm'] else None)} | "
                  f"{f(n['share_le_target'])} / {f(t['share_le_target'])} | {f(n['S'])} / {f(t['S'])} | {'; '.join(n['reasons'])[:90]} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.8, 4.2), dpi=150)
    lx = [r["px_per_true_grain"] for r in rows if r["legacy"]["median_nm"]]
    ly = [r["legacy"]["median_nm"] / r["truth"]["median_nm"] for r in rows if r["legacy"]["median_nm"]]
    ax.scatter(lx, ly, marker="x", color="0.6", s=18, label="existing analyzer, default settings")
    for status, kw in (("low_confidence", dict(facecolors="none", edgecolors="tab:orange", marker="o", s=30)), ("determined", dict(color="tab:green", marker="o", s=30))):
        xs = [r["px_per_true_grain"] for r in rows if r["new"]["status"] == status and r["new"]["median_nm"]]
        ys = [r["new"]["median_nm"] / r["truth"]["median_nm"] for r in rows if r["new"]["status"] == status and r["new"]["median_nm"]]
        ax.scatter(xs, ys, label=f"new analysis: {status.replace('_', ' ')}", **kw)
    ax.axhline(1.0, color="k", lw=0.8)
    ax.axhspan(0.9, 1.1, color="tab:green", alpha=0.08)
    ax.set_xscale("log"); ax.set_ylim(0, 3.5)
    ax.set_xlabel("pixels across the true median grain")
    ax.set_ylabel("measured / true median diameter")
    ax.set_title(f"Grid {a.grid}, analysis {a.analysis}: {len(rows)} synthetic images (not shown: cases the new analysis refuses)", fontsize=8)
    ax.legend(fontsize=7); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(out.with_suffix(".png"))
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"), out.with_suffix(".png"))


if __name__ == "__main__":
    main()
