"""docs/sway-anomaly-protocol.md: a personal, one-class sway anomaly detector on 1 s windows (no stride detection).

Needs the pose cache (cache_home_poses.py) and results/sway_home_test.json (sway_home_score.py: which walks are the
counted normal walks, their test day, and the sway walks). Writes results/sway_anomaly.json.

    python training/evaluation/sway_anomaly.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import butter, filtfilt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
CACHE = ROOT / "training" / "data" / "home" / "pose_cache"
SCORES = HERE / "results" / "sway_home_test.json"

WINDOW_S, HOP_S, MIN_USABLE = 1.0, 0.25, 0.7
TURN_MARGIN_S = 1.0
HOLD = 3                 # windows in a row (0.5 s)
JUMP = 0.5               # iteration 2: torso lengths sideways between posed frames = a pose jump
MAX_GAP_S = 0.2          # iteration 3: a longer gap between usable frames ends a continuous run
PROPORTION = 0.35        # iteration 4: torso / hip-to-ankle length below this = a folded (wrong) skeleton
MIN_VISIBILITY = 0.5     # iteration 4: shoulders and hips
FEATURES = ("hip_range", "trunk_lean", "foot_spread", "hip_speed")
X, Y = 0, 1


def load(sid: str):
    d = np.load(CACHE / f"{sid}.npz")
    return d["t"], d["landmarks"], float(d["width"]), float(d["height"]), float(d["fps"]), str(d["view"])


def as_seq(t, lm, w, h, fps):
    """The minimum of a PoseSequence that views.turning_mask / frontal.reversal_times need."""
    frames = [SimpleNamespace(timestamp_ms=ti * 1000, landmarks=None if np.isnan(l[0, 0]) else l,
                              has_pose=not np.isnan(l[0, 0])) for ti, l in zip(t, lm)]
    return SimpleNamespace(frames=frames, source=SimpleNamespace(width=w, height=h, fps=fps))


def windows(sid: str) -> list[dict]:
    """Feature windows of one recording (front view only)."""
    from gait_engine.config import EngineConfig
    from gait_engine.frontal import reversal_times
    from gait_engine.pose import FRONT_FRAME_LANDMARKS
    from gait_engine.views import front_segments, in_frame_mask, torso_lengths, turning_mask

    t, lm, w, h, fps, view = load(sid)
    if view != "front" or len(t) < 10:
        return []
    cfg = EngineConfig.from_env()
    posed = ~np.isnan(lm[:, 0, 0])
    sm = lm.copy()
    if posed.sum() >= 5:          # 5-frame median per coordinate, over posed frames only
        sm[posed] = median_filter(lm[posed], size=(5, 1, 1), mode="nearest")
    seq = as_seq(t, sm, w, h, fps)
    usable = in_frame_mask(seq, FRONT_FRAME_LANDMARKS) & ~turning_mask(seq, cfg.quality)
    torso = torso_lengths(seq)
    usable &= np.nan_to_num(torso) > 0
    g = cfg.gait                                         # iteration 2: near enough, as the measurement
    floor = g.front_min_torso_fraction * h
    if g.front_min_torso_px > 0:
        floor = min(floor, g.front_min_torso_px)
    usable &= np.nan_to_num(torso) >= floor
    leg = np.nanmean(np.stack([np.linalg.norm((sm[:, a, :2] - sm[:, b, :2]) * [w, h], axis=1)
                               for a, b in ((23, 27), (24, 28))]), axis=0)
    usable &= np.nan_to_num(torso) >= PROPORTION * np.nan_to_num(leg, nan=np.inf)   # iteration 4: not folded
    usable &= np.nan_to_num(sm[:, [11, 12, 23, 24], 3]).min(axis=1) >= MIN_VISIBILITY   # iteration 4
    walking = np.zeros(len(t), bool)                     # iteration 7: only inside front walking stretches
    for g_ in front_segments(seq, cfg.quality):
        walking[g_.start:g_.end] = True
    usable &= walking
    for x in reversal_times(seq, torso, cfg.gait.front_reversal_min_pass_s):
        usable &= np.abs(t - x) > TURN_MARGIN_S
    px = np.nan_to_num(sm[:, :, [X, Y]]) * [w, h]
    tor = np.where(torso > 0, torso, np.nan)
    hip = px[:, [23, 24], 0].mean(1)                     # iteration 5: pixels; divided by the torso later
    jump = np.zeros(len(t), bool)                        # iteration 2: pose jumps are not usable
    prev = None
    for i in np.where(posed)[0]:
        if prev is not None and abs(px[i, [23, 24], 0].mean() - px[prev, [23, 24], 0].mean()) > JUMP * tor[i]:
            usable[i] = False
            jump[i] = True
        prev = i
    lean = (px[:, [11, 12], 0].mean(1) - hip) / tor
    spread = np.abs(px[:, 27, 0] - px[:, 28, 0]) / tor
    lean_med = np.nanmedian(lean[usable]) if usable.any() else 0.0
    # iteration 3: continuous runs of usable frames (a gap above MAX_GAP_S starts a new run)
    run = np.full(len(t), -1)
    idx = np.where(usable)[0]
    k = 0
    for j, i in enumerate(idx):
        if j and (t[i] - t[idx[j - 1]] > MAX_GAP_S or jump[idx[j - 1]:i + 1].any()):   # iteration 6
            k += 1
        run[i] = k
    speed = np.full(len(t), np.nan)
    b, a = butter(2, min(4.0 / (fps / 2), 0.99))
    for r in range(k + 1):
        ri = np.where(run == r)[0]
        if len(ri) > 3 * max(len(a), len(b)):
            speed[ri] = np.abs(np.gradient(filtfilt(b, a, hip[ri]), t[ri])) / tor[ri]
    out = []
    start = t[0]
    while start + WINDOW_S <= t[-1]:
        m = (t >= start) & (t < start + WINDOW_S)
        ok = m & usable
        one_run = ok.any() and len(set(run[ok])) == 1 and not np.isnan(speed[ok]).all()
        if m.sum() and one_run and ok.sum() / m.sum() >= MIN_USABLE and ok.sum() >= 5:
            tt, hh = t[ok], hip[ok]
            resid = hh - np.polyval(np.polyfit(tt, hh, 1), tt)
            out.append({"t": round(float(start - t[0]), 2),
                        "hip_range": float(np.ptp(resid) / np.nanmedian(tor[ok])),
                        "trunk_lean": float(np.nanmax(np.abs(lean[ok] - lean_med))),
                        "foot_spread": float(np.nanmax(spread[ok])),
                        "hip_speed": float(np.nanmax(speed[ok]))})
        start += HOP_S
    return out


def fit(baseline: list[list[dict]]) -> dict:
    allw = [w for walk in baseline for w in walk]
    model = {}
    for f in FEATURES:
        v = np.array([w[f] for w in allw])
        med = float(np.median(v))
        model[f] = (med, float(1.4826 * np.median(np.abs(v - med))) or 1e-9)
    return model


def threshold(baseline: list[list[dict]]) -> float:
    """Iteration 2: the highest walk score among the baseline walks, scored against their own model."""
    model = fit(baseline)
    return max(s for s, _ in (walk_score(w, model) for w in baseline) if s is not None)


def walk_score(walk: list[dict], model: dict) -> tuple[float | None, float | None]:
    """(score held for HOLD windows in a row, its time) or (None, None) without enough consecutive windows."""
    if len(walk) < HOLD:
        return None, None
    z = [max((w[f] - model[f][0]) / model[f][1] for f in FEATURES) for w in walk]
    best, at = None, None
    for i in range(len(z) - HOLD + 1):
        if abs(walk[i + HOLD - 1]["t"] - walk[i]["t"] - (HOLD - 1) * HOP_S) > 1e-6:
            continue                    # not consecutive (a gap of unusable windows in between)
        s = min(z[i:i + HOLD])
        if best is None or s > best:
            best, at = s, walk[i]["t"]
    return best, at


def main() -> None:
    rows = json.loads(SCORES.read_text(encoding="utf-8"))["rows"]
    normal = [r for r in rows if r["role"] in ("normal, baseline", "normal, scored")]
    sway = [r for r in rows if r["role"] == "sway"]
    feats = {r["session"]: windows(r["session"]) for r in normal + sway}
    days = sorted({r["day"] for r in normal})
    result = {"normal": [], "sway": [], "thresholds": {}}
    for day in days:                                     # rule 1: leave one day out
        base = [feats[r["session"]] for r in normal if r["day"] != day]
        model, limit = fit(base), threshold(base)
        result["thresholds"][day] = limit
        for r in normal:
            if r["day"] == day:
                s, at = walk_score(feats[r["session"]], model)
                result["normal"].append({"session": r["session"], "day": day, "windows": len(feats[r["session"]]),
                                         "score": s, "at_s": at, "flag": s is not None and s > limit})
    base = [feats[r["session"]] for r in normal]         # rule 2: seen sway walks, report only
    model, limit = fit(base), threshold(base)
    result["thresholds"]["all"] = limit
    for r in sway:
        s, at = walk_score(feats[r["session"]], model)
        result["sway"].append({"session": r["session"], "kind": r.get("kind"), "windows": len(feats[r["session"]]),
                               "score": s, "at_s": at, "flag": s is not None and s > limit})
    fa = sum(x["flag"] for x in result["normal"])
    unscored = sum(x["score"] is None for x in result["normal"])
    result["false_alarms"], result["normal_unscored"] = fa, unscored
    (HERE / "results" / "sway_anomaly.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    ns = sorted(x["score"] for x in result["normal"] if x["score"] is not None)
    print(f"normal (leave one day out): {len(result['normal'])} walks, {unscored} unscored, false alarms {fa} "
          f"(allowed 1); scores median {np.median(ns):.2f}, top 3 {[round(v, 2) for v in ns[-3:]]}")
    for x in result["sway"]:
        print(f"  seen sway {x['session'][:8]} {x['kind']:7s} windows {x['windows']:3d} score "
              f"{'-' if x['score'] is None else round(x['score'], 2)} at {x['at_s']} -> {'flag' if x['flag'] else 'no'}")
    print("seen sway walks flagged (not a test):", sum(x["flag"] for x in result["sway"]), "of", len(result["sway"]))


if __name__ == "__main__":
    main()
