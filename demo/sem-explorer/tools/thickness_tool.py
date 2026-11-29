#!/usr/bin/env python3
"""Interactive apparent length / thickness tool for fracture-surface images (operator-confirmed edges).

  python tools/thickness_tool.py IMAGE.tif [--mode along|across] [--pixel-nm 13.87] [--operator NAME] [--out FILE.json] [--port 8765] [--no-browser]

Starts a local server (127.0.0.1 only) and opens the browser. Nothing is measured automatically: the tool proposes lines and candidate
edges, you confirm, remove or add edges, and it computes the distribution of the distances between the confirmed edges.
--mode along (default): lines parallel to the platelets, the intercept LENGTH (shorter than the platelets themselves);
--mode across: lines perpendicular to them, the apparent THICKNESS.
--mode grains: random points, each platelet marked tip to tip and side to side: its LENGTH and THICKNESS (IMAGE.grains.json); the shares by area and by number.
The record is saved next to the image as IMAGE.length.json or IMAGE.thickness.json (image hash, pixel size and its source, lines,
candidates, confirmed edges, operator, settings). Stop with Ctrl+C.
"""
from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from semexp.thickness_server import make_server  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--mode", choices=("along", "across", "grains"), default="along", help="along: intercept length along the platelets (default); across: thickness; grains: grain by grain, each platelet marked tip to tip")
    ap.add_argument("--pixel-nm", type=float, help="pixel size in nm (default: read from the file)")
    ap.add_argument("--operator", default="")
    ap.add_argument("--out", help="record file (default: IMAGE.thickness.json)")
    ap.add_argument("--crop-rows", type=int, help="keep only this many rows from the top (default: the databar is detected)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    srv, ses = make_server(a.image, port=a.port, pixel_nm=a.pixel_nm, operator=a.operator, out=a.out, crop_rows=a.crop_rows, mode=a.mode)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"{ses.path.name}: {ses.img.shape[1]} x {ses.img.shape[0]} px (databar cut at row {ses.crop_rows}), pixel size {ses.pixel_nm} nm ({ses.pixel_source}), mode: {ses.mode}")
    print(f"open {url}   (record: {ses.record_path})   Ctrl+C to stop")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
