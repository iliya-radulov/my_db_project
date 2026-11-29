import math

import numpy as np

from semexp.stats import grain_stats


def _area(ecd):
    return math.pi / 4.0 * np.asarray(ecd, float) ** 2


def test_parallel_elongated_grains_are_fully_aligned():
    n = 100
    area = _area(np.full(n, 300.0))
    s = grain_stats(area, np.full(n, 600.0), np.full(n, 150.0), np.full(n, math.radians(25)))
    assert s["alignment_determined"]
    assert abs(s["alignment_S"] - 1.0) < 1e-9
    assert abs(s["axis_direction_deg"] - 25.0) < 1e-6
    assert s["angular_spread_deg"] < 1e-3


def test_axis_is_an_axis_not_a_direction():
    n = 60
    th = np.where(np.arange(n) % 2 == 0, math.radians(10), math.radians(10) + math.pi)
    s = grain_stats(_area(np.full(n, 300.0)), np.full(n, 600.0), np.full(n, 150.0), th)
    assert abs(s["alignment_S"] - 1.0) < 1e-9


def test_random_orientations_have_no_alignment():
    rng = np.random.default_rng(0)
    n = 3000
    s = grain_stats(_area(np.full(n, 300.0)), np.full(n, 500.0), np.full(n, 200.0), rng.uniform(0, math.pi, n))
    assert s["alignment_S"] < 0.08


def test_round_grains_have_no_defined_axis():
    n = 100
    s = grain_stats(_area(np.full(n, 300.0)), np.full(n, 300.0), np.full(n, 300.0), np.zeros(n))
    assert s["determined"] and not s["alignment_determined"]


def test_too_few_grains_are_not_determined():
    s = grain_stats(_area(np.full(10, 300.0)))
    assert not s["determined"] and "only 10 grains" in s["reason"]
    assert "ecd_median_nm" not in s


def test_share_in_range_and_weights():
    ecd = np.array([100.0] * 50 + [300.0] * 30 + [500.0] * 20)
    s = grain_stats(_area(ecd), target_nm=300.0, window_nm=(200.0, 400.0))
    assert abs(s["share_le_target_number"] - 0.8) < 1e-12
    assert abs(s["share_in_window_number"] - 0.3) < 1e-12
    a = _area(ecd)
    assert abs(s["share_le_target_area"] - a[ecd <= 300].sum() / a.sum()) < 1e-12
    assert abs(s["ecd_median_nm"] - 200.0) < 1e-9  # 50 grains of 100 nm, then 30 of 300 nm: the median lies between them
