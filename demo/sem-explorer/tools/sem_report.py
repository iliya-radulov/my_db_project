#!/usr/bin/env python3
"""From a folder of SEM fracture images and a sample table to a report with the decisions, in one command.

  python tools/sem_report.py --images FOLDER --samples samples.csv --out REPORT_DIR [--title TEXT] [--no-montage]

``samples.csv`` (UTF-8, comma separated; one row per file pattern, the first matching row wins):

    file,sample,group,group_order,compare,note,pixel_nm
    230705-2_*,2,50 MPa,50,yes,,
    230705-4_*,4,failed run,,no,temperature control issue,
    S43_*,S43,,,yes,polished section,5.55

- ``file``: a file name or a pattern (``*`` and ``?``) matched against the names in the folder (case-insensitive).
- ``sample``: the sample the image belongs to. ``group``: the condition the sample belongs to (for example a pressure); ``group_order``: a number that orders the groups
  (for the trend decision); empty = not part of a series. ``compare``: ``no`` keeps a sample out of the trend decision (failed runs, edge fields) but still reports it.
  ``note``: free text, repeated in the report. ``pixel_nm``: only when the file does not carry its pixel size.

What it does, for every image: the region map (``semexp.alignmap.classify_regions``, default settings): status, the four shares, the non-lamellar share, the dominant axis, the noise and the
signal-to-noise used. Per sample: the median over the measured fields and the spread between them. Per group: the median of the sample medians. And the **decisions**, by fixed rules (written
in the report): which images are results (status *determined* only; *low confidence* hides the alignment, *not determined* gives no value), whether a sample has enough fields, and whether a
**trend** over the ordered groups is reported (monotone and larger than the spread between fields of one sample, with at least 4 groups) or "no trend detectable".
The decisions are statements about the images, not about the process. Real images of samples are not to be committed to a public repository, nor the outputs made from them.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import importlib.util
import itertools
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from semexp.alignmap import RegionMapSettings, classify_regions  # noqa: E402
from semexp.metadata import read_metadata  # noqa: E402
from semexp.thickness_server import load_gray8  # noqa: E402

MIN_FIELDS = 3                      # fewer measured fields than this: one field does not characterise a sample
MIN_GROUPS = 4                      # fewer ordered groups than this: no trend decision
IMAGE_SUFFIXES = (".tif", ".tiff")
CLASS_NAMES = ("aligned", "other_direction", "isotropic", "no_texture")


# ---- the sample table ---------------------------------------------------------------------------------------------------------------------

def read_sample_table(path) -> list:
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            r = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
            if not r.get("file") or not r.get("sample"):
                raise ValueError(f"{path}, line {i}: the columns 'file' and 'sample' are required")
            order = r.get("group_order", "")
            try:
                r["group_order"] = float(order) if order else None
            except ValueError:
                raise ValueError(f"{path}, line {i}: group_order must be a number, got {order!r}")
            r["compare"] = r.get("compare", "yes").lower() not in ("no", "n", "false", "0")
            px = r.get("pixel_nm", "")
            try:
                r["pixel_nm"] = float(px) if px else None
            except ValueError:
                raise ValueError(f"{path}, line {i}: pixel_nm must be a number, got {px!r}")
            r.setdefault("group", "")
            r.setdefault("note", "")
            rows.append(r)
    return rows


def assign(files, table) -> dict:
    """file name -> its table row (the first pattern that matches); None when no row matches."""
    out = {}
    for name in files:
        out[name] = next((r for r in table if fnmatch.fnmatch(name.lower(), r["file"].lower())), None)
    return out


# ---- the measurement ----------------------------------------------------------------------------------------------------------------------

def _image_row(path: Path, meta: dict | None, settings: RegionMapSettings, want_maps: bool):
    img, _crop = load_gray8(path)
    px = (meta or {}).get("pixel_nm") or read_metadata(str(path))["pixel_nm"]
    row = {"file": path.name, "pixel_nm": px, "width_px": int(img.shape[1]), "height_px": int(img.shape[0])}
    if not px:
        row.update(status="not_determined", reasons=["no pixel size in the file and none in the table (column pixel_nm)"], shares=None, non_lamellar=None, axis_deg=None,
                   signal_to_noise=None, noise=None, display={"alignment": "hidden", "direction": "hidden"})
        return row, img, None, None
    m, maps = classify_regions(img, px, settings, return_maps=True)
    row.update(status=m.status, reasons=m.reasons, shares=m.shares, non_lamellar=m.non_lamellar, axis_deg=m.axis_deg, second_axis_deg=m.second_axis_deg, second_share=m.second_share,
               signal_to_noise=m.signal_to_noise, noise=m.noise, display=m.display)
    return row, img, (maps if want_maps else None), m


# ---- the decisions ------------------------------------------------------------------------------------------------------------------------

def _median(v):
    return float(np.median(v)) if len(v) else None


def summarise_samples(rows) -> dict:
    """sample -> numbers over its images. The alignment values come from the *determined* images only; the non-lamellar share also from low-confidence ones."""
    out = {}
    for r in rows:
        s = out.setdefault(r["sample"], {"sample": r["sample"], "group": r["group"], "group_order": r["group_order"], "compare": r["compare"], "notes": set(), "images": 0,
                                         "determined": 0, "low_confidence": 0, "refused": 0, "aligned": [], "other_direction": [], "non_lamellar": []})
        s["images"] += 1
        if r["note"]:
            s["notes"].add(r["note"])
        if r["status"] == "determined":
            s["determined"] += 1
            s["aligned"].append(r["shares"]["aligned"])
            s["other_direction"].append(r["shares"]["other_direction"])
        elif r["status"] == "low_confidence":
            s["low_confidence"] += 1
        else:
            s["refused"] += 1
        if r["status"] in ("determined", "low_confidence") and r["non_lamellar"] is not None:
            s["non_lamellar"].append(r["non_lamellar"])
    for s in out.values():
        s["aligned_median"] = _median(s["aligned"])
        s["aligned_spread"] = float(max(s["aligned"]) - min(s["aligned"])) if len(s["aligned"]) > 1 else None
        s["other_direction_median"] = _median(s["other_direction"])
        s["non_lamellar_median"] = _median(s["non_lamellar"])
        s["enough_fields"] = s["determined"] >= MIN_FIELDS
        s["notes"] = sorted(s["notes"])
    return out


def summarise_groups(samples: dict) -> dict:
    """group -> median of the sample medians of the samples that take part in the comparison."""
    groups = {}
    for s in samples.values():
        if not s["group"]:
            continue
        g = groups.setdefault(s["group"], {"group": s["group"], "group_order": s["group_order"], "samples": [], "excluded": []})
        (g["samples"] if s["compare"] and s["aligned_median"] is not None else g["excluded"]).append(s["sample"])
    for g in groups.values():
        meds = [samples[x]["aligned_median"] for x in g["samples"]]
        nl = [samples[x]["non_lamellar_median"] for x in g["samples"] if samples[x]["non_lamellar_median"] is not None]
        g["aligned_median"] = _median(meds)
        g["non_lamellar_median"] = _median(nl)
    return groups


def trend_decision(groups: dict, samples: dict) -> dict:
    """The rule of the pressure comparison (fixed in the plan of 29 Nov 2026 before the real images were analysed): over the ordered groups, the medians of the aligned share are
    *monotone* and their range is *larger than the largest spread between fields of one sample* (of the samples in the comparison); with at least 4 groups. Otherwise: no trend
    detectable. No significance is claimed: with k groups the smallest possible two-sided p of a rank test is 2/k!."""
    ordered = sorted((g for g in groups.values() if g["group_order"] is not None and g["aligned_median"] is not None), key=lambda g: g["group_order"])
    d = {"rule": f"at least {MIN_GROUPS} ordered groups; medians of the aligned share strictly monotone; range of the medians larger than the largest spread between fields of one sample"}
    if len(ordered) < MIN_GROUPS:
        d.update(reading="not determinable", reason=f"{len(ordered)} ordered group(s) with a measured sample; at least {MIN_GROUPS} are needed", groups=[g["group"] for g in ordered])
        return d
    med = [g["aligned_median"] for g in ordered]
    mono = all(b > a for a, b in zip(med, med[1:])) or all(b < a for a, b in zip(med, med[1:]))
    in_cmp = [samples[x] for g in ordered for x in g["samples"]]
    within = max([s["aligned_spread"] for s in in_cmp if s["aligned_spread"] is not None] or [0.0])
    rng = max(med) - min(med)
    rank = lambda v: np.argsort(np.argsort(v)).astype(float)
    k = len(med)
    rho = float(np.corrcoef(rank([g["group_order"] for g in ordered]), rank(med))[0, 1])
    p = None
    if k <= 8:
        perms = [float(np.corrcoef(rank(list(range(k))), np.array(q, dtype=float))[0, 1]) for q in itertools.permutations(range(k))]
        p = float(np.mean([abs(x) >= abs(rho) - 1e-12 for x in perms]))
    reported = bool(mono and rng > within)
    direction = None if not reported else ("increasing" if med[-1] > med[0] else "decreasing")
    d.update(groups=[g["group"] for g in ordered], group_medians=med, monotone=bool(mono), range_of_medians=float(rng), largest_spread_between_fields=float(within), spearman_rho=rho,
             exact_two_sided_p=p, smallest_possible_p=2.0 / math.factorial(k), trend_reported=reported, direction=direction,
             reading=(f"trend reported ({direction})" if reported else "no trend detectable"))
    return d


def warnings_for(rows, samples, unassigned) -> list:
    w = []
    for f in unassigned:
        w.append(f"{f}: no row of the sample table matches this file; it is reported as 'unassigned' and takes no part in the comparison")
    few = [s for s in samples.values() if s["determined"] < MIN_FIELDS]
    if few:
        w.append("fewer than %d measured fields: %s. A single field does not characterise a sample (fields of one sample can differ by 0.3 in the aligned share), so these values are descriptive, "
                 "not a comparison" % (MIN_FIELDS, ", ".join(f"sample {s['sample']} ({s['determined']} of {s['images']})" for s in few)))
    for s in samples.values():
        if s["aligned_spread"] is not None and s["aligned_spread"] > 0.25:
            w.append(f"sample {s['sample']}: the aligned share differs by {s['aligned_spread']:.2f} between its fields")
    for r in rows:
        if r["status"] == "not_determined":
            w.append(f"{r['file']}: refused: {r['reasons'][0] if r['reasons'] else ''}")
        elif r["status"] == "low_confidence":
            note = ""
            if r.get("axis_deg") is not None and r.get("second_axis_deg") is not None:
                diff = abs(((r["second_axis_deg"] - r["axis_deg"] + 90.0) % 180.0) - 90.0)
                if diff < 2 * RegionMapSettings().tolerance_deg:
                    note = (f" Note: the second axis is only {diff:.0f} deg from the first, so the two bands of +-{RegionMapSettings().tolerance_deg:g} deg overlap; this is probably curved or scattered lamellae "
                            "around one direction, not two populations (a known weakness of the two-direction flag): check the overlay.")
            w.append(f"{r['file']}: low confidence, the alignment values are hidden: {r['reasons'][-1] if r['reasons'] else ''}{note}")
    return w


# ---- the report ---------------------------------------------------------------------------------------------------------------------------

def _f(x, nd=2):
    return "–" if x is None else f"{x:.{nd}f}"


def render_markdown(title, rows, samples, groups, trend, warns, settings: dict, montage_name) -> str:
    n = len(rows)
    nd = sum(r["status"] == "determined" for r in rows)
    nl = sum(r["status"] == "low_confidence" for r in rows)
    nr = n - nd - nl
    md = [f"# {title}", "",
          f"{n} images: **{nd} determined**, {nl} low confidence, {nr} refused (no value). A value is a result only when the image is determined.", ""]
    md += ["## Decisions", ""]
    md.append(f"- **Trend over the ordered groups: {trend['reading']}.** Rule: {trend['rule']}.")
    if "group_medians" in trend:
        md.append(f"  Groups {', '.join(trend['groups'])}: medians {', '.join(f'{x:.2f}' for x in trend['group_medians'])}; monotone: {'yes' if trend['monotone'] else 'no'}; range {trend['range_of_medians']:.2f} "
                  f"against the largest spread between fields of one sample {trend['largest_spread_between_fields']:.2f}; rank correlation {trend['spearman_rho']:+.2f}"
                  + (f", exact two-sided p {trend['exact_two_sided_p']:.3f}" if trend["exact_two_sided_p"] is not None else "")
                  + f" (smallest possible with {len(trend['groups'])} groups: {trend['smallest_possible_p']:.3f}, so no significance is claimed).")
    else:
        md.append(f"  Reason: {trend['reason']}.")
    md.append("- This is a statement about the images, not about the process: the fields are small, a sample is characterised by a few of them, and the synthetic validation of the measure does not cover real images (see the README).")
    md += ["", "## Warnings", ""] + ([f"- {w}" for w in warns] or ["- none"])
    md += ["", "## Samples", "", "| sample | group | fields (determined / low conf. / refused) | aligned: median (spread) | other direction | non-lamellar (isotropic + no texture) | in the comparison | notes |", "|---|---|---|---|---|---|---|---|"]
    for s in sorted(samples.values(), key=lambda s: (s["group_order"] is None, s["group_order"] if s["group_order"] is not None else 0, str(s["sample"]))):
        md.append(f"| {s['sample']} | {s['group'] or '–'} | {s['determined']} / {s['low_confidence']} / {s['refused']} | {_f(s['aligned_median'])} ({_f(s['aligned_spread'])}) | {_f(s['other_direction_median'])} | "
                  f"{_f(s['non_lamellar_median'])} | {'yes' if s['compare'] else 'no'} | {'; '.join(s['notes'])} |")
    if groups:
        md += ["", "## Groups (median of the sample medians, samples in the comparison)", "", "| group | order | samples | aligned | non-lamellar | left out |", "|---|---|---|---|---|---|"]
        for g in sorted(groups.values(), key=lambda g: (g["group_order"] is None, g["group_order"] if g["group_order"] is not None else 0)):
            md.append(f"| {g['group']} | {_f(g['group_order'], 0) if g['group_order'] is not None else '–'} | {', '.join(map(str, g['samples'])) or '–'} | {_f(g['aligned_median'])} | {_f(g['non_lamellar_median'])} | {', '.join(map(str, g['excluded'])) or '–'} |")
    md += ["", "## Images", "", "| image | sample | pixel size (nm/px) | status | signal-to-noise | aligned | other direction | isotropic | no texture | non-lamellar | dominant axis (deg) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        sh = r["shares"] or {}
        hide = r["status"] == "low_confidence"
        md.append(f"| {r['file']} | {r['sample']} | {_f(r['pixel_nm'], 2)} | {r['status']} | {_f(r.get('signal_to_noise'), 1)} | {'hidden' if hide else _f(sh.get('aligned'))} | {'hidden' if hide else _f(sh.get('other_direction'))} | "
                  f"{_f(sh.get('isotropic'))} | {_f(sh.get('no_texture'))} | {_f(r['non_lamellar'])} | {'hidden' if hide else _f(r.get('axis_deg'), 0)} |")
    if montage_name:
        md += ["", f"![region maps]({montage_name})", "", "*Green aligned, magenta other direction, amber isotropic, blue-grey no texture; refused images are shown plain.*"]
    md += ["", "## How to read", "",
           "- **aligned**: textured and oriented within ±20° of the dominant direction of the image; **other direction**: oriented along another direction; **isotropic**: textured, no common direction; **no texture**: smooth or below the noise.",
           "- **Isotropic and no texture are confused where grains are coarse or smooth blocks are many; only their sum, the non-lamellar share, is validated.** The aligned and other-direction shares are the validated ones.",
           f"- Settings of the measure: `{json.dumps(settings)}`."]
    return "\n".join(md) + "\n"


def _montage(items, out_path, width=330, cols=5):
    import cv2
    tiles = []
    for label, im in items:
        h = max(1, int(im.shape[0] * width / im.shape[1]))
        t = cv2.resize(im, (width, h), interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (0, h - 20), (width, h), (0, 0, 0), -1)
        cv2.putText(t, label[:48], (4, h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(t)
    hmax = max(t.shape[0] for t in tiles)
    rows = []
    for i in range(0, len(tiles), cols):
        r = [np.pad(t, ((0, hmax - t.shape[0]), (0, 0), (0, 0))) for t in tiles[i:i + cols]]
        r += [np.zeros((hmax, width, 3), np.uint8)] * (cols - len(r))
        rows.append(np.hstack(r))
    cv2.imwrite(str(out_path), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))


def run(images_dir, table_path, out_dir, title="SEM fracture images: region map report", montage=True, settings=None) -> dict:
    settings = settings or RegionMapSettings()
    images_dir, out_dir = Path(images_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table = read_sample_table(table_path)
    files = sorted(p.name for p in images_dir.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    if not files:
        raise SystemExit(f"no .tif images in {images_dir}")
    match = assign(files, table)
    spec = importlib.util.spec_from_file_location("ov", ROOT / "tools" / "align_map_overlay.py")
    ov = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ov)
    rows, items, unassigned = [], [], []
    for name in files:
        t = match[name]
        if t is None:
            unassigned.append(name)
            t = {"sample": "unassigned", "group": "", "group_order": None, "compare": False, "note": "", "pixel_nm": None}
        row, img, maps, m = _image_row(images_dir / name, t, settings, montage)
        row.update(sample=t["sample"], group=t["group"], group_order=t["group_order"], compare=t["compare"], note=t["note"])
        rows.append(row)
        if montage:
            im = ov.overlay_regions(img, maps, m) if maps is not None else np.dstack([img] * 3)
            items.append((f"{name[:-4]}: " + (f"a{100 * row['shares']['aligned']:.0f} n-l{100 * row['non_lamellar']:.0f} {row['status'][:5]}" if row["shares"] else row["status"]), im))
    samples = summarise_samples(rows)
    groups = summarise_groups(samples)
    trend = trend_decision(groups, samples)
    warns = warnings_for(rows, samples, unassigned)
    montage_name = None
    if montage and items:
        montage_name = "region_maps.png"
        _montage(items, out_dir / montage_name)
    result = {"title": title, "settings": settings.__dict__, "images": rows, "samples": {k: {a: b for a, b in v.items() if a not in ("aligned", "other_direction", "non_lamellar")} for k, v in samples.items()},
              "groups": groups, "trend": trend, "warnings": warns}
    (out_dir / "results.json").write_text(json.dumps(result, indent=1, default=float))
    with open(out_dir / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "sample", "group", "pixel_nm", "status", "signal_to_noise", *CLASS_NAMES, "non_lamellar", "axis_deg", "noise_sigma", "noise_method", "reason"])
        for r in rows:
            sh = r["shares"] or {}
            w.writerow([r["file"], r["sample"], r["group"], r["pixel_nm"], r["status"], r.get("signal_to_noise"), *[sh.get(c) for c in CLASS_NAMES], r["non_lamellar"], r.get("axis_deg"),
                        (r.get("noise") or {}).get("sigma"), (r.get("noise") or {}).get("method"), (r["reasons"][0] if r["reasons"] else "")])
    (out_dir / "report.md").write_text(render_markdown(title, rows, samples, groups, trend, warns, {k: v for k, v in settings.__dict__.items()}, montage_name), encoding="utf-8")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True, help="folder with the .tif images")
    ap.add_argument("--samples", required=True, help="the sample table (csv)")
    ap.add_argument("--out", required=True, help="folder for report.md, results.json, results.csv and the montage")
    ap.add_argument("--title", default="SEM fracture images: region map report")
    ap.add_argument("--no-montage", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.images, a.samples, a.out, a.title, not a.no_montage)
    n = len(res["images"])
    nd = sum(r["status"] == "determined" for r in res["images"])
    print(f"{n} images, {nd} determined; trend: {res['trend']['reading']}; {len(res['warnings'])} warning(s). Report: {Path(a.out) / 'report.md'}")


if __name__ == "__main__":
    main()
