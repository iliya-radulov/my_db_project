#!/usr/bin/env python3
"""Simulated-operator validation of both modes of the chord tool (along the platelets: length; across: thickness) on synthetic fracture
images at the real platelet size (length 200 to 500 nm, thickness 50 to 120 nm, a minority of abnormal grains of a few micrometres).
Criteria: results/acceptance_modes_real_size_v1.md.

  python tools/validate_modes_real_size.py --set dev   --out /tmp/dev                                  (development images, seeds 750-755)
  python tools/validate_modes_real_size.py --set fresh --out results/modes_real_size_validation_v1       (fresh images, seeds 800-811)

Per image: the truth of each mode (edge-corrected chords from 800 long random lines on the fine label map, with edges closer than 3
pixels merged, as the simulated operators cannot tell them apart; also without merging: the physical truth), then 30 independent line
placements of 16 lines and three simulated operators (ideal, realistic, naive) per placement and mode. The helpers of the thickness
validation (``validate_thickness_tool.py``) are reused unchanged.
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

from semexp import thickness as th  # noqa: E402
from semexp.fracture import FractureSettings, structure_tensor_orientation  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

_spec = importlib.util.spec_from_file_location("v2", ROOT / "tools" / "validate_thickness_tool.py")
v2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v2)

TARGET = 300.0
N_PLACEMENTS = 30
OPS = ("ideal", "realistic", "naive")
MODES = ("along", "across")
# families: mean cell size (nm, equivalent circular diameter of the generator), aspect ratio of the generator, abnormal area fraction.
# Calibrated on the development images to the median platelet length and thickness given in the criteria file.
FAMILIES = {"R2": (115.0, 4.4, 0.0), "R1": (153.0, 4.4, 0.0), "R3": (222.0, 4.4, 0.0), "R1abn": (153.0, 4.4, 0.10)}
SETS = {
    "fresh": [(800 + 3 * i + j, fam, ori, px) for i, (fam, ori) in enumerate((("R2", 20), ("R1", -35), ("R3", 60), ("R1abn", 5))) for j, px in enumerate((5.55, 13.87, 27.0))],
    "dev": [(750, "R1", 20, 13.87), (751, "R2", -35, 5.55), (752, "R3", 60, 27.0), (753, "R1abn", 5, 13.87), (754, "R1", 40, 5.55), (755, "R1abn", -10, 27.0)],
}
ELIGIBLE_MIN_PX = 5.0          # an image counts for a mode only if its (pixel-limited) true median chord is at least this many pixels
DEGENERATE = (0.05, 0.95)      # a truth share outside this range (a share of nearly 0 or 1) has no meaningful interval: not counted in the share criteria
CRIT = {"M1_median": 0.06, "M1_share": 0.05, "M1_fraction": 0.80, "M2_median": 0.12, "M2_share": 0.08, "M2_fraction": 0.80,
        "M3_coverage": 0.80, "M4_naive": 1.00, "M4_other_max": 0.05, "M5_fraction": 0.90, "M6_low_px": 6.0, "M6_high_px": 12.0, "M6_low_min": 0.90, "M6_high_max": 0.10}


def edges_on_line(labels, ss, p0, p1, pixel_nm, gap_px):
    """Positions (nm along the line) of the changes of the platelet label; edges closer than gap_px pixels merged (0: all)."""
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
    return v2.merge_close(s, gap_px * pixel_nm) if gap_px > 0 else sorted(s)


def truth_for_mode(labels, ss, shape, px, axis, mode):
    """Edge-corrected chord distribution of the image in one mode: pixel-limited (edges < 3 px merged) and physical (not merged)."""
    lines = th.sampling_lines(shape, px, axis, n=800, length_nm=6000.0, seed=999, mode=mode)
    keep = [(ln, th.line_length_nm(ln, px)) for ln in lines]
    keep = [(ln, L) for ln, L in keep if L >= 1200.0]
    if len(keep) < 200:
        raise RuntimeError(f"only {len(keep)} truth lines of at least 1200 nm fit into the frame")
    out = {"n_lines": len(keep)}
    for name, gap in (("limited", v2.MIN_GAP_PX), ("physical", 0)):
        chords = [th.chords_from_edges(edges_on_line(labels, ss, ln["p0"], ln["p1"], px, gap)) for ln, _ in keep]
        s = th.summarize(chords, TARGET, n_boot=0, line_lengths_nm=[L for _, L in keep])
        out[name] = {"median_nm": s["median_nm"], "share": s["share_le_target"], "share_by_length": s["share_le_target_by_length"], "n_chords": s["n_chords"]}
    out["median_px_limited"] = out["limited"]["median_nm"] / px
    return out


def run_image(args):
    seed, fam, ori, px = args
    ss = 3
    D, asp, abn = FAMILIES[fam]
    ms = Microstructure(mean_grain_nm=D, aspect_ratio=asp, orientation_deg=ori, orientation_scatter_deg=12, size_spread=0.25, jitter=0.25, seed=seed,
                        abnormal_area_fraction=abn, abnormal_length_nm=2500.0)
    acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=ss, noise=0.02, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000)
    r = render_fracture(ms, acq)
    img = r.micrograph
    axis = structure_tensor_orientation(img.astype(np.float32) / 255.0, px, FractureSettings())["axis_deg"]
    axis_err = abs(((axis - ori + 90) % 180) - 90)
    tab = r.table
    comp = ~tab["touches_border"]
    maj, ar = tab["major_nm"][comp], tab["area_nm2"][comp]
    grains = {"n": int(comp.sum()), "median_length_nm": float(np.median(maj)), "median_thickness_nm": float(np.median(tab["minor_nm"][comp])),
              "share_number": float(np.mean(maj <= TARGET)), "share_area": float(ar[maj <= TARGET].sum() / ar.sum())}
    res = {"seed": seed, "family": fam, "pixel_nm": px, "axis_deg": axis, "axis_error_deg": axis_err, "grains": grains, "modes": {}}
    for mode in MODES:
        dflt = th.mode_defaults(mode, px)
        truth = truth_for_mode(r.labels, ss, img.shape, px, axis, mode)
        sessions = {k: [] for k in OPS}
        props = []
        for k in range(1, N_PLACEMENTS + 1):
            lines = th.sampling_lines(img.shape, px, axis, n=16, length_nm=dflt["length_nm"], seed=k, mode=mode)
            prepared = []
            for ln in lines:
                s, v = th.sample_line(img, ln["p0"], ln["p1"], px, width_px=dflt["width_px"])
                cand, _ = th.candidate_edges(s, v, smooth_nm=12.0, prominence=2.0)
                te = edges_on_line(r.labels, ss, ln["p0"], ln["p1"], px, v2.MIN_GAP_PX)
                prepared.append((ln, cand, te, th.line_length_nm(ln, px)))
            props.append(float(np.mean([len(c) / max(len(t), 1) for _, c, t, _ in prepared])))
            for oi, kind in enumerate(OPS):
                rng = np.random.default_rng(seed * 100003 + k * 7 + oi + (0 if mode == "along" else 50021))
                out_lines, chords, lens = [], [], []
                for ln, cand, te, L in prepared:
                    conf, review = v2.operator(kind, cand, te, px, rng)
                    out_lines.append({"id": ln["id"], "confirmed_nm": conf, "done": True, "review": review})
                    chords.append(th.chords_from_edges(conf))
                    lens.append(L)
                sm = th.summarize(chords, TARGET, seed=k, line_lengths_nm=lens, pixel_nm=px)
                rv = th.review_stats(out_lines)
                row = {"n_chords": sm["n_chords"], "status": sm["status"], "warned": bool(rv["warning"]), "resolution_warned": "resolution_warning" in sm}
                if sm.get("n_chords"):
                    lo, hi = sm["median_ci90_nm"]
                    slo, shi = sm["share_ci90"]
                    llo, lhi = sm["share_by_length_ci90"]
                    t, ph = truth["limited"], truth["physical"]
                    row.update({
                        "ratio": sm["median_nm"] / t["median_nm"], "share_err": sm["share_le_target"] - t["share"], "share_len_err": sm["share_le_target_by_length"] - t["share_by_length"],
                        "plain_ratio": sm["unweighted"]["median_nm"] / t["median_nm"], "plain_share_err": sm["unweighted"]["share_le_target"] - t["share"],
                        "plain_share_len_err": sm["unweighted"]["share_le_target_by_length"] - t["share_by_length"],
                        "ratio_physical": sm["median_nm"] / ph["median_nm"], "share_err_physical": sm["share_le_target"] - ph["share"],
                        "median_in_ci": bool(lo <= t["median_nm"] <= hi), "share_in_ci": bool(slo <= t["share"] <= shi), "share_len_in_ci": bool(llo <= t["share_by_length"] <= lhi),
                        "rel_halfwidth": (hi - lo) / 2.0 / sm["median_nm"]})
                sessions[kind].append(row)
        lim = truth["limited"]
        res["modes"][mode] = {"truth": truth, "defaults": dflt, "sessions": sessions, "proposals_per_true_edge": float(np.mean(props)),
                              "proxy_gap": {"median_chord_over_median_grain_length": lim["median_nm"] / grains["median_length_nm"],
                                            "chord_share_number_minus_grain_share_number": lim["share"] - grains["share_number"],
                                            "chord_share_length_minus_grain_share_area": lim["share_by_length"] - grains["share_area"]}}
    return res


def agg(sess, key):
    v = [s[key] for s in sess if key in s]
    return float(np.mean(v)) if v else float("nan")


def _nd(x):
    return DEGENERATE[0] <= x <= DEGENERATE[1]


def verdict_for_mode(rows, mode):
    elig = [r for r in rows if r["modes"][mode]["truth"]["median_px_limited"] >= ELIGIBLE_MIN_PX]
    excl = [f"seed {r['seed']} ({r['family']}, {r['pixel_nm']:g} nm/px, true median {r['modes'][mode]['truth']['median_px_limited']:.1f} px)" for r in rows if r not in elig]
    S = lambda r, op: r["modes"][mode]["sessions"][op]
    T = lambda r: r["modes"][mode]["truth"]["limited"]

    def frac(op, mt, st, with_length_share):
        ok = []
        for r in elig:
            t = T(r)
            good = abs(agg(S(r, op), "ratio") - 1) <= mt
            if _nd(t["share"]):
                good = good and abs(agg(S(r, op), "share_err")) <= st
            if with_length_share and _nd(t["share_by_length"]):
                good = good and abs(agg(S(r, op), "share_len_err")) <= st
            ok.append(good)
        return (float(np.mean(ok)) if ok else float("nan")), int(sum(ok)), len(ok)
    m1, m2 = frac("ideal", CRIT["M1_median"], CRIT["M1_share"], True), frac("realistic", CRIT["M2_median"], CRIT["M2_share"], False)
    ideal = [(s, T(r)) for r in elig for s in S(r, "ideal") if "ratio" in s]
    cov = {}
    if ideal:
        cov["median_in_ci"] = float(np.mean([s["median_in_ci"] for s, _ in ideal]))
        for key, tk in (("share_in_ci", "share"), ("share_len_in_ci", "share_by_length")):
            sel = [s[key] for s, t in ideal if _nd(t[tk])]
            cov[key] = float(np.mean(sel)) if sel else None
            cov[key + "_sessions"] = len(sel)
    warn = {k: float(np.mean([s["warned"] for r in elig for s in S(r, k)])) for k in OPS} if elig else {}
    suff = float(np.mean([s["status"] == "sufficient" for r in elig for s in S(r, "ideal")])) if elig else float("nan")
    low = [s["resolution_warned"] for r in rows if r["modes"][mode]["truth"]["median_px_limited"] < CRIT["M6_low_px"] for s in S(r, "ideal")]
    high = [s["resolution_warned"] for r in rows if r["modes"][mode]["truth"]["median_px_limited"] >= CRIT["M6_high_px"] for s in S(r, "ideal")]
    m6 = {"low_px_sessions": len(low), "warned_share_low": float(np.mean(low)) if low else None, "high_px_sessions": len(high), "warned_share_high": float(np.mean(high)) if high else None}
    m6["pass"] = (not low or m6["warned_share_low"] >= CRIT["M6_low_min"]) and (not high or m6["warned_share_high"] <= CRIT["M6_high_max"])
    cov_vals = [cov[k] for k in ("median_in_ci", "share_in_ci", "share_len_in_ci") if cov.get(k) is not None]
    return {"eligible_images": len(elig), "excluded": excl,
            "M1": {"pass": m1[0] >= CRIT["M1_fraction"], "images_ok": f"{m1[1]} of {m1[2]}"},
            "M2": {"pass": m2[0] >= CRIT["M2_fraction"], "images_ok": f"{m2[1]} of {m2[2]}"},
            "M3": {"pass": bool(cov_vals) and all(v >= CRIT["M3_coverage"] for v in cov_vals), "coverage": cov, "sessions": len(ideal)},
            "M4": {"pass": bool(warn) and warn["naive"] >= CRIT["M4_naive"] and warn["ideal"] <= CRIT["M4_other_max"] and warn["realistic"] <= CRIT["M4_other_max"], "warned_share": warn},
            "M5": {"pass": suff >= CRIT["M5_fraction"], "sufficient_share": suff},
            "M6": m6}


def informational(rows, mode):
    out = {}
    for fam in FAMILIES:
        rr = [r for r in rows if r["family"] == fam]
        if not rr:
            continue
        S = lambda r, op: [s for s in r["modes"][mode]["sessions"][op] if "ratio" in s]
        ide = [s for r in rr for s in S(r, "ideal")]
        out[fam] = {
            "median_chords_per_session": float(np.median([s["n_chords"] for r in rr for s in r["modes"][mode]["sessions"]["ideal"]])),
            "median_rel_halfwidth_of_90pct_interval": float(np.median([s["rel_halfwidth"] for s in ide])),
            "ideal_single_session_abs_median_error_median": float(np.median([abs(s["ratio"] - 1) for s in ide])),
            "ideal_plain_bias_median": float(np.mean([s["plain_ratio"] for s in ide]) - 1),
            "realistic_bias_share_by_length": float(np.mean([s["share_len_err"] for r in rr for s in S(r, "realistic")])),
            "realistic_bias_share_by_number": float(np.mean([s["share_err"] for r in rr for s in S(r, "realistic")])),
            "proxy_gap_median_chord_over_median_grain_length": float(np.mean([r["modes"][mode]["proxy_gap"]["median_chord_over_median_grain_length"] for r in rr])),
            "proxy_gap_share_number": float(np.mean([r["modes"][mode]["proxy_gap"]["chord_share_number_minus_grain_share_number"] for r in rr])),
            "proxy_gap_share_length_vs_area": float(np.mean([r["modes"][mode]["proxy_gap"]["chord_share_length_minus_grain_share_area"] for r in rr])),
            "realistic_single_session_abs_median_error_median": float(np.median([abs(s["ratio"] - 1) for r in rr for s in S(r, "realistic")])),
            "naive_median_abs_error_median": float(np.median([abs(s["ratio"] - 1) for r in rr for s in S(r, "naive")]))}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(run_image, SETS[a.set]))
    for r in rows:
        g = r["grains"]
        print(f"seed {r['seed']} {r['family']:5s} {r['pixel_nm']:5.2f} nm/px | grains: length {g['median_length_nm']:4.0f} nm, thickness {g['median_thickness_nm']:3.0f} nm, share<=300 by number {g['share_number']:.2f} / area {g['share_area']:.2f} | axis err {r['axis_error_deg']:.1f} deg")
        for mode in MODES:
            m = r["modes"][mode]
            se = m["sessions"]
            t = m["truth"]["limited"]
            print(f"   {mode:6s} truth median {t['median_nm']:5.0f} ({m['truth']['median_px_limited']:4.1f} px) share {t['share']:.2f}/{t['share_by_length']:.2f} | ideal bias {agg(se['ideal'], 'ratio') - 1:+.3f} / {agg(se['ideal'], 'share_err'):+.3f} / {agg(se['ideal'], 'share_len_err'):+.3f} "
                  f"cov {agg(se['ideal'], 'median_in_ci'):.2f}/{agg(se['ideal'], 'share_in_ci'):.2f}/{agg(se['ideal'], 'share_len_in_ci'):.2f} n {np.median([s['n_chords'] for s in se['ideal']]):.0f} | "
                  f"realistic {agg(se['realistic'], 'ratio') - 1:+.3f} / {agg(se['realistic'], 'share_err'):+.3f} / {agg(se['realistic'], 'share_len_err'):+.3f} | naive warned {agg(se['naive'], 'warned'):.2f}")
    verdict = {m: verdict_for_mode(rows, m) for m in MODES}
    info = {m: informational(rows, m) for m in MODES}
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "families": FAMILIES, "n_placements": N_PLACEMENTS, "verdict": verdict, "informational": info, "rows": rows}, indent=1, default=float))
    print(json.dumps({"verdict": verdict, "informational": info}, indent=1))
    md = []
    for mode in MODES:
        md += [f"### Mode: {mode} ({'length' if mode == 'along' else 'thickness'})", "",
               "| family | nm/px | grains: median length / thickness (nm) | truth median (nm), pixels | truth share ≤ 300 nm: number / length | ideal: bias median / share number / share length | ideal: truth in interval (median / number / length) | ideal: chords, half-width | realistic: bias median / number / length | naive: bias median, warned |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            m = r["modes"][mode]
            se, t, g = m["sessions"], m["truth"]["limited"], r["grains"]
            md.append(f"| {r['family']} | {r['pixel_nm']:g} | {g['median_length_nm']:.0f} / {g['median_thickness_nm']:.0f} | {t['median_nm']:.0f}, {m['truth']['median_px_limited']:.1f} px | {t['share']:.2f} / {t['share_by_length']:.2f} | "
                      f"{agg(se['ideal'], 'ratio') - 1:+.3f} / {agg(se['ideal'], 'share_err'):+.3f} / {agg(se['ideal'], 'share_len_err'):+.3f} | "
                      f"{agg(se['ideal'], 'median_in_ci'):.2f} / {agg(se['ideal'], 'share_in_ci'):.2f} / {agg(se['ideal'], 'share_len_in_ci'):.2f} | "
                      f"{np.median([s['n_chords'] for s in se['ideal']]):.0f}, ±{100 * np.median([s['rel_halfwidth'] for s in se['ideal'] if 'ratio' in s]):.0f} % | "
                      f"{agg(se['realistic'], 'ratio') - 1:+.3f} / {agg(se['realistic'], 'share_err'):+.3f} / {agg(se['realistic'], 'share_len_err'):+.3f} | {agg(se['naive'], 'ratio') - 1:+.3f}, {agg(se['naive'], 'warned'):.2f} |")
        md.append("")
    md += ["### Line-based proxies against the grain-based shares of the same images (complete grains of the label map; informational)", "",
           "| family | nm/px | grains: share ≤ 300 nm by number / by area | chords along the axis: by number / by length | median chord along the axis / median grain length |", "|---|---|---|---|---|"]
    md += [f"| {r['family']} | {r['pixel_nm']:g} | {r['grains']['share_number']:.2f} / {r['grains']['share_area']:.2f} | {r['modes']['along']['truth']['limited']['share']:.2f} / {r['modes']['along']['truth']['limited']['share_by_length']:.2f} | "
           f"{r['modes']['along']['proxy_gap']['median_chord_over_median_grain_length']:.2f} |" for r in rows]
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
