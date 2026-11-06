"""docs/livegait-protocol.md scored again from the cached front poses, with the engine's current settings.

    python training/evaluation/livegait_rescore.py floor    # front_min_still_s = 0   (29 Oct check + pixel floor)
    python training/evaluation/livegait_rescore.py still    # front_min_still_s = 0.8 (the current engine)

Front videos are measured again; sagittal rows and videos without a cached pose keep their 29 Oct result.
The original results/livegait_check.json is left alone.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import livegait_check as lc

POSES = lc.ROOT / "pose_cache"


def measure(args: tuple[str, float, str]) -> str:
    from evaluate import load_pose
    from gait_engine import quality
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import measure_for_view
    name, still, out = args
    row = json.loads((lc.CACHE / name).read_text())
    npz = POSES / f"{Path(name).stem}.npz"
    if row["cam"] != "SAGITTAL" and npz.exists():
        base = EngineConfig.from_env()
        cfg = replace(base, gait=replace(base.gait, front_min_still_s=still))
        seq = load_pose(npz)
        q = quality.assess(seq, cfg.quality)
        row.update(quality_passed=q.passed, view=q.view, issues=[i.code for i in q.issues], strides=[])
        if q.passed:
            m = measure_for_view(seq, q.view, cfg)
            row["strides"] = [[s.side, s.start_s, s.duration_s, s.stance_pct] for s in m.strides]
    (Path(out) / name).write_text(json.dumps(row), encoding="utf-8")
    return name


def main() -> None:
    tag = sys.argv[1]
    still = {"floor": 0.0, "still": 0.8}[tag]
    out = lc.ROOT / f"engine_cache_{tag}"
    out.mkdir(exist_ok=True)
    jobs = [(p.name, still, str(out)) for p in sorted(lc.CACHE.glob("*.json"))]
    with ProcessPoolExecutor(6) as ex:
        list(ex.map(measure, jobs, chunksize=8))
    lc.CACHE = out
    lc.RESULTS = lc.RESULTS / f"livegait_{tag}"
    lc.score()


if __name__ == "__main__":
    main()
