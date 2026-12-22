"""Fall check with two people (docs/two-people-protocol.md), rule 1: on every stored real burst, the new check
(stability.detect_fall_people, every person tracked) raises no fall that the shipped check (detect_fall on the
followed person) did not.

    ../.venv/Scripts/python.exe training/evaluation/fall_two_people_check.py cache [workers]   (slow, resumable)
    ../.venv/Scripts/python.exe training/evaluation/fall_two_people_check.py compare
(from the project folder). The cache keeps every pose of every frame (the older caches have only the followed person).
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "gait_engine"))
UPLOADS = ROOT / "backend" / "instance" / "uploads"
CACHE = ROOT / "backend" / "instance" / "pose_cache_two_people"      # git-ignored (instance/)
OUT = ROOT / "training" / "evaluation" / "results" / "fall_two_people_check.json"


def cache_one(path: str):
    from app.api.device import read_burst
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_frame_burst
    out = CACHE / (Path(path).name[:36] + ".npz")
    try:
        frames = read_burst(path)
        check = check_recording(lambda: open_frame_burst(frames, name="device burst"))
    except Exception as err:                      # noqa: BLE001  report, do not stop the run
        return Path(path).name[:8], repr(err)[:200]
    seq = check.pose
    if seq is None:
        return Path(path).name[:8], "unreadable"
    n = len(seq.frames)
    k = max([len(f.others) for f in seq.frames] + [0])
    main = np.full((n, 33, 4), np.nan, np.float32)
    others = np.full((n, max(k, 1), 33, 4), np.nan, np.float32)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            main[i] = f.landmarks
        for j, o in enumerate(f.others):
            others[i, j] = o
    np.savez_compressed(out, t_ms=np.array([f.timestamp_ms for f in seq.frames]),
                        decoded=np.array([f.decoded for f in seq.frames]), people=np.array([f.people for f in seq.frames]),
                        main=main, others=others, fps=seq.source.fps or 0, w=seq.source.width or 0,
                        h=seq.source.height or 0)
    return Path(path).name[:8], None


def load(npz: Path):
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.video_input import SourceInfo
    z = np.load(npz)
    frames = []
    for i in range(len(z["t_ms"])):
        main = None if np.isnan(z["main"][i, 0, 0]) else z["main"][i]
        others = tuple(o for o in z["others"][i] if not np.isnan(o[0, 0]))
        frames.append(PoseFrame(i, int(z["t_ms"][i]), bool(z["decoded"][i]), 120.0, int(z["people"][i]), main,
                                others=others))
    fps = float(z["fps"]) or None
    return PoseSequence(SourceInfo("frame_burst", npz.stem, fps, len(frames), int(z["w"]), int(z["h"])), frames)


def cache(workers: int):
    CACHE.mkdir(parents=True, exist_ok=True)
    todo = [str(p) for p in sorted(UPLOADS.glob("*_burst"))
            if p.is_dir() and not (CACHE / (p.name[:36] + ".npz")).exists()]
    print("to cache", len(todo), flush=True)
    with ProcessPoolExecutor(workers) as ex:
        for done, fut in enumerate(as_completed([ex.submit(cache_one, p) for p in todo]), 1):
            sid, err = fut.result()
            print(done, sid, err or "ok", flush=True)


def compare():
    from gait_engine.config import EngineConfig
    from gait_engine.stability import detect_fall, detect_fall_people
    settings = EngineConfig.from_env().pose
    rows = []
    for npz in sorted(CACHE.glob("*.npz")):
        seq = load(npz)
        old, new = detect_fall(seq), detect_fall_people(seq, settings)
        rows.append({"id": npz.stem[:8], "frames": len(seq.frames),
                     "frames_with_others": sum(bool(f.others) for f in seq.frames),
                     "old": None if old is None else round(old.time_s, 2),
                     "new": None if new is None else round(new.time_s, 2)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=1))
    added = [r for r in rows if r["new"] is not None and r["old"] is None]
    lost = [r for r in rows if r["old"] is not None and r["new"] is None]
    moved = [r for r in rows if r["old"] is not None and r["new"] is not None and r["new"] != r["old"]]
    print(f"recordings {len(rows)}, with a second pose {sum(r['frames_with_others'] > 0 for r in rows)}, "
          f"old falls {sum(r['old'] is not None for r in rows)}, new falls {sum(r['new'] is not None for r in rows)}")
    print("added", [(r["id"], r["new"]) for r in added])
    print("lost", [(r["id"], r["old"]) for r in lost])
    print("moved", [(r["id"], r["old"], r["new"]) for r in moved])


if __name__ == "__main__":
    if sys.argv[1] == "cache":
        cache(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    else:
        compare()
