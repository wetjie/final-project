"""docs/placement-protocol.md, tile retry on the owner's home front recordings: analyses each sway-profile front
recording (uploaded bursts) twice with the current engine, without and with `--mode` (comma-separated PoseSettings
flags, default retry_tiles,never_switch_to_non_person), and compares them.
Rule (revised 5 Nov 2026): no recording loses strides; cadence of the shared strides (same side, start within 0.15 s)
moves by at most 1 step/min. The whole-recording cadence change is reported.

    python training/evaluation/home_tiles.py [--workers 2] [--mode a,b]
"""
from __future__ import annotations

import json
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
DB = ROOT / "backend" / "instance" / "papa_go.db"
PROFILE = json.loads((ROOT / "backend" / "instance" / "sway_home_log.json").read_text(encoding="utf-8"))["profile"]
MATCH_S = 0.15


def _cad(r):
    m = r.metrics.get("cadence")
    return None if m is None or m.value is None else round(m.value, 2)


def shared(a, b):
    """Pairs of strides (same side, start within MATCH_S) from runs a and b."""
    out, used = [], set()
    for x in a:
        best = None
        for j, y in enumerate(b):
            if j not in used and y.side == x.side and abs(y.start_s - x.start_s) <= MATCH_S:
                if best is None or abs(y.start_s - x.start_s) < abs(b[best].start_s - x.start_s):
                    best = j
        if best is not None:
            used.add(best)
            out.append((x, b[best]))
    return out


def one(item):
    sid, path, flags = item
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import analyse_detailed
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import open_frame_burst
    frames = []
    for chunk in sorted(Path(path).glob("chunk_*")):
        frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
    base = EngineConfig.from_env()
    cfg = replace(base, pose=replace(base.pose, **{f: True for f in flags}))
    r0 = analyse_detailed(lambda: open_frame_burst(frames), DataOrigin.DEVICE, base).result
    r1 = analyse_detailed(lambda: open_frame_burst(frames), DataOrigin.DEVICE, cfg).result
    pairs = shared(r0.strides, r1.strides)
    sc = None
    if pairs:
        t0 = sum(p[0].duration_s for p in pairs) / len(pairs)
        t1 = sum(p[1].duration_s for p in pairs) / len(pairs)
        sc = round(120 / t1 - 120 / t0, 2)
    return sid, len(r0.strides), len(r1.strides), _cad(r0), _cad(r1), len(pairs), sc, r0.quality.passed, r1.quality.passed


def main() -> None:
    c = sqlite3.connect(DB)
    flags = (sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv
             else "retry_tiles,never_switch_to_non_person").split(",")
    items = c.execute(
        "select s.id, v.stored_path from monitoring_sessions s join gait_videos v on v.session_id = s.id "
        "join gait_analyses a on a.session_id = s.id "
        "where s.elderly_id = ? and a.view = 'front' and v.stored_path is not null order by s.created_at",
        (PROFILE,)).fetchall()
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 2
    lost = moved = gained = 0
    print(f"mode {flags}", flush=True)
    with ProcessPoolExecutor(n) as ex:
        for sid, s0, s1, c0, c1, k, sc, p0, p1 in ex.map(one, [(i, p, flags) for i, p in items]):
            d = None if c0 is None or c1 is None else round(c1 - c0, 2)
            lost += s1 < s0
            gained += s1 > s0
            moved += sc is not None and abs(sc) > 1
            flag = " <-- fewer strides" if s1 < s0 else (" <-- shared cadence moved" if sc is not None and abs(sc) > 1 else "")
            print(f"{sid[:8]} passed {p0}->{p1} strides {s0} -> {s1} shared {k} shared-cadence change {sc} "
                  f"cadence {c0} -> {c1} ({d}){flag}", flush=True)
    print(f"{len(items)} recordings; fewer strides {lost}; more strides {gained}; shared cadence moved > 1 step/min {moved}")


if __name__ == "__main__":
    main()
