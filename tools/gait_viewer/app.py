"""Gait viewer: a local development page to upload a walking video and inspect
what the gait engine produces (skeleton, quality checks, metrics, gait events).

This is a DEVELOPER TOOL, not the product: no login, no database, one user,
bound to 127.0.0.1 only. The family-facing API is Milestone 5 and the app is
Milestone 6.

Uploaded videos are kept in a temporary folder only so the page can play them
back with the skeleton overlay; they are deleted with the "Delete video"
button or when the server stops.

"Latest device recording" replays the newest ESP32 burst the backend received
(its upload folder, GAITSAFE_UPLOAD_DIR, default backend/instance/uploads), with
the skeleton and results. The backend deletes bursts after analysis unless it
runs with FRAME_RETENTION_HOURS > 0 (development only).

Computer-camera recordings can also be SENT TO THE BACKEND as camera sessions (the same protocol
as the ESP32, docs/api.md), so they are stored and analysed there like any device walk. Set
GAITSAFE_DEVICE_KEY (the key of a camera registered on the backend) and optionally GAITSAFE_SERVER
(default http://127.0.0.1:5000). Without a key nothing is sent.

    # from the project folder
    python tools/gait_viewer/app.py          # then open http://127.0.0.1:5050
"""
from __future__ import annotations

import atexit
import ipaddress
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import numpy as np
from flask import Flask, Response, abort, jsonify, request, send_file, send_from_directory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gait_engine"))

from gait_engine.config import EngineConfig  # noqa: E402
from gait_engine.pipeline import analyse_detailed, measure_for_view  # noqa: E402
from gait_engine.views import assess_view  # noqa: E402
from gait_engine.schemas import DataOrigin, SubjectInfo  # noqa: E402
from gait_engine.video_input import open_frame_burst, open_video  # noqa: E402

ALLOWED = {".mp4", ".mov", ".avi", ".webm", ".ogv", ".mkv"}
DEVICE_KEY = os.environ.get("GAITSAFE_DEVICE_KEY", "").strip()
SERVER = os.environ.get("GAITSAFE_SERVER", "http://127.0.0.1:5000").rstrip("/")
MAX_UPLOAD_MB = 200

KEEP_DIR = os.environ.get("GAITSAFE_KEEP_DIR", "").strip()   # set: recordings are kept there (dev data collection)
UPLOADS = Path(KEEP_DIR).resolve() if KEEP_DIR else Path(tempfile.mkdtemp(prefix="gaitsafe_viewer_"))
UPLOADS.mkdir(parents=True, exist_ok=True)
DEVICE_UPLOADS = Path(os.environ.get("GAITSAFE_UPLOAD_DIR", ROOT / "backend" / "instance" / "uploads"))
if not KEEP_DIR:
    atexit.register(shutil.rmtree, UPLOADS, ignore_errors=True)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
CONFIG = EngineConfig.from_env()
_busy = threading.Lock()   # one analysis at a time: the pose model is CPU-heavy


@app.get("/")
def index():
    return send_from_directory(Path(__file__).parent, "index.html")


def _board_key() -> str:
    """The board's device key: GAITSAFE_BOARD_KEY, else firmware/gaitsafe_cam/include/secrets.h (git-ignored)."""
    key = os.environ.get("GAITSAFE_BOARD_KEY", "").strip()
    if key:
        return key
    secrets = ROOT / "firmware" / "gaitsafe_cam" / "include" / "secrets.h"
    found = re.search(r'#define\s+DEVICE_KEY\s+"([^"]+)"', secrets.read_text(encoding="utf-8")) if secrets.is_file() else None
    return found.group(1) if found else ""


def _board_ip():
    """(address, None) of a LAN board from ?ip=, or (None, error response)."""
    try:
        ip = ipaddress.ip_address(request.args.get("ip", "").strip())
    except ValueError:
        return None, _error("bad_ip", "板子地址不对，例如 192.168.1.20", 400)
    if not ip.is_private or ip.is_loopback:
        return None, _error("bad_ip", "只能连接局域网里的板子", 400)
    return ip, None


@app.get("/api/board/frame")
def api_board_frame():
    """One live JPEG from the board's preview (ENABLE_PREVIEW), through this server."""
    ip, error = _board_ip()
    if error:
        return error
    try:
        with urllib.request.urlopen(f"http://{ip}/jpg", timeout=4) as r:
            return Response(r.read(), mimetype="image/jpeg", headers={"Cache-Control": "no-store"})
    except urllib.error.HTTPError as e:
        if e.code == 503:
            return _error("recording", "板子正在录制", 503)
        return _error("board_refused", f"板子没有画面（{e.code}），确认固件开了预览", 502)
    except OSError:
        return _error("board_unreachable", "连不上板子，检查地址和 Wi-Fi", 502)


