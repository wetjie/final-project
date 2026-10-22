"""Gait viewer: a local development page to upload a walking video and inspect
what the gait engine produces (skeleton, quality checks, metrics, gait events).

This is a DEVELOPER TOOL, not the product: no login, no database, one user,
bound to 127.0.0.1 only. The family-facing API is Milestone 5 and the app is
Milestone 6.

Uploaded videos are kept in a temporary folder only so the page can play them
back with the skeleton overlay; they are deleted with the "Delete video"
button or when the server stops.

    cd papa_go_v2
    python tools/gait_viewer/app.py          # then open http://127.0.0.1:5050
"""
from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
import threading
import uuid
from pathlib import Path

import numpy as np
from flask import Flask, abort, jsonify, request, send_file, send_from_directory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gait_engine"))

from gait_engine.config import EngineConfig  # noqa: E402
from gait_engine.pipeline import analyse_detailed, measure_for_view  # noqa: E402
from gait_engine.views import assess_view  # noqa: E402
from gait_engine.schemas import DataOrigin, SubjectInfo  # noqa: E402
from gait_engine.video_input import open_video  # noqa: E402

ALLOWED = {".mp4", ".mov", ".avi", ".webm", ".ogv", ".mkv"}
MAX_UPLOAD_MB = 200

UPLOADS = Path(tempfile.mkdtemp(prefix="papa_go_viewer_"))
atexit.register(shutil.rmtree, UPLOADS, ignore_errors=True)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
CONFIG = EngineConfig.from_env()
_busy = threading.Lock()   # one analysis at a time: the pose model is CPU-heavy


@app.get("/")
def index():
    return send_from_directory(Path(__file__).parent, "index.html")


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

    payload = {
        "id": video_id,
        "filename": upload.filename,
        "video_url": f"/video/{video_id}{suffix}",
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
                {"t": f.timestamp_ms / 1000, "people": f.people,
                 "lm": None if f.landmarks is None else np.round(f.landmarks[:, [0, 1, 3]], 4).tolist()}
                for f in seq.frames
            ],
        }
        if measurement is not None and measurement.events:
            payload["events"] = {
                key: [float(e["time"]) for e in measurement.events.get(key, []) if "time" in e]
                for key in ("left_hs", "right_hs", "left_to", "right_to")
            }
    return jsonify(payload)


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
    print(f"Gait viewer: http://127.0.0.1:{port}  (uploads in {UPLOADS}, deleted on exit)")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
