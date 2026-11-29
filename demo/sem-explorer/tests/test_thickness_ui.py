import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import numpy as np
import pytest
import tifffile

from semexp.fracture_synth import render_fracture
from semexp.synthetic import Acquisition, Microstructure
from semexp.thickness_server import make_server

NODE_TEST = Path(__file__).resolve().parent / "ui_thickness_tool.cjs"


def _node_ready():
    if not shutil.which("node"):
        return None
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return root if root and (Path(root) / "playwright").exists() else None


def _image(tmp_path):
    ms = Microstructure(mean_grain_nm=700, aspect_ratio=5, orientation_deg=30, orientation_scatter_deg=8, size_spread=0.25, jitter=0.25, seed=21)
    r = render_fracture(ms, Acquisition(pixel_nm=13.87, width_px=640, height_px=480, supersample=3, noise=0.02, grain_level=0.5, psf_fwhm_nm=12.0, seed=22))
    a = np.vstack([r.micrograph, np.full((60, 640), 4, np.uint8)])          # a dark databar at the bottom
    p = tmp_path / "synthetic_fracture.tif"
    tifffile.imwrite(str(p), a)
    return p


def test_server_api_without_a_browser(tmp_path):
    import urllib.request

    p = _image(tmp_path)
    srv, ses = make_server(p, port=0, pixel_nm=13.87)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        def post(path, body):
            req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req).read())

        info = json.loads(urllib.request.urlopen(base + "/api/info").read())
        assert info["crop_rows"] == 480 and info["height"] == 480 and abs(info["pixel_nm"] - 13.87) < 1e-9 and info["axis_deg"] is not None
        assert abs(((info["axis_deg"] - 30 + 90) % 180) - 90) < 4
        png = urllib.request.urlopen(base + "/api/image.png").read()
        assert png[:4] == b"\x89PNG"
        lines = post("/api/lines", {"pixel_nm": 13.87, "axis_deg": info["axis_deg"], "n": 12, "length_nm": 1500, "seed": 1})["lines"]
        assert len(lines) == 12
        prof = post("/api/profile", {"p0": lines[0]["p0"], "p1": lines[0]["p1"], "pixel_nm": 13.87})
        assert len(prof["s_nm"]) == len(prof["values"]) > 20 and len(prof["cand_nm"]) >= 1
        bad = urllib.request.Request(base + "/api/profile", json.dumps({"p0": [1, 1]}).encode(), {"Content-Type": "application/json"})
        with pytest.raises(Exception):
            urllib.request.urlopen(bad)
    finally:
        srv.shutdown()


def test_browser_session_end_to_end(tmp_path):
    root = _node_ready()
    if not root:
        pytest.skip("node with a global playwright is not available")
    p = _image(tmp_path)
    srv, ses = make_server(p, port=0, pixel_nm=13.87)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/"
        r = subprocess.run(["node", str(NODE_TEST), url], capture_output=True, text=True, env={**os.environ, "NODE_PATH": root}, timeout=180)
        assert r.returncode == 0, r.stderr
        out = json.loads(r.stdout.strip().splitlines()[-1])
    finally:
        srv.shutdown()
    assert out["lines"] == 16 and out["errors"] == []
    assert "synthetic_fracture.tif" in out["file"] and out["pix"] == "13.87"
    assert out["summary"]["n_lines"] >= 10 and out["summary"]["n_chords"] > 20 and out["status"] in ("preliminary", "sufficient sample")
    assert out["removed"] == 1 and out["resumeShown"] is True and out["summary"]["review"]["n_unchanged"] >= 9 and out["summary"]["review"]["warning"]
    rec = json.loads(ses.record_path.read_text())
    assert rec["schema"] == "sem-thickness-record/1" and rec["operator"] == "tester" and rec["image"]["crop_rows"] == 480
    assert sum(1 for l in rec["lines"] if l["done"]) >= 10 and rec["pixel"]["kind"] == "given"
