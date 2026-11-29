#!/usr/bin/env python3
"""Run the existing grain analyzer (default settings, pixel size as metadata would give it) on synthetic images of ONE
microstructure imaged at several pixel sizes and image qualities, and compare it with the exact truth.

  python tools/run_baseline.py --out results/baseline_v1
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cv2  # noqa: E402

from semexp.baseline import LEGACY_SHA256, legacy_sha256, run_legacy  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure, render, truth_summary  # noqa: E402

PIXEL_NM = (5.0, 11.0, 22.0, 44.0, 88.0)
# the settings of the legacy call that are varied for the "oracle" column: (dist_thresh, dilate_iter); (0.5, 2) is the default
SWEEP = [(d, i) for d in (0.5, 0.3, 0.15, 0.08) for i in (1, 2)]
# image quality: contrast of the boundary phase against the grains, and the pixel noise (fraction of full scale)
QUALITY = {"good": (1.0, 0.03), "typical": (0.5, 0.05), "poor": (0.25, 0.05)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="output stem (writes .json, .md, .png)")
    ap.add_argument("--grain", type=float, default=300.0)
    ap.add_argument("--boundary", type=float, default=4.0)
    ap.add_argument("--pixels", type=float, nargs="*", default=list(PIXEL_NM))
    ap.add_argument("--quality", nargs="*", default=list(QUALITY))
    a = ap.parse_args()
    assert legacy_sha256() == LEGACY_SHA256, "legacy/sem_grain_analyzer.py is not the copied original"
    ms = Microstructure(mean_grain_nm=a.grain, boundary_nm=a.boundary, seed=0)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for q in a.quality:
            contrast, noise = QUALITY[q]
            for px in a.pixels:
                t0 = time.time()
                r = render(ms, Acquisition(pixel_nm=px, contrast=contrast, noise=noise, seed=1))
                truth = truth_summary(r)
                path = Path(tmp) / f"{q}_{px:g}.png"
                cv2.imwrite(str(path), r.image)
                leg = run_legacy(path, px)  # default settings: what the pipeline does today
                ls, ts = leg["stats"], truth
                best = None  # oracle: the sweep setting whose median is closest to the truth (needs the truth: headroom, not usable)
                if ts.get("ecd_median_nm"):
                    for d, i in SWEEP:
                        o = run_legacy(path, px, dist_thresh=d, dilate_iter=i)["stats"]
                        if o.get("ecd_median_nm"):
                            err = abs(o["ecd_median_nm"] / ts["ecd_median_nm"] - 1.0)
                            if best is None or err < best[0]:
                                best = (err, d, i, o)
                row = {
                    "quality": q, "pixel_nm": px, "px_per_grain": a.grain / px,
                    "frame_um": [r.micrograph.shape[1] * px / 1000, r.micrograph.shape[0] * px / 1000],
                    "image_std": float(r.micrograph.std()), "footer_detected": leg["footer_detected"],
                    "truth_n": ts["n"], "truth_median_nm": ts.get("ecd_median_nm"), "truth_cv": ts.get("ecd_cv"),
                    "truth_share_le_target": ts.get("share_le_target_number"),
                    "legacy_n": ls["n"], "legacy_median_nm": ls.get("ecd_median_nm"), "legacy_cv": ls.get("ecd_cv"),
                    "legacy_share_le_target": ls.get("share_le_target_number"),
                }
                if best is not None:
                    row.update(oracle_dist_thresh=best[1], oracle_dilate_iter=best[2], oracle_n=best[3]["n"],
                               oracle_median_nm=best[3]["ecd_median_nm"], oracle_ratio=best[3]["ecd_median_nm"] / ts["ecd_median_nm"])
                if row["truth_median_nm"] and row["legacy_median_nm"]:
                    row["median_ratio"] = row["legacy_median_nm"] / row["truth_median_nm"]
                    row["n_ratio"] = row["legacy_n"] / row["truth_n"]
                rows.append(row)
                print(f"{q:8s} {px:5g} nm/px  truth {row['truth_n']:6d} grains, median {row['truth_median_nm'] or 0:6.1f} nm | "
                      f"legacy {row['legacy_n']:6d} grains, median {row['legacy_median_nm'] or 0:6.1f} nm  "
                      f"ratio {row.get('median_ratio', float('nan')):.2f} | oracle ratio {row.get('oracle_ratio', float('nan')):.2f} "
                      f"(dist {row.get('oracle_dist_thresh')}, dil {row.get('oracle_dilate_iter')})  ({time.time()-t0:.0f} s)", flush=True)
    out = Path(a.out)
    meta = {"legacy_sha256": LEGACY_SHA256, "microstructure": ms.__dict__, "quality_levels": QUALITY, "rows": rows}
    out.with_suffix(".json").write_text(json.dumps(meta, indent=1))
    md = ["| quality | nm/px | px per grain | frame (µm) | truth n | truth median (nm) | default: n | default: median (nm) | default: ratio | best of sweep: ratio (dist, dilate) | footer found |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        f = lambda v, d=1: "n/d" if v is None else f"{v:.{d}f}"
        md.append(f"| {r['quality']} | {r['pixel_nm']:g} | {r['px_per_grain']:.1f} | {r['frame_um'][0]:.1f}×{r['frame_um'][1]:.1f} | {r['truth_n']} | "
                  f"{f(r['truth_median_nm'])} | {r['legacy_n']} | {f(r['legacy_median_nm'])} | {f(r.get('median_ratio'), 2)} | "
                  f"{f(r.get('oracle_ratio'), 2)} ({r.get('oracle_dist_thresh')}, {r.get('oracle_dilate_iter')}) | {r['footer_detected']} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=150)
    colors = {"good": "tab:blue", "typical": "tab:orange", "poor": "tab:red"}
    for q in a.quality:
        for key, ls, lab in (("median_ratio", "-", "default"), ("oracle_ratio", "--", "best of sweep (uses the truth)")):
            pts = [(r["px_per_grain"], r[key]) for r in rows if r["quality"] == q and key in r]
            if pts:
                ax.plot(*zip(*sorted(pts)), marker="o", ls=ls, color=colors.get(q), label=f"{q}: {lab}")
    ax.axhline(1.0, color="k", lw=0.8)
    ax.set_xscale("log")
    ax.set_xlabel("pixels across the mean grain (300 nm / pixel size)")
    ax.set_ylabel("measured / true median diameter")
    ax.set_title("Existing grain analyzer, synthetic images of one microstructure", fontsize=9)
    ax.legend(fontsize=6, ncol=2)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out.with_suffix(".png"))
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"), out.with_suffix(".png"))


if __name__ == "__main__":
    main()
