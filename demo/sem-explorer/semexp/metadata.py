"""
Pixel size and acquisition metadata read from the image file itself, for the instruments seen so far.

* **Zeiss**: the proprietary tags 34118/34119, decoded by the project's parser (copied unchanged in ``legacy/``). When that parser
  returns no pixel size (seen at 100x), the Zeiss rule that held for every other image seen is used and flagged as derived:
  pixel size = 277 300 nm / magnification (1024-pixel-wide image).
* **Tescan (VEGA3)**: the information of the ``-tif.hdr`` sidecar is **inside the TIFF** (private tag 50431, an INI-like text
  next to a JPEG 2000 preview): ``PixelSizeX`` is read directly (metres).
* **FEI/Philips-style ("Acc.V Spot Magn Det WD" databar)**: tag 34680 (``FEI_SFEG``) holds the magnification and the size of the
  display; the pixel size is derived: horizontal field width = ImageDevice.SizeY x RatioXY / Magnification, divided by the image
  width. On the images seen it agrees within about 2 % with the scale bar in the databar.
* Anything else: the project's sidecar parsers (JEOL ``.txt``, Tescan ``-tif.hdr``), else ``pixel_nm = None``: nothing is guessed.

``read_metadata`` never invents a number: the result says where the pixel size came from (``source``) and whether it was read
or derived (``kind``).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Optional

import tifffile

LEGACY_DIR = Path(__file__).resolve().parent.parent / "legacy"
ZEISS_FIELD_NM_X_MAG = 277_300.0   # nm: pixel size x magnification for 1024-pixel-wide Zeiss images (holds for all 16 resolved images seen)

_TESCAN_TAG = 50431
_FEI_TAG = 34680


def _legacy_universal():
    if str(LEGACY_DIR) not in sys.path:
        sys.path.insert(0, str(LEGACY_DIR))
    import sem_metadata_universal  # noqa: PLC0415

    return sem_metadata_universal


def zeiss_pixel_from_magnification(magnification: float) -> float:
    """Pixel size (nm) of a 1024-pixel-wide Zeiss image at the given magnification (derived, see the module docstring)."""
    return ZEISS_FIELD_NM_X_MAG / float(magnification)


def _num(text: str) -> Optional[float]:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _tescan_from_tag(blob: bytes) -> Optional[dict]:
    txt = blob.decode("latin1", errors="replace")
    kv = dict(re.findall(r"^[ \t]*([A-Za-z][A-Za-z0-9_]*)[ \t]*=[ \t]*([^\r\n]*)", txt, re.M))
    px_m = _num(kv.get("PixelSizeX"))
    if px_m is None or px_m <= 0:
        return None
    mag = _num(kv.get("Magnification"))
    hv = _num(kv.get("HV"))
    wd = _num(kv.get("WD"))
    return {
        "format": "tescan",
        "pixel_nm": px_m * 1e9,
        "magnification": mag,
        "hv_kv": None if hv is None else hv / 1e3,
        "wd_mm": None if wd is None else wd * 1e3,
        "detector": kv.get("Detector"),
        "source": f"TIFF tag {_TESCAN_TAG} (embedded Tescan header: PixelSizeX)",
        "kind": "read",
        "notes": [],
    }


def _fei_from_tag(value, width_px: int) -> Optional[dict]:
    d = value if isinstance(value, dict) else None
    if d is None:
        text = str(value)
        grab = lambda key: _num((re.search(rf"^\s*{key}\s*=\s*([^\r\n]+)", text, re.M) or [None, None])[1])
        size_y, ratio, mag = grab("SizeY"), grab("RatioXY"), grab("Magnification")
        hv, fwd = grab("HighTension"), grab("FWD")
    else:
        dev, vec = d.get("ImageDevice", {}), d.get("Vector", {})
        size_y, ratio, mag = dev.get("SizeY"), dev.get("RatioXY"), vec.get("Magnification")
        hv, fwd = vec.get("HighTension"), vec.get("FWD")
    if not (size_y and ratio and mag):
        return None
    hfw_mm = float(size_y) * float(ratio) / float(mag)
    return {
        "format": "fei",
        "pixel_nm": hfw_mm * 1e6 / width_px,
        "magnification": float(mag),
        "hv_kv": None if hv is None else float(hv) / 1e3,
        "wd_mm": None if fwd is None else float(fwd),
        "detector": None,
        "source": f"TIFF tag {_FEI_TAG} (FEI_SFEG): ImageDevice.SizeY x RatioXY / Magnification, divided by the image width",
        "kind": "derived",
        "notes": ["derived from the display size and the magnification; about 2 % below the pixel size from the databar scale bar on the images seen"],
    }


def read_metadata(path) -> dict:
    """{'format', 'pixel_nm', 'magnification', 'hv_kv', 'wd_mm', 'detector', 'source', 'kind' ('read' | 'derived' | None), 'notes'}"""
    path = Path(path)
    with tifffile.TiffFile(str(path)) as t:
        page = t.pages[0]
        width = int(page.shape[-1] if page.ndim == 2 or page.shape[-1] > 4 else page.shape[-2])
        tags = {tg.code: tg for tg in page.tags.values()}
        zeiss = 34118 in tags or 34119 in tags
        tescan_blob = bytes(tags[_TESCAN_TAG].value) if _TESCAN_TAG in tags else None
        fei_val = tags[_FEI_TAG].value if _FEI_TAG in tags else None
    out = {"format": "unknown", "pixel_nm": None, "magnification": None, "hv_kv": None, "wd_mm": None, "detector": None,
           "source": None, "kind": None, "notes": []}
    if zeiss:
        r = _legacy_universal().parse_sem_metadata_universal(str(path))
        out.update(format="zeiss", pixel_nm=r.get("pixel_size_nm"), magnification=r.get("magnification"), hv_kv=r.get("eht_kv"),
                   wd_mm=r.get("working_distance_mm"), detector=r.get("detector"), source="TIFF tag 34118/34119 (project parser)",
                   kind="read" if r.get("pixel_size_nm") else None)
        if out["pixel_nm"] is None and out["magnification"]:
            out.update(pixel_nm=zeiss_pixel_from_magnification(out["magnification"]), kind="derived",
                       source="derived: 277300 nm / magnification (the parser returned no pixel size)",
                       notes=["rule holds for the 16 Zeiss images with a pixel size in the file; not checked at 100x"])
        return out
    if tescan_blob is not None:
        r = _tescan_from_tag(tescan_blob)
        if r:
            return r
    if fei_val is not None:
        r = _fei_from_tag(fei_val, width)
        if r:
            return r
    r = _legacy_universal().parse_sem_metadata_universal(str(path))   # sidecar files (JEOL .txt, Tescan -tif.hdr)
    if r.get("format") not in (None, "unknown"):
        out.update(format=r["format"], pixel_nm=r.get("pixel_size_nm"), magnification=r.get("magnification"), hv_kv=r.get("eht_kv"),
                   wd_mm=r.get("working_distance_mm"), detector=r.get("detector"), source="sidecar file", kind="read" if r.get("pixel_size_nm") else None)
    else:
        out["notes"].append("no pixel size in the file and no sidecar found: the pixel size must be given by hand")
    return out
