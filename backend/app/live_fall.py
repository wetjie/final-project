"""Live fall check, server side of plan B (docs/live-fall-protocol.md).

While it records, the camera sends a small JPEG every LIVE_FRAME_MS (firmware config.h). Each frame's pose goes into a per-camera window
of the last LIVE_WINDOW_S seconds, held in memory only (LF-05), and the shipped fall detector
(gait_engine.stability.detect_fall, unchanged) runs on that window after every frame. A fall raises `possible_fall`
at once, at most once per LIVE_ALERT_GAP_S per camera (LF-02, LF-03). The recorded walk's later alert joins it (LF-04,
in alerts._check_fall).
"""
from __future__ import annotations

import threading
import time
from collections import deque

import numpy as np
from flask import current_app

_lock = threading.Lock()
_windows: dict[str, deque] = {}          # camera id -> deque of (seconds, [landmarks (33, 4) per person], width, height)
_last_alert: dict[str, float] = {}       # camera id -> frame time of its last live alert
# One fall, one alert; a new fall, a new alert (owner, 6 Dec 2026 23:30, "每次跌倒各一条"): the person seen upright
# for STOOD_UP_S (after an alert, or before any fall in this window) means the next fall is a new one.
STOOD_UP_S = 2.0
TRACK_GAP_S = 3.0      # [engineering] LF-14: a longer silence is a new recording, so the person is looked for afresh
TRACK_IDLE_S = 60.0    # [engineering] a camera quiet this long gives its tracker's memory back
_upright_since: dict[str, float] = {}    # camera id -> start of the current run of upright frames
_stood_up: dict[str, bool] = {}          # camera id -> seen upright for STOOD_UP_S since its last live alert


class LivePose:
    """MediaPipe PoseLandmarker, opened on first use; one call at a time (one worker, threads). One person per frame:
    the check for two people is built but not used (owner, 6 Dec 2026: "不用两个先").

    track() follows the person from frame to frame (VIDEO mode, one landmarker per camera), as the recorded path does
    (LF-14). Calling the object looks at one picture alone (IMAGE mode), as the live check did before 20 Dec 2026."""

    def __init__(self):
        self._landmarker = None
        self._trackers: dict[str, dict] = {}      # camera id -> {marker, ms: last frame time, used: monotonic s}
        self._model = None
        self._lock = threading.Lock()

    def _new(self, video: bool):
        from .analysis import load_engine
        load_engine()
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode
        if self._model is None:
            from gait_engine.config import EngineConfig
            with open(EngineConfig.from_env().pose.model_path, "rb") as f:
                self._model = f.read()
        return PoseLandmarker.create_from_options(PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=self._model),
            running_mode=RunningMode.VIDEO if video else RunningMode.IMAGE, num_poses=1))

    def __call__(self, jpeg: bytes):
        """([landmarks (33, 4) per person found], width, height) of one JPEG; None when it does not decode."""
        image = _decode(jpeg)
        if image is None:
            return None
        with self._lock:
            if self._landmarker is None:
                self._landmarker = self._new(video=False)
            result = self._landmarker.detect(_mp_image(image))
        return _people(result, image)

    def track(self, camera_id: str, t_ms: int, jpeg: bytes):
        """As __call__, with the person followed from this camera's frame before. Tracking starts again when the
        camera's clock went back or it was quiet for more than TRACK_GAP_S (a new recording)."""
        image = _decode(jpeg)
        if image is None:
            return None
        with self._lock:
            now = time.monotonic()
            for cid, t in list(self._trackers.items()):
                restarted = cid == camera_id and not t["ms"] < t_ms <= t["ms"] + TRACK_GAP_S * 1000
                if restarted or now - t["used"] > TRACK_IDLE_S:
                    self._trackers.pop(cid)["marker"].close()
            t = self._trackers.get(camera_id)
            if t is None:
                t = self._trackers[camera_id] = {"marker": self._new(video=True)}
            t.update(ms=t_ms, used=now)
            result = t["marker"].detect_for_video(_mp_image(image), t_ms)
        return _people(result, image)


def _decode(jpeg: bytes):
    import cv2
    image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    return None if image is None else cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def _mp_image(rgb):
    import mediapipe as mp
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)


def _people(result, rgb):
    h, w = rgb.shape[:2]
    return [np.array([[p.x, p.y, p.z, p.visibility] for p in lm]) for lm in result.pose_landmarks], w, h


def _estimator():
    est = current_app.extensions.get("live_pose")
    if est is None:
        est = current_app.extensions["live_pose"] = LivePose()
    return est


