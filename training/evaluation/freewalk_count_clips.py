"""docs/livingroom-freewalk-protocol.md, change 1 version 2, rule 2: clips for the owner to count foot landings.

For each 9 Nov free walk decided front view (backend/instance/freewalk_log.json): the side stretches the side method
gives strides on, and the longest front stretch the front measurement used. Writes half-speed clips in a shuffled
order to backend/instance/count_clips/C01.mp4 ... and the engine counts to training/data/home/freewalk_count_key.json
(both git-ignored). The owner is shown only the clips.

    python training/evaluation/freewalk_count_clips.py [--workers 6]
"""
from __future__ import annotations

import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
LOG = ROOT / "backend" / "instance" / "freewalk_log.json"
DB = ROOT / "backend" / "instance" / "papa_go.db"
CLIPS = ROOT / "backend" / "instance" / "count_clips"
KEY = ROOT / "training" / "data" / "home" / "freewalk_count_key.json"
SEED = 20261109


def strikes(m, a: float, b: float) -> int:
    ev = (m.events or {}) if m is not None else {}
    return sum(a <= e["time"] <= b for side in ("left_hs", "right_hs") for e in ev.get(side, []))


def one(session_id: str, burst: str) -> dict:
    from app.api.device import read_burst
    from gait_engine.config import EngineConfig
    from gait_engine.gait import measure
    from gait_engine.pipeline import _measure, check_recording
    from gait_engine.pose import PoseSequence
    from gait_engine.quality import assess
    from gait_engine.video_input import open_frame_burst
    from gait_engine.views import FRONT, side_stretches
    cfg = EngineConfig.from_env()
    frames = read_burst(burst)
    seq = check_recording(lambda: open_frame_burst(frames, cfg.limits, name=session_id), cfg).pose
    q = assess(seq, cfg.quality)
    out = {"session": session_id, "view": q.view, "passed": q.passed, "windows": []}
    if not q.passed or q.view != FRONT:
        return out
    t = [f.timestamp_ms / 1000 for f in seq.frames]
    off, segments = _measure(seq, q.view, cfg, None, None)
    on_cfg = replace(cfg, gait=replace(cfg.gait, mixed_view_strides=True))
    on, _ = _measure(seq, q.view, on_cfg, None, None)
    for s, e in side_stretches(seq, cfg.quality):
        sm = measure(PoseSequence(seq.source, seq.frames[s:e], seq.model), cfg.gait, None)
        if sm.strides:
            a, b = t[s], t[e - 1]
            ev = sorted(e["time"] for side in ("left_hs", "right_hs") for e in (sm.events or {}).get(side, []))
            out["windows"].append({"kind": "side", "start_s": a, "end_s": b, "engine": strikes(sm, a, b),
                                   "strides": len(sm.strides), "strike_times": ev})
    if segments:
        g = max(segments, key=lambda g: (g.end - g.start, -g.start))
        a, b = t[g.start], t[g.end - 1]
        out["windows"].append({"kind": "front", "start_s": a, "end_s": b, "direction": g.direction,
                               "engine_off": strikes(off, a, b), "engine_on": strikes(on, a, b)})
    return out


def write_clip(path: Path, frames, a_ms: float, b_ms: float) -> int:
    import cv2
    import numpy as np
    t0 = frames[0][0]
    sel = [(ts - t0, jpg) for ts, jpg in frames if a_ms <= ts - t0 <= b_ms]
    if len(sel) < 2:
        return 0
    fps = (len(sel) - 1) / max((sel[-1][0] - sel[0][0]) / 1000, 1e-3)
    first = cv2.imdecode(np.frombuffer(sel[0][1], np.uint8), cv2.IMREAD_COLOR)
    h, w = first.shape[:2]
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps / 2, (w, h))   # half speed
    for _, jpg in sel:
        vw.write(cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR))
    vw.release()
    return len(sel)


def main() -> None:
    import sqlite3
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
    log = json.loads(LOG.read_text(encoding="utf-8"))
    db = sqlite3.connect(DB)
    jobs = []
    for w in log["walks"]:
        row = db.execute("select m.id, v.stored_path, m.excluded_reason from monitoring_sessions m join gait_videos v "
                         "on v.session_id = m.id where m.id like ?", (w["session"] + "%",)).fetchone()
        if row and row[2] is None and w["kind"] in (1, 2, 5, 6):
            jobs.append((row[0], row[1], w["kind"]))
    with ProcessPoolExecutor(workers) as ex:
        results = list(ex.map(one, [j[0] for j in jobs], [j[1] for j in jobs]))
    from app.api.device import read_burst
    windows = []
    for (sid, burst, kind), r in zip(jobs, results):
        print(f"{sid[:8]} kind {kind} view {r['view']} passed {r['passed']} windows "
              f"{[(x['kind'], round(x['start_s'], 1), round(x['end_s'], 1)) for x in r['windows']]}", flush=True)
        for x in r["windows"]:
            windows.append({**x, "session": sid, "walk_kind": kind, "burst": burst})
    random.Random(SEED).shuffle(windows)
    CLIPS.mkdir(parents=True, exist_ok=True)
    for k, x in enumerate(windows, 1):
        x["clip"] = f"C{k:02d}.mp4"
        frames = read_burst(x["burst"])
        x["clip_frames"] = write_clip(CLIPS / x["clip"], frames, x["start_s"] * 1000, x["end_s"] * 1000)
    KEY.write_text(json.dumps({"seed": SEED, "windows": windows}, indent=1), encoding="utf-8")
    print(f"{len(windows)} clips ({sum(x['kind'] == 'side' for x in windows)} side, "
          f"{sum(x['kind'] == 'front' for x in windows)} front) in {CLIPS}")


if __name__ == "__main__":
    main()
