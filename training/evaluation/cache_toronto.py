"""Run MediaPipe (production pose settings, crop retry) on the Toronto Older Adults Gait Archive
"bottom" videos and cache the landmarks (docs/stability-protocol.md). Data: CC0, kept local.

    python training/evaluation/cache_toronto.py [--workers 3]
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))
ROOT = HERE.parent / "data" / "toronto_older"
CACHE = ROOT / "pose_cache"


def one(video: str) -> str:
    os.environ.setdefault("GAIT_LIMIT_MAX_FRAMES", "3000")      # ~70 s videos; this check only
    os.environ.setdefault("GAIT_LIMIT_MAX_DURATION_S", "120")
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    out = CACHE / (Path(video).stem + ".npz")
    if out.exists():
        return f"{out.name} cached"
    cfg = EngineConfig.from_env()
    chk = check_recording(lambda: open_video(video, cfg.limits), cfg)
    seq = chk.pose
    if seq is None:
        return f"{out.name} unreadable: {[i.code for i in chk.quality.issues]}"
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
                        decoded=np.array([f.decoded for f in seq.frames]),
                        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
                        people=np.array([f.people for f in seq.frames]), fps=seq.source.fps, width=seq.source.width,
                        height=seq.source.height, frame_count=len(seq.frames), model=seq.model, name=seq.source.name)
    return f"{out.name}: {len(seq.frames)} frames, quality {chk.quality.passed} {chk.quality.view}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    CACHE.mkdir(exist_ok=True)
    videos = sorted(str(p) for p in (ROOT / "videos" / "Videos").glob("OAW*-bottom.mp4"))
    with ProcessPoolExecutor(args.workers) as ex:
        for msg in ex.map(one, videos):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
