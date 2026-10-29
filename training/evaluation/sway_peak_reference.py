"""docs/sway-alert-protocol.md: the healthy floor for `peak_sway`, frozen once.

GPJATK DEVELOPMENT front walks (odd person IDs, healthy adults; dev_retry.json lists which walks are front view
and passed quality), poses from pose_cache_retry. Writes results/sway_peak_reference_dev.json; refuses to
overwrite it.

    python training/evaluation/sway_peak_reference.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

RESULTS = HERE / "results"
OUT = RESULTS / "sway_peak_reference_dev.json"
CACHE = HERE.parent / "data" / "gpjatk" / "pose_cache_retry"


def main():
    if OUT.exists():
        print("already frozen:", json.loads(OUT.read_text())["p99"])
        return
    from evaluate import load_pose
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import front_sway, measure_for_view

    cfg = EngineConfig.from_env()
    rows = json.loads((RESULTS / "dev_retry.json").read_text())["rows"]
    walks = []
    for r in rows:
        if not (r["true_view"].startswith("front") and r["engine_view"] == "front" and r["quality_passed"]):
            continue
        path = CACHE / f"{r['seq']}_{r['cam']}.npz"
        if not path.exists():
            continue
        seq = load_pose(path)
        m = measure_for_view(seq, "front", cfg)
        sw = front_sway(seq, "front", cfg, m.strides)
        walks.append({"walk": f"{r['seq']}_{r['cam']}", "person": r["person"], "true_view": r["true_view"],
                      "peak": sw.peak, "median": sw.median, "strides": sw.strides})
    peaks = [w["peak"] for w in walks if w["peak"] is not None]
    out = {"p99": round(float(np.percentile(peaks, 99)), 4), "median": round(float(np.median(peaks)), 4),
           "walks_with_value": len(peaks), "walks": len(walks), "persons": len({w["person"] for w in walks}),
           "frozen": "2026-10-28", "note": "GPJATK development front walks, healthy adults, lab, 25 fps", "rows": walks}
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print({k: v for k, v in out.items() if k != "rows"})


if __name__ == "__main__":
    main()
