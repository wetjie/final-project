"""Reference gait events and distances from motion-capture markers.

Heel strike / toe off use the coordinate method of Zeni et al. 2008 (Gait &
Posture 27:710-714), which was developed and validated on marker data against
force plates:

    heel strike = local maxima of (heel - sacrum) along the walking direction
    toe off     = local minima of (toe  - sacrum) along the walking direction

The walking direction is taken per frame from the horizontal pelvis path
low-passed at 0.5 Hz (below the step frequency, so the side-to-side sway of
each step is removed), so curved or diagonal paths are still handled. Only frames where the
pelvis moves faster than `min_speed` count as walking (start, stop and turns are
excluded). Fixed before any results were seen (docs/accuracy-protocol.md).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, filtfilt, find_peaks


@dataclass
class ReferenceWalk:
    hs: dict[str, np.ndarray]          # side -> heel-strike times (s)
    to: dict[str, np.ndarray]          # side -> toe-off times (s)
    walking: tuple[float, float]       # first and last time the person walks (s)
    stride_length_m: float | None
    step_width_m: float | None
    speed_mps: float | None
    direction: np.ndarray              # mean horizontal walking direction (unit, lab frame)
    problems: list[str]


def _lowpass(x: np.ndarray, fs: float, fc: float = 6.0) -> np.ndarray:
    b, a = butter(4, fc / (fs / 2))
    return filtfilt(b, a, x, axis=0)


def _fill(x: np.ndarray) -> np.ndarray:
    """Linear interpolation over missing (NaN) samples, per coordinate."""
    x = x.copy()
    idx = np.arange(len(x))
    for c in range(x.shape[1]):
        bad = np.isnan(x[:, c])
        if bad.all():
            return x
        x[bad, c] = np.interp(idx[bad], idx[~bad], x[~bad, c])
    return x


def reference_events(markers: dict[str, np.ndarray], fs: float, up_axis: int = 2,
                     min_speed: float = 0.3, max_missing: float = 0.10,
                     window: tuple[float, float] | None = None) -> ReferenceWalk:
    """`markers`: name -> (n, 3) positions in metres for 'sacrum', 'l_heel', 'r_heel', 'l_toe', 'r_toe'.
    `window`: the evaluated time span (s); the checks apply only inside it (the markers may
    include padding for the filters)."""
    problems = []
    lo = 0 if window is None else int(window[0] * fs)
    hi = None if window is None else int(np.ceil(window[1] * fs))
    for name, x in markers.items():
        missing = float(np.isnan(x[lo:hi]).any(axis=1).mean())
        if missing > max_missing:
            problems.append(f"{name} missing in {missing:.0%} of frames")
    m = {k: _lowpass(_fill(v), fs) for k, v in markers.items()}
    horiz = [a for a in range(3) if a != up_axis]
    sac = m["sacrum"][:, horiz]
    vel = np.gradient(sac, 1 / fs, axis=0)
    speed = np.linalg.norm(vel, axis=1)
    walking = speed > min_speed
    if walking.sum() < fs:                     # less than a second of walking
        return ReferenceWalk({}, {}, (0.0, 0.0), None, None, None, np.zeros(2), problems + ["no walking found"])
    # direction of travel from a heavily smoothed pelvis path: the pelvis sways sideways
    # within every step, which would otherwise tilt "forward" by up to ~8 degrees and mix
    # the fore-aft gap between the feet into the step width
    slow = np.gradient(_lowpass(sac, fs, 0.5), 1 / fs, axis=0)
    direction = slow / np.maximum(np.linalg.norm(slow, axis=1)[:, None], 1e-9)
    t = np.arange(len(sac)) / fs
    hs, to = {}, {}
    min_gap = int(0.4 * fs)                    # two strikes of one foot are never closer than 0.4 s
    for side, h, toe in (("left", "l_heel", "l_toe"), ("right", "r_heel", "r_toe")):
        heel_rel = np.einsum("ij,ij->i", m[h][:, horiz] - sac, direction)
        toe_rel = np.einsum("ij,ij->i", m[toe][:, horiz] - sac, direction)
        p = find_peaks(heel_rel, distance=min_gap)[0]
        q = find_peaks(-toe_rel, distance=min_gap)[0]
        hs[side] = t[[i for i in p if walking[i]]]
        to[side] = t[[i for i in q if walking[i]]]
    w = np.flatnonzero(walking)
    walk_span = (float(t[w[0]]), float(t[w[-1]]))
    # alternation check: merged heel strikes must alternate left/right
    merged = sorted([(x, "left") for x in hs["left"]] + [(x, "right") for x in hs["right"]])
    inside = [e for e in merged if window is None or window[0] <= e[0] <= window[1]]
    if any(a[1] == b[1] for a, b in zip(inside, inside[1:])):
        problems.append("reference heel strikes do not alternate left/right")
    # distances at heel strikes, from the heel markers
    strides, widths = [], []
    for side, h in (("left", "l_heel"), ("right", "r_heel")):
        idx = np.round(hs[side] * fs).astype(int)
        pos = m[h][idx][:, horiz]
        strides += list(np.linalg.norm(np.diff(pos, axis=0), axis=1))
    for x, side in merged:
        i = int(round(x * fs))
        other = "r_heel" if side == "left" else "l_heel"
        d = m["l_heel" if side == "left" else "r_heel"][i, horiz] - m[other][i, horiz]
        lateral = np.array([-direction[i][1], direction[i][0]])        # perpendicular to walking, horizontal
        widths.append(abs(float(d @ lateral)))
    mean_dir = direction[walking].mean(axis=0)
    mean_dir = mean_dir / (np.linalg.norm(mean_dir) or 1)
    return ReferenceWalk(
        hs, to, walk_span,
        float(np.mean(strides)) if strides else None,
        float(np.mean(widths)) if widths else None,
        float(np.mean(speed[walking])),
        mean_dir, problems)


def reference_metrics(ref: ReferenceWalk, t0: float | None = None, t1: float | None = None) -> dict:
    """Cadence, stride time, step time and stance % from the reference events (optionally within [t0, t1])."""
    def inside(x):
        return x[(x >= (t0 if t0 is not None else -np.inf)) & (x <= (t1 if t1 is not None else np.inf))]

    hs = {s: inside(v) for s, v in ref.hs.items()}
    to = {s: inside(v) for s, v in ref.to.items()}
    strides, stance = [], {"left": [], "right": []}
    for side in ("left", "right"):
        h = hs.get(side, np.array([]))
        for a, b in zip(h, h[1:]):
            strides.append(b - a)
            offs = [x for x in to.get(side, []) if a < x < b]
            if len(offs) == 1:
                stance[side].append((offs[0] - a) / (b - a) * 100)
    merged = sorted(np.concatenate([hs.get("left", []), hs.get("right", [])]))
    steps = np.diff(merged) if len(merged) > 1 else np.array([])
    out = {}
    if len(steps):
        out["step_time"] = float(np.mean(steps))
        out["cadence"] = 60.0 / out["step_time"]
    if strides:
        out["stride_time"] = float(np.mean(strides))
    for side in ("left", "right"):
        if stance[side]:
            out[f"stance_pct_{side}"] = float(np.mean(stance[side]))
    return out


def velocity_events(markers: dict[str, np.ndarray], fs: float, up_axis: int = 2,
                    threshold: float = 0.05) -> dict[str, dict[str, np.ndarray]]:
    """Second reference method, for checking the first: a foot is in stance while its
    marker moves slower than 50 mm/s (Ghoussayni et al. 2004, Gait & Posture 20:266-272).
    Heel strike = heel marker speed drops below the threshold; toe off = toe marker
    speed rises above it. Returns {"hs": {side: times}, "to": {side: times}}."""
    m = {k: _lowpass(_fill(v), fs) for k, v in markers.items()}
    t = np.arange(len(m["sacrum"])) / fs
    out = {"hs": {}, "to": {}}
    for side, h, toe in (("left", "l_heel", "l_toe"), ("right", "r_heel", "r_toe")):
        hv = np.linalg.norm(np.gradient(m[h], 1 / fs, axis=0), axis=1)
        tv = np.linalg.norm(np.gradient(m[toe], 1 / fs, axis=0), axis=1)
        hs = np.flatnonzero((hv[1:] < threshold) & (hv[:-1] >= threshold)) + 1
        to = np.flatnonzero((tv[1:] >= threshold) & (tv[:-1] < threshold)) + 1
        out["hs"][side], out["to"][side] = t[hs], t[to]
    return out
