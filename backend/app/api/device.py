"""Endpoints the camera calls (authenticated with X-Device-Key, not a user token).

    POST /device/heartbeat                       every 60 s
    POST /device/sessions                        PIR fired: open a recording
    POST /device/sessions/<id>/frames?index=N    one PGB1 chunk (re-sending an index replaces it)
    POST /device/sessions/<id>/finish            all chunks sent: queue for analysis
    POST /device/control                         every 5 s: report detection, get the family's switches
    POST /device/preview                         one JPEG while the live picture is on (docs/camera-control.md)

Every authenticated call updates the device's last_seen_at, which is the only
source of its online/offline status. Sessions from a simulated (mock) device
are stored with origin = simulated.
"""
from __future__ import annotations

import os
import shutil
from datetime import timedelta

from flask import current_app, g, request
from werkzeug.exceptions import Conflict, NotFound, RequestEntityTooLarge

from .. import camera_control
from ..analysis import submit
from ..burst_format import BurstFormatError, parse
from ..extensions import db
from ..models import GaitVideo, MonitoringSession, new_id, utcnow
from ..responses import fail, ok
from ..security import require_device
from ..validation import Fields, ValidationError, json_body
from . import api_v1

CHUNK_MAX_FRAMES = 60
FRAME_MAX_BYTES = 2_000_000          # same cap as the gait engine's InputLimits
SESSION_MAX_FRAMES = 1800            # 60 s at 30 fps, the gait engine's limit
JPEG_START, JPEG_END = bytes([0xFF, 0xD8]), bytes([0xFF, 0xD9])   # SOI / EOI markers


def _touch():
    d = g.device
    before = d.last_seen_at
    d.last_seen_at = utcnow()
    if before is not None:
        from ..alerts import camera_back
        camera_back(d, before)   # "back on", only after a "Camera off" alert for that gap (docs/app-issues.md U44)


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
    folders = []
    for s in stale:
        s.status, s.error_code, s.finished_at = "failed", "upload_incomplete", utcnow()
        s.error_message = "The device did not finish uploading this recording."
        if s.video is not None and s.video.stored_path:
            folders.append(s.video.stored_path)
            s.video.stored_path, s.video.deleted_at = None, utcnow()
    db.session.commit()
    for folder in folders:                      # the share after the commit: no row stays locked while it works
        shutil.rmtree(folder, ignore_errors=True)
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
         .string("last_upload", max_len=80)           # firmware 0.9.9: where the last upload ended (F4)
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
    # the folder on the recordings share first: a database write must never wait on the share, or the device row
    # stays locked and every other camera call times out (Azure, 6 Dec 2026)
    sid = new_id()
    path = _burst_dir(sid)
    os.makedirs(path, exist_ok=True)
    _touch()
    origin = "simulated" if g.device.is_simulated else "device"
    s = MonitoringSession(id=sid, elderly_id=g.device.elderly_id, device_id=g.device.id, origin=origin,
                          status="receiving", motion_detected=v.get("motion_detected", True),
                          camera_vfov_deg=g.device.camera_vfov_deg)
    db.session.add(s)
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
    path = os.path.join(s.video.stored_path, f"chunk_{int(raw_index):05d}.pgb")
    with open(path, "wb") as f:                 # same index again = replace (safe retries); before any DB write
        f.write(body)
    _touch()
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


@api_v1.post("/device/live-frame")
@require_device
def live_frame():
    """One live JPEG while the camera records (docs/live-fall-protocol.md, plan B): checked for a fall at once when
    LIVE_FALL is on; never stored (LF-05). X-Frame-Time-Ms: the camera's own clock, for the real frame spacing."""
    _touch()
    g.device.live_frame_at = g.device.last_seen_at      # the camera is recording (docs/app-issues.md U53)
    db.session.commit()
    data = request.get_data(cache=False)
    if len(data) > current_app.config["LIVE_FRAME_MAX_BYTES"]:
        return fail("validation_error", "Invalid input.", 422, {"body": "The frame is too large."})
    if not (data.startswith(JPEG_START) and data.rstrip(b"\x00").endswith(JPEG_END)):
        return fail("validation_error", "Invalid input.", 422, {"body": "Send one JPEG frame."})
    if not current_app.config["LIVE_FALL"]:
        return ok({"accepted": True, "checked": False}, status=202)
    from .. import live_fall
    from ..models import utcnow
    raw = request.headers.get("X-Frame-Time-Ms", "")
    seen_at = utcnow()                                 # when the frame arrived: matches a live alert to its recording
    t_s = int(raw) / 1000 if raw.isdigit() else seen_at.timestamp()
    if current_app.config["LIVE_FALL_MODE"] == "queue":   # the Azure Function checks it (owner, 6 Dec 2026)
        checked = live_fall.enqueue(g.device, data, t_s, seen_at)
    elif current_app.config["LIVE_FALL_ASYNC"]:
        live_fall.submit(g.device, data, t_s, seen_at)   # answer at once; the check runs beside the uploads
        checked = True
    else:
        live_fall.add_frame(g.device, data, t_s, seen_at)
        checked = True
    # LF-10: tell the board a fall was seen, so it keeps and uploads the seconds around it
    alert = live_fall.fall_seen(g.device)
    return ok({"accepted": True, "checked": checked, "fall": alert is not None, "fall_alert": alert}, status=202)


@api_v1.post("/device/control")
@require_device
def control():
    """Report whether detection is on; get the family's switch and whether the live picture is wanted.
    local_change = the switch was flipped on the board (BOOT button, gait viewer): it becomes the setting (C6)."""
    v = Fields(json_body()).boolean("detection_on", required=True).boolean("local_change").done()
    _touch()
    g.device.detection_on = v["detection_on"]
    g.device.detection_reported_at = g.device.last_seen_at
    if v.get("local_change"):
        g.device.detection_wanted = v["detection_on"]
    preview = camera_control.active(g.device)
    db.session.commit()
    return ok({"detection_wanted": bool(g.device.detection_wanted), "preview": preview})


@api_v1.post("/device/preview")
@require_device
def preview_frame():
    """One JPEG of the live picture; kept only as the latest frame, and refused when nobody is watching.
    Several frames a second arrive here, so the database is written only when something changes and last_seen at
    most every TOUCH_EVERY_S (a write per frame made the picture slower on SQLite)."""
    if not camera_control.active(g.device):
        _touch()
        db.session.commit()
        return fail("preview_off", "Nobody is watching the live picture.", 409)
    jpeg = request.get_data(cache=False)
    if len(jpeg) > camera_control.FRAME_MAX_BYTES:
        raise RequestEntityTooLarge(f"A picture frame may be at most {camera_control.FRAME_MAX_BYTES} bytes.")
    if not (jpeg[:2] == JPEG_START and jpeg[-2:] == JPEG_END):
        raise ValidationError({"body": "Must be one JPEG image."})
    camera_control.store(g.device, jpeg)
    seen = g.device.last_seen_at
    if seen is None or (utcnow() - seen).total_seconds() >= camera_control.TOUCH_EVERY_S:
        _touch()
        db.session.commit()
    return ok({"preview": True, "detection_wanted": bool(g.device.detection_wanted)})
