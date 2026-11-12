"""docs/placement-protocol.md, thirteenth change: why a pilot changes with `retry_segmenter`. Caches both pose
sequences (training/data/home/pose_cache_seg/<off|on>/<stem>.npz) and prints the frames that changed and the front
measurement of each (stretches, strikes, cross-check, strides).

    python training/evaluation/seg_diag.py webcam_c05ab18c8a9a [--gait name=value,...]
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "gait_engine"))
from cache_tile_poses import load, save  # noqa: E402
from cached_front import config, run  # noqa: E402

OUT = ROOT / "training" / "data" / "home" / "pose_cache_seg"


def poses(stem: str) -> dict:
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    src = next((ROOT / "backend" / "instance" / "kept_videos").glob(f"viewer_2026-10-28_*/{stem}*.webm"))
    base = EngineConfig.from_env()
    out = {}
    for label, on in (("off", False), ("on", True)):
        target = OUT / label / f"{src.stem}.npz"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            cfg = replace(base, pose=replace(base.pose, retry_segmenter=on))
            save(check_recording(lambda: open_video(str(src), cfg.limits), cfg).pose, target)
        out[label] = target
    return out


def main() -> None:
    stem = sys.argv[1]
    paths = poses(stem)
    gait = sys.argv[sys.argv.index("--gait") + 1] if "--gait" in sys.argv else None
    cfg = config(gait)
    for label in ("off", "on"):
        run(paths[label], cfg, detail=True)
    a, b = load(paths["off"]), load(paths["on"])
    fps = a.source.fps
    diff = []
    for i, (x, y) in enumerate(zip(a.frames, b.frames)):
        if (x.landmarks is None) != (y.landmarks is None):
            diff.append((round(i / fps, 2), "none" if x.landmarks is None else "pose", "->",
                         "none" if y.landmarks is None else "pose"))
        elif x.landmarks is not None and float(np.abs(x.landmarks[:, :2] - y.landmarks[:, :2]).max()) > 1e-4:
            diff.append((round(i / fps, 2), "hip x", round(float(x.landmarks[[23, 24], 0].mean()), 2),
                         round(float(y.landmarks[[23, 24], 0].mean()), 2)))
    print("changed frames", len(diff))
    for d in diff:
        print(" ", d)


if __name__ == "__main__":
    main()
