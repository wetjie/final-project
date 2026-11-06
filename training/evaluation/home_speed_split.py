"""docs/front-speed-protocol.md, rule 2: one day's home walks, front speed with `front_speed_split`
"off" and "turns" (or "sign"). Every walk with a speed must keep one; the spread between walks (CV) must fall.

    python training/evaluation/home_speed_split.py [YYYY-MM-DD local day, default 2026-11-02] [turns|sign]
"""
from __future__ import annotations

import sqlite3
import statistics as st
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
MODE = sys.argv[2] if len(sys.argv) > 2 else "turns"   # front_speed_split value to compare with "off"
sys.path.insert(0, str(HERE))
from home_stance_direction import DB, PROFILE, sessions  # noqa: E402


def main() -> None:
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import analyse_detailed
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import open_frame_burst

    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 11, 2)
    c = sqlite3.connect(DB)
    height, vfov = c.execute("select e.height_cm, d.camera_vfov_deg from elderly_users e join devices d on "
                             "d.elderly_id = e.id where e.id = ? and d.camera_vfov_deg is not null", (PROFILE,)).fetchone()
    subject = SimpleNamespace(height_m=height / 100, camera_vfov_deg=vfov, age=None, sex=None)
    base = EngineConfig.from_env()
    res = {"off": [], "on": []}
    print("mode", MODE)
    for sid, path in sessions(day):
        frames = []
        for chunk in sorted(Path(path).glob("chunk_*")):
            frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
        row = [sid[:8]]
        for name, split in (("off", "off"), ("on", MODE)):
            cfg = replace(base, gait=replace(base.gait, front_speed_split=split))
            m = analyse_detailed(lambda: open_frame_burst(frames), DataOrigin.DEVICE, cfg, subject).result.metrics
            sp, sl = m["walking_speed"].value, m["stride_length"].value
            res[name].append(sp)
            row += [name, sp, sl]
        print(*row, flush=True)
    for name, v in res.items():
        have = [x for x in v if x is not None]
        cv = st.pstdev(have) / st.mean(have) * 100 if len(have) >= 2 else None
        print(f"{name}: {len(have)} of {len(v)} with a speed, median {st.median(have):.2f} m/s, "
              f"range {min(have):.2f}-{max(have):.2f}, CV {cv:.1f} %")


if __name__ == "__main__":
    main()
