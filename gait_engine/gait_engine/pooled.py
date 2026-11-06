"""Gait-model features from the strides of several walks pooled together (docs/m4-daily-protocol.md).

The Random Forest (training/m4) was trained on features pooled over all of a person's walkway
trials. This rebuilds exactly those features (training/m4/features.py, `participant_features`)
from the stride records the engine keeps, so a day of short corridor walks can be assessed once.

Per walk: heel strikes are the stride starts and ends, toe offs are start + stance % x duration.
A step is a heel strike followed by the next heel strike of the other foot, counted only when one
kept stride covers both, so no step spans a stride the engine dropped.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

import numpy as np

from .schemas import StrideRecord

# the training limits (training/m4/features.py)
MIN_STRIDE_S, MAX_STRIDE_S = 0.4, 2.5
MIN_STANCE, MAX_STANCE = 35.0, 85.0
MIN_STEP_S, MAX_STEP_S = 0.2, 1.5
_EPS = 1e-6


def walk_steps(strides: Sequence[StrideRecord]) -> tuple[list[float], list[str]]:
    """Step durations of one walk and the side of the heel strike that ends each step."""
    # one stride's end is the next stride's start: keep each strike once (rounded key, exact time)
    unique: dict[tuple[float, str], float] = {}
    for s in strides:
        for t in (s.start_s, s.start_s + s.duration_s):
            unique.setdefault((round(t, 6), s.side), t)
    strikes = sorted((t, side) for (_, side), t in unique.items())
    steps, sides = [], []
    for (a, sa), (b, sb) in zip(strikes, strikes[1:]):
        if sa == sb or not MIN_STEP_S <= b - a <= MAX_STEP_S:
            continue
        if any(s.start_s - _EPS <= a and b <= s.start_s + s.duration_s + _EPS for s in strides):
            steps.append(b - a)
            sides.append(sb)
    return steps, sides


def steady_strides(walk: Sequence[StrideRecord], trim_ends: bool = False,
                   band: float | None = None) -> list[StrideRecord]:
    """The walk's strides within the training limits, optionally only the steady ones
    (docs/m4-daily-protocol.md "Steady strides at home"; experimental, off by default):
    trim_ends drops each foot's first and last stride (a foot with < 3 strides keeps none);
    band drops strides more than `band` (a fraction) from the walk's median stride duration."""
    good = [s for s in walk if MIN_STRIDE_S <= s.duration_s <= MAX_STRIDE_S]
    median = float(np.median([s.duration_s for s in good])) if good else None
    if trim_ends:
        keep = []
        for side in ("left", "right"):
            mine = sorted((s for s in good if s.side == side), key=lambda s: s.start_s)
            keep += mine[1:-1] if len(mine) >= 3 else []
        good = sorted(keep, key=lambda s: s.start_s)
    if band is not None and median:
        good = [s for s in good if abs(s.duration_s / median - 1) <= band]
    return good


def steady_cv(durations: Sequence[float], mad_k: float = 3.0) -> tuple[float, int] | None:
    """(stride-time CV in %, strides used) of a day's steady strides, after median +- k MAD (Leys et al. 2013)."""
    d = np.asarray(durations, float)
    if len(d) == 0:
        return None
    med = np.median(d)
    d = d[np.abs(d - med) <= mad_k * 1.4826 * np.median(np.abs(d - med))]
    return (float(d.std() / d.mean() * 100), len(d)) if len(d) else None


def pooled_features(walks: Iterable[Sequence[StrideRecord]], trim_ends: bool = False,
                    band: float | None = None) -> dict[str, float] | None:
    """Model features (without age) from the strides of several walks; None when they cannot be computed.
    Also returns `n_strides`, the number of pooled strides. trim_ends / band: see `steady_strides`."""
    strides: list[tuple[str, float, float | None]] = []
    steps: list[float] = []
    step_sides: list[str] = []
    for walk in walks:
        good = steady_strides(walk, trim_ends, band)
        for s in good:
            pct = s.stance_pct if s.stance_pct is not None and MIN_STANCE <= s.stance_pct <= MAX_STANCE else None
            strides.append((s.side, s.duration_s, pct))
        st, sd = walk_steps(good)
        steps += st
        step_sides += sd
    if len(strides) < 2 or len(steps) < 2:
        return None
    d = np.array([s[1] for s in strides])
    step = float(np.mean(steps))
    out = {"cadence": 60.0 / step, "stride_time": float(d.mean()), "step_time": step,
           "stride_time_variability": float(d.std() / d.mean() * 100), "n_strides": len(strides)}
    stance: dict[str, list[tuple[float, float]]] = {"left": [], "right": []}
    for side, dur, pct in strides:
        if pct is not None:
            stance[side].append((pct, dur))
    if not stance["left"] or not stance["right"]:
        return None
    means = {s: float(np.mean([p for p, _ in v])) for s, v in stance.items()}
    out["stance_pct_high"], out["stance_pct_low"] = max(means.values()), min(means.values())
    st_t = {s: float(np.mean([p / 100 * dd for p, dd in v])) for s, v in stance.items()}
    sw_t = {s: float(np.mean([(1 - p / 100) * dd for p, dd in v])) for s, v in stance.items()}
    out["stance_time_symmetry_ratio"] = max(st_t.values()) / min(st_t.values())
    out["swing_time_symmetry_ratio"] = max(sw_t.values()) / min(sw_t.values())
    by_side: dict[str, list[float]] = {"left": [], "right": []}
    for dd, side in zip(steps, step_sides):
        by_side[side].append(dd)
    if min(len(v) for v in by_side.values()) >= 2:
        a, b = np.mean(by_side["left"]), np.mean(by_side["right"])
        out["step_time_symmetry_ratio"] = float(max(a, b) / min(a, b))
    return out
