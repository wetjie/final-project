"""Recordings (ERD GaitMonitoring + GaitVideo + GaitAnalysis): upload, list, detail, delete, retry."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Response, current_app, g, request
from sqlalchemy.orm import selectinload
from werkzeug.exceptions import Conflict

from ..analysis import ALLOWED_VIDEO_SUFFIXES, delete_video_file, submit
from ..day_assessment import FINALIZE_LOOKBACK_DAYS
from ..extensions import db
from ..models import GaitAnalysis, GaitVideo, MonitoringSession, utcnow
from ..responses import fail, ok
from ..security import elderly_for_current_user, require_auth, session_for_current_user
from ..validation import ValidationError, int_arg
from . import api_v1
from .elderly import VFOV_DEG

UPLOAD_ORIGINS = ("local_video", "simulated")   # "device" uploads come from the camera (Milestone 7)
STATUSES = ("receiving", "queued", "processing", "done", "failed")
# an uploaded older video keeps the day it was filmed; no further back than the days the sweep still
# (re)assesses, so the walk always reaches its day's assessment
MAX_BACKDATE = timedelta(days=FINALIZE_LOOKBACK_DAYS)
CLOCK_SKEW = timedelta(minutes=5)


def _captured_at(text: str) -> datetime:
    """UTC ISO 8601 with Z -> naive UTC (as stored); not in the future, at most MAX_BACKDATE old."""
    if not text.endswith("Z"):
        raise ValueError
    t = datetime.fromisoformat(text[:-1] + "+00:00").astimezone(timezone.utc).replace(tzinfo=None)
    now = utcnow()
    if t > now + CLOCK_SKEW or t < now - MAX_BACKDATE:
        raise ValueError
    return t


@api_v1.post("/elderly/<elderly_id>/recordings")
@require_auth
def upload_recording(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    upload = request.files.get("video")
    errors = {}
    if upload is None or not upload.filename:
        errors["video"] = "A video file is required (multipart field 'video')."
    suffix = Path(upload.filename).suffix.lower() if upload and upload.filename else ""
    if upload and upload.filename and suffix not in ALLOWED_VIDEO_SUFFIXES:
        errors["video"] = f"Allowed types: {', '.join(sorted(ALLOWED_VIDEO_SUFFIXES))}."
    origin = request.form.get("origin", "local_video")
    if origin not in UPLOAD_ORIGINS:
        errors["origin"] = f"Must be one of: {', '.join(UPLOAD_ORIGINS)}."
    fov = request.form.get("camera_vfov_deg", "").strip()
    if fov:
        try:
            fov = float(fov)
            if not VFOV_DEG[0] <= fov <= VFOV_DEG[1]:
                raise ValueError
        except ValueError:
            errors["camera_vfov_deg"] = f"Must be a number between {VFOV_DEG[0]} and {VFOV_DEG[1]}."
    captured = request.form.get("captured_at", "").strip()
    if captured:
        try:
            captured = _captured_at(captured)
        except ValueError:
            errors["captured_at"] = f"Must be a UTC time like 2026-10-25T01:22:30Z, not in the future, at most {MAX_BACKDATE.days} days ago."
    if errors:
        raise ValidationError(errors)

    session = MonitoringSession(elderly=elderly, origin=origin, uploaded_by_id=g.family_member.id,
                                camera_vfov_deg=fov or None, **({"captured_at": captured} if captured else {}))
    db.session.add(session)
    db.session.flush()
    path = os.path.join(current_app.config["UPLOAD_DIR"], f"{session.id}{suffix}")
    upload.save(path)
    session.video = GaitVideo(stored_path=path, original_filename=Path(upload.filename).name[:255],
                              video_format=suffix.lstrip("."), file_size=os.path.getsize(path))
    db.session.commit()
    sid = session.id
    submit(current_app._get_current_object(), sid)
    db.session.expire_all()
    return ok(db.session.get(MonitoringSession, sid).summary(), status=202)


@api_v1.get("/elderly/<elderly_id>/recordings")
@require_auth
def list_recordings(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    limit = int_arg("limit", 20, 1, 100)
    offset = int_arg("offset", 0, 0, 1_000_000)
    q = MonitoringSession.query.filter_by(elderly_id=elderly.id)
    status = request.args.get("status")
    if status is not None:
        if status not in STATUSES:
            raise ValidationError({"status": f"Must be one of: {', '.join(STATUSES)}."})
        q = q.filter_by(status=status)
    total = q.count()
    # each walk's analysis and assessment in one query each, not one by one (docs/mobile-performance.md: 206 queries
    # for 100 walks, 661 ms on Azure where every query is a round trip to MySQL)
    rows = (q.options(selectinload(MonitoringSession.analysis).selectinload(GaitAnalysis.assessment))
            .order_by(MonitoringSession.captured_at.desc()).offset(offset).limit(limit).all())
    return ok([s.summary() for s in rows], meta={"total": total, "limit": limit, "offset": offset})


@api_v1.get("/recordings/<session_id>")
@require_auth
def get_recording(session_id):
    s = session_for_current_user(session_id)
    data = s.summary()
    data["error"] = None if s.error_code is None else {"code": s.error_code, "message": s.error_message}
    data["video"] = None if s.video is None else s.video.to_dict()
    data["analysis"] = None if s.analysis is None else s.analysis.to_dict()
    return ok(data)


@api_v1.get("/recordings/<session_id>/burst")
@require_auth
def recording_burst(session_id):
    """The kept frames of a camera walk (PGB1, with their real capture times) so the family can watch an alert's walk
    (owner, 23 Nov 2026). Only while the frames are kept (FRAME_RETENTION_HOURS); access-checked like the recording."""
    from ..api.device import read_burst
    from ..burst_format import pack
    s = session_for_current_user(session_id)
    v = s.video
    if v is None or v.video_format != "jpeg_burst" or not v.stored_path or not os.path.isdir(v.stored_path):
        return fail("no_recording", "This walk's recording is not kept.", 404)
    return Response(pack(read_burst(v.stored_path)), mimetype="application/octet-stream",
                    headers={"Cache-Control": "no-store"})


@api_v1.delete("/recordings/<session_id>")
@require_auth
def delete_recording(session_id):
    s = session_for_current_user(session_id)
    if s.status in ("processing", "receiving"):
        raise Conflict("The recording is still being received or analysed; try again when it finishes.")
    if s.video is not None:
        delete_video_file(s.video)
    db.session.delete(s)
    db.session.commit()
    return ok({"deleted": session_id})


@api_v1.post("/recordings/<session_id>/retry")
@require_auth
def retry_recording(session_id):
    s = session_for_current_user(session_id)
    if s.status != "failed":
        raise Conflict("Only failed recordings can be retried.")
    if s.video is None or s.video.stored_path is None:
        raise Conflict("The video was deleted after the failure; upload it again.")
    s.status, s.error_code, s.error_message, s.attempts, s.finished_at = "queued", None, None, 0, None
    db.session.commit()
    submit(current_app._get_current_object(), s.id)
    db.session.expire_all()
    return ok(db.session.get(MonitoringSession, session_id).summary(), status=202)
