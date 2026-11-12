"""docs/sway-anomaly-protocol.md, wiring: the engine's copy (gait_engine/sway_anomaly.py) must give the same windows,
thresholds and scores as the frozen script (training/evaluation/sway_anomaly.py) on every cached walk of the real
test. The engine copy is fed a real PoseSequence built from the cache, as in the backend.

    python training/evaluation/sway_port_check.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "gait_engine"))
import sway_anomaly as frozen  # noqa: E402

FROZEN_SHA = "2901fa7c34a532bb"


def as_pose_sequence(sid: str):
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.video_input import SourceInfo
    t, lm, w, h, fps, view = frozen.load(sid)
    frames = [PoseFrame(i, int(round(t[i] * 1000)), True, None, 0 if np.isnan(lm[i, 0, 0]) else 1,
                        None if np.isnan(lm[i, 0, 0]) else lm[i]) for i in range(len(t))]
    return PoseSequence(SourceInfo("frame_burst", sid, fps, len(t), int(w), int(h)), frames), view


def main() -> None:
    sha = hashlib.sha256((HERE / "sway_anomaly.py").read_bytes()).hexdigest()
    assert sha.startswith(FROZEN_SHA), f"frozen script changed: {sha[:16]}"
    from gait_engine import sway_anomaly as port
    from gait_engine.config import EngineConfig
    cfg = EngineConfig.from_env()
    rows = json.loads(frozen.SCORES.read_text(encoding="utf-8"))["rows"]
    walks = [r for r in rows if r["role"] in ("normal, baseline", "normal, scored", "sway")]
    a, b, worst = {}, {}, 0.0
    for r in walks:
        sid = r["session"]
        a[sid] = frozen.windows(sid)
        seq, view = as_pose_sequence(sid)
        b[sid] = port.windows(seq, cfg, **port.FROZEN_7) if view == "front" else []   # guards off
        if len(a[sid]) != len(b[sid]):
            print("DIFFERENT window count", sid[:8], len(a[sid]), len(b[sid]))
            continue
        for x, y in zip(a[sid], b[sid]):
            worst = max(worst, abs(x["t"] - y["t"]), *(abs(x[f] - y[f]) for f in port.FEATURES))
    normal = [r["session"] for r in walks if r["role"] != "sway"]
    sway = [r["session"] for r in walks if r["role"] == "sway"]
    ta, tb = frozen.threshold([a[s] for s in normal]), port.threshold([b[s] for s in normal])
    ma, mb = frozen.fit([a[s] for s in normal]), port.fit([b[s] for s in normal])
    sa = [frozen.walk_score(a[s], ma)[0] for s in sway]
    sb = [port.walk_score(b[s], mb)[0] for s in sway]
    print(f"frozen sha {sha[:16]}; walks {len(walks)} ({len(normal)} normal, {len(sway)} sway); "
          f"windows {sum(map(len, a.values()))} vs {sum(map(len, b.values()))}; largest feature difference {worst:.2e}")
    print(f"threshold frozen {ta:.6f} port {tb:.6f}; sway scores identical: "
          f"{all((x is None and y is None) or (x is not None and y is not None and abs(x - y) < 1e-9) for x, y in zip(sa, sb))}")
    print("flagged frozen", sum(s is not None and s > ta for s in sa), "port", sum(s is not None and s > tb for s in sb),
          "of", len(sway))


if __name__ == "__main__":
    main()
