import numpy as np

from semexp.synthetic import Microstructure, _abnormal_grains, fine_labels, make_seeds


def _ms(**kw):
    base = dict(mean_grain_nm=153.0, aspect_ratio=4.4, orientation_deg=20.0, orientation_scatter_deg=12.0, size_spread=0.25, jitter=0.25, seed=5)
    base.update(kw)
    return Microstructure(**base)


def test_no_abnormal_grains_by_default_and_the_tessellation_does_not_change():
    ms0, ms1 = _ms(), _ms(abnormal_area_fraction=0.1)
    s0, s1 = make_seeds(ms0, 4000.0, 3000.0), make_seeds(ms1, 4000.0, 3000.0)
    assert s0.abn is None and s1.abn is not None
    assert np.array_equal(s0.xy, s1.xy) and np.array_equal(s0.w2, s1.w2)          # same seeds: only the overlay is new


def test_abnormal_grains_do_not_depend_on_the_frame():
    ms = _ms(abnormal_area_fraction=0.1)
    small, large = _abnormal_grains(ms, 8000.0, 6000.0), _abnormal_grains(ms, 20000.0, 14000.0)
    assert small is not None and len(small) >= 1 and len(large) >= len(small)
    for row in small:                                    # every grain of the small frame is in the large one, unchanged
        assert any(np.allclose(row, r) for r in large)


def test_abnormal_grains_appear_as_labels_of_their_own():
    ms = _ms(abnormal_area_fraction=0.15)
    seeds = make_seeds(ms, 9000.0, 6000.0)
    lab = fine_labels(seeds, 300, 200, 30.0, 2)
    areas = np.bincount(lab.ravel())
    assert areas.max() > 30 * np.median(areas[areas > 0])   # one grain is much larger than a platelet
