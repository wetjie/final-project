"""Analysis jobs: uploaded recording -> gait engine -> stored results.

- ANALYSIS_MODE=thread (default): one background worker thread processes the
  queue, so uploads return immediately (202). The pose model is CPU-heavy, so
  one job runs at a time.
- ANALYSIS_MODE=sync: processed inside the request (tests, debugging).
- Failure recovery: at start-up, sessions left "queued" or "processing" (e.g.
  the server stopped mid-analysis) are queued again, up to MAX_ATTEMPTS.
- Alerts (M8): after a walk is stored, the alert rules run on it (app/alerts.py). A failure
  there never fails the analysis; a sweep thread re-checks missed walks, device status and
  failed pushes every ALERT_SWEEP_S seconds.
- Privacy: the video file is deleted as soon as analysis finishes when
  FRAME_RETENTION_HOURS=0 (default); otherwise it is purged after that many hours.
"""
from __future__ import annotations

import logging
import os
import queue
import shutil
import sys
import threading
from datetime import timedelta
from pathlib import Path

from flask import Flask, current_app

from .extensions import db
from .models import Assessment, GaitAnalysis, GaitMetric, GaitStride, GaitVideo, MonitoringSession, utcnow

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".mov", ".avi", ".webm", ".mkv"}

_queue: "queue.Queue[str]" = queue.Queue()
_worker: threading.Thread | None = None


def load_engine():
    """Import gait_engine from the repository (it is not pip-installed).

    When the working directory is the repository root, `import gait_engine`
    can resolve to the outer gait_engine/ folder as an empty namespace package;
    that is detected (no __file__) and replaced by the real package.
    """
    try:
        import gait_engine
        if getattr(gait_engine, "__file__", None):
            return gait_engine
    except ImportError:
        pass
    for name in [m for m in sys.modules if m == "gait_engine" or m.startswith("gait_engine.")]:
        del sys.modules[name]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gait_engine"))
    import gait_engine
    return gait_engine


def subject_for(session: MonitoringSession):
    """Height (elderly profile) and camera field of view (upload / device) for the engine, or None."""
    height_cm = session.elderly.height_cm if session.elderly else None
    if height_cm is None and session.camera_vfov_deg is None:
        return None
    load_engine()
    from gait_engine.schemas import SubjectInfo
    return SubjectInfo(height_m=None if height_cm is None else height_cm / 100,
                       camera_vfov_deg=session.camera_vfov_deg)


def default_analyzer(path: str, origin: str, subject=None):
    """Real analysis with the gait engine. Returns (GaitResult, video info dict).

    `path` is a video file, or a folder of PGB1 chunks from a camera. `subject`
    (SubjectInfo or None) lets the engine ESTIMATE distances in metres.
    """
    load_engine()
    from gait_engine.pipeline import analyse
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import InputError, open_frame_burst, open_video

    if os.path.isdir(path):
        from .api.device import read_burst
        frames = read_burst(path)
        src = open_frame_burst(frames, name="device burst")
        info = {"width": src.info.width, "height": src.info.height, "duration_s": src.info.duration_s}
        return analyse(lambda: open_frame_burst(frames, name="device burst"), DataOrigin(origin),
                       subject=subject), info

    info = {}
    try:
        src_info = open_video(path).info
        info = {"width": src_info.width, "height": src_info.height, "duration_s": src_info.duration_s}
    except InputError:
        pass   # analyse() reports it as a failed quality check
    return analyse(lambda: open_video(path), DataOrigin(origin), subject=subject), info


def submit(app: Flask, session_id: str) -> None:
    mode = app.config["ANALYSIS_MODE"]
    if mode == "sync":
        process(app, session_id)
    elif mode == "queue":
        enqueue(app, session_id)
    else:
        _queue.put(session_id)


# ---------------------------------------------------------------- ANALYSIS_MODE=queue (docs/azure-functions.md)
# The Azure Function (functions/function_app.py) takes each session id from the queue and calls process(); one at a
# time on one instance, so a repeated message only finds the walk done. Its timer calls periodic().
REQUEUE_AFTER_MIN = 10


def _queue_client(app: Flask):
    client = app.extensions.get("analysis_queue")
    if client is None:
        from azure.storage.queue import QueueClient, TextBase64EncodePolicy   # the Functions trigger reads base64
        client = QueueClient.from_connection_string(app.config["ANALYSIS_QUEUE_CONNECTION"],
                                                    app.config["ANALYSIS_QUEUE_NAME"],
                                                    message_encode_policy=TextBase64EncodePolicy())
        app.extensions["analysis_queue"] = client
    return client


