"""Why do front-view speed estimates of one person's home walks range from 0.15 to 0.75 m/s (2 Nov 2026)?

Re-runs the engine on one day's home recordings (uploaded bursts) and prints, per straight stretch, its
direction, length, the fitted speed and whether the distance to the camera reverses inside it.

    python training/evaluation/home_speed.py [YYYY-MM-DD local day, default 2026-11-02]
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
from scipy.signal import butter, filtfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from home_stance_direction import DB, PROFILE, ROOT, sessions  # noqa: E402


def main() -> None:
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.frontal import TORSO_HEIGHT_RATIO
    from gait_engine.pipeline import _front_segments, analyse_detailed
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import open_frame_burst
    from gait_engine.views import torso_lengths

    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 11, 2)
    c = sqlite3.connect(DB)
    height, vfov = c.execute("select e.height_cm, d.camera_vfov_deg from elderly_users e join devices d on "
                             "d.elderly_id = e.id where e.id = ? and d.camera_vfov_deg is not null", (PROFILE,)).fetchone()
    cfg = EngineConfig.from_env()
    for sid, path in sessions(day):
        frames = []
        for chunk in sorted(Path(path).glob("chunk_*")):
            frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
        d = analyse_detailed(lambda: open_frame_burst(frames), DataOrigin.DEVICE, cfg)
        seq = d.check.pose
        if d.result.quality.view != "front":
            continue
        fps = seq.source.fps
        f_px = (seq.source.height / 2) / np.tan(np.radians(vfov) / 2)
        torso_m = TORSO_HEIGHT_RATIO * height / 100
        torso = torso_lengths(seq)
        b, a = butter(2, min(1.0 / (fps / 2), 0.99))
        t0 = seq.frames[0].timestamp_ms / 1000
        print(sid[:8])
        for g in _front_segments(seq, "front", cfg):
            if g.end - g.start <= 3 * max(len(a), len(b)):
                continue
            tt = np.array([seq.frames[i].timestamp_ms / 1000 for i in range(g.start, g.end)])
            z = f_px * torso_m / np.exp(filtfilt(b, a, np.log(torso[g.start:g.end])))
            fit = abs(np.polyfit(tt, z, 1)[0])
            vz = np.gradient(z, tt)
            print(f"   {tt[0] - t0:5.1f}-{tt[-1] - t0:5.1f}s {g.direction:7s} Z {z.min():.1f}-{z.max():.1f} m  "
                  f"fit {fit:.2f}  median|dZ/dt| {np.median(np.abs(vz)):.2f}  "
                  f"approach {np.mean(vz < 0):.0%}  recede {np.mean(vz > 0):.0%}")


if __name__ == "__main__":
    main()
