#!/usr/bin/env python3
"""Simulated-operator validation of the grain-by-grain mode (criteria: results/acceptance_grain_mode_v1.md).

  python tools/validate_grain_mode.py --set dev   --out /tmp/dev                          (development images, seeds 850-855)
  python tools/validate_grain_mode.py --set fresh --out results/grain_mode_validation_v1   (fresh images, seeds 900-911)

The images are the synthetic fracture images at the real platelet size of ``validate_modes_real_size.py`` (same four families, new
seeds). Truth: the **complete** platelets of the label map (those not touching the frame): length = extent along the platelet's own
principal axis (tip to tip), thickness = extent across it (side to side), area = pixel count; number share, area share, medians.
Sessions: 40 independent placements of 100 random points; the simulated operator marks the platelet under each point:
  ideal      marks the true tips and sides with the rounding of a pixel grid; skips a platelet that is cut by the frame or that is
             not resolved (thickness below 3 px or length below 6 px);
  realistic  as ideal, with a 1 px error on every mark, an overlooked boundary at one tip (the neighbour is added) in 10 % of the
             measurements and a truncation at a false edge in 5 %, for the length and the thickness alike.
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

from semexp import grains as gr  # noqa: E402
from semexp.fracture import FractureSettings, structure_tensor_orientation  # noqa: E402
from semexp.fracture_synth import render_fracture  # noqa: E402
from semexp.stats import _wquantile  # noqa: E402
from semexp.synthetic import Acquisition, Microstructure  # noqa: E402

_spec = importlib.util.spec_from_file_location("vm", ROOT / "tools" / "validate_modes_real_size.py")
vm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vm)

TARGET = 300.0
N_PLACEMENTS = 40
N_POINTS = 100
OPS = ("ideal", "realistic")
FAMILIES = vm.FAMILIES
SETS = {
    "fresh": [(900 + 3 * i + j, fam, ori, px) for i, (fam, ori) in enumerate((("R2", 20), ("R1", -35), ("R3", 60), ("R1abn", 5))) for j, px in enumerate((5.55, 13.87, 27.0))],
    "dev": [(850, "R1", 20, 13.87), (851, "R2", -35, 5.55), (852, "R3", 60, 27.0), (853, "R1abn", 5, 13.87), (854, "R1", 40, 5.55), (855, "R1abn", -10, 27.0)],
}
ELIGIBLE_MIN_THICKNESS_PX = 5.0
ELIGIBLE_MIN_LENGTH_PX = 8.0
RESOLVED_MIN_THICKNESS_PX = 3.0     # the simulated operator skips platelets thinner than this
RESOLVED_MIN_LENGTH_PX = 6.0
DEGENERATE = (0.05, 0.95)
CRIT = {"G1_area": 0.03, "G1_number": 0.05, "G1_area_median": 0.05, "G1_number_median": 0.08, "G1_fraction": 0.80,
        "G2_area": 0.06, "G2_number": 0.08, "G2_area_median": 0.10, "G2_number_median": 0.12, "G2_fraction": 0.80,
        "G3_coverage": 0.80, "G4_high_skip": 0.25, "G4_low_skip": 0.15, "G4_warn_min": 0.90, "G4_warn_max": 0.10, "G5_fraction": 0.90,
        "G6_low_px": 5.0, "G6_high_px": 8.0, "G6_low_min": 0.90, "G6_high_max": 0.10}


def feret_table(lab, pf, tab):
    """Per platelet: extent along its own principal axis (length, tip to tip) and across it (thickness), both in nm."""
    hf, wf = lab.shape
    xs, ys = (np.arange(wf) + 0.5) * pf, (hf - np.arange(hf) - 0.5) * pf
    X = np.broadcast_to(xs[None, :], lab.shape).ravel()
    Y = np.broadcast_to(ys[:, None], lab.shape).ravel()
    l = lab.ravel()
    c, s = np.cos(tab["theta_rad"])[l], np.sin(tab["theta_rad"])[l]
    u, v = X * c + Y * s, -X * s + Y * c
    order = np.argsort(l, kind="stable")
    ls = l[order]
    starts = np.r_[0, np.flatnonzero(np.diff(ls)) + 1]
    uo, vo = u[order], v[order]
    length = np.maximum.reduceat(uo, starts) - np.minimum.reduceat(uo, starts) + pf
    thick = np.maximum.reduceat(vo, starts) - np.minimum.reduceat(vo, starts) + pf
    return length, thick


def truth_of(length, thick, tab):
    comp = ~tab["touches_border"]
    L, T, A = length[comp], thick[comp], tab["area_nm2"][comp]
    return {"n": int(comp.sum()), "share_number": float(np.mean(L <= TARGET)), "share_area": float(A[L <= TARGET].sum() / A.sum()),
            "median_length_number_nm": float(np.median(L)), "median_length_area_nm": float(_wquantile(L, A, 0.5)),
            "median_thickness_number_nm": float(np.median(T)), "median_thickness_area_nm": float(_wquantile(T, A, 0.5)), "median_aspect_number": float(np.median(L / T))}


class Lookup:
    def __init__(self, lab, pf, tab, length, thick, px, ss):
        self.lab, self.pf, self.tab, self.length, self.thick, self.px, self.ss = lab, pf, tab, length, thick, px, ss
        self.hf, self.wf = lab.shape

    def label_at_image_xy(self, x, y):
        ix = int(round((x + 0.5) * self.ss - 0.5))
        iy = int(round((y + 0.5) * self.ss - 0.5))
        return int(self.lab[min(max(iy, 0), self.hf - 1), min(max(ix, 0), self.wf - 1)])

    def label_at_nm(self, x_nm, y_nm):
        col, row = int(x_nm / self.pf), self.hf - 1 - int(y_nm / self.pf)
        if 0 <= col < self.wf and 0 <= row < self.hf:
            return int(self.lab[row, col])
        return -1

    def neighbour(self, g, direction, extent_nm):
        """The platelet reached by stepping from the centroid of g along the principal axis (direction 'axis') or across it (direction 'normal')."""
        th = self.tab["theta_rad"][g]
        ux, uy = (math.cos(th), math.sin(th)) if direction == "axis" else (-math.sin(th), math.cos(th))
        sign = 1.0 if self._rng.random() < 0.5 else -1.0
        d = 0.5 * extent_nm + 3.0 * self.px
        return self.label_at_nm(self.tab["cx_nm"][g] + sign * d * ux, self.tab["cy_nm"][g] + sign * d * uy)

    def measure(self, g, kind, rng):
        """(length_nm, thickness_nm) the simulated operator marks for platelet g, or (None, reason) when it skips it."""
        self._rng = rng
        if self.tab["touches_border"][g]:
            return None, "cut by the frame"
        Lg, Tg = float(self.length[g]), float(self.thick[g])
        if Tg < RESOLVED_MIN_THICKNESS_PX * self.px or Lg < RESOLVED_MIN_LENGTH_PX * self.px:
            return None, "ends not visible"
        if kind == "ideal":
            return (Lg + (rng.random() - rng.random()) * self.px, Tg + (rng.random() - rng.random()) * self.px), None
        out = []
        for ext, direction, trunc in ((Lg, "axis", (0.4, 0.8)), (Tg, "normal", (0.5, 0.9))):
            val = ext
            r = rng.random()
            if r < 0.10:                                       # an overlooked boundary at one end: the neighbour is added
                h = self.neighbour(g, direction, ext)
                if h >= 0 and h != g:
                    val = ext + float(self.length[h] if direction == "axis" else self.thick[h])
            elif r < 0.15:                                     # stopped at a false edge
                val = ext * rng.uniform(*trunc)
            out.append(max(val + rng.normal(0, 1.0 * self.px) + rng.normal(0, 1.0 * self.px), 0.5 * self.px))   # a 1 px error at each of the two marks
        return (out[0], out[1]), None


def run_image(args):
    seed, fam, ori, px = args
    ss = 3
    D, asp, abn = FAMILIES[fam]
    ms = Microstructure(mean_grain_nm=D, aspect_ratio=asp, orientation_deg=ori, orientation_scatter_deg=12, size_spread=0.25, jitter=0.25, seed=seed,
                        abnormal_area_fraction=abn, abnormal_length_nm=2500.0)
    acq = Acquisition(pixel_nm=px, width_px=768, height_px=512, supersample=ss, noise=0.02, contrast=1.0, psf_fwhm_nm=12.0, grain_level=0.5, shading=0.05, seed=seed + 1000)
    r = render_fracture(ms, acq)
    length, thick = feret_table(r.labels, r.pixel_fine_nm, r.table)
    truth = truth_of(length, thick, r.table)
    truth["median_thickness_px"] = truth["median_thickness_number_nm"] / px
    truth["median_length_px"] = truth["median_length_number_nm"] / px
    lk = Lookup(r.labels, r.pixel_fine_nm, r.table, length, thick, px, ss)
    sessions = {k: [] for k in OPS}
    for k in range(1, N_PLACEMENTS + 1):
        pts = gr.sample_points(r.micrograph.shape, px, n=N_POINTS, seed=k)
        gs = [lk.label_at_image_xy(p["x"], p["y"]) for p in pts]
        for oi, kind in enumerate(OPS):
            rng = np.random.default_rng(seed * 100003 + k * 13 + oi)
            vals = []
            for g in gs:
                m, reason = lk.measure(g, kind, rng)
                vals.append({"status": "skipped", "length_nm": None, "thickness_nm": None} if m is None else {"status": "measured", "length_nm": m[0], "thickness_nm": m[1]})
            sm = gr.summarize_values(vals, TARGET, n_boot=2000, seed=k, pixel_nm=px)
            row = {"n_measured": sm["n_measured"], "skip_share": sm["skip_share"], "status": sm["status"], "skip_warned": "skip_warning" in sm,
                   "resolution_warned": "resolution_warning" in sm, "number_warned": "number_warning" in sm}
            if sm["n_measured"] >= 2:
                row.update({"area_err": sm["share_by_area"] - truth["share_area"], "area_in_ci": bool(sm["share_by_area_ci90"][0] <= truth["share_area"] <= sm["share_by_area_ci90"][1]),
                            "area_median_ratio": sm["median_length_area_nm"] / truth["median_length_area_nm"],
                            "area_median_in_ci": bool(sm["median_length_area_ci90_nm"][0] <= truth["median_length_area_nm"] <= sm["median_length_area_ci90_nm"][1]),
                            "area_halfwidth": (sm["share_by_area_ci90"][1] - sm["share_by_area_ci90"][0]) / 2.0})
                if "share_by_number" in sm and "share_by_number_ci90" in sm:
                    row.update({"number_err": sm["share_by_number"] - truth["share_number"], "number_in_ci": bool(sm["share_by_number_ci90"][0] <= truth["share_number"] <= sm["share_by_number_ci90"][1]),
                                "number_median_ratio": sm["median_length_number_nm"] / truth["median_length_number_nm"],
                                "number_median_in_ci": bool(sm["median_length_number_ci90_nm"][0] <= truth["median_length_number_nm"] <= sm["median_length_number_ci90_nm"][1]),
                                "effective_n": sm["effective_n_number"]})
            sessions[kind].append(row)
    return {"seed": seed, "family": fam, "pixel_nm": px, "truth": truth, "sessions": sessions}


def agg(sess, key):
    v = [s[key] for s in sess if key in s]
    return float(np.mean(v)) if v else float("nan")


def eligible(r):
    t = r["truth"]
    return t["median_thickness_px"] >= ELIGIBLE_MIN_THICKNESS_PX and t["median_length_px"] >= ELIGIBLE_MIN_LENGTH_PX


def _nd(x):
    return DEGENERATE[0] <= x <= DEGENERATE[1]


def verdict(rows):
    elig = [r for r in rows if eligible(r)]
    excl = [f"seed {r['seed']} ({r['family']}, {r['pixel_nm']:g} nm/px: median thickness {r['truth']['median_thickness_px']:.1f} px, length {r['truth']['median_length_px']:.1f} px)" for r in rows if r not in elig]

    def frac(op, a, n, am, nm):
        ok = []
        for r in elig:
            S, t = r["sessions"][op], r["truth"]
            good = abs(agg(S, "area_median_ratio") - 1) <= am and abs(agg(S, "number_median_ratio") - 1) <= nm
            if _nd(t["share_area"]):
                good = good and abs(agg(S, "area_err")) <= a
            if _nd(t["share_number"]):
                good = good and abs(agg(S, "number_err")) <= n
            ok.append(good)
        return (float(np.mean(ok)) if ok else float("nan")), int(sum(ok)), len(ok)
    g1 = frac("ideal", CRIT["G1_area"], CRIT["G1_number"], CRIT["G1_area_median"], CRIT["G1_number_median"])
    g2 = frac("realistic", CRIT["G2_area"], CRIT["G2_number"], CRIT["G2_area_median"], CRIT["G2_number_median"])
    ideal = [(s, r["truth"]) for r in elig for s in r["sessions"]["ideal"]]
    cov = {}
    for key, tk in (("area_in_ci", "share_area"), ("number_in_ci", "share_number")):
        sel = [s[key] for s, t in ideal if key in s and _nd(t[tk])]
        cov[key] = float(np.mean(sel)) if sel else None
        cov[key + "_sessions"] = len(sel)
    for key in ("area_median_in_ci", "number_median_in_ci"):
        sel = [s[key] for s, t in ideal if key in s]
        cov[key] = float(np.mean(sel)) if sel else None
        cov[key + "_sessions"] = len(sel)
    cov_vals = [cov[k] for k in ("area_in_ci", "number_in_ci", "area_median_in_ci", "number_median_in_ci") if cov.get(k) is not None]
    allideal = [s for r in rows for s in r["sessions"]["ideal"]]
    hi = [s["skip_warned"] for s in allideal if s["skip_share"] > CRIT["G4_high_skip"]]
    lo = [s["skip_warned"] for s in allideal if s["skip_share"] < CRIT["G4_low_skip"]]
    g4 = {"sessions_high_skip": len(hi), "warned_share_high": float(np.mean(hi)) if hi else None, "sessions_low_skip": len(lo), "warned_share_low": float(np.mean(lo)) if lo else None}
    g4["pass"] = (not hi or g4["warned_share_high"] >= CRIT["G4_warn_min"]) and (not lo or g4["warned_share_low"] <= CRIT["G4_warn_max"])
    suff = float(np.mean([s["status"] == "sufficient" for r in elig for s in r["sessions"]["ideal"]])) if elig else float("nan")
    low = [s["resolution_warned"] for r in rows if r["truth"]["median_thickness_px"] < CRIT["G6_low_px"] for s in r["sessions"]["ideal"] if s["n_measured"] >= 2]
    high = [s["resolution_warned"] for r in rows if r["truth"]["median_thickness_px"] >= CRIT["G6_high_px"] for s in r["sessions"]["ideal"] if s["n_measured"] >= 2]
    g6 = {"sessions_low": len(low), "warned_share_low": float(np.mean(low)) if low else None, "sessions_high": len(high), "warned_share_high": float(np.mean(high)) if high else None}
    g6["pass"] = (not low or g6["warned_share_low"] >= CRIT["G6_low_min"]) and (not high or g6["warned_share_high"] <= CRIT["G6_high_max"])
    return {"eligible_images": len(elig), "excluded": excl,
            "G1": {"pass": g1[0] >= CRIT["G1_fraction"], "images_ok": f"{g1[1]} of {g1[2]}"},
            "G2": {"pass": g2[0] >= CRIT["G2_fraction"], "images_ok": f"{g2[1]} of {g2[2]}"},
            "G3": {"pass": bool(cov_vals) and all(v >= CRIT["G3_coverage"] for v in cov_vals), "coverage": cov, "sessions": len(ideal)},
            "G4": g4, "G5": {"pass": suff >= CRIT["G5_fraction"], "sufficient_share": suff}, "G6": g6}


def informational(rows):
    out = {}
    for fam in FAMILIES:
        rr = [r for r in rows if r["family"] == fam]
        if not rr:
            continue
        ide = [s for r in rr for s in r["sessions"]["ideal"] if "area_err" in s]
        rea = [s for r in rr for s in r["sessions"]["realistic"] if "area_err" in s]
        out[fam] = {"median_measured_of_100": float(np.median([s["n_measured"] for r in rr for s in r["sessions"]["ideal"]])),
                    "median_skip_share_ideal": float(np.median([s["skip_share"] for r in rr for s in r["sessions"]["ideal"]])),
                    "area_share_halfwidth_median": float(np.median([s["area_halfwidth"] for s in ide])) if ide else None,
                    "ideal_single_session_abs_area_share_error_median": float(np.median([abs(s["area_err"]) for s in ide])) if ide else None,
                    "realistic_bias_area_share": float(np.mean([s["area_err"] for s in rea])) if rea else None,
                    "realistic_bias_number_share": float(np.mean([s["number_err"] for s in rea if "number_err" in s])) if any("number_err" in s for s in rea) else None,
                    "effective_n_number_median": float(np.median([s["effective_n"] for s in ide if "effective_n" in s])) if any("effective_n" in s for s in ide) else None,
                    "number_warned_share_ideal": float(np.mean([s["number_warned"] for r in rr for s in r["sessions"]["ideal"]]))}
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
        t, I, R = r["truth"], r["sessions"]["ideal"], r["sessions"]["realistic"]
        print(f"seed {r['seed']} {r['family']:5s} {r['pixel_nm']:5.2f} nm/px | truth: {t['n']} platelets, median length {t['median_length_number_nm']:.0f} nm ({t['median_length_px']:.0f} px), thickness {t['median_thickness_number_nm']:.0f} nm ({t['median_thickness_px']:.1f} px), "
              f"share<=300 number {t['share_number']:.2f} / area {t['share_area']:.2f} | measured {np.median([s['n_measured'] for s in I]):.0f}/100 | ideal bias area {agg(I, 'area_err'):+.3f} number {agg(I, 'number_err'):+.3f} "
              f"medians x{agg(I, 'area_median_ratio'):.2f} / x{agg(I, 'number_median_ratio'):.2f} cov {agg(I, 'area_in_ci'):.2f}/{agg(I, 'number_in_ci'):.2f} | realistic area {agg(R, 'area_err'):+.3f} number {agg(R, 'number_err'):+.3f}", flush=True)
    v, info = verdict(rows), informational(rows)
    out = Path(a.out)
    out.with_suffix(".json").write_text(json.dumps({"criteria": CRIT, "families": FAMILIES, "n_placements": N_PLACEMENTS, "n_points": N_POINTS, "verdict": v, "informational": info, "rows": rows}, indent=1, default=float))
    print(json.dumps({"verdict": v, "informational": info}, indent=1))
    md = ["| family | nm/px | platelets: median length / thickness (nm), thickness (px) | truth share ≤ 300 nm: by area / by number | points measured of 100 (ideal) | ideal: bias area share / number share | ideal: area / number median ratio | ideal: truth in interval (area share / number share) | ideal: interval half-width (area share) | realistic: bias area share / number share |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        t, I, R = r["truth"], r["sessions"]["ideal"], r["sessions"]["realistic"]
        md.append(f"| {r['family']} | {r['pixel_nm']:g} | {t['median_length_number_nm']:.0f} / {t['median_thickness_number_nm']:.0f}, {t['median_thickness_px']:.1f} px | {t['share_area']:.2f} / {t['share_number']:.2f} | {np.median([s['n_measured'] for s in I]):.0f} | "
                  f"{agg(I, 'area_err'):+.3f} / {agg(I, 'number_err'):+.3f} | x{agg(I, 'area_median_ratio'):.2f} / x{agg(I, 'number_median_ratio'):.2f} | {agg(I, 'area_in_ci'):.2f} / {agg(I, 'number_in_ci'):.2f} | "
                  f"±{agg(I, 'area_halfwidth'):.2f} | {agg(R, 'area_err'):+.3f} / {agg(R, 'number_err'):+.3f} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    print("wrote", out.with_suffix(".json"), out.with_suffix(".md"))


if __name__ == "__main__":
    main()