def enqueue(app: Flask, session_id: str) -> None:
    """Send a walk to the Function. A failed send leaves it queued; the timer sends it again (requeue_waiting)."""
    try:
        _queue_client(app).send_message(session_id)
    except Exception:
        log.exception("Could not queue %s for analysis; the timer will send it again", session_id)


def requeue_waiting(app: Flask) -> list[str]:
    """Walks still 'queued' REQUEUE_AFTER_MIN after their session was opened go to the queue again (a lost message,
    or the Function was down). A walk sent twice is analysed once: process() skips a walk that is done."""
    cutoff = utcnow() - timedelta(minutes=REQUEUE_AFTER_MIN)
    with app.app_context():
        ids = [s.id for s in MonitoringSession.query.filter(MonitoringSession.status == "queued",
                                                             MonitoringSession.created_at < cutoff)]
    for sid in ids:
        enqueue(app, sid)
    return ids


def periodic(app: Flask, started_at=None) -> dict:
    """The Function's timer: the alert sweep the web app runs in thread mode, then housekeeping. One part failing
    does not stop the others."""
    from .alerts import sweep
    from .api.device import expire_stale_device_sessions
    out = {}
    for name, job in (("sweep", lambda: sweep(started_at)), ("expired_uploads", expire_stale_device_sessions),
                      ("purged_videos", purge_expired_videos),
                      ("purged_alert_snapshots", purge_alert_snapshots)):
        try:
            with app.app_context():
                out[name] = job()
        except Exception:
            log.exception("Timer job %s failed", name)
            out[name] = "failed"
    out["requeued"] = len(requeue_waiting(app))
    return out


def requeue_unfinished(app: Flask) -> list[str]:
    """Sessions left queued/processing (server stopped mid-way) go back to "queued"."""
    with app.app_context():
        pending = MonitoringSession.query.filter(MonitoringSession.status.in_(("queued", "processing")))             .order_by(MonitoringSession.created_at).all()
        for s in pending:
            s.status = "queued"
        db.session.commit()
        purge_expired_videos()
        from .api.device import expire_stale_device_sessions
        expire_stale_device_sessions()
        return [s.id for s in pending]


def start_worker(app: Flask) -> None:
    """Start the worker thread once per process and re-queue unfinished sessions."""
    global _worker
    if _worker is not None and _worker.is_alive():
        return
    ids = requeue_unfinished(app)
    for sid in ids:
        _queue.put(sid)
    if ids:
        log.info("Re-queued %d unfinished recording(s) after restart", len(ids))

    def run():
        while True:
            sid = _queue.get()
            try:
                process(app, sid)
            except Exception:   # keep the worker alive whatever happens
                log.exception("Analysis worker error for %s", sid)

    _worker = threading.Thread(target=run, name="analysis-worker", daemon=True)
    _worker.start()
    started_at = utcnow()

    def sweep_loop():
        from .alerts import sweep
        stop = threading.Event()
        while not stop.wait(app.config["ALERT_SWEEP_S"]):
            try:
                with app.app_context():
                    sweep(started_at)
            except Exception:
                log.exception("Alert sweep failed")

    threading.Thread(target=sweep_loop, name="alert-sweep", daemon=True).start()


def process(app: Flask, session_id: str) -> None:
    with app.app_context():
        session = db.session.get(MonitoringSession, session_id)
        if session is None or session.status not in ("queued", "processing"):
            return
        if session.attempts >= MAX_ATTEMPTS:
            _fail(session, "too_many_attempts", f"Analysis failed {MAX_ATTEMPTS} times.")
            return
        session.status = "processing"
        session.attempts += 1
        db.session.commit()

        video = session.video
        if video is None or not video.stored_path or not os.path.exists(video.stored_path):
            _fail(session, "video_missing", "The uploaded video file is no longer available.")
            return
        analyzer = app.extensions.get("gait_analyzer", default_analyzer)
        try:
            result, info = analyzer(video.stored_path, session.origin, subject_for(session))
        except FileNotFoundError as exc:      # e.g. pose model not downloaded
            _fail(session, "engine_unavailable", str(exc)[:500])
            return
        except Exception as exc:
            log.exception("Analysis failed for %s", session_id)
            _fail(session, "analysis_error", f"{type(exc).__name__}: {exc}"[:500])
            return

        store_result(session, result, info)
        if app.config["FRAME_RETENTION_HOURS"] == 0:
            delete_video_file(video)
        session.status = "done"
        session.finished_at = utcnow()
        db.session.commit()
        run_alerts(session)


