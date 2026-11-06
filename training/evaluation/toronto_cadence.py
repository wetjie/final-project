"""docs/front-older-protocol.md, cadence estimate trial: engine cadence against steady Xsens strides on Toronto.

    python training/evaluation/toronto_cadence.py
"""
from __future__ import annotations

import json
import os
from dataclasses import replace

import numpy as np

import toronto_check as tc
import toronto_compare as cmp
from evaluate import load_pose


def main() -> None:
    os.environ.setdefault("GAIT_LIMIT_MAX_FRAMES", "3000")
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import measure_for_view
    base = EngineConfig.from_env()
    rows = []
    for pid in sorted(tc.participants()):
        ref = cmp.xsens(pid)
        if ref is None:
            continue
        seq = load_pose(tc.ROOT / "pose_cache" / f"OAW{pid:02d}-bottom.npz")
        row = {"pid": pid, "xsens": ref["cadence_steady"]}
        for source in ("mean", "median", "consensus"):
            cfg = replace(base, gait=replace(base.gait, front_cadence_source=source))
            row[source] = measure_for_view(seq, "front", cfg).metrics["cadence"].value
        rows.append(row)
        print(pid, {k: round(v, 1) for k, v in row.items() if k != "pid"}, flush=True)
    summary = {}
    for source in ("mean", "median", "consensus"):
        e = np.array([r[source] - r["xsens"] for r in rows])
        summary[source] = {"mae": round(float(np.abs(e).mean()), 2), "bias": round(float(e.mean()), 2), "worst": round(float(np.abs(e).max()), 1)}
    (tc.RESULTS / "toronto_cadence.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
