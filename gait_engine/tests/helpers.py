"""Synthetic recordings for tests. These are generated test inputs (origin = simulated),
not real walking data: they exercise input handling and failure paths only."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from gait_engine.pose import PoseFrame, PoseSequence
from gait_engine.video_input import SourceInfo


FIXTURES = Path(__file__).parent / "fixtures"


def load_pose_fixture(name: str = "beach_walk_pose.npz", first_frames: int | None = None) -> PoseSequence:
    """A PoseSequence rebuilt from stored landmarks (see fixtures/README.md)."""
    d = np.load(FIXTURES / name)
    lm = d["landmarks"][:first_frames]
    n = len(lm)
    info = SourceInfo("video", name, float(d["fps"]), n, int(d["width"]), int(d["height"]))
    frames = [
        PoseFrame(i, int(d["timestamps_ms"][i]), True, 128.0, int(d["people"][i]),
                  None if np.isnan(lm[i]).all() else lm[i])
        for i in range(n)
    ]
    return PoseSequence(info, frames, model=str(d["model"]))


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
    """A standing figure seen from the side: left and right joints overlap."""
    lm = np.zeros((33, 4), np.float32)
    lm[:, 0] = 0.5
    lm[:, 1] = 0.2                                   # face and arms
    for idx, (x, y) in {
        0: (0.52, 0.15), 11: (0.5, 0.3), 12: (0.5, 0.3), 23: (0.5, 0.55), 24: (0.5, 0.55),
        25: (0.51, 0.7), 26: (0.51, 0.7), 27: (0.5, 0.85), 28: (0.5, 0.85),
        29: (0.49, 0.86), 30: (0.49, 0.86), 31: (0.53, 0.87), 32: (0.53, 0.87),
    }.items():
        lm[idx, :2] = (x, y)
    lm[:, 0] += offset
    lm[:, 3] = visibility
    if leg_visibility is not None:
        lm[23:33, 3] = leg_visibility
    return lm


def sequence(n=100, fps=20.0, luma=120.0, pose_every=1, people=1, leg_visibility=None, decoded=True,
             head_cut_every=None, travel=0.4, hip_width=None) -> PoseSequence:
    """A PoseSequence built directly, to test the quality rules without the model.

    The body drifts `travel` of the frame width to the right over the sequence
    (walking across). head_cut_every=k puts the nose above the image (y < 0) in
    every k-th frame. hip_width sets the hips' horizontal separation (0.4 of
    the frame ~ a front view).
    """
    info = SourceInfo("video", "synthetic", fps, n, 640, 480)
    frames = []
    for i in range(n):
        has_pose = decoded and people > 0 and i % pose_every == 0
        lm = landmarks(leg_visibility=leg_visibility, offset=travel * i / max(n - 1, 1) - travel / 2) if has_pose else None
        if lm is not None and hip_width is not None:
            lm[23, 0], lm[24, 0] = lm[23, 0] - hip_width / 2, lm[23, 0] + hip_width / 2
        if lm is not None and head_cut_every and i % head_cut_every == 0:
            lm[0, 1] = -0.05
        frames.append(PoseFrame(
            i, round(i * 1000 / fps) if fps else i, decoded,
            luma if decoded else None,
            people if has_pose else 0,
            lm,
        ))
    return PoseSequence(info, frames, model="test")
