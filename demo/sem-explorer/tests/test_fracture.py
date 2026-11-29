import numpy as np

from semexp.fracture import FractureSettings, analyze_fracture, display_policy
from semexp.fracture_synth import chords_across, render_fracture
from semexp.synthetic import Acquisition, Microstructure

FRAME = dict(width_px=512, height_px=384, supersample=3, grain_level=0.5, psf_fwhm_nm=12.0, contrast=1.0)


def _img(ms, px=13.87, noise=0.02, seed=1):
    return render_fracture(ms, Acquisition(pixel_nm=px, noise=noise, seed=seed, **FRAME))


def test_generator_is_deterministic_and_truth_is_sane():
    ms = Microstructure(mean_grain_nm=700, aspect_ratio=5, orientation_deg=30, orientation_scatter_deg=8, size_spread=0.25, jitter=0.25, seed=5)
    a, b = _img(ms), _img(ms)
    assert np.array_equal(a.micrograph, b.micrograph)
    t = a.truth
    assert 50 < t["chord_median_nm"] < 500 and t["alignment_S"] > 0.9 and abs(t["axis_direction_deg"] - 30) < 4


def test_chords_across_known_stripes():
    lab = np.repeat(np.arange(40), 10)[:, None] * np.ones((1, 400), int)       # 40 horizontal stripes of 10 rows
    ch = chords_across(lab, 5.0, 0.0)
    assert len(ch) > 0 and np.allclose(ch, 50.0)


def test_alignment_of_aligned_platelets_is_measured_and_shown():
    r = _img(Microstructure(mean_grain_nm=700, aspect_ratio=5, orientation_deg=25, orientation_scatter_deg=8, size_spread=0.25, jitter=0.25, seed=6))
    m = analyze_fracture(r.micrograph, 13.87)
    assert m.status == "determined", m.reasons
    d = (m.alignment["axis_deg"] - r.truth["axis_direction_deg"] + 90) % 180 - 90
    assert abs(d) < 4.0 and abs(m.alignment["S"] - r.truth["alignment_S"]) < 0.2
    assert m.display == {"alignment": "result", "direction": "result"}


def test_round_grains_have_no_common_direction():
    r = _img(Microstructure(mean_grain_nm=500, aspect_ratio=1, size_spread=0.25, jitter=0.25, seed=7))
    m = analyze_fracture(r.micrograph, 13.87)
    assert m.alignment["S"] < 0.3 and m.display["direction"] == "hidden"


def test_unresolved_pixel_size_is_refused_before_measuring():
    m = analyze_fracture(np.full((200, 200), 120, np.uint8), 110.0, FractureSettings(expected_thickness_nm=200.0))
    assert m.status == "not_determined" and "at most 67 nm" in m.reasons[0]
    assert m.display == {"alignment": "hidden", "direction": "hidden"}


def test_display_policy_hides_alignment_unless_determined():
    assert display_policy("determined", 0.8) == {"alignment": "result", "direction": "result"}
    assert display_policy("determined", 0.1) == {"alignment": "result", "direction": "hidden"}
    assert display_policy("low_confidence", 0.8) == {"alignment": "hidden", "direction": "hidden"}
    assert display_policy("not_determined") == {"alignment": "hidden", "direction": "hidden"}
