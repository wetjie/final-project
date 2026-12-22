"""docs/live-fall-protocol.md LF-13: what a 25 s maximum recording loses against 30 s, on saved recordings.

    python training/evaluation/cut_25s.py <bursts_dir> [<bursts_dir> ...]

Every recording longer than 25 s is analysed twice with the shipped engine: its first 30 s and its first 25 s. The
poses are computed once: the video-mode pose of a frame depends only on the frames before it.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from live_rate import RESULTS, read  # noqa: E402


def one(folder):
    frames = read(Path(folder))
    if len(frames) < 2 or frames[-1][0] - frames[0][0] <= 25_000:
        return None
    from gait_engine import pipeline
    from gait_engine.config import EngineConfig
    from gait_engine.pose import PoseEstimator, PoseSequence
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import open_frame_burst
    first = frames[0][0]
    frames = [f for f in frames if f[0] - first <= 30_000]
    cfg = EngineConfig.from_env()
    with PoseEstimator(cfg.pose) as est:
        seq = est.run(open_frame_burst(frames, name="cut"))
    out = {"seconds": round((frames[-1][0] - first) / 1000, 1)}
    for limit in (30, 25):
        part = [f for f in frames if f[0] - first <= limit * 1000]

        class Ready:
            def __init__(self, *_): pass
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def run(self, source): return PoseSequence(source.info, list(seq.frames[:len(part)]), model=seq.model)
        pipeline.PoseEstimator = Ready
        r = pipeline.analyse(lambda: open_frame_burst(part, name="cut"), DataOrigin("device"), cfg)
        c = r.metrics["cadence"]
        out[str(limit)] = {"quality": r.quality.passed, "view": r.quality.view, "status": c.status.value,
                           "cadence": c.value, "cycles": r.cycles_detected,
                           "fall": None if r.fall is None else r.fall.time_s}
    return Path(folder).name[:8], out


def main(dirs):
    folders = [str(d) for x in dirs for d in sorted(Path(x).glob("*_burst"))]
    with ProcessPoolExecutor(4) as pool:
        res = dict(r for r in pool.map(one, folders) if r)
    (RESULTS / "cut_25s.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    has = lambda r, k: r[k]["cadence"] is not None          # noqa: E731
    both = [abs(r["25"]["cadence"] - r["30"]["cadence"]) for r in res.values() if has(r, "30") and has(r, "25")]
    print(len(res), "recordings longer than 25 s; cadence at 30 s:", sum(has(r, "30") for r in res.values()),
          "at 25 s:", sum(has(r, "25") for r in res.values()))
    print("lost:", [k for k, r in res.items() if has(r, "30") and not has(r, "25")],
          "gained:", [k for k, r in res.items() if has(r, "25") and not has(r, "30")])
    if both:
        both.sort()
        print("cadence change, steps/min: median", round(both[len(both) // 2], 1), "largest", round(both[-1], 1))
    print("falls:", {k: (r["30"]["fall"], r["25"]["fall"]) for k, r in res.items() if r["30"]["fall"] or r["25"]["fall"]})


if __name__ == "__main__":
    main(sys.argv[1:])
