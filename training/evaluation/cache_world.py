"""docs/accuracy-protocol.md, 3D experiment: re-run MediaPipe on the GPJATK DEVELOPMENT front walks (cameras c2, c4;
straight walks only) keeping the world landmarks. Writes training/data/gpjatk/pose_cache_world/<seq>_<cam>.npz
(git-ignored): the same fields as cache_poses.py plus `world` (frames x 33 x 3, NaN without a pose). Skips files
that exist. The test split is not touched.

    python training/evaluation/cache_world.py [--workers 8]
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))
from cache_poses import is_straight  # noqa: E402
from gpjatk import ROOT, sequences  # noqa: E402

OUT = ROOT / "pose_cache_world"
CAMS = ("c2", "c4")


def one(seq_id: str, start: int, cam: str) -> str:
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    out = OUT / f"{seq_id}_{cam}.npz"
    if out.exists():
        return f"{out.name} cached"
    video = ROOT / "Sequences" / seq_id / "Images" / f"{cam}_{start:04d}.avi"
    if not video.exists():
        return f"{video.name} missing"
    base = EngineConfig.from_env()
    cfg = replace(base, pose=replace(base.pose, keep_world_landmarks=True))
    seq = check_recording(lambda: open_video(str(video), cfg.limits), cfg).pose
    if seq is None:
        return f"{out.name} unreadable"
    n = len(seq.frames)
    lm, world = np.full((n, 33, 4), np.nan), np.full((n, 33, 3), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
        if f.world is not None:
            world[i] = f.world
    tmp = out.with_name(out.stem + ".part.npz")
    np.savez_compressed(
        tmp, landmarks=lm, world=world, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
        decoded=np.array([f.decoded for f in seq.frames]),
        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
        people=np.array([f.people for f in seq.frames]), fps=seq.source.fps, width=seq.source.width,
        height=seq.source.height, frame_count=seq.source.frame_count or n, model=seq.model, name=seq.source.name)
    tmp.replace(out)
    return f"{out.name} {n} frames"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    seqs = [s for s in sequences() if s["mocap"] and s["person"] % 2 == 1 and is_straight(s)]   # development only
    jobs = [(s["id"], s["start"], c) for s in seqs for c in CAMS]
    print(f"{len(seqs)} development sequences, {len(jobs)} front videos", flush=True)
    with ProcessPoolExecutor(args.workers) as ex:
        futs = [ex.submit(one, *j) for j in jobs]
        for k, f in enumerate(as_completed(futs), 1):
            try:
                msg = f.result()
            except Exception as exc:
                msg = f"ERROR {type(exc).__name__}: {exc}"
            print(f"[{k}/{len(jobs)}] {msg}", flush=True)


if __name__ == "__main__":
    main()
