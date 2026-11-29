import cv2

from semexp.baseline import LEGACY_SHA256, legacy_sha256, run_legacy
from semexp.synthetic import Acquisition, Microstructure, render


def test_the_legacy_copy_is_the_original():
    assert legacy_sha256() == LEGACY_SHA256


def test_legacy_runs_on_a_synthetic_image(tmp_path):
    acq = Acquisition(width_px=256, height_px=192, supersample=3)
    r = render(Microstructure(boundary_nm=20.0), acq)
    p = tmp_path / "s.png"
    cv2.imwrite(str(p), r.image)
    out = run_legacy(p, acq.pixel_nm)
    assert out["footer_detected"] and out["n_grains_raw"] > 0
