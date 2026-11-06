"""docs/front-older-protocol.md: settings and stride summaries compared on Toronto (development).

    python training/evaluation/toronto_tune.py [--workers 6]

Writes results/toronto_tune.json. Toronto chooses here, so these numbers are not an independent result.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np

import toronto_check as tc
import toronto_compare as cmp

GRID = {"front_ankle_filter_hz": (6.0, 4.0, 3.0), "front_strike_alternation": (False, True),
        "front_reversal_margin_s": (0.0, 0.75, 1.0, 1.5)}
STANCE = (0.5, 0.6, 0.7, 0.8)


def one(pid: int) -> list[dict]:
    os.environ.setdefault("GAIT_LIMIT_MAX_FRAMES", "3000")
    from evaluate import load_pose
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import _front_segments, measure_for_view
    base = EngineConfig.from_env()
    seq = load_pose(tc.ROOT / "pose_cache" / f"OAW{pid:02d}-bottom.npz")
    out = []
    keys = list(GRID)
    for values in itertools.product(*GRID.values()):
        for frac in STANCE if values == (6.0, False, 0.0) else (0.5,):
            cfg = replace(base, gait=replace(base.gait, front_stance_speed_fraction=frac, **dict(zip(keys, values))))
            m = measure_for_view(seq, "front", cfg)
            segs = [(seq.frames[g.start].timestamp_ms / 1000, seq.frames[g.end - 1].timestamp_ms / 1000)
                    for g in _front_segments(seq, "front", cfg)]
            out.append({"pid": pid, **dict(zip(keys, values)), "stance_fraction": frac, "segments": segs,
                        "strides": [[s.start_s, s.duration_s] for s in m.strides],
                        "stance": [m.metrics[k].value for k in ("stance_pct_left", "stance_pct_right")],
                        "cadence": m.metrics["cadence"].value})
    return out


def summarise(row: dict, ends: int, k_mad: float) -> dict | None:
    """Stride statistics inside stretches: `ends` strides dropped at each stretch end, then median +- k MAD."""
    kept = []
    for a, b in row["segments"]:
        inside = sorted(s for s in row["strides"] if a <= s[0] and s[0] + s[1] <= b)
        kept += [d for _, d in (inside[ends:len(inside) - ends] if ends else inside)]
    if len(kept) < 4:
        return None
    d = np.array(kept)
    if k_mad:
        med, mad = np.median(d), 1.4826 * np.median(np.abs(d - np.median(d)))
        d = d[np.abs(d - med) <= k_mad * mad]
    return {"n": len(d), "stride": float(np.median(d)), "mean": float(np.mean(d)), "cv": float(np.std(d) / np.mean(d) * 100)}


def main() -> None:
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
    refs = {pid: r for pid in tc.participants() if (r := cmp.xsens(pid))}
    with ProcessPoolExecutor(workers) as ex:
        rows = [x for part in ex.map(one, sorted(refs)) for x in part]
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["front_ankle_filter_hz"], r["front_strike_alternation"], r["front_reversal_margin_s"],
                           r["stance_fraction"]), []).append(r)
    out = []
    for key, part in groups.items():
        for ends, k in itertools.product((0, 1, 2), (0, 3)):    # 3 MAD on both sides, as the reference
            s = [(r, summarise(r, ends, k)) for r in part]
            ok = [(refs[r["pid"]], x, r) for r, x in s if x]
            if not ok:
                continue
            cv = np.array([x["cv"] - ref["cv_steady"] for ref, x, _ in ok])
            cad = np.array([120 / x["stride"] - ref["cadence_steady"] for ref, x, _ in ok])
            sta = [abs(v - ref.get(n)) for ref, _, r in ok for v, n in zip(r["stance"], ("stance_pct_left", "stance_pct_right")) if v is not None]
            acc = float(np.mean([max(0, 1 - abs(x["stride"] - ref["stride_steady"]) / ref["stride_steady"]) for ref, x, _ in ok]))
            out.append({"ankle_hz": key[0], "alternate": key[1], "turn_margin": key[2], "stance_fraction": key[3], "ends": ends, "mad": k,
                        "people": len(ok), "cadence_mae": round(float(np.abs(cad).mean()), 2), "cadence_bias": round(float(cad.mean()), 2),
                        "stride_acc": round(acc, 3), "cv_mae": round(float(np.abs(cv).mean()), 2), "cv_bias": round(float(cv.mean()), 2),
                        "stance_mae": round(float(np.mean(sta)), 2), "strides": sum(x["n"] for _, x, _ in ok)})
    (tc.RESULTS / "toronto_tune.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for key, name in (("cadence_mae", "cadence"), ("cv_mae", "variability"), ("stance_mae", "stance")):
        print("best by", name)
        for r in sorted((x for x in out if x["people"] == len(refs)), key=lambda x: x[key])[:6]:
            print(r)
    print("per person, current summary")
    current = [r for r in rows if r["front_ankle_filter_hz"] == 6.0 and not r["front_strike_alternation"]
               and r["front_reversal_margin_s"] == 0 and r["stance_fraction"] == .5]
    for r in current:
        x = summarise(r, 0, 0)
        print(r["pid"], "engine", r["cadence"], "median", round(120 / x["stride"], 1), "xsens steady", round(refs[r["pid"]]["cadence_steady"], 1))
    print("current", next(x for x in out if x["ankle_hz"] == 6.0 and not x["alternate"] and x["turn_margin"] == 0 and x["stance_fraction"] == .5 and x["ends"] == 0 and x["mad"] == 0))


if __name__ == "__main__":
    main()
