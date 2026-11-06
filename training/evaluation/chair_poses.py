"""Chair problem (docs/placement-protocol.md): every pose MediaPipe returns per frame, not only the one followed.

For each frame: number of poses, and per pose its hip x, box height (image heights), torso / hip-to-ankle ratio,
mean visibility of the face landmarks, whether `is_plausible_person` accepts it, and which one `select_people`
follows. Diagnosis only.

    python training/evaluation/chair_poses.py <video> [start_s] [end_s]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gait_engine"))


def describe(p: np.ndarray, aspect: float) -> str:
    from gait_engine.pose import X, Y, _box
    x0, y0, x1, y1 = _box(p, aspect)
    px = p[:, :2] * [aspect, 1.0]
    torso = np.linalg.norm(px[[11, 12]].mean(0) - px[[23, 24]].mean(0))
    leg = np.mean([np.linalg.norm(px[a] - px[b]) for a, b in ((23, 27), (24, 28))])
    face = float(p[:11, 3].mean())
    return f"hipx {p[[23, 24], X].mean():.2f} h {y1 - y0:.2f} torso/leg {torso / max(leg, 1e-6):.2f} face {face:.2f}"


def main() -> None:
    import cv2
    from gait_engine.config import EngineConfig
    from gait_engine.pose import PoseEstimator, _array, is_plausible_person, select_people
    from gait_engine.video_input import open_video
    path = sys.argv[1]
    lo = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    hi = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
    cfg = EngineConfig.from_env()
    src = open_video(path, cfg.limits)
    with PoseEstimator(cfg.pose) as est:
        prev = None
        for frame in src.frames():
            if frame.rgb is None:
                continue
            rgb = est._fit(frame.rgb)
            h, w = rgb.shape[:2]
            image = est._mp.Image(image_format=est._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
            poses = [_array(p) for p in est._landmarker.detect_for_video(image, frame.timestamp_ms).pose_landmarks]
            main, people = select_people(poses, prev, w / h, cfg.pose)
            if main is not None:
                prev = main
            t = frame.timestamp_ms / 1000
            if lo <= t <= hi:
                parts = [("*" if p is main else " ") + ("P " if is_plausible_person(p, w / h, cfg.pose) else "- ")
                         + describe(p, w / h) for p in poses]
                print(f"{t:6.2f} n={len(poses)} | " + " | ".join(parts))


if __name__ == "__main__":
    main()
