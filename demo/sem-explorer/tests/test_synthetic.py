import math

import numpy as np
import pytest

from semexp.synthetic import (
    Acquisition,
    Microstructure,
    fine_labels,
    grain_table,
    label_points,
    make_seeds,
    render,
    truth_summary,
    _scale_bar_nm,
)

SMALL = dict(width_px=256, height_px=192, supersample=3)


def test_render_is_deterministic():
    a = render(Microstructure(seed=3), Acquisition(**SMALL))
    b = render(Microstructure(seed=3), Acquisition(**SMALL))
    assert np.array_equal(a.image, b.image)
    c = render(Microstructure(seed=4), Acquisition(**SMALL))
    assert not np.array_equal(a.image, c.image)


def test_labels_partition_the_frame_and_areas_add_up():
    acq = Acquisition(**SMALL)
    r = render(Microstructure(aspect_ratio=2.0, orientation_deg=30, orientation_scatter_deg=10), acq)
    t = r.truth_table
    frame = acq.width_px * acq.height_px * acq.pixel_nm**2
    assert abs(t["area_nm2"].sum() - frame) < 1e-6 * frame
    assert (t["area_nm2"] > 0).all()


def test_seed_density_follows_the_spec_for_any_aspect_ratio():
    # the stretch is area preserving: seeds per frame area = 1 / (mean grain area), whatever the aspect ratio
    w, h = 8000.0, 6000.0
    for aspect in (1.0, 3.0):
        for jitter in (0.2, None):
            seeds = make_seeds(Microstructure(mean_grain_nm=300, aspect_ratio=aspect, orientation_deg=20, jitter=jitter), w, h)
            inside = ((seeds.xy[:, 0] >= 0) & (seeds.xy[:, 0] <= w) & (seeds.xy[:, 1] >= 0) & (seeds.xy[:, 1] <= h)).sum()
            assert abs(inside * math.pi / 4 * 300**2 / (w * h) - 1.0) < 0.06, (aspect, jitter, inside)


def test_mean_grain_area_of_the_rendered_frame_follows_the_spec():
    # all regions of a large frame, including the pieces cut by the frame (which lower the mean a little)
    acq = Acquisition(width_px=1024, height_px=704, supersample=2)
    r = render(Microstructure(mean_grain_nm=300, aspect_ratio=3.0, orientation_deg=20), acq)
    assert abs(r.truth_table["area_nm2"].mean() / (math.pi / 4 * 300**2) - 1.0) < 0.12


def test_orientation_and_aspect_of_aligned_platelets_are_recovered():
    acq = Acquisition(width_px=512, height_px=384, supersample=3)
    r = render(Microstructure(aspect_ratio=3.0, orientation_deg=30, orientation_scatter_deg=0), acq)
    s = truth_summary(r)
    assert s["alignment_S"] > 0.9
    assert abs(s["axis_direction_deg"] - 30.0) < 3.0
    assert 2.4 < s["aspect_median"] < 3.4


def test_orientation_convention_is_y_up():
    acq = Acquisition(width_px=512, height_px=384, supersample=3)
    s = truth_summary(render(Microstructure(aspect_ratio=3.0, orientation_deg=-40), acq))
    assert abs(s["axis_direction_deg"] + 40.0) < 3.0


def test_orientation_scatter_lowers_the_alignment():
    acq = Acquisition(width_px=512, height_px=384, supersample=3)
    tight = truth_summary(render(Microstructure(aspect_ratio=3.0, orientation_scatter_deg=5), acq))
    loose = truth_summary(render(Microstructure(aspect_ratio=3.0, orientation_scatter_deg=35), acq))
    assert tight["alignment_S"] > loose["alignment_S"] + 0.15


def test_candidate_search_agrees_with_brute_force():
    ms = Microstructure(aspect_ratio=3.0, orientation_deg=15, orientation_scatter_deg=20, size_spread=0.3)
    seeds = make_seeds(ms, 4000.0, 3000.0)
    rng = np.random.default_rng(1)
    x, y = rng.uniform(0, 4000, 2000), rng.uniform(0, 3000, 2000)
    fast = label_points(seeds, x, y)
    dx, dy = x[:, None] - seeds.xy[None, :, 0], y[:, None] - seeds.xy[None, :, 1]
    u = seeds.cos * dx + seeds.sin * dy
    v = -seeds.sin * dx + seeds.cos * dy
    brute = (((u / seeds.su) ** 2 + (v / seeds.sv) ** 2) / seeds.w2).argmin(1)
    assert (fast == brute).mean() > 0.995


def test_truth_does_not_depend_on_the_supersampling_much():
    base = dict(width_px=192, height_px=144)
    ms = Microstructure(aspect_ratio=2.0, orientation_deg=10)
    a = truth_summary(render(ms, Acquisition(supersample=3, **base)))
    b = truth_summary(render(ms, Acquisition(supersample=6, **base)))
    assert abs(a["ecd_median_nm"] / b["ecd_median_nm"] - 1.0) < 0.03


def test_the_same_microstructure_has_the_same_truth_at_two_pixel_sizes():
    ms = Microstructure(aspect_ratio=2.0, orientation_deg=10, seed=5)
    a = truth_summary(render(ms, Acquisition(pixel_nm=22.0, width_px=256, height_px=192, supersample=4)))
    b = truth_summary(render(ms, Acquisition(pixel_nm=11.0, width_px=512, height_px=384, supersample=2)))
    assert abs(a["ecd_median_nm"] / b["ecd_median_nm"] - 1.0) < 0.04
    assert abs(a["n"] / b["n"] - 1.0) < 0.06


def test_boundary_phase_is_brighter_than_the_grains():
    acq = Acquisition(noise=0.0, shading=0.0, grain_to_grain=0.0, psf_fwhm_nm=0.0, **SMALL)
    r = render(Microstructure(boundary_nm=20.0), acq)
    img = r.micrograph.astype(float)
    assert img.max() > img.mean() + 3 * 255 * 0.0 + 30  # thin bright lines on a flat grain level
    assert r.boundary_fraction > 0.02


def test_footer_is_found_by_the_legacy_detection_and_scale_bar_matches_the_pixel_size():
    from semexp.baseline import _module

    sga = _module()
    for px in (5.0, 11.0, 44.0):
        acq = Acquisition(pixel_nm=px, **SMALL)
        r = render(Microstructure(), acq)
        cropped, found, row = sga.crop_databar_footer(r.image)
        assert found and row == acq.height_px
        foot = r.image[acq.height_px :]
        y = acq.footer_px // 2
        row = np.r_[0, (foot[y] == 255).astype(int), 0]
        edges = np.flatnonzero(np.diff(row))
        bar = (edges[1::2] - edges[0::2]).max()  # longest run of white pixels = the scale bar (text strokes are a few px)
        expected = _scale_bar_nm(px, acq.width_px) / px
        assert abs(bar - expected) <= 3, (px, bar, expected)
