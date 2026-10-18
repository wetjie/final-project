"""Synthetic recordings for tests. These are generated test inputs (origin = simulated),
not real walking data: they exercise input handling and failure paths only."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from gait_engine.pose import PoseFrame, PoseSequence
from gait_engine.video_input import SourceInfo


def write_video(path: Path, frames: int, fps: float = 20.0, value=None, size=(640, 480), seed=0) -> Path:
    """MJPG .avi of constant grey `value`, or random noise when value is None."""
    rng = np.random.default_rng(seed)
    w, h = size
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (w, h))
    for _ in range(frames):
        img = np.full((h, w, 3), value, np.uint8) if value is not None else rng.integers(0, 256, (h, w, 3), np.uint8)
        writer.write(img)
    writer.release()
    return path


def jpeg(value=128, size=(64, 48)) -> bytes:
    ok, buf = cv2.imencode(".jpg", np.full((size[1], size[0], 3), value, np.uint8))
    assert ok
    return buf.tobytes()


def landmarks(visibility=0.9, leg_visibility=None, offset=0.0) -> np.ndarray:
    lm = np.zeros((33, 4), np.float32)
    lm[:, 0] = np.linspace(0.4, 0.6, 33) + offset
    lm[:, 1] = np.linspace(0.1, 0.9, 33)
    lm[:, 3] = visibility
    if leg_visibility is not None:
        lm[23:33, 3] = leg_visibility
    return lm


def sequence(n=100, fps=20.0, luma=120.0, pose_every=1, people=1, leg_visibility=None, decoded=True,
             head_cut_every=None) -> PoseSequence:
    """A PoseSequence built directly, to test the quality rules without the model.

    head_cut_every=k puts the nose above the image (y < 0) in every k-th frame.
    """
    info = SourceInfo("video", "synthetic", fps, n, 640, 480)
    frames = []
    for i in range(n):
        has_pose = decoded and people > 0 and i % pose_every == 0
        lm = landmarks(leg_visibility=leg_visibility) if has_pose else None
        if lm is not None and head_cut_every and i % head_cut_every == 0:
            lm[0, 1] = -0.05
        frames.append(PoseFrame(
            i, round(i * 1000 / fps) if fps else i, decoded,
            luma if decoded else None,
            people if has_pose else 0,
            lm,
        ))
    return PoseSequence(info, frames, model="test")
