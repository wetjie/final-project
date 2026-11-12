"""Personal sway anomaly detector on 1 s windows (experimental; docs/sway-anomaly-protocol.md).

A copy of the frozen detector training/evaluation/sway_anomaly.py (iteration 7, sha256 starts 2901fa7c34a532bb),
with the same logic, so that a walk's windows are computed while its poses exist (frames are deleted after
analysis) and the backend can score the walk against the person's own earlier walks. The training script stays
frozen; `training/evaluation/sway_port_check.py` checks that both give the same windows and scores.

- `windows(seq, config)`: feature windows of one front-view walk: hip_range (sideways hip movement around its
  trend, in torso lengths), trunk_lean, foot_spread and hip_speed, over usable frames only (in frame, not turning,
  near enough, a whole skeleton, inside front walking stretches, away from turns, no pose jumps; since engine 0.3.14
  also iteration 9's pose plausibility guards: an upright trunk, a steady torso, the walk's own proportion).
- `fit(baseline)`, `threshold(baseline)`, `walk_score(walk, model)`: robust z-scores against the person's own
  walks; the threshold is the highest score among the baseline walks themselves.

Awareness only: a high score says the person moved sideways more than in their own usual walks; it is not a
diagnosis and does not predict or rule out any condition.
"""
from __future__ import annotations

import numpy as np

WINDOW_S, HOP_S, MIN_USABLE = 1.0, 0.25, 0.7
TURN_MARGIN_S = 1.0
HOLD = 3                 # windows in a row (0.5 s)
JUMP = 0.5               # torso lengths sideways between posed frames = a pose jump
MAX_GAP_S = 0.2          # a longer gap between usable frames ends a continuous run
PROPORTION = 0.35        # torso / hip-to-ankle length below this = a folded (wrong) skeleton
MIN_VISIBILITY = 0.5     # shoulders and hips
FEATURES = ("hip_range", "trunk_lean", "foot_spread", "hip_speed")
X, Y = 0, 1
# pose plausibility guards (docs/sway-anomaly-protocol.md, iteration 9; used since engine 0.3.14, 13 Nov 2026):
# trunk within 30 degrees of the walk's median lean, torso within 25 % of its 5-frame median, torso / leg proportion at
# least 0.7 x the walk's own median. FROZEN_7 turns them off = the frozen detector (iteration 7).
ITERATION_9 = {"max_lean": 0.5, "max_torso_change": 0.25, "min_own_proportion": 0.7}
FROZEN_7 = {"max_lean": None, "max_torso_change": None, "min_own_proportion": None}


def _as_seq(t, lm, w, h, fps):
    """The minimum of a PoseSequence that views.turning_mask / frontal.reversal_times need (as the frozen script)."""
    from types import SimpleNamespace
    frames = [SimpleNamespace(timestamp_ms=ti * 1000, landmarks=None if np.isnan(l[0, 0]) else l,
                              has_pose=not np.isnan(l[0, 0])) for ti, l in zip(t, lm)]
    return SimpleNamespace(frames=frames, source=SimpleNamespace(width=w, height=h, fps=fps))


