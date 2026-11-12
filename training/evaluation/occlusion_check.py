"""docs/livingroom-freewalk-protocol.md change 2 (legs hidden by furniture): off vs on, measurement only.

    python training/evaluation/occlusion_check.py freewalk <folder of 9 Nov free-walk pose npz>
    python training/evaluation/occlusion_check.py cached <cache folder> [...]       # cache_tile_poses.py format
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "gait_engine"))
LIMIT = 0.1
LEGS = ([25, 27, 29, 31], [26, 28, 30, 32])


def load_freewalk(path: Path):
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.video_input import SourceInfo
    d = np.load(path)
    lm, t = d["landmarks"], d["t"]
    frames = [PoseFrame(i, int(t[i]), True, 128.0, 0 if np.isnan(lm[i, 0, 0]) else 1,
                        None if np.isnan(lm[i, 0, 0]) else lm[i].astype(np.float32)) for i in range(len(t))]
    return PoseSequence(SourceInfo("frame_burst", path.stem, float(d["fps"]), len(t), int(d["w"]), int(d["h"])), frames)


def run(seq, cfg):
    from gait_engine.pipeline import measure_for_view
    from gait_engine.quality import assess
    q = assess(seq, cfg.quality)
    m = measure_for_view(seq, q.view, cfg) if q.passed else None
    cad = None if m is None or "cadence" not in m.metrics else m.metrics["cadence"].value
    return q.passed, q.view, (m.strides if m is not None else []), cad


def hidden_times(seq) -> np.ndarray:
    return np.array([f.timestamp_ms / 1000 for f in seq.frames if f.landmarks is not None
                     and max(float(f.landmarks[LEGS[0], 3].mean()), float(f.landmarks[LEGS[1], 3].mean())) < LIMIT])


def main() -> None:
    from gait_engine.config import EngineConfig
    off = EngineConfig.from_env()
    on = replace(off, gait=replace(off.gait, occlusion_max_leg_visibility=LIMIT))
    mode, folders = sys.argv[1], [Path(p) for p in sys.argv[2:]]
    kinds = {}
    if mode == "freewalk":
        log = json.loads((ROOT / "backend" / "instance" / "freewalk_log.json").read_text(encoding="utf-8"))
        kinds = {w["session"]: w["kind"] for w in log["walks"]}
        from cache_tile_poses import load as _unused  # noqa: F401  (same import path as the cached mode)
    from cache_tile_poses import load
    lost = moved = 0
    for folder in folders:
        for p in sorted(x for x in folder.glob("*.npz") if ".part" not in x.name):
            seq = load_freewalk(p) if mode == "freewalk" else load(p)
            a, b = run(seq, off), run(seq, on)
            kind = next((k for s, k in kinds.items() if p.stem.startswith(s)), None)
            ht = hidden_times(seq)
            overlap = lambda strides: sum(any((s.start_s <= t) & (t <= s.start_s + s.duration_s) for t in ht) for s in strides)
            d = None if a[3] is None or b[3] is None else b[3] - a[3]
            if a[3] is not None and b[3] is None:
                lost += 1
            if d is not None and abs(d) > 1 and kind in (1, 2, 5, 6):
                moved += 1
            flag = "" if (a[3] is None or b[3] is not None) and (d is None or abs(d) <= 1) else "  <--"
            print(f"{folder.name[:10]:10s} {p.stem[:8]} kind {kind} {a[1] or '-':5s} hidden {len(ht) / len(seq.frames):4.0%} "
                  f"strides {len(a[2]):2d}->{len(b[2]):2d} overlapping hidden {overlap(a[2])}->{overlap(b[2])} "
                  f"cadence {a[3] if a[3] is None else round(a[3], 1)} -> {b[3] if b[3] is None else round(b[3], 1)}{flag}")
    print(f"lost cadence {lost}; kinds 1/2/5/6 moved > 1 step/min {moved}")


if __name__ == "__main__":
    main()
