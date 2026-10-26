"""Run MediaPipe (production pose settings) once on every GPJATK video and cache
the landmarks, so gait algorithms can be re-evaluated without re-running pose.

    python cache_poses.py [--workers 3]

Output: training/data/gpjatk/pose_cache/<seq>_<cam>.npz (git-ignored).
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from gpjatk import ROOT, sequences  # noqa: E402

CACHE = ROOT / os.environ.get("GPJATK_POSE_CACHE", "pose_cache")   # another folder to compare pose settings
CAMS = ("c1", "c2", "c3", "c4")


def one(seq_id: str, start: int, cam: str) -> str:
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    out = CACHE / f"{seq_id}_{cam}.npz"
    if out.exists():
        return f"{out.name} cached"
    video = ROOT / "Sequences" / seq_id / "Images" / f"{cam}_{start:04d}.avi"
    if not video.exists():
        return f"{video.name} missing"
    cfg = EngineConfig.from_env()
    chk = check_recording(lambda: open_video(str(video), cfg.limits), cfg)
    seq = chk.pose
    if seq is None:
        return f"{out.name} unreadable"
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(
        out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
        decoded=np.array([f.decoded for f in seq.frames]),
        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
        people=np.array([f.people for f in seq.frames]), fps=seq.source.fps, width=seq.source.width,
        height=seq.source.height, frame_count=seq.source.frame_count or len(seq.frames), model=seq.model,
        name=seq.source.name)
    return f"{out.name} {len(seq.frames)} frames, quality {chk.quality.passed} {chk.quality.view}"


def is_straight(s: dict) -> bool:
    """Walks along the C2-C4 line (front for C2/C4, side for C1/C3). Diagonal walks are
    oblique to every camera and are not part of the pass/fail (docs/accuracy-protocol.md)."""
    from gpjatk import load_markers
    mk, first = load_markers(ROOT / "Sequences" / s["id"] / "MoCap" / f"{s['id']}.c3d", ["LPSI", "RPSI"])
    i0 = s["start"] * 4 - (first - 1)
    sac = (mk["LPSI"] + mk["RPSI"])[i0:i0 + s["frames"] * 4, :2] / 2
    d = sac[~np.isnan(sac).any(axis=1)]
    if len(d) < 50:
        return False
    v = d[-1] - d[0]
    return abs(v[1]) / (np.linalg.norm(v) or 1) > np.cos(np.radians(25))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--all", action="store_true", help="also the diagonal walks (oblique to every camera)")
    args = ap.parse_args()
    CACHE.mkdir(exist_ok=True)
    seqs = [s for s in sequences() if s["mocap"]]
    if not args.all:
        seqs = [s for s in seqs if is_straight(s)]
    # development people (odd ids) first, so iterating can start before the test set is cached
    seqs.sort(key=lambda s: (s["person"] % 2 == 0, s["person"], s["seq"]))
    jobs = [(s["id"], s["start"], c) for s in seqs for c in CAMS]
    print(f"{len(seqs)} sequences, {len(jobs)} videos", flush=True)
    done = 0
    with ProcessPoolExecutor(args.workers) as ex:
        futs = [ex.submit(one, *j) for j in jobs]
        for f in as_completed(futs):
            done += 1
            try:
                msg = f.result()
            except Exception as exc:            # report and keep going
                msg = f"ERROR {type(exc).__name__}: {exc}"
            print(f"[{done}/{len(jobs)}] {msg}", flush=True)


if __name__ == "__main__":
    main()
