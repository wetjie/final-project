"""docs/front-coverage-protocol.md: front-view gait-timing coverage on LIVE-GaitNeuroKids.

    python training/evaluation/front_coverage.py cache [--workers 6]   # production pose once per front video
    python training/evaluation/front_coverage.py dev                   # coverage + reasons, development half
    python training/evaluation/front_coverage.py test                  # the test half, run ONCE

Poses go to training/data/livegait/pose_cache/ (git-ignored), in the GPJATK cache format, so gait
settings can be changed (GAIT_* environment overrides) without re-running pose.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from livegait_check import NAME, ROOT, videos  # noqa: E402

POSES = ROOT / "pose_cache"
RESULTS = HERE / "results"


def half(code: str) -> str:
    return "dev" if int(re.sub(r"\D", "", code)) % 2 else "test"


def front_videos(which: str | None = None) -> list[Path]:
    out = [p for p in videos() if NAME.search(p.name)["cam"] in ("LEFT", "RIGHT")]
    return [p for p in out if which is None or half(NAME.search(p.name)["code"]) == which]


def cache_one(path: Path) -> str:
    out = POSES / f"{path.stem}.npz"
    if out.exists():
        return f"{path.name} cached"
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    cfg = EngineConfig.from_env()
    chk = check_recording(lambda: open_video(str(path), cfg.limits), cfg)
    seq = chk.pose
    if seq is None:                    # rejected before pose (e.g. too long): keep the reason
        out.with_suffix(".json").write_text(json.dumps([i.code for i in chk.quality.issues]))
        return f"{path.name} no pose: {[i.code for i in chk.quality.issues]}"
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(
        out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
        decoded=np.array([f.decoded for f in seq.frames]),
        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
        people=np.array([f.people for f in seq.frames]), fps=seq.source.fps, width=seq.source.width,
        height=seq.source.height, frame_count=seq.source.frame_count or len(seq.frames), model=seq.model,
        name=seq.source.name)
    return f"{path.name} {len(seq.frames)} frames"


def measure_one(path: Path) -> dict:
    """Quality + front measurement from the cached pose, with the current (env) settings."""
    from evaluate import load_pose
    from gait_engine import quality
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import measure_for_view
    g = NAME.search(path.name).groupdict()
    row = {"file": path.name, "code": g["code"], "cam": g["cam"]}
    npz = POSES / f"{path.stem}.npz"
    if not npz.exists():
        issues = json.loads(npz.with_suffix(".json").read_text()) if npz.with_suffix(".json").exists() else ["no cache"]
        return {**row, "passed": False, "issues": issues, "strides": 0, "warnings": []}
    cfg = EngineConfig.from_env()
    seq = load_pose(npz)
    q = quality.assess(seq, cfg.quality)
    row.update(passed=q.passed, view=q.view, issues=[i.code for i in q.issues], strides=0, warnings=[])
    if q.passed:
        m = measure_for_view(seq, q.view, cfg)
        row.update(strides=len(m.strides), cycles=m.cycles_detected, warnings=list(m.warnings))
    return row


def report(which: str) -> dict:
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(measure_one, front_videos(which)))
    out = {"half": which, "coverage": {}, "reasons": {}}
    for cam, name in (("RIGHT", "towards"), ("LEFT", "away")):
        mine = [r for r in rows if r["cam"] == cam]
        ok = sum(r["passed"] and r["strides"] >= 2 for r in mine)
        out["coverage"][name] = {"videos": len(mine), "with_timing": ok, "share": round(ok / len(mine), 3)}
        why = Counter()
        for r in mine:
            if not r["passed"]:
                why["quality: " + ",".join(r["issues"])] += 1
            elif r["strides"] < 2:
                w = [x for x in r["warnings"] if not x.startswith("front view: experimental")
                     and "frame rate" not in x and "is an outlier" not in x]
                why[re.sub(r"\d+(\.\d+)?", "N", w[-1] if w else "no reason given")[:110]] += 1
        out["reasons"][name] = why.most_common()
    out["rows"] = rows
    return out


def main():
    mode = sys.argv[1]
    if mode == "cache":
        POSES.mkdir(exist_ok=True)
        workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
        vs = front_videos()
        print(f"{len(vs)} front videos", flush=True)
        with ProcessPoolExecutor(workers) as ex:
            for msg in ex.map(cache_one, vs):
                print(msg, flush=True)
        return
    rep = report(mode)
    RESULTS.mkdir(exist_ok=True)
    tag = sys.argv[2] if len(sys.argv) > 2 else "current"
    (RESULTS / f"front_coverage_{mode}_{tag}.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