@app.route("/api/board/detect", methods=["GET", "POST"])
def api_board_detect():
    """The ESP32's detection switch, through this server (the board sends no CORS headers). LAN boards only."""
    ip, error = _board_ip()
    if error:
        return error
    key = _board_key()
    if not key:
        return _error("no_key", "找不到板子的设备密钥（firmware/gaitsafe_cam/include/secrets.h）", 400)
    url = f"http://{ip}/detect"
    if request.method == "POST":
        if request.args.get("on") not in ("0", "1"):
            return _error("bad_value", "on 必须是 0 或 1", 400)
        url += f"?on={request.args['on']}"
    req = urllib.request.Request(url, method=request.method, data=b"" if request.method == "POST" else None,
                                 headers={"X-Device-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=4) as r:
            return jsonify(json.loads(r.read()))
    except urllib.error.HTTPError as e:
        return _error("board_refused", f"板子拒绝了请求（{e.code}）", 502)
    except OSError:
        return _error("board_unreachable", "连不上板子，检查地址和 Wi-Fi", 502)


@app.post("/api/analyse")
def api_analyse():
    upload = request.files.get("video")
    if upload is None or not upload.filename:
        return _error("no_file", "Choose a video file to upload.", 400)
    suffix = Path(upload.filename).suffix.lower()
    if suffix not in ALLOWED:
        return _error("unsupported_type", f"Allowed types: {', '.join(sorted(ALLOWED))}", 400)
    try:
        origin = DataOrigin(request.form.get("origin", DataOrigin.LOCAL_VIDEO.value))
    except ValueError:
        return _error("invalid_origin", "origin must be one of: " + ", ".join(o.value for o in DataOrigin), 400)
    diagnostic = request.form.get("diagnostic") == "1"
    try:
        subject = _subject(request.form.get("height_cm", ""), request.form.get("camera_vfov_deg", ""))
    except ValueError as exc:
        return _error("invalid_subject", str(exc), 400)

    video_id = uuid.uuid4().hex
    path = UPLOADS / f"{video_id}{suffix}"
    upload.save(path)

    if not _busy.acquire(blocking=False):
        path.unlink(missing_ok=True)
        return _error("busy", "Another video is being analysed. Try again when it finishes.", 409)
    try:
        detail = analyse_detailed(lambda: open_video(path, CONFIG.limits), origin, CONFIG, subject)
        seq = detail.check.pose
        measurement = detail.measurement
        diagnostic_metrics = None
        if diagnostic and measurement is None and seq is not None and any(f.has_pose for f in seq.frames):
            # Developer view only: measurements of a recording that FAILED quality checks.
            measurement = measure_for_view(seq, detail.result.quality.view, CONFIG, subject)
            diagnostic_metrics = {k: _measurement(v) for k, v in measurement.metrics.items()}
            diagnostic_metrics["_cycles"] = measurement.cycles_detected
            diagnostic_metrics["_warnings"] = measurement.warnings
    finally:
        _busy.release()

    return jsonify(_payload(detail, measurement, diagnostic_metrics, video_id, upload.filename,
                            f"/video/{video_id}{suffix}"))


def _payload(detail, measurement, diagnostic_metrics, video_id, filename, video_url, frame_times=None):
    """What the page shows. `frame_times` replaces the pose times when the video is played
    at a constant rate (device bursts are re-encoded), so the skeleton stays in sync."""
    seq = detail.check.pose
    payload = {
        "id": video_id,
        "filename": filename,
        "video_url": video_url,
        "result": detail.result.to_dict(),
        "diagnostic_metrics": diagnostic_metrics,
        "view": None,
        "pose": None,
        "events": None,
    }
    if seq is not None:
        posed = [f.landmarks for f in seq.frames if f.has_pose]
        if posed:
            v = assess_view(seq, np.stack(posed), CONFIG.quality)
            payload["view"] = {
                "view": v.view,
                "deviation_deg": round(v.side_deviation_deg, 1),
                "travel_body_heights": round(v.side_travel_body_heights, 2),
                "front_walk_s": round(v.front_walk_s, 1),
                "segments": [[seq.frames[g.start].timestamp_ms / 1000, seq.frames[g.end - 1].timestamp_ms / 1000,
                              g.direction] for g in v.segments],
            }
        payload["pose"] = {
            "fps": seq.source.fps,
            "width": seq.source.width,
            "height": seq.source.height,
            "frames": [
                {"t": f.timestamp_ms / 1000 if frame_times is None else frame_times[i], "people": f.people,
                 "lm": None if f.landmarks is None else np.round(f.landmarks[:, [0, 1, 3]], 4).tolist()}
                for i, f in enumerate(seq.frames)
            ],
        }
        if measurement is not None and measurement.events:
            payload["events"] = {
                key: [float(e["time"]) for e in measurement.events.get(key, []) if "time" in e]
                for key in ("left_hs", "right_hs", "left_to", "right_to")
            }
            if frame_times is not None:          # events are in capture time; map to playback time
                cap = [f.timestamp_ms / 1000 for f in seq.frames]
                payload["events"] = {k: [float(np.interp(t, cap, frame_times)) for t in v]
                                     for k, v in payload["events"].items()}
    return payload


def _burst_frames(folder: Path) -> list[tuple[int, bytes]]:
    import importlib.util
    spec = importlib.util.spec_from_file_location("gaitsafe_burst_format", ROOT / "backend" / "app" / "burst_format.py")
    fmt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fmt)
    frames = []
    for chunk in sorted(folder.glob("*.pgb")):
        frames += fmt.parse(chunk.read_bytes(), 10_000, 2_000_000)
    return frames


SETTLE_S = 5.0   # a burst still being uploaded changes; wait until it has been quiet this long


def _latest_burst() -> Path | None:
    """Newest burst whose upload has finished (no chunk written for SETTLE_S seconds)."""
    import time
    if not DEVICE_UPLOADS.is_dir():
        return None
    now = time.time()
    bursts = []
    for d in DEVICE_UPLOADS.glob("*_burst"):
        chunks = list(d.glob("*.pgb")) if d.is_dir() else []
        if chunks:
            last = max(c.stat().st_mtime for c in chunks)
            if now - last >= SETTLE_S:
                bursts.append((last, d))
    return max(bursts)[1] if bursts else None


def _analyse_frames(frames, video_id, label, origin, subject):
    """Shared by device bursts and webcam captures: re-encode for playback, analyse, build the payload."""
    import cv2
    if len(frames) < 2:
        return _error("too_few_frames", "The recording has fewer than 2 frames.", 422)
    span = (frames[-1][0] - frames[0][0]) / 1000
    fps = (len(frames) - 1) / span if span > 0 else 10.0
    out = UPLOADS / f"{video_id}.webm"
    if not out.exists():                         # WebM / VP8 at the mean frame rate, for the browser
        first = cv2.imdecode(np.frombuffer(frames[0][1], np.uint8), cv2.IMREAD_COLOR)
        h, w = first.shape[:2]
        writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"VP80"), fps, (w, h))
        for _, jpg in frames:
            img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                writer.write(img)
        writer.release()
    if not _busy.acquire(blocking=False):
        return _error("busy", "Another video is being analysed. Try again when it finishes.", 409)
    try:
        detail = analyse_detailed(lambda: open_frame_burst(frames, CONFIG.limits, name=label), origin, CONFIG, subject)
        seq, measurement, diagnostic_metrics = detail.check.pose, detail.measurement, None
        if measurement is None and seq is not None and any(f.has_pose for f in seq.frames):
            # quality failed: still show what the engine would measure, clearly marked as diagnostic
            measurement = measure_for_view(seq, detail.result.quality.view, CONFIG, subject)
            diagnostic_metrics = {k: _measurement(v) for k, v in measurement.metrics.items()}
            diagnostic_metrics["_cycles"] = measurement.cycles_detected
            diagnostic_metrics["_warnings"] = measurement.warnings
    finally:
        _busy.release()
    times = [i / fps for i in range(len(seq.frames))] if seq is not None else None
    payload = _payload(detail, measurement, diagnostic_metrics, video_id, label, f"/video/{video_id}.webm", times)
    payload.update({"new": True, "device": {"frames": len(frames), "fps": round(fps, 2), "seconds": round(span, 1)}})
    return jsonify(payload)


