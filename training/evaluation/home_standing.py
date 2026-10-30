"""Owner's home walks: how many front-view strides fall where the person is standing, not walking?

    python training/evaluation/home_standing.py cache [--workers 4]   # pose once per kept recording
    python training/evaluation/home_standing.py audit                 # stored strides against body movement
    python training/evaluation/home_standing.py compare               # engine without and with front_min_still_s

Recordings come from the sway-test profile (backend/instance/sway_home_log.json). Pose is run on each session's
uploaded frames, exactly what the backend analysed, not on the re-encoded kept .webm (its frame rate differs).
Poses go to training/data/home/pose_cache_burst/ (git-ignored).
Writes results/home_standing.json.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from scipy.signal import butter, filtfilt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(HERE))
INSTANCE = ROOT / "backend" / "instance"
POSES = ROOT / "training" / "data" / "home" / "pose_cache_burst"
OUT = HERE / "results" / "home_standing.json"

STILL_RATE_PER_S = 0.08    # same limit as the view decision (front_min_size_change_per_s)


def sessions() -> list[dict]:
    log = json.loads((INSTANCE / "sway_home_log.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(f"file:{(INSTANCE / 'papa_go.db').as_posix()}?mode=ro", uri=True)
    rows = db.execute(
        """select s.id, coalesce(s.captured_at, s.created_at), a.id, a.frames_total, a.duration_s, a.fps
           from monitoring_sessions s join gait_analyses a on a.session_id = s.id
           where s.elderly_id = ? and a.quality_passed = 1 and a.view = 'front' order by 2, a.duration_s""",
        (log["profile"],))
    out = []
    for sid, when, aid, frames, dur, fps in rows.fetchall():
        local = datetime.fromisoformat(when[:19]) + timedelta(hours=8)
        strides = db.execute("select side, start_s, duration_s from gait_strides where analysis_id = ?", (aid,)).fetchall()
        out.append({"session": sid, "local": local.strftime("%d %b %H:%M:%S"), "day": local.date().isoformat(),
                    "frames": frames, "duration_s": dur, "fps": fps, "excluded": sid in log["excluded"],
                    "burst": db.execute("select stored_path from gait_videos where session_id = ?", (sid,)).fetchone()[0],
                    "strides": sorted((float(a), float(b), s) for s, a, b in strides)})
    return out


def npz_of(s: dict) -> Path:
    return POSES / f"{s['session']}.npz"


def cache_one(s: dict) -> str:
    name, out = s["session"][:8], npz_of(s)
    if out.exists():
        return f"{name} cached"
    sys.path.insert(0, str(ROOT / "backend"))
    from app.burst_format import parse
    frames = []
    for chunk in sorted(Path(s["burst"]).glob("*.pgb")):
        frames += parse(chunk.read_bytes(), 10_000, 2_000_000)
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_frame_burst
    cfg = EngineConfig.from_env()
    seq = check_recording(lambda: open_frame_burst(frames, name="device burst"), cfg).pose
    if seq is None:
        return f"{name} no pose"
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(  # same format as front_coverage.py, for evaluate.load_pose
        out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
        decoded=np.array([f.decoded for f in seq.frames]),
        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
        people=np.array([f.people for f in seq.frames]), fps=seq.source.fps, width=seq.source.width,
        height=seq.source.height, frame_count=seq.source.frame_count or len(seq.frames), model=seq.model,
        name=seq.source.name)
    return f"{name} {len(seq.frames)} frames"


def moving(npz: Path) -> tuple[np.ndarray, np.ndarray]:
    """(times, moving?): the smoothed body size or the sideways hip position is changing."""
    d = np.load(npz)
    lm, t, fps = d["landmarks"], d["timestamps_ms"] / 1000, float(d["fps"])
    w, h = float(d["width"]), float(d["height"])
    ok = ~np.isnan(lm[:, 11, 0]) & ~np.isnan(lm[:, 23, 0])
    px = lm[:, :, :2] * [w, h]
    torso = np.linalg.norm(px[:, [11, 12]].mean(1) - px[:, [23, 24]].mean(1), axis=1)
    hip_x = px[:, [23, 24], 0].mean(1)
    size = np.interp(t, t[ok], np.log(torso[ok]))
    hip = np.interp(t, t[ok], hip_x[ok]) / np.interp(t, t[ok], torso[ok])
    b, a = butter(2, min(1.0 / (fps / 2), 0.99))
    rate = np.abs(np.gradient(filtfilt(b, a, size), t))
    side = np.abs(np.gradient(filtfilt(b, a, hip), t))
    return t, (rate >= STILL_RATE_PER_S) | (side >= 0.5)       # 0.5 torso lengths per second sideways


def audit() -> None:
    rows = []
    for s in sessions():
        npz = npz_of(s)
        t, mov = moving(npz)
        standing = [x for x in s["strides"] if mov[(t >= x[0]) & (t <= x[0] + x[1])].mean() < 0.5]
        durs = [x[1] for x in s["strides"]]
        keep = [x[1] for x in s["strides"] if x not in standing]
        cv = lambda v: float(np.std(v) / np.mean(v) * 100) if len(v) > 1 else None
        rows.append({"session": s["session"][:8], "local": s["local"], "excluded": s["excluded"],
                     "strides": len(durs), "standing": len(standing), "last_moving_s": round(float(t[mov][-1]), 1),
                     "end_s": round(float(t[-1]), 1), "cv_now": cv(durs), "cv_without": cv(keep),
                     "standing_at": [round(x[0], 1) for x in standing]})
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    for r in rows:
        print(r["local"], r["session"], "EX" if r["excluded"] else "  ", r["strides"], r["standing"], r.get("last_moving_s"),
              r.get("end_s"), None if r.get("cv_now") is None else round(r["cv_now"], 1),
              None if r.get("cv_without") is None else round(r["cv_without"], 1), r.get("standing_at"))


def compare() -> None:
    """docs/front-standing-protocol.md rules 1 and 2. Strides are measured from the cached pose both ways."""
    from dataclasses import replace

    from evaluate import load_pose
    from gait_engine import quality
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import measure_for_view
    base = EngineConfig.from_env()
    rows = []
    for s in sessions():
        npz = npz_of(s)
        seq = load_pose(npz)
        q = quality.assess(seq, base.quality)
        t, mov = moving(npz)
        row = {"session": s["session"][:8], "local": s["local"], "excluded": s["excluded"], "passed": q.passed}
        for key, value in (("off", 0.0), ("on", 0.8)):
            cfg = replace(base, gait=replace(base.gait, front_min_still_s=value))
            m = measure_for_view(seq, q.view, cfg)
            st = [(x.start_s, x.duration_s) for x in m.strides]
            standing = sum(mov[(t >= a) & (t <= a + b)].mean() < 0.5 for a, b in st)
            cad = m.metrics["cadence"].value
            cv = m.metrics["stride_time_variability"].value
            row[key] = {"strides": len(st), "standing": int(standing), "moving": len(st) - int(standing),
                        "cadence": None if cad is None else round(cad, 1), "cv": None if cv is None else round(cv, 1)}
        rows.append(row)
    done = [r for r in rows if not r["excluded"]]
    total = {k: {f: sum(r[k][f] for r in done) for f in ("strides", "standing", "moving")} for k in ("off", "on")}
    lost = [r["local"] for r in done if r["off"]["strides"] >= 2 and r["on"]["strides"] == 0]
    result = {"recordings": len(done), "total": total, "lost_all": lost, "rows": rows}
    (HERE / "results" / "home_standing_compare.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    for r in rows:
        print(r["local"], r["session"], "EX" if r["excluded"] else "  ", r["off"], r["on"])
    print(total, "lost all:", lost)


def main() -> None:
    if sys.argv[1] == "cache":
        POSES.mkdir(parents=True, exist_ok=True)
        n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
        with ProcessPoolExecutor(n) as ex:
            for msg in ex.map(cache_one, sessions()):
                print(msg, flush=True)
    elif sys.argv[1] == "compare":
        compare()
    else:
        audit()


if __name__ == "__main__":
    main()
