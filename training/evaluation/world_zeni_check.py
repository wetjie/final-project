"""docs/accuracy-protocol.md, 3D experiment: Zeni's rule on MediaPipe world landmarks for GPJATK development front
walks, against motion capture, next to the current front method (from results/dev_mixbase.json, same walks).

    python training/evaluation/world_zeni_check.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, filtfilt, find_peaks

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))
from evaluate import load_pose  # noqa: E402
from gpjatk import ROOT  # noqa: E402

CACHE = ROOT / "pose_cache_world"
RESULTS = HERE / "results" / "dev_mixbase.json"
HEEL, TOE = {"left": 29, "right": 30}, {"left": 31, "right": 32}


def zeni_events(world, t, fps, start, end, direction):
    """Heel strikes / toe offs inside [start, end) frames: extrema of the heel (toe) depth relative to the pelvis,
    signed so that 'anterior' is the walking direction (towards the camera = smaller depth)."""
    sign = -1.0 if direction == "towards" else 1.0
    seg = world[start:end]
    tt = t[start:end]
    ok = ~np.isnan(seg[:, 0, 0])
    if ok.sum() < 3 * 7:
        return {"left": [], "right": []}, {"left": [], "right": []}
    pelvis = (seg[:, 23, 2] + seg[:, 24, 2]) / 2
    b, a = butter(2, min(6.0 / (fps / 2), 0.99))
    hs, to = {}, {}
    dist = max(1, int(round(0.4 * fps)))
    for side in ("left", "right"):
        def rel(idx):
            x = sign * (seg[:, idx, 2] - pelvis)
            x = np.interp(tt, tt[ok], x[ok])
            return filtfilt(b, a, x)
        heel, toe = rel(HEEL[side]), rel(TOE[side])
        hs[side] = [float(tt[i]) for i in find_peaks(heel, distance=dist)[0]]
        to[side] = [float(tt[i]) for i in find_peaks(-toe, distance=dist)[0]]
    return hs, to


def f1(det, ref, tol=0.1):
    det, ref = sorted(det), sorted(ref)
    used, tp = set(), 0
    for d in det:
        j = next((j for j, r in enumerate(ref) if j not in used and abs(r - d) <= tol), None)
        if j is not None:
            used.add(j)
            tp += 1
    return tp, len(det) - tp, len(ref) - tp


def main() -> None:
    from gait_engine.config import EngineConfig
    from gait_engine.frontal import front_stretches
    from gait_engine.gait import cycles
    cfg = EngineConfig.from_env()
    rows = {(r["seq"], r["cam"]): r for r in json.loads(RESULTS.read_text())["rows"]}
    cur_err, new_err, cur_step, new_step = [], [], [], []
    cov_cur = cov_new = n = 0
    tp = fp = fn = 0
    for p in sorted(x for x in CACHE.glob("*.npz") if ".part" not in x.name):
        seq_id, cam = p.stem.rsplit("_", 1)
        r = rows.get((seq_id, cam))
        if r is None or r["ref_problems"] or not r["true_view"].startswith("front"):
            continue
        ref = r.get("ref") or {}
        if ref.get("stance_pct_left") is None or ref.get("stance_pct_right") is None:
            continue
        n += 1
        est = r.get("est") or {}
        if est.get("stance_pct_left") is not None and est.get("stance_pct_right") is not None:
            cov_cur += 1
            cur_err += [abs(est["stance_pct_left"] - ref["stance_pct_left"]), abs(est["stance_pct_right"] - ref["stance_pct_right"])]
            if est.get("step_time") is not None and ref.get("step_time") is not None:
                cur_step.append(abs(est["step_time"] - ref["step_time"]))
        d = np.load(p)
        seq = load_pose(p)
        fps = seq.source.fps
        world = d["world"]
        t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
        hs = {"left": [], "right": []}
        to = {"left": [], "right": []}
        for g in front_stretches(seq, cfg.quality, cfg.gait):
            h, o = zeni_events(world, t, fps, g.start, g.end, g.direction)
            for s in ("left", "right"):
                hs[s] += h[s]
                to[s] += o[s]
        c = cycles(hs, to, cfg.gait)
        stance = {s: [pct for side, _, pct, _ in c.strides if side == s and pct is not None] for s in ("left", "right")}
        if stance["left"] and stance["right"]:
            cov_new += 1
            new_err += [abs(np.mean(stance["left"]) - ref["stance_pct_left"]), abs(np.mean(stance["right"]) - ref["stance_pct_right"])]
            if c.steps and ref.get("step_time") is not None:
                new_step.append(abs(float(np.mean(c.steps)) - ref["step_time"]))
        rev = r.get("ref_events") or {}
        ref_hs = [x["time"] if isinstance(x, dict) else x for k in ("left_hs", "right_hs") for x in rev.get(k, [])]
        a, b_, c_ = f1([x for s in ("left", "right") for x in hs[s]], ref_hs)
        tp, fp, fn = tp + a, fp + b_, fn + c_
    print(f"GPJATK development front walks with a stance reference: {n}")
    print(f"current front method: coverage {cov_cur / n:.2f}, stance error {np.mean(cur_err):.2f} points, step time error {np.mean(cur_step):.3f} s")
    print(f"3D world-landmark Zeni: coverage {cov_new / n:.2f}, stance error {np.mean(new_err) if new_err else float('nan'):.2f} points, "
          f"step time error {np.mean(new_step) if new_step else float('nan'):.3f} s, heel-strike F1 "
          f"{2 * tp / max(2 * tp + fp + fn, 1):.3f} (P {tp / max(tp + fp, 1):.2f} R {tp / max(tp + fn, 1):.2f})")


if __name__ == "__main__":
    main()