@app.get("/api/device/latest")
def device_latest():
    """Analyse and replay the newest device burst. ?after=<id> returns {"new": false} if nothing newer."""
    burst = _latest_burst()
    if burst is None:
        return _error("no_device_recording",
                      f"No device recording in {DEVICE_UPLOADS}. Start the backend with FRAME_RETENTION_HOURS=24 "
                      "so it keeps the frames, then walk past the camera.", 404)
    session_id = burst.name.removesuffix("_burst")
    frames = _burst_frames(burst)
    video_id = f"{session_id}_{len(frames)}"           # changes if more chunks arrive
    if request.args.get("after") == video_id:
        return jsonify({"new": False, "id": video_id})
    try:
        subject = _subject(request.args.get("height_cm", ""), request.args.get("camera_vfov_deg", ""))
    except ValueError as exc:
        return _error("invalid_subject", str(exc), 400)
    return _analyse_frames(frames, video_id, f"ESP32 {burst.name}", DataOrigin.DEVICE, subject)


@app.post("/api/webcam")
def webcam():
    """Frames captured in the browser from the computer's camera, as one PGB1 body (real capture times)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("gaitsafe_burst_format", ROOT / "backend" / "app" / "burst_format.py")
    fmt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fmt)
    try:
        frames = fmt.parse(request.get_data(), 2000, 2_000_000)
    except fmt.BurstFormatError as exc:
        return _error("bad_frames", str(exc), 400)
    try:
        subject = _subject(request.args.get("height_cm", ""), request.args.get("camera_vfov_deg", ""))
    except ValueError as exc:
        return _error("invalid_subject", str(exc), 400)
    t0 = frames[0][0] if frames else 0
    frames = [(ts - t0, jpg) for ts, jpg in frames]
    backend = _send_to_backend(frames, fmt) if DEVICE_KEY else None
    resp = _analyse_frames(frames, "webcam_" + uuid.uuid4().hex[:12], "电脑摄像头", DataOrigin.LOCAL_VIDEO, subject)
    if backend is None:
        return resp
    body, status = (resp if isinstance(resp, tuple) else (resp, resp.status_code))
    data = body.get_json()
    data["backend"] = backend
    return jsonify(data), status


def _send_to_backend(frames, fmt) -> dict:
    """Upload one webcam recording as a camera session: open, chunks of <= 60 frames, finish.
    Returns {"recording_id"} or {"error"}; the local analysis is shown either way."""
    import requests
    h = {"X-Device-Key": DEVICE_KEY}
    try:
        r = requests.post(f"{SERVER}/api/v1/device/sessions", json={"motion_detected": True}, headers=h, timeout=15)
        r.raise_for_status()
        sess = r.json()["data"]
        size = int(sess.get("chunk_max_frames", 60))
        for i in range(0, len(frames), size):
            body = fmt.MAGIC + b"".join(fmt._HEADER.pack(int(ts), len(jpg)) + jpg for ts, jpg in frames[i:i + size])
            rr = requests.post(f"{SERVER}/api/v1/device/sessions/{sess['session_id']}/frames", params={"index": i // size},
                               data=body, headers={**h, "Content-Type": "application/octet-stream"}, timeout=60)
            rr.raise_for_status()
        rr = requests.post(f"{SERVER}/api/v1/device/sessions/{sess['session_id']}/finish", json={"frames": len(frames)},
                           headers=h, timeout=30)
        rr.raise_for_status()
        return {"recording_id": sess["session_id"], "frames": len(frames), "server": SERVER}
    except Exception as exc:                       # network, key or validation error: say so on the page
        detail = getattr(getattr(exc, "response", None), "text", "") or str(exc)
        return {"error": detail[:300]}


@app.get("/video/<name>")
def video(name):
    path = UPLOADS / Path(name).name
    if not path.is_file():
        abort(404)
    return send_file(path, conditional=True)


@app.delete("/api/video/<video_id>")
def delete_video(video_id):
    for p in UPLOADS.glob(f"{Path(video_id).name}.*"):
        p.unlink(missing_ok=True)
    return jsonify({"deleted": video_id})


@app.errorhandler(Exception)
def unexpected(exc):
    """Always JSON, never an HTML error page (the page parses every reply as JSON)."""
    from werkzeug.exceptions import HTTPException
    if isinstance(exc, HTTPException):
        return _error(exc.name.lower().replace(" ", "_"), exc.description or exc.name, exc.code)
    app.logger.exception("viewer error")
    return _error("internal_error", f"{type(exc).__name__}: {exc}", 500)


@app.errorhandler(413)
def too_large(_):
    return _error("file_too_large", f"Videos up to {MAX_UPLOAD_MB} MB.", 413)


def _subject(height_cm: str, fov: str) -> SubjectInfo | None:
    """Optional height (cm) and vertical field of view (deg) -> SubjectInfo, so distances can be ESTIMATED."""
    height_cm, fov = height_cm.strip(), fov.strip()
    if not height_cm and not fov:
        return None
    try:
        h = float(height_cm) / 100 if height_cm else None
        f = float(fov) if fov else None
    except ValueError:
        raise ValueError("height_cm and camera_vfov_deg must be numbers") from None
    return SubjectInfo(height_m=h, camera_vfov_deg=f)     # validates the ranges


def _measurement(m):
    return {"value": m.value, "unit": m.unit, "status": m.status.value, "note": m.note,
            "interval": None if m.interval is None else list(m.interval)}


def _error(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


if __name__ == "__main__":
    port = int(os.environ.get("GAIT_VIEWER_PORT", "5050"))
    print(f"Gait viewer: http://127.0.0.1:{port}  (uploads in {UPLOADS}, {'kept' if KEEP_DIR else 'deleted on exit'})")
    print(f"Webcam recordings sent to the backend: {SERVER if DEVICE_KEY else 'no (GAITSAFE_DEVICE_KEY not set)'}")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
