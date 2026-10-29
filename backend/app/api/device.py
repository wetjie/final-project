"""Endpoints the camera calls (authenticated with X-Device-Key, not a user token).

    POST /device/heartbeat                       every 60 s
    POST /device/sessions                        PIR fired: open a recording
    POST /device/sessions/<id>/frames?index=N    one PGB1 chunk (re-sending an index replaces it)
    POST /device/sessions/<id>/finish            all chunks sent: queue for analysis

Every authenticated call updates the device's last_seen_at, which is the only
source of its online/offline status. Sessions from a simulated (mock) device
are stored with origin = simulated.
"""
from __future__ import annotations

import os
import shutil
from datetime import timedelta

from flask import current_app, g, request
from werkzeug.exceptions import Conflict, NotFound

from ..analysis import submit
from ..burst_format import BurstFormatError, parse
from ..extensions import db
from ..models import GaitVideo, MonitoringSession, utcnow
from ..responses import ok
from ..security import require_device
from ..validation import Fields, ValidationError, json_body
from . import api_v1

CHUNK_MAX_FRAMES = 60
FRAME_MAX_BYTES = 2_000_000          # same cap as the gait engine's InputLimits
SESSION_MAX_FRAMES = 1800            # 60 s at 30 fps, the gait engine's limit


def _touch():
    g.device.last_seen_at = utcnow()


def _burst_dir(session_id: str) -> str:
    return os.path.join(current_app.config["UPLOAD_DIR"], f"{session_id}_burst")


def _own_session(session_id: str) -> MonitoringSession:
    s = db.session.get(MonitoringSession, session_id)
    if s is None or s.device_id != g.device.id:
        raise NotFound("Session not found.")
    return s


def expire_stale_device_sessions() -> int:
    """Sessions still 'receiving' after DEVICE_SESSION_TIMEOUT_MIN -> failed (upload_incomplete)."""
    cutoff = utcnow() - timedelta(minutes=current_app.config["DEVICE_SESSION_TIMEOUT_MIN"])
    stale = MonitoringSession.query.filter(MonitoringSession.status == "receiving",
                                           MonitoringSession.created_at < cutoff).all()
    for s in stale:
        s.status, s.error_code, s.finished_at = "failed", "upload_incomplete", utcnow()
        s.error_message = "The device did not finish uploading this recording."
        if s.video is not None and s.video.stored_path:
            shutil.rmtree(s.video.stored_path, ignore_errors=True)
            s.video.stored_path, s.video.deleted_at = None, utcnow()
    db.session.commit()
    return len(stale)


@api_v1.post("/device/heartbeat")
@require_device
def heartbeat():
    v = (Fields(json_body(), partial=True)
         .string("firmware_version", max_len=32)
         .integer("uptime_s", minimum=0, maximum=10**9)
         .integer("rssi_dbm", minimum=-127, maximum=0)
         .integer("free_heap", minimum=0, maximum=10**9)
         .integer("free_psram", minimum=0, maximum=10**10)
         .integer("last_burst_frames", minimum=0, maximum=100000)
         .string("last_stop_reason", max_len=24)      # firmware 0.8: still / max_time / buffer_full / max_frames
         .done())
    body = request.get_json()
    for name in ("last_burst_fps", "last_burst_seconds", "temperature_c"):   # floats reported by the device
        if name in body and body[name] is not None:
            if isinstance(body[name], bool) or not isinstance(body[name], (int, float)):
                raise ValidationError({name: "Must be a number."})
            v[name] = round(float(body[name]), 2)
    _touch()
    if v.get("firmware_version"):
        g.device.firmware_version = v["firmware_version"]
    g.device.last_heartbeat = {**v, "received_at": g.device.last_seen_at.isoformat() + "Z"}
    db.session.commit()
    return ok({"device_id": g.device.id, "status": "online",
               "server_time": utcnow().isoformat(timespec="milliseconds") + "Z"})


@api_v1.post("/device/sessions")
@require_device
def open_session():
    v = Fields(request.get_json(silent=True) or {}, partial=True).boolean("motion_detected").done()
    expire_stale_device_sessions()
    _touch()
    origin = "simulated" if g.device.is_simulated else "device"
    s = MonitoringSession(elderly_id=g.device.elderly_id, device_id=g.device.id, origin=origin, status="receiving",
                          motion_detected=v.get("motion_detected", True),
                          camera_vfov_deg=g.device.camera_vfov_deg)
    db.session.add(s)
    db.session.flush()
    path = _burst_dir(s.id)
    os.makedirs(path, exist_ok=True)
    s.video = GaitVideo(stored_path=path, original_filename=f"{g.device.name} burst", video_format="jpeg_burst")
    db.session.commit()
    return ok({"session_id": s.id, "chunk_max_frames": CHUNK_MAX_FRAMES, "frame_max_bytes": FRAME_MAX_BYTES,
               "session_max_frames": SESSION_MAX_FRAMES}, status=201)


@api_v1.post("/device/sessions/<session_id>/frames")
@require_device
def upload_chunk(session_id):
    s = _own_session(session_id)
    if s.status != "receiving":
        raise Conflict(f"Session is {s.status}; it no longer accepts frames.")
    raw_index = request.args.get("index", "")
    if not raw_index.isdigit() or int(raw_index) > 9999:
        raise ValidationError({"index": "Chunk index 0-9999 is required (?index=N)."})
    body = request.get_data(cache=False)       # read once: the stream cannot be read again
    try:
        frames = parse(body, CHUNK_MAX_FRAMES, FRAME_MAX_BYTES)
    except BurstFormatError as exc:
        raise ValidationError({"body": str(exc)})
    _touch()
    path = os.path.join(s.video.stored_path, f"chunk_{int(raw_index):05d}.pgb")
    with open(path, "wb") as f:                 # same index again = replace (safe retries)
        f.write(body)
    db.session.commit()
    return ok({"session_id": s.id, "index": int(raw_index), "frames": len(frames)})


@api_v1.post("/device/sessions/<session_id>/finish")
@require_device
def finish_session(session_id):
    s = _own_session(session_id)
    if s.status != "receiving":
        raise Conflict(f"Session is already {s.status}.")
    v = Fields(json_body()).integer("frames", required=True, minimum=1, maximum=SESSION_MAX_FRAMES).done()
    frames = read_burst(s.video.stored_path)
    errors = {}
    if len(frames) != v["frames"]:
        errors["frames"] = f"Device reported {v['frames']} frames but {len(frames)} were received; resend missing chunks."
    times = [ts for ts, _ in frames]
    if any(b <= a for a, b in zip(times, times[1:])):
        errors["timestamps"] = "Frame timestamps must be strictly increasing across chunks."
    if errors:
        raise ValidationError(errors)
    _touch()
    s.video.frame_count = len(frames)
    s.video.file_size = sum(len(d) for _, d in frames)
    s.status = "queued"
    db.session.commit()
    submit(current_app._get_current_object(), s.id)
    db.session.expire_all()
    return ok(db.session.get(MonitoringSession, session_id).summary(), status=202)


def read_burst(folder: str) -> list[tuple[int, bytes]]:
    """All frames of a session, chunk by chunk in index order."""
    frames = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".pgb"):
            with open(os.path.join(folder, name), "rb") as f:
                frames += parse(f.read(), CHUNK_MAX_FRAMES, FRAME_MAX_BYTES)
    return frames
