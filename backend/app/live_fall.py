"""Live fall check, server side of plan B (docs/live-fall-protocol.md).

While it records, the camera sends a small JPEG about twice a second. Each frame's pose goes into a per-camera window
of the last LIVE_WINDOW_S seconds, held in memory only (LF-05), and the shipped fall detector
(gait_engine.stability.detect_fall, unchanged) runs on that window after every frame. A fall raises `possible_fall`
at once, at most once per LIVE_ALERT_GAP_S per camera (LF-02, LF-03). The recorded walk's later alert joins it (LF-04,
in alerts._check_fall).
"""
from __future__ import annotations

import threading
from collections import deque

import numpy as np
from flask import current_app

_lock = threading.Lock()
_windows: dict[str, deque] = {}          # camera id -> deque of (seconds, landmarks (33, 4) or None, width, height)
_last_alert: dict[str, float] = {}       # camera id -> frame time of its last live alert


class LivePose:
    """MediaPipe PoseLandmarker in IMAGE mode, opened on first use; one call at a time (one worker, threads)."""

    def __init__(self):
        self._landmarker = None
        self._lock = threading.Lock()

    def __call__(self, jpeg: bytes):
        """(landmarks (33, 4) or None, width, height) of one JPEG; None when it does not decode."""
        import cv2
        image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            return None
        from .analysis import load_engine
        load_engine()
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode
        from gait_engine.config import EngineConfig
        with self._lock:
            if self._landmarker is None:
                path = EngineConfig.from_env().pose.model_path
                self._landmarker = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
                    base_options=BaseOptions(model_asset_buffer=open(path, "rb").read()),
                    running_mode=RunningMode.IMAGE, num_poses=1))
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            result = self._landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        h, w = image.shape[:2]
        if not result.pose_landmarks:
            return None, w, h
        return np.array([[p.x, p.y, p.z, p.visibility] for p in result.pose_landmarks[0]]), w, h


def _estimator():
    est = current_app.extensions.get("live_pose")
    if est is None:
        est = current_app.extensions["live_pose"] = LivePose()
    return est


def add_frame(device, jpeg: bytes, t_s: float):
    """Pose of one live frame into the camera's window, then the fall check. Returns the new alert or None."""
    out = _estimator()(jpeg)
    if out is None:
        return None
    landmarks, w, h = out
    window_s = current_app.config["LIVE_WINDOW_S"]
    with _lock:
        win = _windows.setdefault(device.id, deque())
        if win and t_s < win[-1][0]:                  # the camera restarted its clock: start a new window
            win.clear()
        win.append((t_s, landmarks, w, h))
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
    from .alerts import live_fall_alert
    return live_fall_alert(device, event, jpeg)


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
        PoseFrame(i, int(round((t - t0) * 1000)), True, None, 0 if lm is None else 1, lm)
        for i, (t, lm, _, _) in enumerate(frames)])
    return detect_fall(seq)


def reset():
    """Forget every window (tests; a restart does the same)."""
    with _lock:
        _windows.clear()
        _last_alert.clear()
