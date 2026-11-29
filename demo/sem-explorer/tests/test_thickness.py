import json
import math

import numpy as np
import pytest
import tifffile

from semexp.thickness import (
    MIN_CHORDS,
    review_stats,
    autocrop_databar,
    candidate_edges,
    chords_from_edges,
    edge_weights,
    line_length_nm,
    make_record,
    mode_defaults,
    sample_line,
    sampling_lines,
    save_record,
    summarize,
)


def _stripes(period_px=20, rows=400, cols=300, rim=4):
    """Horizontal bright rims every period_px rows on a flat grey background."""
    a = np.full((rows, cols), 100.0)
    for y in range(period_px // 2, rows, period_px):
        a[y - rim // 2 : y + rim // 2 + 1, :] += 60.0
    return a


def test_profile_and_candidates_find_the_rims():
    img = _stripes(20)
    s, v = sample_line(img, (150, 10), (150, 390), pixel_nm=10.0, width_px=5)
    assert abs(s[-1] - 380 * 10.0) < 1e-6
    pos, strength = candidate_edges(s, v, smooth_nm=12.0, prominence=2.0)
    ch = chords_from_edges(pos)
    assert len(pos) >= 17 and abs(np.median(ch) - 200.0) < 10.0 and (strength > 2.0).all()


def test_chords_from_edges_sorts_and_handles_short_input():
    assert np.allclose(chords_from_edges([300, 100, 200]), [100, 100])
    assert len(chords_from_edges([5])) == 0 and len(chords_from_edges([])) == 0


def test_summarize_status_and_bootstrap_over_lines():
    rng = np.random.default_rng(0)
    lines = [rng.normal(250, 40, 6) for _ in range(12)]
    s = summarize(lines, target_nm=300.0, seed=1)
    assert s["status"] == "sufficient" and s["n_chords"] == 72 and 200 < s["median_nm"] < 300
    lo, hi = s["median_ci90_nm"]
    assert lo < s["median_nm"] < hi and 0.0 <= s["share_ci90"][0] <= s["share_le_target"] <= s["share_ci90"][1] <= 1.0
    few = summarize(lines[:3], target_nm=300.0)
    assert few["status"] == "preliminary" and few["n_chords"] < MIN_CHORDS
    assert summarize([], 300.0)["n_chords"] == 0


def test_sampling_lines_are_inside_perpendicular_and_reproducible():
    shape = (500, 700)
    for axis in (0.0, 30.0, 90.0, -45.0):
        a = sampling_lines(shape, 13.87, axis, n=16, length_nm=1500.0, seed=3)
        b = sampling_lines(shape, 13.87, axis, n=16, length_nm=1500.0, seed=3)
        assert a == b and len(a) == 16 and sampling_lines(shape, 13.87, axis, 16, 1500.0, seed=4) != a
        for ln in a:
            (x0, y0), (x1, y1) = ln["p0"], ln["p1"]
            assert 0 <= x0 <= 699 and 0 <= x1 <= 699 and 0 <= y0 <= 499 and 0 <= y1 <= 499
            d = np.array([x1 - x0, y1 - y0]); ax = np.array([math.cos(math.radians(axis)), -math.sin(math.radians(axis))])
            assert abs(np.dot(d, ax)) / (np.linalg.norm(d) + 1e-9) < 1e-6      # perpendicular to the platelet axis


def test_autocrop_finds_a_databar():
    a = np.full((400, 300), 120, np.uint8)
    a[340:] = 5
    assert autocrop_databar(a) == 340
    assert autocrop_databar(np.full((400, 300), 120, np.uint8)) == 400


def test_record_round_trip(tmp_path):
    img = tmp_path / "x.tif"
    tifffile.imwrite(str(img), np.zeros((50, 60), np.uint8))
    lines = [{"id": 1, "p0": [1, 1], "p1": [20, 20], "origin": "sampling", "candidates_nm": [10, 20], "confirmed_nm": [10, 110, 230], "done": True}]
    rec = make_record(image_path=img, image_shape=(50, 60), crop_rows=50, pixel_nm=13.87, pixel_source="test", pixel_kind="read", pixel_overridden=False,
                      axis_deg_suggested=30.0, line_angle_note="perpendicular", settings={"width_px": 7}, lines=lines, operator="tester", target_nm=300.0)
    out = tmp_path / "x.thickness.json"
    save_record(rec, out)
    back = json.loads(out.read_text())
    assert back["schema"] == "sem-thickness-record/1" and back["operator"] == "tester" and back["image"]["sha256"] == rec["image"]["sha256"]
    assert back["summary"]["n_chords"] == 2 and back["summary"]["status"] == "preliminary"


def test_review_stats_warns_when_most_lines_are_accepted_unchanged():
    lines = [{"done": True, "review": "accepted_all"} for _ in range(5)] + [{"done": True, "review": "edited"}]
    r = review_stats(lines)
    assert r["n_done"] == 6 and r["n_unchanged"] == 5 and r["warning"]
    ok = review_stats([{"done": True, "review": "edited"} for _ in range(5)] + [{"done": True, "review": "accepted_all"}])
    assert ok["warning"] is None
    assert review_stats([{"done": True, "review": "accepted_all"}] * 2)["warning"] is None      # too few lines to say
    assert review_stats([])["n_done"] == 0


def test_edge_correction_removes_the_line_end_bias():
    """A line of finite length only holds the chords that fit inside it: the plain numbers are biased towards short chords,
    the edge-corrected ones recover the population (log-normal chords, median 300 nm, so the share at or below 300 nm is 0.5)."""
    rng = np.random.default_rng(5)
    pop = rng.lognormal(math.log(300.0), 0.5, 300000)
    edges = np.concatenate([[0.0], np.cumsum(pop)])
    L = 1200.0
    by_line = []
    for start in rng.uniform(0, edges[-1] - L, 6000):
        e = edges[(edges >= start) & (edges <= start + L)] - start
        by_line.append(np.diff(e))
    plain = summarize(by_line, 300.0, n_boot=0)
    corr = summarize(by_line, 300.0, n_boot=0, line_lengths_nm=[L] * len(by_line))
    assert plain["estimator"] == "plain" and corr["estimator"] == "edge-corrected"
    assert plain["share_le_target"] > 0.56 and plain["median_nm"] < 280          # biased towards short chords
    assert abs(corr["share_le_target"] - 0.5) < 0.03 and abs(corr["median_nm"] - 300.0) < 15.0
    assert abs(corr["unweighted"]["median_nm"] - plain["median_nm"]) < 1e-9 and abs(corr["unweighted"]["share_le_target"] - plain["share_le_target"]) < 1e-12
    with pytest.raises(ValueError):
        summarize(by_line[:3], 300.0, line_lengths_nm=[L, L])


def test_edge_weights_limit_one_very_long_chord():
    w = edge_weights([100.0, 1000.0, 1190.0], 1200.0)
    assert w[0] < w[1] and abs(w[2] - 1.0 / (0.2 * 1200.0)) < 1e-12 and np.all(np.isfinite(w))
    assert abs(line_length_nm({"p0": [0, 0], "p1": [3, 4]}, 10.0) - 50.0) < 1e-9


def test_sampling_lines_along_are_parallel_and_across_are_perpendicular():
    shape = (500, 700)
    for axis in (0.0, 30.0, 90.0, -45.0):
        ax = np.array([math.cos(math.radians(axis)), -math.sin(math.radians(axis))])
        for mode, expect in (("along", 1.0), ("across", 0.0)):
            lines = sampling_lines(shape, 13.87, axis, n=16, length_nm=2400.0, seed=3, mode=mode)
            assert len(lines) == 16
            for ln in lines:
                d = np.array(ln["p1"]) - np.array(ln["p0"])
                assert abs(abs(np.dot(d, ax)) / (np.linalg.norm(d) + 1e-9) - expect) < 1e-6
                for x, y in (ln["p0"], ln["p1"]):
                    assert 0 <= x <= 699 and 0 <= y <= 499
    with pytest.raises(ValueError):
        sampling_lines(shape, 13.87, 0.0, mode="diagonal")


def test_mode_defaults_width_follows_the_pixel_size_along_the_platelets():
    assert mode_defaults("across", 13.87) == {"length_nm": 1500.0, "width_px": 7}
    assert mode_defaults("along", 13.87)["width_px"] == 2 and mode_defaults("along", 5.55)["width_px"] == 5
    assert mode_defaults("along", 55.0)["width_px"] == 1 and mode_defaults("along", 1.0)["width_px"] == 7
    assert mode_defaults("along", 13.87)["length_nm"] == 2400.0


def test_share_by_length_and_resolution_warning():
    s = summarize([[100.0, 100.0, 100.0, 400.0]] * 10, 300.0, n_boot=0)
    assert abs(s["share_le_target"] - 0.75) < 0.02 and abs(s["share_le_target_by_length"] - 300.0 / 700.0) < 0.02
    assert "resolution_warning" not in s and "median_px" not in s
    coarse = summarize([[100.0, 100.0, 100.0, 400.0]] * 10, 300.0, n_boot=0, pixel_nm=30.0)
    assert coarse["median_px"] < 6 and "pixels" in coarse["resolution_warning"]
    fine = summarize([[100.0, 100.0, 100.0, 400.0]] * 10, 300.0, n_boot=0, pixel_nm=5.0)
    assert fine["median_px"] > 6 and "resolution_warning" not in fine
    both = summarize([[100.0, 100.0, 100.0, 400.0]] * 10, 300.0, n_boot=50, line_lengths_nm=[2000.0] * 10)
    lo, hi = both["share_by_length_ci90"]
    assert lo <= both["share_le_target_by_length"] <= hi and "share_le_target_by_length" in both["unweighted"]


def test_make_record_stores_the_mode_and_both_shares(tmp_path):
    img = tmp_path / "a.tif"
    tifffile.imwrite(str(img), np.zeros((20, 20), np.uint8))
    lines = [{"id": i, "p0": [0, 0], "p1": [100, 0], "origin": "sampling", "confirmed_nm": [0, 100, 250, 800], "done": True, "review": "edited"} for i in range(10)]
    r = make_record(image_path=img, image_shape=(20, 20), crop_rows=20, pixel_nm=10.0, pixel_source="test", pixel_kind="given", pixel_overridden=False,
                    axis_deg_suggested=0.0, line_angle_note="x", settings={}, lines=lines, operator="t", target_nm=300.0, mode="along")
    assert r["mode"] == "along" and "length" in r["note"]
    assert "share_le_target_by_length" in r["summary"] and r["summary"]["median_px"] > 0
