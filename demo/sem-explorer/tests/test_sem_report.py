import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest
import tifffile

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sem_report", ROOT / "tools" / "sem_report.py")
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)


def _sample(name, group, order, aligned, compare=True):
    return {"sample": name, "group": group, "group_order": order, "compare": compare, "notes": [], "images": len(aligned), "determined": len(aligned), "low_confidence": 0, "refused": 0,
            "aligned": aligned, "aligned_median": float(np.median(aligned)) if aligned else None,
            "aligned_spread": float(max(aligned) - min(aligned)) if len(aligned) > 1 else None, "other_direction_median": 0.0, "non_lamellar_median": 0.2, "enough_fields": len(aligned) >= 3}


def _decide(per_group):
    samples = {n: _sample(n, g, o, a, c) for n, g, o, a, c in per_group}
    return sr.trend_decision(sr.summarise_groups(samples), samples)


def test_trend_rule_monotone_and_larger_than_the_spread_is_reported_otherwise_not():
    up = _decide([("a", "p1", 1, [0.30, 0.34], True), ("b", "p2", 2, [0.50, 0.52], True), ("c", "p3", 3, [0.70, 0.66], True), ("d", "p4", 4, [0.90, 0.86], True)])
    assert up["trend_reported"] and up["direction"] == "increasing" and up["reading"].startswith("trend reported")
    assert up["smallest_possible_p"] == pytest.approx(2 / 24)
    wiggly = _decide([("a", "p1", 1, [0.30, 0.34], True), ("b", "p2", 2, [0.70, 0.72], True), ("c", "p3", 3, [0.50, 0.54], True), ("d", "p4", 4, [0.90, 0.86], True)])
    assert not wiggly["monotone"] and wiggly["reading"] == "no trend detectable"
    noisy = _decide([("a", "p1", 1, [0.30, 0.74], True), ("b", "p2", 2, [0.45, 0.60], True), ("c", "p3", 3, [0.50, 0.60], True), ("d", "p4", 4, [0.58, 0.62], True)])
    assert noisy["monotone"] and not noisy["trend_reported"]                  # monotone, but the range (0.08) is not larger than the spread between fields of one sample (0.44)
    few = _decide([("a", "p1", 1, [0.3], True), ("b", "p2", 2, [0.5], True), ("c", "p3", 3, [0.7], True)])
    assert few["reading"] == "not determinable" and "at least 4" in few["reason"]


def test_samples_left_out_of_the_comparison_do_not_enter_the_group_medians_or_the_spread():
    d = _decide([("a", "p1", 1, [0.30], True), ("b", "p2", 2, [0.50], True), ("c", "p3", 3, [0.70], True), ("d", "p4", 4, [0.90], True), ("x", "p4", 4, [0.0, 1.0], False)])
    assert d["trend_reported"] and d["largest_spread_between_fields"] == 0.0 and d["group_medians"][-1] == pytest.approx(0.9)


def _stripes(shape, angle_deg, seed=0, noise=0.02):
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    a = math.radians(angle_deg)
    t = (xx * math.sin(a) + yy * math.cos(a)) / 30.0
    img = 0.5 + 0.35 * np.sin(2 * math.pi * t) + noise * np.random.default_rng(seed).normal(size=shape)
    return np.clip(img * 255, 0, 255).astype(np.uint8)


def test_report_from_a_folder_and_a_table_end_to_end(tmp_path):
    imgs = tmp_path / "imgs"
    imgs.mkdir()
    for name, ang, seed in (("a_1.tif", 20, 1), ("a_2.tif", 20, 2), ("a_3.tif", 25, 3), ("b_1.tif", 100, 4), ("coarse_1.tif", 20, 5), ("stray.tif", 20, 6)):
        tifffile.imwrite(imgs / name, _stripes((420, 640), ang, seed))
    table = tmp_path / "samples.csv"
    table.write_text("file,sample,group,group_order,compare,note,pixel_nm\n"
                     "a_*,A,low,1,yes,three fields,5.55\n"
                     "b_*,B,high,2,yes,one field,5.55\n"
                     "coarse_*,C,high,2,no,too coarse for the platelets,27.03\n", encoding="utf-8")
    out = tmp_path / "report"
    res = sr.run(imgs, table, out, "test report", montage=True)
    assert (out / "report.md").exists() and (out / "results.json").exists() and (out / "results.csv").exists() and (out / "region_maps.png").exists()
    by = {r["file"]: r for r in res["images"]}
    assert len(by) == 6 and by["a_1.tif"]["status"] == "determined" and by["a_1.tif"]["shares"]["aligned"] > 0.9 and by["a_1.tif"]["sample"] == "A"
    assert by["coarse_1.tif"]["status"] == "not_determined" and by["coarse_1.tif"]["shares"] is None                     # 27 nm/px: the platelets are not resolved
    assert by["stray.tif"]["sample"] == "unassigned"
    assert res["samples"]["A"]["determined"] == 3 and res["samples"]["A"]["enough_fields"] and not res["samples"]["B"]["enough_fields"]
    assert res["trend"]["reading"] == "not determinable"                                                                   # two ordered groups only
    text = (out / "report.md").read_text(encoding="utf-8")
    assert "## Decisions" in text and "single field does not characterise a sample" in text and "stray.tif: no row of the sample table" in text and "not_determined" in text
    j = json.loads((out / "results.json").read_text())
    assert j["trend"]["reading"] == "not determinable" and len(j["warnings"]) >= 3
    csv_lines = (out / "results.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(csv_lines) == 7 and csv_lines[0].startswith("file,sample,group")


def test_a_bad_table_gives_a_clear_error(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("file,sample,group_order\nx_*,X,notanumber\n", encoding="utf-8")
    with pytest.raises(ValueError, match="group_order must be a number"):
        sr.read_sample_table(bad)
    bad.write_text("file,group\nx_*,low\n", encoding="utf-8")
    with pytest.raises(ValueError, match="'file' and 'sample' are required"):
        sr.read_sample_table(bad)