def add_frame(device, jpeg: bytes, t_s: float, seen_at=None):
    """Pose of one live frame into the camera's window, then the fall check. Returns the new alert or None.
    seen_at: when the web app received this frame (UTC); defaults to now."""
    est = _estimator()
    track = getattr(est, "track", None) if current_app.config["LIVE_TRACK"] else None
    out = track(device.id, int(round(t_s * 1000)), jpeg) if track else est(jpeg)
    if out is None:
        return None
    landmarks, w, h = out
    if landmarks is None:
        landmarks = []
    elif isinstance(landmarks, np.ndarray):                 # one person (older estimators, tests)
        landmarks = [landmarks]
    window_s = current_app.config["LIVE_WINDOW_S"]
    upright = bool(landmarks) and _upright(landmarks[0], w / h if h else 1.0)
    with _lock:
        win = _windows.setdefault(device.id, deque())
        if win and t_s < win[-1][0]:                  # the camera restarted its clock: start a new window
            win.clear()
        win.append((t_s, landmarks, w, h))
        if not upright:
            _upright_since.pop(device.id, None)
        else:
            since = _upright_since.setdefault(device.id, t_s)
            # Upright for STOOD_UP_S: the next fall is a new one. This is seen in the frames themselves, not only
            # after an alert held in memory: each recording may run on a new Function instance (board test,
            # 13 Dec 2026), so the person walking in upright and then falling is a new fall, a new alert.
            if t_s - since >= STOOD_UP_S and not _stood_up.get(device.id):
                _last_alert.pop(device.id, None)      # got up after the alert
                _stood_up[device.id] = True
                while win and win[0][0] < since:      # and an old fall leaves the window
                    win.popleft()
        while win and win[0][0] < t_s - window_s:
            win.popleft()
        frames = list(win)
        last = _last_alert.get(device.id)
        if last is not None and t_s < last:
            last = None
    if last is not None and t_s - last < current_app.config["LIVE_ALERT_GAP_S"]:
        return None
    event = _detect(frames)
    if event is None:
        return None
    with _lock:
        _last_alert[device.id] = t_s
        new_fall = _stood_up.pop(device.id, False)
    from datetime import timedelta
    from .alerts import live_fall_alert
    from .models import utcnow
    fall_t = frames[0][0] + event.time_s             # the fall's first frame, on the camera's clock
    frame_at = (seen_at or utcnow()) - timedelta(seconds=max(0.0, t_s - fall_t))
    return live_fall_alert(device, event, jpeg, new_fall=new_fall, frame_at=frame_at)


def _upright(lm, aspect: float) -> bool:
    """A standing or walking person (the engine's own test, pose.is_plausible_person)."""
    from .analysis import load_engine
    load_engine()
    from gait_engine.config import PoseSettings
    from gait_engine.pose import is_plausible_person
    return is_plausible_person(np.asarray(lm), aspect, PoseSettings())


# 6 Dec 2026 (board test, release 0.11.0): with the check inside the request, the camera's upload slowed (121 vs
# 206 KB/s) and one live answer took 14 s once LIVE_FALL was on, on the 1-vCPU B1 plan. With LIVE_FALL_ASYNC the
# request only hands the frame over and answers at once; one background thread runs the checks, and a frame that is
# still waiting when a newer one of the same camera arrives is skipped (the detector works at 1 frame a second,
# docs/stability-protocol.md section 6).
_pending: dict[str, tuple] = {}          # camera id -> newest unchecked (app, jpeg, seconds)
_cond = threading.Condition()
_busy = 0
_worker = None
skipped = 0


def submit(device, jpeg: bytes, t_s: float, seen_at=None):
    """Hand one frame to the background check and return at once."""
    global _worker, skipped
    app = current_app._get_current_object()
    with _cond:
        if device.id in _pending:
            skipped += 1
        _pending[device.id] = (app, jpeg, t_s, seen_at)
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_run, name="live-fall", daemon=True)
            _worker.start()
        _cond.notify_all()


def _run():
    global _busy
    from .extensions import db
    from .models import Device
    while True:
        with _cond:
            while not _pending:
                _cond.wait()
            device_id, (app, jpeg, t_s, seen_at) = next(iter(_pending.items()))
            del _pending[device_id]
            _busy += 1
        try:
            with app.app_context():
                device = db.session.get(Device, device_id)
                if device is not None:
                    add_frame(device, jpeg, t_s, seen_at)
                db.session.remove()
        except Exception:                               # one bad frame must not stop the live check
            app.logger.exception("live fall check failed")
        finally:
            with _cond:
                _busy -= 1
                _cond.notify_all()


# ---- LIVE_FALL_MODE=queue (owner, 6 Dec 2026): the check runs in the Azure Function, not on the web app's one vCPU.
# The web app puts each frame on the Storage queue LIVE_QUEUE_NAME; the Function (functions/function_app.py,
# live_fall_check) calls handle_message, which runs the same add_frame. The Function keeps one instance
# (WEBSITE_MAX_DYNAMIC_APPLICATION_SCALE_OUT=1), so each camera's window stays in its memory as it did here.
# The Functions host base64-decodes a queue message and then reads it as text before Python gets it (Azure, 6 Dec
# 2026: every frame failed with DecoderFallbackException). So the frame travels as base64 text inside the queue's own
# base64: 36,000 bytes -> 48,000 characters -> 64,000 in the queue (limit 64 KB). Camera frames are 11-24 KB.
QUEUE_MAX_RAW = 36_000
_seen: dict[str, float] = {}  # camera id -> newest frame time handled in this process
SEP = bytes([10])             # newline between the JSON header and the JPEG
RESTART_GAP_S = 30            # a frame this much older than the newest one means the camera restarted its clock


