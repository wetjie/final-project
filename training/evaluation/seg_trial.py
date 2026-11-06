"""docs/placement-protocol.md, segmentation test (owner's request, test only): MediaPipe Image Segmenter with
DeepLab-V3 on the far-person frames of a pilot. Per frame: person regions on the whole frame and on the three
tiles, and whether the IMAGE-mode pose landmarker finds a plausible person on a crop around the largest region.

    python training/evaluation/seg_trial.py webcam_ec402b3a94aa 0 4.2 [--overlays <folder>]
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
MODEL = ROOT / "gait_engine" / "models" / "deeplab_v3.tflite"
PERSON, CHAIR = 15, 9          # Pascal VOC classes of DeepLab-V3
TILES = ((0.0, 0.6), (0.2, 0.8), (0.4, 1.0))


def regions(mask: np.ndarray, cls: int, min_px: int, x_off: int = 0, scale_x: float = 1.0, scale_y: float = 1.0):
    n, lab, stats, _ = cv2.connectedComponentsWithStats((mask == cls).astype(np.uint8))
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area * scale_x * scale_y >= min_px:
            out.append((int(x * scale_x) + x_off, int(y * scale_y), int(w * scale_x), int(h * scale_y), int(area * scale_x * scale_y)))
    return out


def main() -> None:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import (ImageSegmenter, ImageSegmenterOptions, PoseLandmarker,
                                               PoseLandmarkerOptions, RunningMode)
    from gait_engine.config import EngineConfig
    from gait_engine.pose import _array, is_plausible_person

    stem, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    over = Path(sys.argv[sys.argv.index("--overlays") + 1]) if "--overlays" in sys.argv else None
    src = next((ROOT / "backend" / "instance" / "kept_videos").glob(f"viewer_2026-10-28_*/{stem}*.webm"))
    cfg = EngineConfig.from_env()
    seg = ImageSegmenter.create_from_options(ImageSegmenterOptions(
        base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes()), running_mode=RunningMode.IMAGE,
        output_category_mask=True))
    pose = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=Path(cfg.pose.model_path).read_bytes()),
        running_mode=RunningMode.IMAGE, num_poses=1))
    cap = cv2.VideoCapture(str(src))
    n = found_full = found_tile = posed = 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if t < a:
            continue
        if t > b:
            break
        n += 1
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        mask = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))).category_mask.numpy_view()
        sx, sy = w / mask.shape[1], h / mask.shape[0]
        full = regions(mask, PERSON, 150, 0, sx, sy)
        chairs = regions(mask, CHAIR, 150, 0, sx, sy)
        tiles = []
        for x0, x1 in TILES:
            a0, a1 = int(x0 * w), int(x1 * w)
            m = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb[:, a0:a1]))).category_mask.numpy_view()
            tiles += regions(m, PERSON, 150, a0, (a1 - a0) / m.shape[1], h / m.shape[0])
        found_full += bool(full)
        found_tile += bool(tiles)
        best = max(full + tiles, key=lambda r: r[4], default=None)
        got = None
        if best is not None:
            x, y, bw, bh, _ = best
            side = max(bw, bh) * 1.5
            cx, cy = x + bw / 2, y + bh / 2
            c0, r0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
            c1, r1 = int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
            for p in pose.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                          data=np.ascontiguousarray(rgb[r0:r1, c0:c1]))).pose_landmarks:
                arr = _array(p)
                arr[:, 0] = (arr[:, 0] * (c1 - c0) + c0) / w
                arr[:, 1] = (arr[:, 1] * (r1 - r0) + r0) / h
                if is_plausible_person(arr, w / h, cfg.pose):
                    got = arr
            posed += got is not None
        print(f"{t:5.2f} person full {[(r[0] + r[2] // 2, r[3], r[4]) for r in full]} tiles "
              f"{[(r[0] + r[2] // 2, r[3], r[4]) for r in tiles]} chair {[(r[0] + r[2] // 2, r[4]) for r in chairs]} "
              f"pose {'yes hip x %.2f' % got[[23, 24], 0].mean() if got is not None else 'no'}", flush=True)
        if over is not None and n % 8 == 1:
            vis = bgr.copy()
            for x, y, bw, bh, _ in full:
                cv2.rectangle(vis, (x, y), (x + bw, y + bh), (0, 255, 0), 2)
            for x, y, bw, bh, _ in tiles:
                cv2.rectangle(vis, (x, y), (x + bw, y + bh), (0, 200, 255), 1)
            for x, y, bw, bh, _ in chairs:
                cv2.rectangle(vis, (x, y), (x + bw, y + bh), (255, 0, 0), 2)
            if got is not None:
                for px, py in got[:, :2]:
                    cv2.circle(vis, (int(px * w), int(py * h)), 3, (0, 0, 255), -1)
            cv2.putText(vis, f"{t:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            over.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(over / f"{stem}_{t:05.2f}.jpg"), vis)
    print(f"{n} frames; person region full frame {found_full}, on tiles {found_tile}; plausible pose on its crop {posed}")


if __name__ == "__main__":
    main()
