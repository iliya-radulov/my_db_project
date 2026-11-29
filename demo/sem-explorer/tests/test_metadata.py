import hashlib
from pathlib import Path

import numpy as np
import pytest
import tifffile

from semexp.metadata import LEGACY_DIR, read_metadata, zeiss_pixel_from_magnification

TESCAN_TEXT = (
    "[Main]\r\nHV=20.000e3\r\nWD=9.4297e-3\r\nDetector=SE\r\nMagnification=10.0000e3\r\n"
    "ImageStripSize=200\r\nPixelSizeX=27.031e-9\r\nPixelSizeY=27.031e-9\r\nSpotSize=91.2e-9\r\n"
)
FEI_TEXT = "[ImageDevice]\r\nSizeY=185.0\r\nRatioXY=1.333\r\n[Vector]\r\nMagnification=2000.0\r\nHighTension=15000.0\r\nFWD=16.267\r\n"


def _write(tmp_path, name, shape, dtype, extratags):
    p = tmp_path / name
    tifffile.imwrite(str(p), np.zeros(shape, dtype), extratags=extratags)
    return p


def test_tescan_pixel_size_is_read_from_the_embedded_header(tmp_path):
    blob = b"\x00\x01jp2-preview-bytes\x00" + TESCAN_TEXT.encode("latin1")
    p = _write(tmp_path, "t.tif", (96, 128), np.uint16, [(50431, "B", len(blob), blob, True)])
    m = read_metadata(p)
    assert m["format"] == "tescan" and m["kind"] == "read"
    assert abs(m["pixel_nm"] - 27.031) < 1e-9 and m["magnification"] == 10000.0
    assert abs(m["hv_kv"] - 20.0) < 1e-9 and abs(m["wd_mm"] - 9.4297) < 1e-9 and m["detector"] == "SE"


def test_fei_pixel_size_is_derived_from_display_size_and_magnification(tmp_path):
    for width, expect in ((1424, 86.6), (712, 173.2)):
        p = _write(tmp_path, f"f{width}.tif", (96, width), np.uint8, [(34680, "s", 0, FEI_TEXT, True)])
        m = read_metadata(p)
        assert m["format"] == "fei" and m["kind"] == "derived"
        assert abs(m["pixel_nm"] - expect) < 0.1, (width, m["pixel_nm"])
        assert m["magnification"] == 2000.0 and abs(m["hv_kv"] - 15.0) < 1e-9


def test_unknown_file_gives_no_pixel_size_and_says_so(tmp_path):
    p = _write(tmp_path, "u.tif", (64, 64), np.uint8, [])
    m = read_metadata(p)
    assert m["pixel_nm"] is None and m["format"] == "unknown" and m["notes"]


def test_zeiss_rule_reproduces_the_pixel_sizes_seen():
    for mag, px in ((50000, 5.547), (20000, 13.87), (5000, 55.47), (1000, 277.3), (2770, 100.1), (500, 554.7)):
        assert abs(zeiss_pixel_from_magnification(mag) - px) / px < 0.002, mag


def test_metadata_parsers_in_legacy_are_the_copied_originals():
    sums = {
        "sem_metadata_universal.py": "03b53e1412615ab44d544cc5336a59e8b2b2224eec45d92dc06c862264c460b6",
        "parse_sem_v2.py": "2ac4a7ec2830419b0ecc40fd12737205b952f80b22f79127270ffecac5f36f2d",
    }
    for name, sha in sums.items():
        assert hashlib.sha256((LEGACY_DIR / name).read_bytes()).hexdigest() == sha
