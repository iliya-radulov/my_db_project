import json
import math

import numpy as np
import pytest
import tifffile

from semexp.grains import (
    MIN_MEASURED,
    make_record,
    point_values,
    sample_points,
    save_record,
    summarize,
    summarize_values,
)


def test_sample_points_are_inside_stratified_and_reproducible():
    shape = (500, 700)
    a, b = sample_points(shape, 13.87, n=100, seed=3), sample_points(shape, 13.87, n=100, seed=3)
    assert a == b and len(a) == 100 and sample_points(shape, 13.87, 100, seed=4) != a
    for p in a:
        assert 10 <= p["x"] <= 690 and 10 <= p["y"] <= 490 and p["status"] == "open" and p["length_ends"] is None
    # stratified: every quarter of the image holds about a quarter of the points (a plain random sample would scatter more)
    q = [sum(1 for p in a if (p["x"] > 350) == i and (p["y"] > 250) == j) for i in (0, 1) for j in (0, 1)]
    assert min(q) >= 18 and max(q) <= 32


def test_point_values_length_and_thickness_projected_on_the_normal():
    pt = {"status": "measured", "length_ends": [[0, 0], [10, 0]], "thickness_ends": [[3, -2], [3, 2]]}
    v = point_values(pt, 10.0)
    assert abs(v["length_nm"] - 100.0) < 1e-9 and abs(v["thickness_nm"] - 40.0) < 1e-9
    tilted = {"status": "measured", "length_ends": [[0, 0], [6, 8]], "thickness_ends": [[4, 0], [4 + 8, 0 - 6]]}   # the second segment is along the normal (8, -6)
    v = point_values(tilted, 1.0)
    assert abs(v["length_nm"] - 10.0) < 1e-9 and abs(v["thickness_nm"] - 10.0) < 1e-9
    assert point_values({"status": "skipped", "length_ends": None}, 1.0)["length_nm"] is None
    assert point_values({"status": "measured", "length_ends": [[0, 0], [5, 0]]}, 2.0)["thickness_nm"] is None


def _population(n=200000, seed=0):
    rng = np.random.default_rng(seed)
    L = 300.0 * np.exp(0.4 * rng.normal(size=n))
    T = L / 4.0 * np.exp(0.2 * rng.normal(size=n))
    A = math.pi / 4.0 * L * T
    return L, T, A


def test_area_and_number_shares_recover_a_known_population():
    L, T, A = _population()
    true_number = float(np.mean(L <= 300))
    true_area = float(A[L <= 300].sum() / A.sum())
    assert abs(true_number - true_area) > 0.1                      # the two shares really differ in this population
    rng = np.random.default_rng(1)
    idx = rng.choice(len(L), size=6000, p=A / A.sum())               # point sampling: probability proportional to the area
    vals = [{"status": "measured", "length_nm": L[i], "thickness_nm": T[i]} for i in idx]
    s = summarize_values(vals, 300.0, n_boot=200)
    assert abs(s["share_by_area"] - true_area) < 0.03
    assert abs(s["share_by_number"] - true_number) < 0.04
    assert abs(s["median_length_number_nm"] - np.median(L)) < 25.0
    lo, hi = s["share_by_area_ci90"]
    assert lo < s["share_by_area"] < hi and s["status"] == "sufficient" and s["n_measured"] == 6000


def test_status_skips_resolution_and_effective_sample_warnings():
    few = summarize_values([{"status": "measured", "length_nm": 250.0, "thickness_nm": 70.0}] * 10, 300.0, n_boot=0)
    assert few["status"] == "preliminary" and few["n_measured"] < MIN_MEASURED
    vals = [{"status": "measured", "length_nm": 250.0 + i, "thickness_nm": 70.0} for i in range(30)] + [{"status": "skipped", "length_nm": None, "thickness_nm": None}] * 20
    s = summarize_values(vals, 300.0, n_boot=0)
    assert abs(s["skip_share"] - 0.4) < 1e-9 and "skip_warning" in s
    ok = summarize_values([{"status": "measured", "length_nm": 250.0 + i, "thickness_nm": 70.0} for i in range(80)] + [{"status": "skipped"}] * 5, 300.0, n_boot=0)
    assert "skip_warning" not in ok
    coarse = summarize_values([{"status": "measured", "length_nm": 250.0 + i, "thickness_nm": 70.0} for i in range(80)], 300.0, n_boot=0, pixel_nm=27.0)
    assert coarse["median_thickness_px"] < 6 and "pixels" in coarse["resolution_warning"]
    near = summarize_values([{"status": "measured", "length_nm": 250.0 + i, "thickness_nm": 70.0} for i in range(80)], 300.0, n_boot=0, pixel_nm=13.87)
    assert near["median_thickness_px"] < 6 and "resolution_warning" in near            # 5 px: warned (the platelets near the 3 px floor are skipped)
    fine = summarize_values([{"status": "measured", "length_nm": 250.0 + i, "thickness_nm": 70.0} for i in range(80)], 300.0, n_boot=0, pixel_nm=5.55)
    assert "resolution_warning" not in fine
    spread = [{"status": "measured", "length_nm": 250.0, "thickness_nm": t} for t in [1.0] * 5 + [100.0] * 75]   # a few tiny areas dominate the weights
    assert "number_warning" in summarize_values(spread, 300.0, n_boot=0)
    only_length = summarize_values([{"status": "measured", "length_nm": 250.0, "thickness_nm": None}] * 70, 300.0, n_boot=20)
    assert "share_by_area" in only_length and "share_by_number" not in only_length


def test_record_round_trip(tmp_path):
    img = tmp_path / "a.tif"
    tifffile.imwrite(str(img), np.zeros((40, 40), np.uint8))
    pts = sample_points((40, 40), 10.0, n=6, seed=1)
    for p in pts[:4]:
        p.update(status="measured", length_ends=[[p["x"] - 5, p["y"]], [p["x"] + 5, p["y"]]], thickness_ends=[[p["x"], p["y"] - 2], [p["x"], p["y"] + 2]])
    pts[4].update(status="skipped", skip_reason="cut by the frame")
    rec = make_record(image_path=img, image_shape=(40, 40), crop_rows=40, pixel_nm=10.0, pixel_source="test", pixel_kind="given", pixel_overridden=False,
                      axis_deg_suggested=0.0, settings={"n": 6}, points=pts, operator="t", target_nm=300.0)
    assert rec["mode"] == "grains" and rec["summary"]["n_measured"] == 4 and rec["summary"]["n_skipped"] == 1 and len(rec["image"]["sha256"]) == 64
    out = tmp_path / "rec.json"
    save_record(rec, out)
    assert json.loads(out.read_text())["points"][4]["skip_reason"] == "cut by the frame"
    assert summarize(pts, 10.0, n_boot=0)["n_done"] == 5