def windows_from_arrays(t: np.ndarray, lm: np.ndarray, w: float, h: float, fps: float, config,
                        max_lean: float | None = None, max_torso_change: float | None = None,
                        min_own_proportion: float | None = None) -> list[dict]:
    """Feature windows from times (s) and landmarks (frames x 33 x 4, NaN without a pose).

    `max_lean`, `max_torso_change` (iteration 8, docs/sway-anomaly-protocol.md; None = off, the frozen detector):
    frames whose trunk leans more than `max_lean` torso lengths sideways from the walk's median lean, or whose torso
    differs by more than `max_torso_change` (fraction) from the median of itself and two posed frames on each side,
    are not usable. `min_own_proportion` (iteration 9): frames whose raw torso / hip-to-ankle proportion is below
    this fraction of the walk's own median proportion are not usable."""
    from scipy.ndimage import median_filter
    from scipy.signal import butter, filtfilt

    from .frontal import reversal_times
    from .pose import FRONT_FRAME_LANDMARKS
    from .views import front_segments, in_frame_mask, torso_lengths, turning_mask

    if len(t) < 10:
        return []
    cfg = config
    posed = ~np.isnan(lm[:, 0, 0])
    sm = lm.copy()
    if posed.sum() >= 5:          # 5-frame median per coordinate, over posed frames only
        sm[posed] = median_filter(lm[posed], size=(5, 1, 1), mode="nearest")
    seq = _as_seq(t, sm, w, h, fps)
    usable = in_frame_mask(seq, FRONT_FRAME_LANDMARKS) & ~turning_mask(seq, cfg.quality)
    torso = torso_lengths(seq)
    usable &= np.nan_to_num(torso) > 0
    g = cfg.gait                                         # near enough, as the measurement
    floor = g.front_min_torso_fraction * h
    if g.front_min_torso_px > 0:
        floor = min(floor, g.front_min_torso_px)
    usable &= np.nan_to_num(torso) >= floor
    leg = np.nanmean(np.stack([np.linalg.norm((sm[:, a, :2] - sm[:, b, :2]) * [w, h], axis=1)
                               for a, b in ((23, 27), (24, 28))]), axis=0)
    usable &= np.nan_to_num(torso) >= PROPORTION * np.nan_to_num(leg, nan=np.inf)   # not folded
    usable &= np.nan_to_num(sm[:, [11, 12, 23, 24], 3]).min(axis=1) >= MIN_VISIBILITY
    walking = np.zeros(len(t), bool)                     # only inside front walking stretches
    for g_ in front_segments(seq, cfg.quality):
        walking[g_.start:g_.end] = True
    usable &= walking
    for x in reversal_times(seq, torso, cfg.gait.front_reversal_min_pass_s):
        usable &= np.abs(t - x) > TURN_MARGIN_S
    px = np.nan_to_num(sm[:, :, [X, Y]]) * [w, h]
    tor = np.where(torso > 0, torso, np.nan)
    hip = px[:, [23, 24], 0].mean(1)                     # pixels; divided by the torso later
    jump = np.zeros(len(t), bool)                        # pose jumps are not usable
    prev = None
    for i in np.where(posed)[0]:
        if prev is not None and abs(px[i, [23, 24], 0].mean() - px[prev, [23, 24], 0].mean()) > JUMP * tor[i]:
            usable[i] = False
            jump[i] = True
        prev = i
    lean = (px[:, [11, 12], 0].mean(1) - hip) / tor
    spread = np.abs(px[:, 27, 0] - px[:, 28, 0]) / tor
    if min_own_proportion is not None:                   # iteration 9: the walk's own torso / leg proportion
        raw_t = torso_lengths(_as_seq(t, lm, w, h, fps))
        raw_l = np.nanmean(np.stack([np.linalg.norm((lm[:, a, :2] - lm[:, b, :2]) * [w, h], axis=1)
                                     for a, b in ((23, 27), (24, 28))]), axis=0)
        prop = np.where(np.nan_to_num(raw_l) > 0, raw_t / np.where(raw_l > 0, raw_l, np.nan), np.nan)
        if np.isfinite(prop).any():
            usable &= ~(np.nan_to_num(prop, nan=np.inf) < min_own_proportion * np.nanmedian(prop))
    if max_torso_change is not None:                     # iteration 8: torso length steady (raw pose, not smoothed)
        raw = torso_lengths(_as_seq(t, lm, w, h, fps))
        pi = np.where(posed & (np.nan_to_num(raw) > 0))[0]
        for j, i in enumerate(pi):
            near = raw[pi[max(0, j - 2):j + 3]]
            if abs(raw[i] - np.median(near)) > max_torso_change * np.median(near):
                usable[i] = False
    lean_med = np.nanmedian(lean[usable]) if usable.any() else 0.0
    if max_lean is not None:                             # iteration 8: trunk upright
        usable &= ~(np.abs(np.nan_to_num(lean - lean_med, nan=np.inf)) > max_lean)
    run = np.full(len(t), -1)                            # continuous runs of usable frames
    idx = np.where(usable)[0]
    k = 0
    for j, i in enumerate(idx):
        if j and (t[i] - t[idx[j - 1]] > MAX_GAP_S or jump[idx[j - 1]:i + 1].any()):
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


def windows(seq, config, **guards) -> list[dict]:
    """Feature windows of one front-view walk (a PoseSequence), with iteration 9's guards unless `guards` (as in
    `windows_from_arrays`) say otherwise; `**FROZEN_7` gives the frozen detector's windows."""
    guards = {**ITERATION_9, **guards}
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames], float)
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    s = seq.source
    return windows_from_arrays(t, lm, float(s.width or 1), float(s.height or 1), float(s.fps or 0), config,
                               **guards) if s.fps else []


def fit(baseline: list[list[dict]]) -> dict:
    allw = [w for walk in baseline for w in walk]
    model = {}
    for f in FEATURES:
        v = np.array([w[f] for w in allw])
        med = float(np.median(v))
        model[f] = (med, float(1.4826 * np.median(np.abs(v - med))) or 1e-9)
    return model


def threshold(baseline: list[list[dict]]) -> float:
    """The highest walk score among the baseline walks, scored against their own model."""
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
