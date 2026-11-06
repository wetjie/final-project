"""Cache the pose of every sway-test recording (uploaded bursts), so sway experiments need not run MediaPipe again.

Writes training/data/home/pose_cache/<session id>.npz (git-ignored): t (s), landmarks (frames x 33 x 4, NaN where
no pose), width, height, fps, and the stored analysis' view. Skips files that exist.

    python training/evaluation/cache_home_poses.py [--workers 3]
"""
from __future__ import annotations

import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
DB = ROOT / "backend" / "instance" / "papa_go.db"
OUT = ROOT / "training" / "data" / "home" / "pose_cache"
PROFILE = json.loads((ROOT / "backend" / "instance" / "sway_home_log.json").read_text(encoding="utf-8"))["profile"]


def one(item: tuple[str, str]) -> str:
    sid, path = item
    target = OUT / f"{sid}.npz"
    if target.exists():
        return f"{sid[:8]} cached"
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_frame_burst
    frames = []
    for chunk in sorted(Path(path).glob("chunk_*")):
        frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
    chk = check_recording(lambda: open_frame_burst(frames), EngineConfig.from_env())
    seq = chk.pose
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(target, t=np.array([f.timestamp_ms / 1000 for f in seq.frames]), landmarks=lm,
                        width=seq.source.width, height=seq.source.height, fps=seq.source.fps,
                        view=str(chk.quality.view))
    return f"{sid[:8]} {len(seq.frames)} frames, view {chk.quality.view}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    items = c.execute("select s.id, v.stored_path from monitoring_sessions s join gait_videos v on v.session_id = s.id "
                      "where s.elderly_id = ? and v.stored_path is not null order by s.created_at", (PROFILE,)).fetchall()
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
    with ProcessPoolExecutor(n) as ex:
        for msg in ex.map(one, items):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
