"""Chair problem: in frames where the video-mode landmarker returns no plausible person, would a fresh IMAGE-mode
detection on the whole frame, or on overlapping enlarged tiles, find the far person? Diagnosis only.

    python training/evaluation/chair_redetect.py <video> [start_s] [end_s]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gait_engine"))
TILES = ((0.0, 0.0, 0.6, 1.0), (0.2, 0.0, 0.8, 1.0), (0.4, 0.0, 1.0, 1.0))   # x0, y0, x1, y1 (fractions)


def main() -> None:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode
    from gait_engine.config import EngineConfig
    from gait_engine.pose import X, Y, PoseEstimator, _array, is_plausible_person
    from gait_engine.video_input import open_video
    path = sys.argv[1]
    lo = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    hi = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
    cfg = EngineConfig.from_env()
    image_lm = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(cfg.pose.model_path)), running_mode=RunningMode.IMAGE,
        num_poses=2))
    src = open_video(path, cfg.limits)
    found = {"video": 0, "image": 0, "tiles": 0, "frames": 0}
    with PoseEstimator(cfg.pose) as est:
        for frame in src.frames():
            if frame.rgb is None:
                continue
            rgb = est._fit(frame.rgb)
            h, w = rgb.shape[:2]
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
            vid = [_array(p) for p in est._landmarker.detect_for_video(img, frame.timestamp_ms).pose_landmarks]
            t = frame.timestamp_ms / 1000
            if not lo <= t <= hi:
                continue
            found["frames"] += 1
            if any(is_plausible_person(p, w / h, cfg.pose) for p in vid):
                found["video"] += 1
                continue
            full = [_array(p) for p in image_lm.detect(img).pose_landmarks]
            ok_full = [p for p in full if is_plausible_person(p, w / h, cfg.pose)]
            found["image"] += bool(ok_full)
            ok_tiles = []
            for x0, y0, x1, y1 in TILES:
                a0, a1, b0, b1 = int(x0 * w), int(x1 * w), int(y0 * h), int(y1 * h)
                crop = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb[b0:b1, a0:a1]))
                for p in image_lm.detect(crop).pose_landmarks:
                    q = _array(p)
                    q[:, X] = (q[:, X] * (a1 - a0) + a0) / w
                    q[:, Y] = (q[:, Y] * (b1 - b0) + b0) / h
                    if is_plausible_person(q, w / h, cfg.pose):
                        ok_tiles.append(q)
            found["tiles"] += bool(ok_tiles or ok_full)
            print(f"{t:6.2f} video: no person | image: {[round(float(p[[23, 24], X].mean()), 2) for p in ok_full]}"
                  f" | tiles: {[round(float(p[[23, 24], X].mean()), 2) for p in ok_tiles]}")
    print(found)


if __name__ == "__main__":
    main()
