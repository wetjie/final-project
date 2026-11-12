"""docs/sway-anomaly-protocol.md, iteration 9 in use (engine 0.3.14): recompute the stored sway windows of the
sway-test profile's front-view walks from the pose cache with the engine's windows (iteration 9's guards). First checks
that the cache gives the stored windows with the guards off (the same poses), then writes the new windows. Back up the
database first.

    python training/evaluation/sway_reanalyse_windows.py [--write]
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
DB = ROOT / "backend" / "instance" / "papa_go.db"
CACHE = ROOT / "training" / "data" / "home" / "pose_cache"
PROFILE = json.loads((ROOT / "backend" / "instance" / "sway_home_log.json").read_text(encoding="utf-8"))["profile"]


def main() -> None:
    from gait_engine.config import EngineConfig
    from gait_engine.sway_anomaly import FEATURES, FROZEN_7, ITERATION_9, windows_from_arrays
    cfg = EngineConfig.from_env()
    db = sqlite3.connect(DB)
    rows = db.execute("select a.id, s.id, a.sway_windows from gait_analyses a join monitoring_sessions s on "
                      "s.id = a.session_id where s.elderly_id = ? and a.sway_windows is not null", (PROFILE,)).fetchall()
    same, differ, missing, updates = 0, [], [], []
    for aid, sid, stored in rows:
        f = CACHE / f"{sid}.npz"
        if not f.exists():
            missing.append(sid[:8])
            continue
        d = np.load(f)
        args = (d["t"], d["landmarks"], float(d["width"]), float(d["height"]), float(d["fps"]), cfg)
        old = json.loads(stored) if isinstance(stored, str) else stored
        off = windows_from_arrays(*args, **FROZEN_7)
        ok = len(off) == len(old) and all(abs(a["t"] - b["t"]) < 1e-6 and
                                          all(abs(a[k] - b[k]) < 1e-6 for k in FEATURES) for a, b in zip(off, old))
        if not ok:
            differ.append((sid[:8], len(old), len(off)))
            continue
        same += 1
        updates.append((json.dumps(windows_from_arrays(*args, **ITERATION_9)), aid))
    print(f"{len(rows)} walks with windows: cache reproduces the stored windows for {same}; differ {differ}; "
          f"not cached {missing}")
    if "--write" in sys.argv:
        db.executemany("update gait_analyses set sway_windows = ? where id = ?", updates)
        db.commit()
        print(f"written: {len(updates)}")


if __name__ == "__main__":
    main()