def run_alerts(session: MonitoringSession) -> None:
    """Alert rules for a finished walk; never fails the analysis (the sweep retries)."""
    from .alerts import check_session
    try:
        check_session(session)
    except Exception:
        log.exception("Alert check failed for %s; the sweep will retry", session.id)
        db.session.rollback()


def store_result(session: MonitoringSession, result, info: dict) -> None:
    load_engine()
    q = result.quality
    analysis = GaitAnalysis(
        session=session, schema_version=result.schema_version, quality_passed=q.passed, view=q.view,
        frames_total=q.frames_total, frames_with_pose=q.frames_with_pose, fps=q.fps, duration_s=q.duration_s,
        mean_landmark_visibility=q.mean_landmark_visibility, cycles_detected=result.cycles_detected,
        quality_issues=[{"code": i.code, "message": i.message} for i in q.issues],
        warnings=list(result.warnings), engine_versions=dict(result.engine_versions),
    )
    fall = getattr(result, "fall", None)          # experimental possible fall, also on failed walks
    if fall is not None:
        analysis.fall_at_s, analysis.fall_reason = fall.time_s, fall.reason[:120]
    sway = getattr(result, "sway", None)
    if sway is not None:
        analysis.sway_peak, analysis.sway_median, analysis.sway_strides = sway.peak, sway.median, sway.strides
    if q.passed and q.view == "front" and hasattr(result, "steady_strides"):
        analysis.steady_strides = [round(d, 4) for d in result.steady_strides]
    if q.passed and q.view == "front" and hasattr(result, "sway_windows"):
        analysis.sway_windows = [dict(w) for w in result.sway_windows]   # exact values: scores must match the test
    db.session.add(analysis)       # before any lazy load below can autoflush
    for name, m in result.metrics.items():
        iv = getattr(m, "interval", None)
        analysis.metrics.append(GaitMetric(name=name, value=m.value, unit=m.unit, status=m.status.value, note=m.note,
                                           interval_low=None if iv is None else iv[0],
                                           interval_high=None if iv is None else iv[1]))
    for st in getattr(result, "strides", ()):
        analysis.strides.append(GaitStride(side=st.side, start_s=st.start_s, duration_s=st.duration_s,
                                           stance_pct=st.stance_pct))
    from .assessment import assess
    a = assess(result, current_app.config.get("GAIT_MODEL_PATHS"), session.elderly.age if session.elderly else None)
    analysis.assessment = Assessment(method=a.method.value, outcome=a.outcome.value, reasons=list(a.reasons),
                                     model_version=a.model_version, model_score=a.model_score,
                                     disclaimer=a.disclaimer)
    v = session.video
    if v is not None:
        v.duration_s = info.get("duration_s") or q.duration_s
        v.width, v.height = info.get("width"), info.get("height")


def _fail(session: MonitoringSession, code: str, message: str) -> None:
    session.status = "failed"
    session.error_code = code
    session.error_message = message
    session.finished_at = utcnow()
    if session.video is not None and current_app.config["FRAME_RETENTION_HOURS"] == 0:
        delete_video_file(session.video)
    db.session.commit()


def delete_video_file(video: GaitVideo) -> None:
    if video.stored_path:
        if os.path.isdir(video.stored_path):          # camera burst: a folder of chunks
            shutil.rmtree(video.stored_path, ignore_errors=True)
        else:
            try:
                os.remove(video.stored_path)
            except FileNotFoundError:
                pass
        video.stored_path = None
        video.deleted_at = utcnow()


def purge_alert_snapshots() -> int:
    """Live fall snapshots older than FRAME_RETENTION_HOURS are deleted, as the recordings are (LF-08)."""
    from .alerts import SNAPSHOT_DIR
    hours = current_app.config["FRAME_RETENTION_HOURS"]
    folder = os.path.join(current_app.config["UPLOAD_DIR"], SNAPSHOT_DIR)
    if hours <= 0 or not os.path.isdir(folder):
        return 0
    import time
    cutoff = time.time() - hours * 3600          # file times are epoch seconds
    gone = 0
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
            os.remove(path)
            gone += 1
    return gone


def purge_expired_videos() -> int:
    hours = current_app.config["FRAME_RETENTION_HOURS"]
    if hours <= 0:
        return 0
    cutoff = utcnow() - timedelta(hours=hours)
    old = GaitVideo.query.join(MonitoringSession).filter(
        GaitVideo.stored_path.isnot(None), MonitoringSession.finished_at.isnot(None),
        MonitoringSession.finished_at < cutoff).all()
    for v in old:
        delete_video_file(v)
    db.session.commit()
    return len(old)
