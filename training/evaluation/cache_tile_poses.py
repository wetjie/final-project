"""Cache the full pose sequence of the 19 living-room pilots and the owner's home front recordings, without and with
the tile retry (`retry_tiles` + `never_switch_to_non_person`), so measurement-only changes (docs/placement-protocol.md)
can be tested in minutes without running MediaPipe again.

Writes training/data/home/pose_cache_full/<off|on>/<id>.npz (git-ignored, under training/data): every PoseFrame field.
Skips files that exist. `load(path)` rebuilds the PoseSequence.

    python training/evaluation/cache_tile_poses.py [--workers 2] [--first 7fe24e45,13d9bd55]
"""
from __future__ import annotations

import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
DB = ROOT / "backend" / "instance" / "papa_go.db"
OUT = ROOT / "training" / "data" / "home" / "pose_cache_full"
PILOTS = sorted((ROOT / "backend" / "instance" / "kept_videos").glob("viewer_2026-10-28_*/*.webm"))
PROFILE = json.loads((ROOT / "backend" / "instance" / "sway_home_log.json").read_text(encoding="utf-8"))["profile"]
FLAGS = ("retry_tiles", "never_switch_to_non_person")


def save(seq, target: Path) -> None:
    n = len(seq.frames)
    lm = np.full((n, 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    s = seq.source
    tmp = target.with_name(target.stem + ".part.npz")   # renamed when complete, so a stopped run leaves no bad file
    np.savez_compressed(
        tmp, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames], np.int64),
        decoded=np.array([f.decoded for f in seq.frames]), people=np.array([f.people for f in seq.frames]),
        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
        kind=s.kind, name=s.name, fps=np.nan if s.fps is None else s.fps,
        frame_count=-1 if s.frame_count is None else s.frame_count,
        width=-1 if s.width is None else s.width, height=-1 if s.height is None else s.height, model=seq.model)
    tmp.replace(target)


def load(path: Path):
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.video_input import SourceInfo
    d = np.load(path, allow_pickle=False)
    opt = lambda v: None if int(v) < 0 else int(v)
    fps = float(d["fps"])
    info = SourceInfo(str(d["kind"]), str(d["name"]), None if np.isnan(fps) else fps, opt(d["frame_count"]),
                      opt(d["width"]), opt(d["height"]))
    lm = d["landmarks"]
    frames = [PoseFrame(i, int(d["timestamps_ms"][i]), bool(d["decoded"][i]),
                        None if np.isnan(d["luma"][i]) else float(d["luma"][i]), int(d["people"][i]),
                        None if np.isnan(lm[i]).all() else lm[i]) for i in range(len(lm))]
    return PoseSequence(info, frames, model=str(d["model"]))


def items() -> list[tuple[str, str, str]]:
    """(id, kind, path): pilots by file stem, home front recordings by session id."""
    c = sqlite3.connect(DB)
    home = c.execute(
        "select s.id, v.stored_path from monitoring_sessions s join gait_videos v on v.session_id = s.id "
        "join gait_analyses a on a.session_id = s.id "
        "where s.elderly_id = ? and a.view = 'front' and v.stored_path is not null order by s.created_at",
        (PROFILE,)).fetchall()
    return [(p.stem, "pilot", str(p)) for p in PILOTS] + [(sid, "home", path) for sid, path in home]


def one(item) -> str:
    rid, kind, path = item
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    base = EngineConfig.from_env()
    done = []
    for label, on in (("off", False), ("on", True)):
        target = OUT / label / f"{rid}.npz"
        if target.exists():
            continue
        cfg = replace(base, pose=replace(base.pose, **{f: on for f in FLAGS}))
        if kind == "pilot":
            from gait_engine.video_input import open_video
            opener = lambda: open_video(path, cfg.limits)
        else:
            from app.burst_format import parse
            from gait_engine.video_input import open_frame_burst
            frames = []
            for chunk in sorted(Path(path).glob("chunk_*")):
                frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
            opener = lambda: open_frame_burst(frames)
        save(check_recording(opener, cfg).pose, target)
        done.append(label)
    return f"{rid[:12]} {kind} cached {done or 'already'}"


def main() -> None:
    for label in ("off", "on"):
        (OUT / label).mkdir(parents=True, exist_ok=True)
    todo = items()
    if "--first" in sys.argv:
        first = tuple(sys.argv[sys.argv.index("--first") + 1].split(","))
        todo.sort(key=lambda x: not x[0].startswith(first))
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 2
    with ProcessPoolExecutor(n) as ex:
        for msg in ex.map(one, todo):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
