#!/usr/bin/env python3
"""Write one synthetic micrograph (8-bit TIFF with databar footer) and its ground truth (JSON), and optionally a preview PNG.

  python tools/make_case.py --out case --grain 300 --pixel 11 --aspect 3 --orientation 20 --scatter 10
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tifffile  # noqa: E402

from semexp.synthetic import Acquisition, Microstructure, render, truth_summary  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output stem (writes STEM.tif and STEM.truth.json)")
    ap.add_argument("--grain", type=float, default=300.0, help="mean grain (equivalent circular diameter, nm)")
    ap.add_argument("--aspect", type=float, default=1.0)
    ap.add_argument("--orientation", type=float, default=0.0, help="mean long-axis direction, degrees from +x, y up")
    ap.add_argument("--scatter", type=float, default=0.0, help="per-grain orientation scatter (degrees)")
    ap.add_argument("--spread", type=float, default=0.15, help="lognormal sigma of the grain size weights")
    ap.add_argument("--jitter", type=float, default=0.2, help="seed jitter (lattice spacings); negative = Poisson seeds")
    ap.add_argument("--boundary", type=float, default=4.0, help="boundary-phase thickness (nm)")
    ap.add_argument("--pixel", type=float, default=11.0, help="pixel size (nm)")
    ap.add_argument("--contrast", type=float, default=1.0)
    ap.add_argument("--noise", type=float, default=0.04)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--target", type=float, default=300.0, help="target grain size for the share statistic (nm)")
    a = ap.parse_args()
    ms = Microstructure(a.grain, a.aspect, a.orientation, a.scatter, a.spread, None if a.jitter < 0 else a.jitter, a.boundary, a.seed)
    acq = Acquisition(pixel_nm=a.pixel, contrast=a.contrast, noise=a.noise, seed=a.seed + 1)
    r = render(ms, acq)
    out = Path(a.out)
    tifffile.imwrite(out.with_suffix(".tif"), r.image)
    truth = {"spec": r.spec, "boundary_fraction_rendered": r.boundary_fraction, "truth_complete_grains": truth_summary(r, target_nm=a.target)}
    out.with_suffix(".truth.json").write_text(json.dumps(truth, indent=1))
    print(f"wrote {out.with_suffix('.tif')} and {out.with_suffix('.truth.json')}")


if __name__ == "__main__":
    main()
