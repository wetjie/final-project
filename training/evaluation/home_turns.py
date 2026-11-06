"""Owner's home walks: docs/front-turn-protocol.md, measured from the cached poses of home_standing.py.

    python training/evaluation/home_turns.py reversals        # where the reversals are, per recording
    python training/evaluation/home_turns.py compare 0.5 0.75 1.0

Writes results/home_turns.json.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

import home_standing as hs
from evaluate import load_pose
from gait_engine import quality
from gait_engine.config import EngineConfig
from gait_engine.frontal import reversal_times
from gait_engine.pipeline import _front_segments, measure_for_view
from gait_engine.views import torso_lengths

OUT = Path(__file__).resolve().parent / "results" / "home_turns.json"


def reversals(seq) -> list[float]:
    """The times the engine leaves out."""
    gait = EngineConfig.from_env().gait
    return [round(x, 1) for x in reversal_times(seq, torso_lengths(seq), gait.front_reversal_min_pass_s)]


def show() -> None:
    base = EngineConfig.from_env()
    for s in hs.sessions():
        seq = load_pose(hs.npz_of(s))
        q = quality.assess(seq, base.quality)
        t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
        segs = [(round(float(t[g.start]), 1), round(float(t[g.end - 1]), 1)) for g in _front_segments(seq, q.view, base)]
        print(s["local"], s["session"][:8], "EX" if s["excluded"] else "  ", "rev", reversals(seq), "stretches", segs)


def cv(v: list[float]) -> float | None:
    return round(float(np.std(v) / np.mean(v) * 100), 1) if len(v) > 1 else None


def compare(margins: list[float]) -> None:
    base = EngineConfig.from_env()
    rows = []
    for s in hs.sessions():
        seq = load_pose(hs.npz_of(s))
        q = quality.assess(seq, base.quality)
        rev = reversals(seq)
        row = {"session": s["session"][:8], "local": s["local"], "excluded": s["excluded"], "reversals": rev}
        for m in [0.0, *margins]:
            cfg = replace(base, gait=replace(base.gait, front_reversal_margin_s=m))
            r = measure_for_view(seq, q.view, cfg)
            st = [(x.start_s, x.duration_s) for x in r.strides]
            cross = sum(any(a <= x <= a + d for x in rev) for a, d in st)
            row[str(m)] = {"strides": len(st), "crossing": cross, "cv": cv([d for _, d in st]),
                           "starts": [round(a, 2) for a, _ in st], "durations": [round(d, 2) for _, d in st]}
        rows.append(row)
    done = [r for r in rows if not r["excluded"]]
    total = {}
    for m in [str(float(x)) for x in margins]:
        outside = kept = 0
        for r in done:
            far = lambda a, d: all(abs(a + d / 2 - x) >= float(m) + 1.2 for x in r["reversals"])
            before = [(a, d) for a, d in zip(r["0.0"]["starts"], r["0.0"]["durations"]) if far(a, d)]
            after = [(a, d) for a, d in zip(r[m]["starts"], r[m]["durations"]) if far(a, d)]
            outside += len(before)
            kept += len(after)
        total[m] = {"strides": sum(r[m]["strides"] for r in done), "crossing": sum(r[m]["crossing"] for r in done),
                    "outside_before": outside, "outside_after": kept,
                    "lost_all": [r["session"] for r in done if r["0.0"]["strides"] >= 2 and r[m]["strides"] == 0]}
    total["0.0"] = {"strides": sum(r["0.0"]["strides"] for r in done), "crossing": sum(r["0.0"]["crossing"] for r in done)}
    OUT.write_text(json.dumps({"total": total, "rows": rows}, indent=1), encoding="utf-8")
    for r in rows:
        print(r["local"], r["session"], "EX" if r["excluded"] else "  ", r["reversals"],
              [(k, r[k]["strides"], r[k]["crossing"], r[k]["cv"]) for k in r if k[0].isdigit()])
    print(json.dumps(total, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "reversals":
        show()
    else:
        compare([float(x) for x in sys.argv[2:]])
