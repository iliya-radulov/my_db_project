#!/usr/bin/env python3
"""Simulated-operator validation of the interactive thickness tool (results/acceptance_thickness_tool_v1.md).

  python tools/validate_thickness_tool.py --set dev  --out /tmp/dev        (development images, seeds 450-455)
  python tools/validate_thickness_tool.py --set fresh --out results/thickness_tool_validation_v1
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
from semexp.fracture_synth import _rotate_labels, render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

MIN_GAP_PX = 3.0
SETS = {
    "fresh": [(500 + i, ecd, ori, px) for i, (ecd, ori, px) in enumerate([(e, o, p) for (e, o) in ((450, 20), (700, -35), (900, 60), (1100, 5)) for p in (5.55, 13.87, 27.0)])],
    "dev": [(450 + i, ecd, ori, px) for i, (ecd, ori, px) in enumerate([(450, 20, 13.87), (700, -35, 13.87), (900, 60, 5.55), (1100, 5, 27.0), (700, 40, 27.0), (450, -10, 5.55)])],
}
CRIT = {"T1_median": 0.10, "T1_share": 0.08, "T1_fraction": 0.90, "T2_median": 0.15, "T2_share": 0.10, "T2_fraction": 0.80, "T3_fraction": 0.80, "T5_chords": 60, "T5_fraction": 0.90}
TARGET = 300.0


def merge_close(pos, gap):
    out = []
    for p in sorted(pos):
        if not out or p - out[-1] >= gap:
            out.append(p)
    return out


def population_chords(labels, pf_nm, axis_deg, pixel_nm):
    """Chords across the platelets of the whole frame along the normal to the platelet axis; edges closer than MIN_GAP_PX merged."""
    r = _rotate_labels(labels, axis_deg)
    h, w = r.shape
    sub = r[int(h * .25):int(h * .75), int(w * .25):int(w * .75)]
    gap = MIN_GAP_PX * pixel_nm
    ch = []
    for c in range(0, sub.shape[1], 4):
        col = sub[:, c]
        idx = np.flatnonzero(col[1:] != col[:-1]) + 1
        e = merge_close(idx * pf_nm, gap)
        if len(e) >= 2:
            ch.append(np.diff(e))
    return np.concatenate(ch)


def true_edges_on_line(labels, ss, p0, p1, pixel_nm):
    """Positions (nm along the line) of the changes of the platelet label, merged within MIN_GAP_PX."""
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    n = int(L * ss) + 1
    t = np.linspace(0, 1, n)
    fx = ((p0[0] + t * (p1[0] - p0[0])) + 0.5) * ss - 0.5
    fy = ((p0[1] + t * (p1[1] - p0[1])) + 0.5) * ss - 0.5
    ix = np.clip(np.rint(fx).astype(int), 0, labels.shape[1] - 1)
    iy = np.clip(np.rint(fy).astype(int), 0, labels.shape[0] - 1)
    lab = labels[iy, ix]
    idx = np.flatnonzero(lab[1:] != lab[:-1])
    s = (t[idx] + t[idx + 1]) / 2 * L * pixel_nm
    return merge_close(s, MIN_GAP_PX * pixel_nm)


def operator(kind, cand, truth_e, pixel_nm, rng):
    tol = 2.5 * pixel_nm
    cand = list(cand)
    if kind == "naive":
        return sorted(cand), "accepted_all"
    conf = []
    matched = set()
    for te in truth_e:
        near = [i for i, c in enumerate(cand) if abs(c - te) <= tol and i not in matched]
        if kind == "realistic" and rng.random() < 0.10:
            if near:
                matched.add(min(near, key=lambda i: abs(cand[i] - te)))
            continue                                   # a missed true edge
        if near:
            i = min(near, key=lambda i: abs(cand[i] - te)); matched.add(i); pos = cand[i]
        else:
            pos = te                                    # added by hand at the true position
        if kind == "realistic":
            pos += rng.normal(0, 1.0 * pixel_nm)
        conf.append(pos)
    if kind == "realistic":
        for i, c in enumerate(cand):
            if i not in matched and rng.random() < 0.05 and not any(abs(c - te) <= tol for te in truth_e):
                conf.append(c)                          # a false proposal that was confirmed
    return merge_close(conf, MIN_GAP_PX * pixel_nm), "edited"


def run_image(seed, ecd, ori, px, ss=3):
    ms = Microstructure(mean_grain_nm=ecd, aspect_ratio=5, orientation_deg=ori, orientation_scatter_deg=8, size_spread=0.25, jitter=0.25, seed=seed)
    acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=ss, noise=0.02, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000)
    r = render_fracture(ms, acq)
    img = r.micrograph
    axis = structure_tensor_orientation(img.astype(np.float32) / 255.0, px, FractureSettings())["axis_deg"]
    pop = population_chords(r.labels, r.pixel_fine_nm, axis, px)
    truth = {"median_nm": float(np.median(pop)), "share_le_target": float(np.mean(pop <= TARGET)), "n": int(len(pop))}
    lines = th.sampling_lines(img.shape, px, axis, n=16, length_nm=1500.0, seed=1)
    prepared = []
    for ln in lines:
        s, v = th.sample_line(img, ln["p0"], ln["p1"], px, width_px=7)
        cand, _ = th.candidate_edges(s, v, smooth_nm=12.0, prominence=2.0)
        prepared.append((ln, cand, true_edges_on_line(r.labels, ss, ln["p0"], ln["p1"], px)))
    res = {"seed": seed, "cell_nm": ecd, "pixel_nm": px, "axis_deg": axis, "truth": truth, "operators": {}}
    for kind in ("ideal", "realistic", "naive"):
        rng = np.random.default_rng(seed * 7 + {"ideal": 1, "realistic": 2, "naive": 3}[kind])
        out_lines = []
        for ln, cand, te in prepared:
            conf, review = operator(kind, cand, te, px, rng)
            out_lines.append({"id": ln["id"], "confirmed_nm": conf, "done": True, "review": review})
        chords = [th.chords_from_edges(l["confirmed_nm"]) for l in out_lines]
        sm = th.summarize(chords, TARGET, seed=2)
        rv = th.review_stats(out_lines)
        res["operators"][kind] = {"summary": {k: sm.get(k) for k in ("n_lines", "n_chords", "status", "median_nm", "median_ci90_nm", "share_le_target", "share_ci90")}, "review": rv,
                                  "median_ratio": (sm["median_nm"] / truth["median_nm"]) if sm.get("median_nm") else None,
                                  "share_error": (sm["share_le_target"] - truth["share_le_target"]) if sm.get("median_nm") else None,
                                  "truth_in_ci": bool(sm["median_ci90_nm"][0] <= truth["median_nm"] <= sm["median_ci90_nm"][1]) if sm.get("median_ci90_nm") else None}
    res["proposals_per_true_edge"] = float(np.mean([len(c) / max(len(t), 1) for _, c, t in prepared]))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    for seed, ecd, ori, px in SETS[a.set]:
        r = run_image(seed, ecd, ori, px)
        rows.append(r)
        o = r["operators"]
        print(f"seed {seed} cell {ecd:4d} nm  {px:5.2f} nm/px  truth median {r['truth']['median_nm']:5.0f} share {r['truth']['share_le_target']:.2f} | "
              f"ideal x{o['ideal']['median_ratio']:.2f} ({o['ideal']['share_error']:+.2f}) n={o['ideal']['summary']['n_chords']} ci_ok={o['ideal']['truth_in_ci']} | "
              f"realistic x{o['realistic']['median_ratio']:.2f} ({o['realistic']['share_error']:+.2f}) | naive x{o['naive']['median_ratio']:.2f} ({o['naive']['share_error']:+.2f}) warn={bool(o['naive']['review']['warning'])}", flush=True)
    frac = lambda f: float(np.mean([f(r) for r in rows]))
    t1 = frac(lambda r: abs(r["operators"]["ideal"]["median_ratio"] - 1) <= CRIT["T1_median"] and abs(r["operators"]["ideal"]["share_error"]) <= CRIT["T1_share"])
    t2 = frac(lambda r: abs(r["operators"]["realistic"]["median_ratio"] - 1) <= CRIT["T2_median"] and abs(r["operators"]["realistic"]["share_error"]) <= CRIT["T2_share"])
    t3 = frac(lambda r: bool(r["operators"]["ideal"]["truth_in_ci"]))
    t4_bad = [f"seed {r['seed']}: " + ", ".join(k for k in ("ideal", "realistic", "naive") if bool(r["operators"][k]["review"]["warning"]) != (k == "naive")) for r in rows
              if any(bool(r["operators"][k]["review"]["warning"]) != (k == "naive") for k in ("ideal", "realistic", "naive"))]
    t5 = frac(lambda r: r["operators"]["ideal"]["summary"]["n_chords"] >= CRIT["T5_chords"] and r["operators"]["ideal"]["summary"]["status"] == "sufficient")
    verdict = {"T1": {"pass": t1 >= CRIT["T1_fraction"], "fraction_ok": t1}, "T2": {"pass": t2 >= CRIT["T2_fraction"], "fraction_ok": t2},
               "T3": {"pass": t3 >= CRIT["T3_fraction"], "fraction_ok": t3}, "T4": {"pass": not t4_bad, "exceptions": t4_bad},
               "T5": {"pass": t5 >= CRIT["T5_fraction"], "fraction_ok": t5}}
    nv = [abs(r["operators"]["naive"]["median_ratio"] - 1) for r in rows]
    info = {"naive_median_abs_error_median": float(np.median(nv)), "naive_median_abs_error_max": float(max(nv)), "proposals_per_true_edge_mean": float(np.mean([r["proposals_per_true_edge"] for r in rows]))}
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "verdict": verdict, "informational": info, "rows": rows}, indent=1, default=float))
    print(json.dumps({"verdict": verdict, "informational": info}, indent=1))
    md = ["| cell (nm) | nm/px | truth median (nm) | truth share ≤ 300 | ideal: ratio / share err / chords | realistic: ratio / share err | naive: ratio / share err (warned) |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        o = r["operators"]
        md.append(f"| {r['cell_nm']} | {r['pixel_nm']:g} | {r['truth']['median_nm']:.0f} | {r['truth']['share_le_target']:.2f} | {o['ideal']['median_ratio']:.2f} / {o['ideal']['share_error']:+.2f} / {o['ideal']['summary']['n_chords']} | "
                  f"{o['realistic']['median_ratio']:.2f} / {o['realistic']['share_error']:+.2f} | {o['naive']['median_ratio']:.2f} / {o['naive']['share_error']:+.2f} ({'yes' if o['naive']['review']['warning'] else 'no'}) |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
