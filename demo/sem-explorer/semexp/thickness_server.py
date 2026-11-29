"""
Local server of the interactive thickness tool: it reads one image (TIFF, 8 or 16 bit), serves a browser page and does every
computation with ``semexp.thickness`` (the page only draws and collects the operator's decisions). It listens on 127.0.0.1 only and
writes only the record file next to the image (or ``--out``); nothing is uploaded anywhere.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import tifffile

from . import grains as gr
from . import thickness as th
from .fracture import FractureSettings, structure_tensor_orientation
from .metadata import read_metadata

UI_DIR = Path(__file__).resolve().parent / "thickness_ui"
GRAINS_UI_DIR = Path(__file__).resolve().parent / "grains_ui"
SESSION_MODES = th.MODES + ("grains",)
MAX_BODY = 5_000_000


def load_gray8(path) -> tuple:
    """(8-bit gray image without the databar, rows kept). 16 bit images are stretched between the 0.5 and 99.5 percentiles."""
    a = tifffile.imread(str(path))
    if a.ndim == 3:
        a = a[..., 0] if a.shape[-1] <= 4 else a[0]
    if a.dtype != np.uint8:
        a = a.astype(np.float64)
        lo, hi = np.percentile(a, (0.5, 99.5))
        a = np.clip((a - lo) / max(hi - lo, 1e-9) * 255.0, 0, 255).astype(np.uint8)
    keep = th.autocrop_databar(a)
    return a[:keep], keep


class Session:
    def __init__(self, image_path, pixel_nm: Optional[float] = None, operator: str = "", out: Optional[str] = None, crop_rows: Optional[int] = None,
                 mode: str = "along"):
        if mode not in SESSION_MODES:
            raise ValueError(f"mode must be one of {SESSION_MODES}")
        self.mode = mode
        self.path = Path(image_path)
        a8, keep = load_gray8(self.path)
        if crop_rows:
            a8, keep = a8[:crop_rows], crop_rows
        self.img, self.crop_rows = a8, keep
        md = read_metadata(self.path)
        self.metadata = md
        if pixel_nm:
            self.pixel_nm, self.pixel_source, self.pixel_kind = float(pixel_nm), "given on the command line", "given"
        else:
            self.pixel_nm, self.pixel_source, self.pixel_kind = md["pixel_nm"], md["source"], md["kind"]
        self.operator = operator
        self.record_path = Path(out) if out else self.path.with_suffix({"along": ".length.json", "across": ".thickness.json", "grains": ".grains.json"}[mode])
        self.sha256 = th.file_sha256(self.path)
        self.axis_deg: Optional[float] = None
        if self.pixel_nm:
            self.axis_deg = structure_tensor_orientation(self.img.astype(np.float32) / 255.0, self.pixel_nm, FractureSettings())["axis_deg"]
        self.lock = threading.Lock()

    def existing_record(self) -> Optional[dict]:
        if self.record_path.exists():
            try:
                r = json.loads(self.record_path.read_text())
                same = r.get("image", {}).get("sha256") == self.sha256 and r.get("mode", "across") == self.mode   # records of version 0.2 have no mode: across
                return r if same else None
            except (OSError, ValueError):
                return None
        return None

    def info(self) -> dict:
        h, w = self.img.shape
        return {"file": self.path.name, "width": w, "height": h, "crop_rows": self.crop_rows, "pixel_nm": self.pixel_nm, "pixel_source": self.pixel_source,
                "pixel_kind": self.pixel_kind, "format": self.metadata["format"], "axis_deg": self.axis_deg, "operator": self.operator,
                "record_path": str(self.record_path), "existing_record": self.existing_record(), "tool_version": th.TOOL_VERSION,
                "min_lines": th.MIN_LINES, "min_chords": th.MIN_CHORDS, "mode": self.mode,
                "mode_defaults": {m: th.mode_defaults(m, self.pixel_nm or 10.0) for m in th.MODES}, "grains_defaults": {"n_points": 100, "view_nm": 1500.0},
                "min_measured": gr.MIN_MEASURED, "skip_reasons": list(gr.SKIP_REASONS),
                "width_rule_along": {"nm": 25.0, "min_px": 1, "max_px": 7}}

    def png(self) -> bytes:
        ok, buf = cv2.imencode(".png", self.img)
        return buf.tobytes()


def make_handler(session: Session):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):   # quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200):
            self._send(code, json.dumps(obj).encode(), "application/json")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                page = (GRAINS_UI_DIR if session.mode == "grains" else UI_DIR) / "index.html"
                self._send(200, page.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/info":
                self._json(session.info())
            elif self.path == "/api/image.png":
                self._send(200, session.png(), "image/png")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n > MAX_BODY:
                    return self._json({"error": "request too large"}, 413)
                body = json.loads(self.rfile.read(n) or b"{}")
                if self.path == "/api/points" and session.mode == "grains":
                    pts = gr.sample_points(session.img.shape, float(body["pixel_nm"]), int(body.get("n", 100)), int(body.get("seed", 0)))
                    self._json({"points": pts})
                elif self.path == "/api/gsummary" and session.mode == "grains":
                    self._json({**gr.summarize(body["points"], float(body["pixel_nm"]), float(body.get("target_nm", 300))), "mode": "grains"})
                elif self.path == "/api/gsave" and session.mode == "grains":
                    with session.lock:
                        rec = gr.make_record(image_path=session.path, image_shape=session.img.shape, crop_rows=session.crop_rows, pixel_nm=float(body["pixel_nm"]),
                                             pixel_source=session.pixel_source, pixel_kind=session.pixel_kind, pixel_overridden=bool(body.get("pixel_overridden", False)),
                                             axis_deg_suggested=session.axis_deg, settings=body.get("settings", {}), points=body["points"],
                                             operator=str(body.get("operator", ""))[:80], target_nm=float(body.get("target_nm", 300)))
                        gr.save_record(rec, session.record_path)
                    self._json({"path": str(session.record_path), "summary": rec["summary"]})
                elif self.path == "/api/profile":
                    px = float(body["pixel_nm"])
                    s, v = th.sample_line(session.img, body["p0"], body["p1"], px, float(body.get("width_px", 7)))
                    pos, strength = th.candidate_edges(s, v, float(body.get("smooth_nm", 12)), float(body.get("prominence", 2)))
                    step = max(1, len(s) // 600)
                    self._json({"s_nm": s[::step].tolist(), "values": v[::step].tolist(), "cand_nm": pos.tolist(), "cand_strength": strength.tolist()})
                elif self.path == "/api/lines":
                    lines = th.sampling_lines(session.img.shape, float(body["pixel_nm"]), float(body["axis_deg"]), int(body.get("n", 16)),
                                              float(body.get("length_nm", th.mode_defaults(session.mode, body["pixel_nm"])["length_nm"])),
                                              int(body.get("seed", 0)), mode=session.mode)
                    self._json({"lines": lines})
                elif self.path == "/api/summary":
                    done = [l for l in body["lines"] if l.get("done")]
                    chords = [th.chords_from_edges(l.get("confirmed_nm", [])) for l in done]
                    px = float(body["pixel_nm"]) if body.get("pixel_nm") else None
                    lengths = [th.line_length_nm(l, px) for l in done] if px and all("p0" in l and "p1" in l for l in done) else None
                    self._json({**th.summarize(chords, float(body.get("target_nm", 300)), line_lengths_nm=lengths, pixel_nm=px), "mode": session.mode,
                                "review": th.review_stats(body["lines"])})
                elif self.path == "/api/save":
                    with session.lock:
                        rec = th.make_record(
                            image_path=session.path, image_shape=session.img.shape, crop_rows=session.crop_rows, pixel_nm=float(body["pixel_nm"]),
                            pixel_source=session.pixel_source, pixel_kind=session.pixel_kind, pixel_overridden=bool(body.get("pixel_overridden", False)),
                            axis_deg_suggested=session.axis_deg,
                            line_angle_note="sampling lines run " + ("parallel to" if session.mode == "along" else "perpendicular to") + " the suggested platelet axis",
                            settings=body.get("settings", {}), lines=body["lines"], operator=str(body.get("operator", ""))[:80], target_nm=float(body.get("target_nm", 300)),
                            mode=session.mode)
                        th.save_record(rec, session.record_path)
                    self._json({"path": str(session.record_path), "summary": rec["summary"]})
                else:
                    self._json({"error": "not found"}, 404)
            except (KeyError, ValueError, TypeError) as e:
                self._json({"error": f"bad request: {e}"}, 400)

    return Handler


def make_server(image_path, port: int = 0, **kw) -> tuple:
    """(server, session). port 0 picks a free port; bind to localhost only."""
    session = Session(image_path, **kw)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(session))
    return srv, session
