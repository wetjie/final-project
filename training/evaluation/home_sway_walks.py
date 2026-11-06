"""Diagnosis only (docs/sway-alert-protocol.md, after the sway walks were scored on 4 Nov 2026; the rule is frozen
and nothing here changes it): for each logged sway walk, how many strides and stretches the engine found, every
stride's sideways sway in time order, which strides the frozen rule kept, and the reversal times.

    python training/evaluation/home_sway_walks.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from home_stance_direction import DB, ROOT  # noqa: E402

LOG = ROOT / "backend" / "instance" / "sway_home_log.json"


def main() -> None:
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.frontal import reversal_times
    from gait_engine.pipeline import _front_segments, analyse_detailed
    from gait_engine.schemas import DataOrigin
    from gait_engine.stability import sway_ranges
    from gait_engine.video_input import open_frame_burst
    from gait_engine.views import torso_lengths

    walks = json.loads(LOG.read_text(encoding="utf-8"))["sway_walks"]
    c = sqlite3.connect(DB)
    cfg = EngineConfig.from_env()
    g = cfg.gait
    for sid, kind in walks.items():
        path = c.execute("select stored_path from gait_videos where session_id = ?", (sid,)).fetchone()[0]
        frames = []
        for chunk in sorted(Path(path).glob("chunk_*")):
            frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
        d = analyse_detailed(lambda: open_frame_burst(frames), DataOrigin.DEVICE, cfg)
        seq = d.check.pose
        q = d.result.quality
        t0 = seq.frames[0].timestamp_ms / 1000
        print(f"{sid[:8]} {kind:7s} view {q.view} passed {q.passed} strides {len(d.result.strides)}")
        if q.view != "front":
            continue
        segs = _front_segments(seq, "front", cfg)
        print("   stretches", [(round(seq.frames[s.start].timestamp_ms / 1000 - t0, 1),
                                round(seq.frames[s.end - 1].timestamp_ms / 1000 - t0, 1), s.direction) for s in segs])
        turns = reversal_times(seq, torso_lengths(seq), g.front_reversal_min_pass_s)
        print("   turns at", [round(x - t0, 1) for x in turns])
        every = sway_ranges(seq, segs, d.result.strides)
        print("   every stride  ", [round(x, 2) for x in every])
        kept = sway_ranges(seq, segs, d.result.strides, turns, g.front_sway_turn_margin_s, g.front_sway_skip_end_strides)
        print("   kept (frozen) ", [round(x, 2) for x in kept], "peak", d.result.sway.peak if d.result.sway else None)
        warn = [w for w in d.result.warnings if "experimental" not in w]
        if not d.result.strides:
            print("   warnings", warn[-2:])


if __name__ == "__main__":
    main()
