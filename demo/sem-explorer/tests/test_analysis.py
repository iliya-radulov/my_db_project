import math

import numpy as np
import pytest

from semexp.analysis import Settings, analyze, line_intercepts, max_pixel_nm
from semexp.synthetic import Acquisition, Microstructure, render, truth_summary

CLEAN = dict(contrast=1.0, noise=0.01)
FRAME = dict(width_px=512, height_px=384, supersample=3)


def _clean(ms, px, **kw):
    r = render(ms, Acquisition(pixel_nm=px, **FRAME, **CLEAN, **kw))
    return r, truth_summary(r)


def test_line_intercepts_follow_the_direction_of_parallel_lines():
    h, w = 400, 500
    yy, xx = np.mgrid[:h, :w]
    for deg in (0.0, 30.0, 90.0):
        off = (h - 1 - yy) * math.cos(math.radians(deg)) - xx * math.sin(math.radians(deg))
        mask = np.abs(((off / 12.0) + 0.5) % 1.0 - 0.5) * 12.0 < 0.8
        ic = line_intercepts(mask, 1.0, 12)
        d = (ic["axis_direction_deg"] - deg + 90) % 180 - 90
        assert abs(d) < 6.0, (deg, ic["axis_direction_deg"])


def test_unresolvable_pixel_size_is_refused_before_measuring():
    img = np.full((200, 200), 120, np.uint8)
    m = analyze(img, 44.0, Settings(expected_grain_nm=300.0))
    assert m.status == "not_determined"
    assert "at most 30 nm" in m.reasons[0]
    assert max_pixel_nm(300.0) == 30.0


def test_a_featureless_noise_image_is_not_determined_or_low_confidence():
    rng = np.random.default_rng(0)
    img = np.clip(rng.normal(120, 6, (384, 512)), 0, 255).astype(np.uint8)
    m = analyze(img, 11.0)
    assert m.status != "determined"


def test_clean_equiaxed_image_is_measured_correctly():
    r, t = _clean(Microstructure(seed=11), 11.0)
    m = analyze(r.micrograph, 11.0)
    assert m.status == "determined", m.reasons
    assert abs(m.stats["ecd_median_nm"] / t["ecd_median_nm"] - 1.0) < 0.05
    assert abs(m.stats["n"] / t["n"] - 1.0) < 0.10
    assert abs(m.stats["share_le_target_number"] - t["share_le_target_number"]) < 0.06
    assert m.stats["alignment_S"] < 0.3


def test_clean_aligned_platelets_are_measured_as_aligned():
    r, t = _clean(Microstructure(aspect_ratio=3.0, orientation_deg=20, orientation_scatter_deg=10, seed=12), 11.0)
    m = analyze(r.micrograph, 11.0)
    assert m.status == "determined", m.reasons
    assert m.stats["alignment_S"] > 0.85 and abs(m.stats["alignment_S"] - t["alignment_S"]) < 0.1
    assert abs(m.stats["axis_direction_deg"] - 20.0) < 6.0
    d = (m.intercept["from_segmentation"]["axis_direction_deg"] - 20.0 + 90) % 180 - 90
    assert abs(d) < 10.0


def test_the_same_microstructure_gives_the_same_size_at_two_pixel_sizes():
    ms = Microstructure(seed=13)
    sizes = []
    for px, w, h in ((11.0, 512, 384), (22.0, 256, 192)):
        r = render(ms, Acquisition(pixel_nm=px, width_px=w, height_px=h, supersample=3, **CLEAN))
        m = analyze(r.micrograph, px)
        assert m.status == "determined", (px, m.reasons)
        sizes.append(m.stats["ecd_median_nm"])
    assert max(sizes) / min(sizes) < 1.08


def test_display_policy_never_shows_alignment_unless_determined():
    from semexp.analysis import display_policy

    assert display_policy("determined", {"alignment_determined": True}) == {"size": "result", "alignment": "result"}
    assert display_policy("determined", {"alignment_determined": False}) == {"size": "result", "alignment": "hidden"}
    assert display_policy("low_confidence", {"alignment_determined": True}) == {"size": "indicative", "alignment": "hidden"}
    assert display_policy("not_determined", {}) == {"size": "hidden", "alignment": "hidden"}


def test_displayed_stats_leave_out_hidden_quantities():
    from semexp.analysis import displayed_stats

    r, _ = _clean(Microstructure(aspect_ratio=3.0, orientation_deg=20, orientation_scatter_deg=10, seed=14), 11.0)
    m = analyze(r.micrograph, 11.0)
    assert m.status == "determined"
    shown = displayed_stats(m)
    assert shown["size"]["level"] == "result" and shown["alignment"]["level"] == "result" and "alignment_S" in shown["alignment"]
    m.status, m.display = "low_confidence", {"size": "indicative", "alignment": "hidden"}
    shown = displayed_stats(m)
    assert shown["size"]["level"] == "indicative" and "alignment" not in shown


def test_noisy_image_does_not_show_an_alignment_number():
    r = render(Microstructure(aspect_ratio=3.0, orientation_deg=20, orientation_scatter_deg=10, seed=15),
               Acquisition(pixel_nm=11.0, contrast=0.5, noise=0.05, **FRAME))
    m = analyze(r.micrograph, 11.0)
    assert m.status != "determined"
    assert m.display["alignment"] == "hidden"


def test_round1_analysis_is_frozen_and_reproduces_the_recorded_grid_case():
    """results/grid_v1.json is the record of round 1; semexp/analysis_r1.py must still give the recorded numbers."""
    import json
    from pathlib import Path

    from semexp import analysis_r1

    rec = json.loads((Path(__file__).resolve().parent.parent / "results" / "grid_v1.json").read_text())["rows"]
    row = next(r for r in rec if r["micro"].startswith("M1") and r["quality"] == "clean" and r["pixel_nm"] == 11.0)
    ms = Microstructure(mean_grain_nm=300, boundary_nm=4, seed=1)
    r = render(ms, Acquisition(pixel_nm=11.0, width_px=768, height_px=512, supersample=3, contrast=1.0, noise=0.01, seed=2))
    m = analysis_r1.analyze(r.micrograph, 11.0, analysis_r1.Settings(), keep_labels=False)
    assert m.status == row["new"]["status"]
    assert m.stats["n"] == row["new"]["n"]
    assert abs(m.stats["ecd_median_nm"] - row["new"]["median_nm"]) < 1e-6
