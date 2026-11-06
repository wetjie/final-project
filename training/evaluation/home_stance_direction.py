"""Owner's question (2 Nov 2026): are front-view stance % values wrong because left and right swap after a turn?
Walking away, the camera sees the back, and the pose model may label the legs the other way round.

Re-runs the engine on one day's home recordings (uploaded bursts, not the re-encoded kept videos) and splits
each stride's stance % by side and by the direction of the stretch it lies in (towards / away). If the labels
swap, left-towards should match right-away and the other way round.

    python training/evaluation/home_stance_direction.py [YYYY-MM-DD local day, default 2026-11-02]
"""
from __future__ import annotations

import json
import sqlite3
import statistics as st
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
DB = ROOT / "backend" / "instance" / "papa_go.db"
PROFILE = json.loads((ROOT / "backend" / "instance" / "sway_home_log.json").read_text(encoding="utf-8"))["profile"]
LOCAL = timezone(timedelta(hours=8))


def sessions(day: date) -> list[tuple[str, str]]:
    start = datetime.combine(day, datetime.min.time(), LOCAL).astimezone(timezone.utc).replace(tzinfo=None)
    c = sqlite3.connect(DB)
    return c.execute(
        "select s.id, v.stored_path from monitoring_sessions s join gait_videos v on v.session_id = s.id "
        "where s.elderly_id = ? and s.created_at >= ? and s.created_at < ? order by s.created_at",
        (PROFILE, str(start), str(start + timedelta(days=1)))).fetchall()


def main() -> None:
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import _front_segments, analyse_detailed
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import open_frame_burst

    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 11, 2)
    cfg = EngineConfig.from_env()
    groups: dict[tuple[str, str], list[float]] = {}
    for sid, path in sessions(day):
        frames = []
        for chunk in sorted(Path(path).glob("chunk_*")):
            frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
        d = analyse_detailed(lambda: open_frame_burst(frames), DataOrigin.DEVICE, cfg)
        seq = d.check.pose
        if d.result.quality.view != "front":
            print(sid[:8], "not front, skipped")
            continue
        t0 = seq.frames[0].timestamp_ms
        times = [(f.timestamp_ms - t0) / 1000 for f in seq.frames]
        segs = [(times[s.start], times[min(s.end, len(times)) - 1], s.direction)
                for s in _front_segments(seq, "front", cfg)]
        row = {}
        for r in d.result.strides:
            if r.stance_pct is None:
                continue
            direction = next((dr for a, b, dr in segs if a - 0.05 <= r.start_s <= b), "outside")
            groups.setdefault((r.side, direction), []).append(r.stance_pct)
            row.setdefault((r.side, direction), []).append(r.stance_pct)
        print(sid[:8], {f"{k[0]}-{k[1]}": round(st.median(v), 1) for k, v in sorted(row.items())})
    print("\nall walks: median stance % (n)")
    for k in sorted(groups):
        print(f"  {k[0]:5s} {k[1]:8s} {st.median(groups[k]):5.1f}  ({len(groups[k])})")


if __name__ == "__main__":
    main()
