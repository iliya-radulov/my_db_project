"""Baseline: the existing grain analyzer (legacy/sem_grain_analyzer.py, copied unchanged from the main repository) run on a
synthetic image. The pixel size is passed in as the metadata would supply it. Only the settings of its default call are used."""
from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path

import numpy as np

from .stats import grain_stats

LEGACY_DIR = Path(__file__).resolve().parent.parent / "legacy"
LEGACY_FILE = LEGACY_DIR / "sem_grain_analyzer.py"
# SHA-256 of stage_two/tools/sem_grain_analyzer.py at commit bf5f4f4ae8162b8526e17536a2641b685ad33770 of the main repository
LEGACY_SHA256 = "6fd54bcf83404a36d2eff694e19cee52f3d2ff6bb39d7f8a79a6349d4b3743d1"


def legacy_sha256() -> str:
    return hashlib.sha256(LEGACY_FILE.read_bytes()).hexdigest()


def _module():
    if str(LEGACY_DIR) not in sys.path:
        sys.path.insert(0, str(LEGACY_DIR))
    import sem_grain_analyzer  # noqa: PLC0415

    return sem_grain_analyzer


def run_legacy(image_path: str | Path, pixel_nm: float, *, target_nm: float = 300.0, **kwargs) -> dict:
    """Run analyze_sem_grains (adaptive Canny + watershed, default settings) and summarise its grains with grain_stats.
    The legacy result has areas only (no axes, no orientation), and includes grains cut by the frame."""
    sga = _module()
    t0 = time.time()
    res = sga.analyze_sem_grains(str(image_path), sem_metadata={"pixel_size_nm": float(pixel_nm)}, **kwargs)
    areas_nm2 = np.asarray(res["grain_areas"], dtype=float) * 1e6 if res["calibrated"] else np.array([])
    stats = grain_stats(areas_nm2, target_nm=target_nm)
    return {
        "footer_detected": bool(res["footer_detected"]),
        "n_grains_raw": int(res["n_grains"]),
        "seconds": round(time.time() - t0, 2),
        "stats": stats,
    }
