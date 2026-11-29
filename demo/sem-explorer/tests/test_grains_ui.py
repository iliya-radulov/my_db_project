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

NODE_TEST = Path(__file__).resolve().parent / "ui_grains_tool.cjs"


def _node_ready():
    if not shutil.which("node"):
        return None
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    return root if root and (Path(root) / "playwright").exists() else None


def _image(tmp_path):
    ms = Microstructure(mean_grain_nm=153.0, aspect_ratio=4.4, orientation_deg=30, orientation_scatter_deg=12, size_spread=0.25, jitter=0.25, seed=21)
    r = render_fracture(ms, Acquisition(pixel_nm=13.87, width_px=640, height_px=480, supersample=3, noise=0.02, grain_level=0.5, psf_fwhm_nm=12.0, seed=22))
    a = np.vstack([r.micrograph, np.full((60, 640), 4, np.uint8)])
    p = tmp_path / "synthetic_real_size.tif"
    tifffile.imwrite(str(p), a)
    return p


def test_grains_server_api(tmp_path):
    import urllib.request

    p = _image(tmp_path)
    srv, ses = make_server(p, port=0, pixel_nm=13.87, mode="grains")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        def post(path, body):
            req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req).read())

        assert ses.mode == "grains" and ses.record_path.name.endswith(".grains.json")
        info = json.loads(urllib.request.urlopen(base + "/api/info").read())
        assert info["mode"] == "grains" and info["min_measured"] == 60 and "cut by the frame" in info["skip_reasons"]
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "grain by grain" in page.lower() and "tips" in page
        pts = post("/api/points", {"pixel_nm": 13.87, "n": 80, "seed": 2})["points"]
        assert len(pts) == 80 and all(10 <= q["x"] <= 630 and 10 <= q["y"] <= 470 for q in pts)
        for q in pts[:70]:
            q.update(status="measured", length_ends=[[q["x"] - 11, q["y"]], [q["x"] + 11, q["y"]]], thickness_ends=[[q["x"], q["y"] - 3], [q["x"], q["y"] + 3]])
        for q in pts[70:75]:
            q.update(status="skipped", skip_reason="cut by the frame")
        s = post("/api/gsummary", {"points": pts, "pixel_nm": 13.87, "target_nm": 300})
        assert s["n_measured"] == 70 and s["n_skipped"] == 5 and s["status"] == "sufficient" and abs(s["median_length_area_nm"] - 22 * 13.87) < 1e-6
        assert s["share_by_area"] == 0.0 and "share_by_number_ci90" in s      # 22 px x 13.87 nm = 305 nm: every platelet is above the 300 nm target
        saved = post("/api/gsave", {"points": pts, "pixel_nm": 13.87, "settings": {"n": 80}, "operator": "t", "target_nm": 300})
        rec = json.loads(Path(saved["path"]).read_text())
        assert rec["mode"] == "grains" and rec["tool_version"] == "0.1.0" and len(rec["points"]) == 80 and rec["image"]["height"] == 480
    finally:
        srv.shutdown()
    # a line-mode record is not offered for resuming in a grains session, and the other way round
    srv, ses = make_server(p, port=0, pixel_nm=13.87, mode="along", out=str(tmp_path / "synthetic_real_size.grains.json"))
    assert ses.existing_record() is None
    srv.server_close()


@pytest.mark.skipif(_node_ready() is None, reason="node with a global playwright is not available")
def test_grains_page_end_to_end(tmp_path):
    root = _node_ready()
    p = _image(tmp_path)
    srv, ses = make_server(p, port=0, pixel_nm=13.87, mode="grains", operator="")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    try:
        r = subprocess.run(["node", str(NODE_TEST), url], capture_output=True, text=True, timeout=180, env={**os.environ, "NODE_PATH": root})
        assert r.returncode == 0, r.stderr + r.stdout
        out = json.loads(r.stdout.strip().splitlines()[-1])
    finally:
        srv.shutdown()
    assert out["errors"] == [] and "grain by grain" in out["title"].lower()
    s = out["summary"]
    assert s["n_measured"] == 15 and s["n_skipped"] == 2 and s["n_with_thickness"] == 14 and out["clicksAfterUndo"] == 0
    assert sorted(out["byKeys"]) == ["cut by the frame", "ends not visible"]
    assert s["median_length_area_nm"] > 0 and "share_by_area" in s and "by area" in out["statsText"]
    assert out["resumeShown"] and out["resumedPoints"] == 40 and out["resumedMeasured"] == 15
    rec = json.loads(ses.record_path.read_text())
    assert rec["mode"] == "grains" and rec["summary"]["n_measured"] == 15
