import math

import numpy as np

from semexp.alignmap import AlignMapSettings, measure_aligned_area, orientation_field
from semexp.fracture_synth import render_fracture
from semexp.synthetic import Acquisition, Microstructure, _misaligned_domains, fine_labels, make_seeds

PX = 5.55


def _stripes(shape, angle_deg, period_px=30.0, noise=0.05, seed=0):
    """Stripes whose long direction makes angle_deg with +x (counter-clockwise, y up), grey values 0 to 1."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    a = math.radians(angle_deg)
    t = (xx * math.sin(a) + yy * math.cos(a)) / period_px          # distance along the normal (image coordinates, y down)
    img = 0.5 + 0.35 * np.sin(2 * math.pi * t) + noise * np.random.default_rng(seed).normal(size=shape)
    return np.clip(img * 255, 0, 255).astype(np.uint8)


def test_pure_stripes_are_aligned_and_the_axis_is_found():
    for ang in (0.0, 30.0, -50.0, 80.0):
        m = measure_aligned_area(_stripes((420, 640), ang), PX)
        assert m.status == "determined" and m.aligned_fraction > 0.97 and m.oriented_fraction > 0.97
        assert abs(((m.axis_deg - ang + 90) % 180) - 90) < 2.0 and m.display["alignment"] == "result"
        assert m.fractions_by_tolerance["10"] <= m.fractions_by_tolerance["20"] <= m.fractions_by_tolerance["30"]


def test_two_halves_in_different_directions_are_flagged_as_ambiguous():
    a, b = _stripes((420, 320), 20.0), _stripes((420, 320), 100.0, seed=1)
    m = measure_aligned_area(np.hstack([a, b]), PX)
    assert m.status == "low_confidence" and m.display["alignment"] == "hidden"
    assert 0.35 < m.aligned_fraction < 0.6 and m.second_fraction > 0.35 and "ambiguous" in m.reasons[0]


def test_a_small_rotated_region_does_not_drag_the_dominant_axis_away():
    img = _stripes((420, 640), 20.0)
    img[:, 480:] = _stripes((420, 160), 90.0, seed=2)               # a quarter of the area in another direction
    m = measure_aligned_area(img, PX)
    assert m.status == "determined" and abs(((m.axis_deg - 20.0 + 90) % 180) - 90) < 4.0
    assert 0.6 < m.aligned_fraction < 0.8


def test_an_isotropic_texture_has_no_common_direction_and_coarse_pixels_are_refused():
    from scipy import ndimage as ndi

    rng = np.random.default_rng(3)
    tex = ndi.gaussian_filter(rng.normal(size=(420, 640)), 4.0)                       # blobs of the platelet scale, no direction, good signal
    tex = 128 + 25 * tex / tex.std() + 1.5 * rng.normal(size=tex.shape)
    noise = np.clip(tex, 0, 255).astype(np.uint8)
    m = measure_aligned_area(noise, PX)
    assert m.status == "determined" and m.aligned_fraction < 0.1 and m.axis_deg is None and m.display["direction"] == "hidden"
    coarse = measure_aligned_area(_stripes((420, 640), 30.0), 27.03)
    assert coarse.status == "not_determined" and coarse.aligned_fraction is None and coarse.display["alignment"] == "hidden"


def test_orientation_field_keeps_the_conventions_of_the_global_analysis():
    from semexp.fracture import FractureSettings, structure_tensor_orientation

    img = _stripes((420, 640), 35.0)
    f = orientation_field(img, PX, AlignMapSettings())
    g = structure_tensor_orientation(img.astype(np.float32) / 255.0, PX, FractureSettings())
    z = (f["energy"] * np.exp(2j * f["theta"])).sum()
    assert abs(((math.degrees(0.5 * np.angle(z)) - g["axis_deg"] + 90) % 180) - 90) < 1.0


def _ms(**kw):
    base = dict(mean_grain_nm=153.0, aspect_ratio=4.4, orientation_deg=20.0, orientation_scatter_deg=12.0, size_spread=0.25, jitter=0.25, seed=5)
    base.update(kw)
    return Microstructure(**base)


def test_misaligned_domains_are_off_by_default_frame_independent_and_leave_the_tessellation_alone():
    s0, s1 = make_seeds(_ms(), 6000.0, 4000.0), make_seeds(_ms(misaligned_area_fraction=0.5), 6000.0, 4000.0)
    assert s0.misaligned is None and s1.misaligned is not None and 0.0 < s1.misaligned.mean() < 1.0
    big = make_seeds(_ms(misaligned_area_fraction=0.5), 40000.0, 28000.0)             # many domains: the realised share is close to the nominal one
    assert 0.2 < big.misaligned.mean() < 0.6        # a Boolean model of overlapping ellipses covers 1 - exp(-0.5) = 0.39 on average, with a seed-to-seed spread of about 0.3 to 0.5
    assert np.array_equal(s0.xy, s1.xy) and np.array_equal(s0.w2, s1.w2)
    ms = _ms(misaligned_area_fraction=0.5)
    small, large = _misaligned_domains(ms, 6000.0, 4000.0), _misaligned_domains(ms, 15000.0, 10000.0)
    assert small is not None and len(large) >= len(small) and all(any(np.allclose(r, q) for q in large) for r in small)


def test_random_and_rotated_domains_set_the_platelet_directions():
    base, rnd = make_seeds(_ms(), 8000.0, 6000.0), make_seeds(_ms(misaligned_area_fraction=0.5, misaligned_mode="random"), 8000.0, 6000.0)
    rot = make_seeds(_ms(misaligned_area_fraction=0.5, misaligned_mode="rotated", misaligned_rotation_deg=60.0), 8000.0, 6000.0)
    inside = rnd.misaligned
    assert np.array_equal(base.cos[~inside], rnd.cos[~inside])                      # outside the domains nothing changes
    th_rnd = np.arctan2(rnd.sin, rnd.cos)[inside] % math.pi
    assert abs(th_rnd.mean() - math.pi / 2) < 0.2 and th_rnd.std() > 0.7             # about uniform on 0..pi
    th_rot = (np.degrees(np.arctan2(rot.sin, rot.cos))[rot.misaligned] - 80.0 + 90) % 180 - 90
    assert abs(th_rot.mean()) < 6.0 and th_rot.std() < 20.0                          # 20 + 60 degrees, scatter 12


def test_truth_of_the_aligned_area_fraction_is_consistent_with_the_label_map():
    acq = Acquisition(pixel_nm=13.87, width_px=384, height_px=256, supersample=2, noise=0.02, grain_level=0.5, psf_fwhm_nm=12.0, seed=2)
    r0 = render_fracture(_ms(), acq)
    assert r0.truth["aligned_area_fraction"] == 1.0
    r1 = render_fracture(_ms(misaligned_area_fraction=0.6, misaligned_mode="random"), acq)
    t = r1.truth["aligned_area_fraction"]
    assert 0.0 < t < 1.0 and r1.misaligned_label is not None and abs((1 - r1.misaligned_label[r1.labels].mean()) - t) < 1e-12
    seeds = make_seeds(_ms(misaligned_area_fraction=0.6), 384 * 13.87, 256 * 13.87)
    lab, ids = fine_labels(seeds, 384, 256, 13.87, 2, return_seed_ids=True)
    assert len(ids) == lab.max() + 1 and ids.max() < len(seeds.xy)


def test_signal_to_noise_guard_refuses_images_whose_texture_is_as_weak_as_their_noise():
    from semexp.alignmap import signal_to_noise

    strong = _stripes((420, 640), 30.0, noise=0.02)
    weak = np.clip(128 + 0.8 * (_stripes((420, 640), 30.0, noise=0.0).astype(float) - 128) + 8.0 * np.random.default_rng(4).normal(size=(420, 640)), 0, 255).astype(np.uint8)
    flat_noise = np.clip(128 + 8.0 * np.random.default_rng(5).normal(size=(420, 640)), 0, 255).astype(np.uint8)
    assert signal_to_noise(strong, PX) > 5.0 > signal_to_noise(weak, PX) > signal_to_noise(flat_noise, PX)
    ok = measure_aligned_area(strong, PX)
    assert ok.status == "determined" and ok.signal_to_noise > 5.0
    refused = measure_aligned_area(flat_noise, PX)
    assert refused.status == "not_determined" and refused.aligned_fraction is None and refused.display["alignment"] == "hidden" and "noise" in refused.reasons[0]
    off = measure_aligned_area(flat_noise, PX, AlignMapSettings(min_signal_to_noise=0.0))
    assert off.status == "determined"                       # the guard can be switched off: the old behaviour (a noise image has no common direction)


# ---- generator additions for the region map: equiaxed domains and smooth blocks, with the four-class truth -------------------------------------

def test_equiaxed_domains_replace_the_platelets_by_isotropic_cells_of_the_requested_size():
    ms = _ms(misaligned_area_fraction=0.5, misaligned_mode="equiaxed", equiaxed_grain_nm=300.0, seed=6)
    s = make_seeds(ms, 12000.0, 8000.0)
    inside = s.misaligned
    assert inside is not None and inside.any() and np.ndim(s.su) == 1 and np.all(s.su[inside] == 1.0) and np.all(s.sv[inside] == 1.0)
    assert np.all(s.su[~inside] > 1.5)                                              # the platelets keep their stretched metric
    lab, ids = fine_labels(s, 600, 400, 20.0, 2, return_seed_ids=True)
    assert 0.2 < inside[ids][lab].mean() < 0.8                                       # area share of the domains (the seed share is smaller: the cells are larger)
    from semexp.regions import grain_table
    t = grain_table(lab, 10.0)
    flagged = inside[ids]
    ar = (t["major_nm"] / np.maximum(t["minor_nm"], 1e-9))[~t["touches_border"]]
    fl = flagged[~t["touches_border"]]
    assert np.median(ar[fl]) < 1.8 < np.median(ar[~fl])                              # equiaxed cells are round, platelets are elongated
    eqd = np.sqrt(4 * t["area_nm2"][~t["touches_border"]][fl] / math.pi)
    assert 200.0 < np.median(eqd) < 380.0
    plain = make_seeds(_ms(misaligned_area_fraction=0.5, misaligned_mode="equiaxed"), 12000.0, 8000.0)         # default size: the cell area of the platelets
    assert plain.misaligned is not None


def test_smooth_blocks_are_off_by_default_frame_independent_and_do_not_move_the_other_seeds():
    s0, s1 = make_seeds(_ms(), 8000.0, 6000.0), make_seeds(_ms(block_area_fraction=0.3), 8000.0, 6000.0)
    assert s0.blocks is None and s1.blocks is not None and len(s1.blocks) >= 1
    assert np.array_equal(s0.xy, s1.xy) and np.array_equal(s0.cos, s1.cos)
    large = make_seeds(_ms(block_area_fraction=0.3), 20000.0, 14000.0)
    assert all(any(np.allclose(r, q) for q in large.blocks) for r in s1.blocks)       # the same blocks on a larger frame


def test_region_truth_has_four_classes_that_cover_the_frame_and_blocks_are_flat():
    acq = Acquisition(pixel_nm=13.87, width_px=384, height_px=256, supersample=2, noise=0.0, noise_corr_px=0.0, grain_level=0.5, psf_fwhm_nm=12.0, seed=2)
    r = render_fracture(_ms(misaligned_area_fraction=0.4, misaligned_mode="equiaxed", equiaxed_grain_nm=300.0, block_area_fraction=0.25), acq)
    sh = r.truth["population_shares"]
    assert set(sh) == {"aligned_population", "rotated_population", "isotropic", "no_texture"} and abs(sum(sh.values()) - 1.0) < 1e-9
    assert sh["isotropic"] > 0.02 and sh["no_texture"] > 0.02 and sh["rotated_population"] == 0.0
    ss = acq.supersample
    cls = r.region_class_label[r.labels][ss // 2::ss, ss // 2::ss]
    h, w = r.micrograph.shape
    blk = cls[:h, :w] == 3
    from scipy import ndimage as ndi
    inner = ndi.binary_erosion(blk, iterations=6)
    a = r.micrograph.astype(float)
    detail = a - ndi.gaussian_filter(a, 3.0)                                          # platelet-scale detail (shading is slow, noise is off)
    assert inner.any() and detail[inner].std() < 0.3 * detail[ndi.binary_erosion(~blk, iterations=6)].std()
    r0 = render_fracture(_ms(), acq)
    assert r0.truth["population_shares"]["aligned_population"] == 1.0 and r0.truth["population_shares"]["no_texture"] == 0.0
    rr = render_fracture(_ms(misaligned_area_fraction=0.5, misaligned_mode="rotated", misaligned_rotation_deg=60.0), acq)
    assert rr.truth["population_shares"]["rotated_population"] > 0.05 and rr.truth["population_shares"]["isotropic"] == 0.0


# ---- region map: aligned / other direction / isotropic / no texture --------------------------------------------------------------------------

def _blobs(shape, seed, sigma=4.0, amp=25.0):
    from scipy import ndimage as ndi

    rng = np.random.default_rng(seed)
    tex = ndi.gaussian_filter(rng.normal(size=shape), sigma)
    return 128 + amp * tex / tex.std() + 1.5 * rng.normal(size=shape)


def _flat(shape, seed, noise=1.5):
    return 128 + noise * np.random.default_rng(seed).normal(size=shape)


def test_region_map_shares_add_up_and_pure_stripes_are_aligned():
    from semexp.alignmap import classify_regions

    m = classify_regions(_stripes((420, 640), 25.0, noise=0.02), PX)
    assert m.status == "determined" and abs(sum(m.shares.values()) - 1.0) < 1e-9
    assert m.shares["aligned"] > 0.97 and m.shares["no_texture"] < 0.02 and abs(((m.axis_deg - 25.0 + 90) % 180) - 90) < 2.0


def test_region_map_finds_smooth_isotropic_and_rotated_parts():
    from semexp.alignmap import classify_regions

    h, w = 420, 960
    img = np.zeros((h, w))
    img[:, :320] = _stripes((h, 320), 20.0, noise=0.02)                                   # aligned third
    img[:, 320:640] = np.clip(_blobs((h, 320), 1, sigma=2.5, amp=70.0), 0, 255)           # isotropic texture of a comparable energy in the platelet band
    img[:, 640:] = _flat((h, 320), 2)                                                      # smooth third
    m = classify_regions(np.clip(img, 0, 255).astype(np.uint8), PX)
    assert m.status == "determined"
    for k in ("aligned", "isotropic", "no_texture"):
        assert abs(m.shares[k] - 1.0 / 3.0) < 0.08, (k, m.shares)
    assert m.shares["other_direction"] < 0.05
    rot = np.hstack([_stripes((h, 600), 20.0, noise=0.02), _stripes((h, 360), 100.0, noise=0.02, seed=3)])
    r = classify_regions(rot, PX)
    assert r.status == "determined" and abs(r.shares["aligned"] - 0.625) < 0.08 and abs(r.shares["other_direction"] - 0.375) < 0.08


def test_region_map_flags_two_equal_directions_and_refuses_noise_and_coarse_pixels():
    from semexp.alignmap import classify_regions

    two = classify_regions(np.hstack([_stripes((420, 320), 20.0), _stripes((420, 320), 100.0, seed=1)]), PX)
    assert two.status == "low_confidence" and two.display["alignment"] == "hidden" and "ambiguous" in two.reasons[-1]
    noise = classify_regions(np.clip(_flat((420, 640), 5, noise=8.0), 0, 255).astype(np.uint8), PX)
    assert noise.status == "not_determined" and noise.shares is None and "noise" in noise.reasons[0]
    coarse = classify_regions(_stripes((420, 640), 30.0), 27.03)
    assert coarse.status == "not_determined" and coarse.shares is None
    assert classify_regions(_stripes((420, 640), 30.0), PX, return_maps=True)[1]["valid"].any()


def test_region_map_on_synthetic_fracture_image_matches_the_truth_roughly():
    from semexp.alignmap import classify_regions

    acq = Acquisition(pixel_nm=13.87, width_px=768, height_px=512, supersample=3, noise=0.02, noise_corr_px=0.6, grain_level=0.5, psf_fwhm_nm=12.0, shading=0.05, seed=11)
    r = render_fracture(_ms(misaligned_area_fraction=0.5, misaligned_mode="equiaxed", equiaxed_grain_nm=300.0, block_area_fraction=0.2, seed=1902), acq)
    m = classify_regions(r.micrograph, 13.87)
    t = r.truth["population_shares"]
    assert m.status == "determined"
    assert abs(m.shares["aligned"] - t["aligned_population"]) < 0.15 and abs(m.shares["isotropic"] - t["isotropic"]) < 0.15 and abs(m.shares["no_texture"] - t["no_texture"]) < 0.15


# ---- region map, version 2: noise estimate on clean images, non-lamellar share -----------------------------------------------------------------

def test_noise_model_reads_white_noise_and_does_not_saturate_on_clean_textured_images():
    from semexp.alignmap import noise_model

    for sigma in (3.0, 8.0):
        s, c, method = noise_model(_flat((420, 640), 7, noise=sigma))
        assert abs(s - sigma) < 0.2 * sigma and c < 0.3 and method == "lag"
    clean = _stripes((420, 640), 25.0, noise=0.004)                        # noise of about 1 grey level against a texture of tens of grey levels
    s, c, method = noise_model(clean.astype(float))
    assert s < 3.0 and method in ("lag", "second_difference")              # version 1 returned 50 or more grey levels here
    from scipy import ndimage as ndi
    smooth = np.clip(ndi.gaussian_filter(np.random.default_rng(2).normal(size=(420, 640)), 5.0) * 600 + 128 + np.random.default_rng(3).normal(size=(420, 640)), 0, 255)
    s2, c2, m2 = noise_model(smooth)                                        # smooth texture, white noise of 1 grey level
    assert s2 < 3.0


def test_clean_images_are_not_refused_and_report_a_large_signal_to_noise():
    from semexp.alignmap import classify_regions

    m = classify_regions(_stripes((420, 640), 25.0, noise=0.004), PX)
    assert m.status == "determined" and m.signal_to_noise > 10.0 and m.noise["sigma"] < 3.0
    assert m.shares["aligned"] > 0.97


def test_non_lamellar_is_isotropic_plus_no_texture_and_missing_when_refused():
    from semexp.alignmap import classify_regions

    h, w = 420, 960
    img = np.zeros((h, w))
    img[:, :480] = _stripes((h, 480), 20.0, noise=0.02)
    img[:, 480:] = _flat((h, 480), 2)
    m = classify_regions(np.clip(img, 0, 255).astype(np.uint8), PX)
    assert m.status == "determined" and abs(m.non_lamellar - (m.shares["isotropic"] + m.shares["no_texture"])) < 1e-12 and 0.4 < m.non_lamellar < 0.6
    r = classify_regions(_stripes((420, 640), 30.0), 27.03)
    assert r.non_lamellar is None


# ---- orientation scatter inside the lamellar areas ------------------------------------------------------------------------------------------

def test_lamellar_scatter_is_small_for_parallel_stripes_larger_for_spread_directions_and_missing_for_granular_images():
    from semexp.alignmap import classify_regions

    pure = classify_regions(_stripes((420, 640), 25.0, noise=0.02), PX)
    assert pure.status == "determined" and pure.lamellar_scatter_deg < 3.0 and pure.lamellar_fraction > 0.9
    spread = classify_regions(np.hstack([_stripes((420, 320), 10.0, noise=0.02), _stripes((420, 320), 40.0, noise=0.02, seed=1)]), PX)
    assert spread.lamellar_scatter_deg > 3 * pure.lamellar_scatter_deg + 3.0                        # two directions 30 deg apart: a scatter of about 20 deg around either axis
    granular = classify_regions(np.clip(_blobs((420, 640), 5, sigma=2.5, amp=70.0), 0, 255).astype(np.uint8), PX)
    assert granular.status == "determined" and granular.lamellar_scatter_deg is None and granular.lamellar_fraction is None


def test_lamellar_scatter_is_missing_when_not_determined():
    from semexp.alignmap import classify_regions

    assert classify_regions(_stripes((420, 640), 30.0), 27.03).lamellar_scatter_deg is None
