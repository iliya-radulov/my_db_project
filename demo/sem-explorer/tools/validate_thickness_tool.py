#!/usr/bin/env python3
"""Simulated-operator validation of the interactive thickness tool (criteria: results/acceptance_thickness_tool_v2.md).

  python tools/validate_thickness_tool.py --set dev   --out /tmp/dev                                  (development images, seeds 450-455)
  python tools/validate_thickness_tool.py --set fresh --out results/thickness_tool_validation_v2       (fresh images, seeds 500-511)

For every image: the truth (edge-corrected chords from many long lines on the fine label map), then 30 independent line placements
(16 lines each) and three simulated operators per placement (ideal, realistic, naive). Bias, interval coverage, sample size and the
"accepted unchanged" warning are collected over the sessions.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402

from semexp import thickness as th  # noqa: E402
from semexp.fracture import FractureSettings, structure_tensor_orientation  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

MIN_GAP_PX = 3.0
TARGET = 300.0
N_PLACEMENTS = 30
OPS = ("ideal", "realistic", "naive")
SETS = {
    "fresh": [(500 + i, ecd, ori, px) for i, (ecd, ori, px) in enumerate([(e, o, p) for (e, o) in ((450, 20), (700, -35), (900, 60), (1100, 5)) for p in (5.55, 13.87, 27.0)])],
    "dev": [(450 + i, ecd, ori, px) for i, (ecd, ori, px) in enumerate([(450, 20, 13.87), (700, -35, 13.87), (900, 60, 5.55), (1100, 5, 27.0), (700, 40, 27.0), (450, -10, 5.55)])],
}
CRIT = {"T1_median": 0.06, "T1_share": 0.05, "T1_fraction": 0.80, "T2_median": 0.12, "T2_share": 0.08, "T2_fraction": 0.80,
        "T3_coverage": 0.80, "T4_naive": 1.00, "T4_other_max": 0.05, "T5_fraction": 0.90}


def merge_close(pos, gap):
    out = []
    for p in sorted(pos):
        if not out or p - out[-1] >= gap:
            out.append(p)
    return out


def true_edges_on_line(labels, ss, p0, p1, pixel_nm):
    """Positions (nm along the line from p0) of the changes of the platelet label of the fine label map, merged within MIN_GAP_PX."""
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    n = int(L * ss) + 2
    t = np.linspace(0, 1, n)
    fx = ((p0[0] + t * (p1[0] - p0[0])) + 0.5) * ss - 0.5
    fy = ((p0[1] + t * (p1[1] - p0[1])) + 0.5) * ss - 0.5
    ix = np.clip(np.rint(fx).astype(int), 0, labels.shape[1] - 1)
    iy = np.clip(np.rint(fy).astype(int), 0, labels.shape[0] - 1)
    lab = labels[iy, ix]
    idx = np.flatnonzero(lab[1:] != lab[:-1])
    s = (t[idx] + t[idx + 1]) / 2 * L * pixel_nm
    return merge_close(s, MIN_GAP_PX * pixel_nm)


def truth_distribution(labels, ss, shape, px, axis):
    """Edge-corrected chord distribution of the image from 800 long random lines (the same statistics as the tool)."""
    lines = th.sampling_lines(shape, px, axis, n=800, length_nm=6000.0, seed=999)
    chords, lens = [], []
    for ln in lines:
        L = th.line_length_nm(ln, px)
        if L < 1200.0:
            continue
        chords.append(th.chords_from_edges(true_edges_on_line(labels, ss, ln["p0"], ln["p1"], px)))
        lens.append(L)
    if len(chords) < 200:
        raise RuntimeError(f"only {len(chords)} truth lines of at least 1200 nm fit into the frame")
    s = th.summarize(chords, TARGET, n_boot=0, line_lengths_nm=lens)
    return {"median_nm": s["median_nm"], "share_le_target": s["share_le_target"], "n_chords": s["n_chords"], "n_lines": len(chords),
            "plain_median_nm": s["unweighted"]["median_nm"], "plain_share_le_target": s["unweighted"]["share_le_target"]}


def operator(kind, cand, truth_e, pixel_nm, rng):
    """The edges the simulated operator confirms on one line, and the label the page would give the line."""
    tol = 2.5 * pixel_nm
    cand = [float(c) for c in cand]
    if kind == "naive":
        conf = sorted(cand)
    else:
        conf, matched = [], set()
        for te in truth_e:
            near = [i for i, c in enumerate(cand) if abs(c - te) <= tol and i not in matched]
            if kind == "realistic" and rng.random() < 0.10:           # a true edge the operator overlooks
                if near:
                    matched.add(min(near, key=lambda i: abs(cand[i] - te)))
                continue
            if near:
                i = min(near, key=lambda i: abs(cand[i] - te))
                matched.add(i)
                conf.append(cand[i])                                  # confirmed proposal: the proposal's own position
            else:
                conf.append(te + (rng.normal(0, 1.0 * pixel_nm) if kind == "realistic" else 0.0))   # added by hand
        if kind == "realistic":
            for i, c in enumerate(cand):
                if i not in matched and rng.random() < 0.05 and not any(abs(c - te) <= tol for te in truth_e):
                    conf.append(c)                                    # a false proposal that was confirmed
        conf = merge_close(conf, MIN_GAP_PX * pixel_nm)
    same = len(conf) == len(cand) and all(abs(a - b) < 1e-6 for a, b in zip(sorted(conf), sorted(cand)))
    return conf, ("accepted_all" if same else "edited")


def run_image(seed, ecd, ori, px, ss=3):
    ms = Microstructure(mean_grain_nm=ecd, aspect_ratio=5, orientation_deg=ori, orientation_scatter_deg=8, size_spread=0.25, jitter=0.25, seed=seed)
    acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=ss, noise=0.02, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000)
    r = render_fracture(ms, acq)
    img = r.micrograph
    axis = structure_tensor_orientation(img.astype(np.float32) / 255.0, px, FractureSettings())["axis_deg"]
    truth = truth_distribution(r.labels, ss, img.shape, px, axis)
    sessions = {k: [] for k in OPS}
    props = []
    for k in range(1, N_PLACEMENTS + 1):
        lines = th.sampling_lines(img.shape, px, axis, n=16, length_nm=1500.0, seed=k)
        prepared = []
        for ln in lines:
            s, v = th.sample_line(img, ln["p0"], ln["p1"], px, width_px=7)
            cand, _ = th.candidate_edges(s, v, smooth_nm=12.0, prominence=2.0)
            te = true_edges_on_line(r.labels, ss, ln["p0"], ln["p1"], px)
            prepared.append((ln, cand, te, th.line_length_nm(ln, px)))
        props.append(float(np.mean([len(c) / max(len(t), 1) for _, c, t, _ in prepared])))
        for oi, kind in enumerate(OPS):
            rng = np.random.default_rng(seed * 100003 + k * 7 + oi)
            out_lines, chords, lens = [], [], []
            for ln, cand, te, L in prepared:
                conf, review = operator(kind, cand, te, px, rng)
                out_lines.append({"id": ln["id"], "confirmed_nm": conf, "done": True, "review": review})
                chords.append(th.chords_from_edges(conf))
                lens.append(L)
            sm = th.summarize(chords, TARGET, seed=k, line_lengths_nm=lens)
            rv = th.review_stats(out_lines)
            if not sm.get("n_chords"):
                sessions[kind].append({"n_chords": 0, "status": sm["status"], "warned": bool(rv["warning"])})
                continue
            lo, hi = sm["median_ci90_nm"]
            slo, shi = sm["share_ci90"]
            sessions[kind].append({
                "n_chords": sm["n_chords"], "status": sm["status"], "warned": bool(rv["warning"]),
                "ratio": sm["median_nm"] / truth["median_nm"], "share_err": sm["share_le_target"] - truth["share_le_target"],
                "plain_ratio": sm["unweighted"]["median_nm"] / truth["median_nm"], "plain_share_err": sm["unweighted"]["share_le_target"] - truth["share_le_target"],
                "median_in_ci": bool(lo <= truth["median_nm"] <= hi), "share_in_ci": bool(slo <= truth["share_le_target"] <= shi),
                "rel_halfwidth": (hi - lo) / 2.0 / sm["median_nm"]})
    return {"seed": seed, "cell_nm": ecd, "pixel_nm": px, "axis_deg": axis, "truth": truth, "sessions": sessions, "proposals_per_true_edge": float(np.mean(props))}


def agg(sess, key):
    v = [s[key] for s in sess if key in s]
    return float(np.mean(v)) if v else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    for seed, ecd, ori, px in SETS[a.set]:
        r = run_image(seed, ecd, ori, px)
        rows.append(r)
        se = r["sessions"]
        print(f"seed {seed} cell {ecd:4d} nm {px:5.2f} nm/px truth median {r['truth']['median_nm']:5.0f} share {r['truth']['share_le_target']:.2f} | "
              f"ideal bias {agg(se['ideal'], 'ratio') - 1:+.3f} / {agg(se['ideal'], 'share_err'):+.3f} cov {agg(se['ideal'], 'median_in_ci'):.2f}/{agg(se['ideal'], 'share_in_ci'):.2f} "
              f"n {np.median([s['n_chords'] for s in se['ideal']]):.0f} | realistic bias {agg(se['realistic'], 'ratio') - 1:+.3f} / {agg(se['realistic'], 'share_err'):+.3f} | "
              f"naive warned {agg(se['naive'], 'warned'):.2f}", flush=True)

    def frac_img(op, mk, sk, mt, st):
        ok = [abs(agg(r["sessions"][op], "ratio") - 1) <= mt and abs(agg(r["sessions"][op], "share_err")) <= st for r in rows]
        return float(np.mean(ok)), int(sum(ok))
    t1 = frac_img("ideal", "ratio", "share_err", CRIT["T1_median"], CRIT["T1_share"])
    t2 = frac_img("realistic", "ratio", "share_err", CRIT["T2_median"], CRIT["T2_share"])
    ideal_all = [s for r in rows for s in r["sessions"]["ideal"] if "ratio" in s]
    cov_m = float(np.mean([s["median_in_ci"] for s in ideal_all]))
    cov_s = float(np.mean([s["share_in_ci"] for s in ideal_all]))
    warn = {k: float(np.mean([s["warned"] for r in rows for s in r["sessions"][k]])) for k in OPS}
    suff = float(np.mean([s["status"] == "sufficient" for r in rows for s in r["sessions"]["ideal"]]))
    verdict = {
        "T1": {"pass": t1[0] >= CRIT["T1_fraction"], "images_ok": f"{t1[1]} of {len(rows)}"},
        "T2": {"pass": t2[0] >= CRIT["T2_fraction"], "images_ok": f"{t2[1]} of {len(rows)}"},
        "T3": {"pass": cov_m >= CRIT["T3_coverage"] and cov_s >= CRIT["T3_coverage"], "coverage_median": cov_m, "coverage_share": cov_s, "sessions": len(ideal_all)},
        "T4": {"pass": warn["naive"] >= CRIT["T4_naive"] and warn["ideal"] <= CRIT["T4_other_max"] and warn["realistic"] <= CRIT["T4_other_max"], "warned_share": warn},
        "T5": {"pass": suff >= CRIT["T5_fraction"], "sufficient_share": suff},
    }
    info = {"by_cell_nm": {}}
    for ecd in sorted({r["cell_nm"] for r in rows}):
        rr = [r for r in rows if r["cell_nm"] == ecd]
        ide = [s for r in rr for s in r["sessions"]["ideal"] if "ratio" in s]
        info["by_cell_nm"][str(ecd)] = {
            "median_chords_per_session": float(np.median([s["n_chords"] for s in ide])),
            "median_rel_halfwidth_of_90pct_interval": float(np.median([s["rel_halfwidth"] for s in ide])),
            "ideal_single_session_abs_median_error_median": float(np.median([abs(s["ratio"] - 1) for s in ide])),
            "ideal_single_session_abs_share_error_median": float(np.median([abs(s["share_err"]) for s in ide])),
            "ideal_plain_bias_median": float(np.mean([s["plain_ratio"] for s in ide]) - 1),
            "ideal_plain_bias_share": float(np.mean([s["plain_share_err"] for s in ide]))}
    info["realistic_single_session_abs_median_error_median"] = float(np.median([abs(s["ratio"] - 1) for r in rows for s in r["sessions"]["realistic"] if "ratio" in s]))
    info["naive_median_abs_error_median"] = float(np.median([abs(s["ratio"] - 1) for r in rows for s in r["sessions"]["naive"] if "ratio" in s]))
    info["proposals_per_true_edge_mean"] = float(np.mean([r["proposals_per_true_edge"] for r in rows]))
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "n_placements": N_PLACEMENTS, "verdict": verdict, "informational": info, "rows": rows}, indent=1, default=float))
    print(json.dumps({"verdict": verdict, "informational": info}, indent=1))
    md = ["| cell (nm) | nm/px | truth median (nm) | truth share ≤ 300 nm | ideal: bias median / bias share | ideal: truth in interval (median / share) | ideal: chords, interval half-width | realistic: bias median / bias share | naive: bias median, warned |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        se = r["sessions"]
        md.append(f"| {r['cell_nm']} | {r['pixel_nm']:g} | {r['truth']['median_nm']:.0f} | {r['truth']['share_le_target']:.2f} | {agg(se['ideal'], 'ratio') - 1:+.3f} / {agg(se['ideal'], 'share_err'):+.3f} | "
                  f"{agg(se['ideal'], 'median_in_ci'):.2f} / {agg(se['ideal'], 'share_in_ci'):.2f} | {np.median([s['n_chords'] for s in se['ideal']]):.0f}, ±{100 * np.median([s['rel_halfwidth'] for s in se['ideal'] if 'ratio' in s]):.0f} % | "
                  f"{agg(se['realistic'], 'ratio') - 1:+.3f} / {agg(se['realistic'], 'share_err'):+.3f} | {agg(se['naive'], 'ratio') - 1:+.3f}, {agg(se['naive'], 'warned'):.2f} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
