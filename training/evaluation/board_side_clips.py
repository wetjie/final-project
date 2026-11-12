"""docs/livingroom-freewalk-protocol.md, "Board side view", rule 2: clips for the owner to count foot contacts.

For each board side walk of the set (10 Nov 2026 from 02:25 MYT, device "Corridor ESP32") that passed rule 1 (side
view, cadence published): the longest crossing found by `views.side_stretches`, and the engine's heel strikes inside it
from the walk's own side measurement. Half-speed clips in a shuffled order go to backend/instance/count_clips_side/
S01.mp4 ... and the engine counts to training/data/home/board_side_count_key.json (both git-ignored). The owner is
shown only the clips.

    python training/evaluation/board_side_clips.py
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(HERE))
DB = ROOT / "backend" / "instance" / "papa_go.db"
CLIPS = ROOT / "backend" / "instance" / "count_clips_side"
KEY = ROOT / "training" / "data" / "home" / "board_side_count_key.json"
SEED = 20261110
SINCE_UTC = "2026-11-09 18:25:00"          # 02:25 MYT, when the rule was written


def main() -> None:
    from app.api.device import read_burst
    from freewalk_count_clips import strikes, write_clip
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import _measure, check_recording
    from gait_engine.quality import assess
    from gait_engine.video_input import open_frame_burst
    from gait_engine.views import SIDE, side_stretches
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = db.execute(
        "select s.id, v.stored_path, a.view, (select status from gait_metrics m where m.analysis_id = a.id and "
        "m.name = 'cadence') from monitoring_sessions s join gait_videos v on v.session_id = s.id join gait_analyses a "
        "on a.session_id = s.id where s.device_id like 'dd2491%' and datetime(s.created_at) >= datetime(?) "
        "order by s.created_at", (SINCE_UTC,)).fetchall()
    cfg = EngineConfig.from_env()
    windows = []
    for order, (sid, burst, view, cad) in enumerate(rows, 1):
        if view != SIDE or cad != "measured":
            print(f"{order:2d} {sid[:8]} not in rule 2 (view {view}, cadence {cad})")
            continue
        frames = read_burst(burst)
        seq = check_recording(lambda: open_frame_burst(frames, cfg.limits, name=sid), cfg).pose
        q = assess(seq, cfg.quality)
        m, _ = _measure(seq, q.view, cfg, None, None)
        t = [f.timestamp_ms / 1000 for f in seq.frames]
        st = side_stretches(seq, cfg.quality)
        if not st:
            print(f"{order:2d} {sid[:8]} view {q.view}: no crossing found")
            windows.append({"session": sid, "order": order, "start_s": None, "end_s": None, "engine": None})
            continue
        s, e = max(st, key=lambda r: (t[r[1] - 1] - t[r[0]], -r[0]))
        a, b = t[s], t[e - 1]
        windows.append({"session": sid, "order": order, "start_s": a, "end_s": b, "engine": strikes(m, a, b),
                        "burst": burst})
        print(f"{order:2d} {sid[:8]} view {q.view} crossings {len(st)}, longest {a:.1f}-{b:.1f} s", flush=True)
    clips = [w for w in windows if w["start_s"] is not None]
    random.Random(SEED).shuffle(clips)
    CLIPS.mkdir(parents=True, exist_ok=True)
    for k, w in enumerate(clips, 1):
        w["clip"] = f"S{k:02d}.mp4"
        w["clip_frames"] = write_clip(CLIPS / w["clip"], read_burst(w["burst"]), w["start_s"] * 1000, w["end_s"] * 1000)
    KEY.write_text(json.dumps({"seed": SEED, "since_utc": SINCE_UTC, "windows": windows}, indent=1), encoding="utf-8")
    print(f"{len(clips)} clips in {CLIPS}")


if __name__ == "__main__":
    main()