def pack(device_id: str, t_s: float, jpeg: bytes, seen_at=None) -> bytes:
    """seen_at: when the web app received the frame (UTC), kept as epoch seconds."""
    import json
    from datetime import timezone
    head = {"d": device_id, "t": t_s}
    if seen_at is not None:
        head["w"] = seen_at.replace(tzinfo=timezone.utc).timestamp()
    return json.dumps(head).encode() + SEP + jpeg


def unpack(body: bytes):
    import json
    from datetime import datetime, timezone
    head, jpeg = body.split(SEP, 1)
    h = json.loads(head)
    seen_at = datetime.fromtimestamp(h["w"], timezone.utc).replace(tzinfo=None) if "w" in h else None
    return h["d"], float(h["t"]), jpeg, seen_at


def wire(body: bytes) -> str:
    """The queued text of one packed frame (see QUEUE_MAX_RAW)."""
    import base64
    return base64.b64encode(body).decode("ascii")


def _live_queue(app):
    client = app.extensions.get("live_queue")
    if client is None:
        from azure.storage.queue import QueueClient, TextBase64EncodePolicy   # the Functions trigger reads base64
        client = QueueClient.from_connection_string(app.config["ANALYSIS_QUEUE_CONNECTION"],
                                                    app.config["LIVE_QUEUE_NAME"],
                                                    message_encode_policy=TextBase64EncodePolicy())
        app.extensions["live_queue"] = client
    return client


def enqueue(device, jpeg: bytes, t_s: float, seen_at=None) -> bool:
    """Put one frame on the live queue for the Function. False when it was not sent (too big, queue error)."""
    app = current_app._get_current_object()
    body = pack(device.id, t_s, jpeg, seen_at)
    if len(body) > QUEUE_MAX_RAW:
        return False
    try:
        _live_queue(app).send_message(wire(body))
    except Exception:
        app.logger.exception("could not queue a live frame")
        return False
    return True


def handle_message(app, body: bytes):
    """One queued frame, in the Function (the message text, as bytes: see wire): the same check as in the web app.
    Returns the new alert or None."""
    import base64
    from .extensions import db
    from .models import Device
    device_id, t_s, jpeg, seen_at = unpack(base64.b64decode(body))
    with app.app_context():
        try:
            device = db.session.get(Device, device_id)
            if device is None:
                return None
            last = _seen.get(device_id)
            if last is not None and last - RESTART_GAP_S < t_s <= last:
                return None                                # older than a frame already checked: out of order
            _seen[device_id] = t_s
            return add_frame(device, jpeg, t_s, seen_at)
        finally:
            db.session.remove()


def fall_seen(device) -> str | None:
    """LF-10: the id of this camera's live fall alert of the last LIVE_FALL_FLAG_S seconds, or None. The board keeps
    the id so that one fall gives one clip."""
    from datetime import timedelta
    from .models import Notification, utcnow
    since = utcnow() - timedelta(seconds=current_app.config["LIVE_FALL_FLAG_S"])
    recent = Notification.query.filter(Notification.elderly_id == device.elderly_id,
                                       Notification.alert_type == "possible_fall",
                                       Notification.created_at >= since).all()
    mine = [n for n in recent if (n.details or {}).get("live") and (n.details or {}).get("device_id") == device.id]
    return max(mine, key=lambda n: n.created_at).id if mine else None


def drain(timeout_s: float) -> bool:
    """Wait until every handed-over frame is checked (tests). True when idle within the time."""
    with _cond:
        return _cond.wait_for(lambda: not _pending and _busy == 0, timeout_s)


def _detect(frames):
    """The shipped detector on the window, as a PoseSequence with the frames' real times."""
    from .analysis import load_engine
    load_engine()
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.stability import detect_fall
    from gait_engine.video_input import SourceInfo
    if len(frames) < 3:
        return None
    t0 = frames[0][0]
    span = frames[-1][0] - t0
    fps = (len(frames) - 1) / span if span > 0 else None
    w, h = frames[-1][2], frames[-1][3]                 # the detector measures in pixels, as for recordings
    seq = PoseSequence(SourceInfo("frame_burst", "live", fps, len(frames), w, h), [
        PoseFrame(i, int(round((t - t0) * 1000)), True, None, len(poses), poses[0] if poses else None)
        for i, (t, poses, _, _) in enumerate(frames)])
    return detect_fall(seq)


def reset():
    """Forget every window (tests; a restart does the same)."""
    with _lock:
        _windows.clear()
        _last_alert.clear()
        _upright_since.clear()
        _stood_up.clear()
    with _cond:
        _pending.clear()
    _seen.clear()
