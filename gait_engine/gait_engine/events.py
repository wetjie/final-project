"""Gait cycles from detected events, without trusting left/right labels.

Pose estimators often swap the two legs for a few frames (most of all in a side
view, where one leg hides the other), so one foot contact can come out labelled
as both feet, or as the wrong foot. Checked against motion capture
(docs/accuracy-protocol.md), these swaps — not missed contacts — caused most of
the side-view errors.

So the labels are only used at the end:

1. All heel strikes are merged into one time line; detections closer than
   `min_step_s` are one contact.
2. Consecutive strikes alternate feet by definition, so steps are the gaps
   between them and strides the gaps between every second strike. A gap that
   is not a plausible step (e.g. a missed contact) splits the walk into runs.
3. Steps outside median +- 3 MAD are left out (robust outlier rule, Leys et
   al. 2013). Dropping the first and last step of each run (steady state) is
   available but off: on the short reference walks it removed more good data
   than it helped (docs/accuracy-protocol.md, dev set).
4. Stance of the strike at k = from strike k to its own toe off when the
   detector pairs them (the front-view still-foot detector sees whole stances),
   otherwise to the toe off between strikes k+1 and k+2 (the foot leaves the
   floor after the other foot lands).
5. Sides: the alternating assignment that agrees with most detector labels.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class EventCycles:
    strikes: list[tuple[float, str]]                 # (time, side) after merging and side assignment
    steps: list[float] = field(default_factory=list)
    step_sides: list[str] = field(default_factory=list)   # side of the strike that ends each step
    strides: list[tuple[str, float, float | None, float]] = field(default_factory=list)  # side, duration, stance %, start
    runs: int = 0
    dropped: list[str] = field(default_factory=list)


def merge_strikes(labelled: list[tuple[float, str]], min_step_s: float,
                  own_to: dict[tuple[float, str], float] | None = None) -> list[tuple[float, list[str], list[float]]]:
    """Strikes closer than `min_step_s` are one contact: (mean time, detector labels, paired toe offs)."""
    out: list[tuple[float, list[str], list[float]]] = []
    for t, side in sorted(labelled):
        to = (own_to or {}).get((t, side))
        tos = [to] if to is not None else []
        if out and t - out[-1][0] < min_step_s:
            prev_t, sides, prev_tos = out[-1]
            out[-1] = ((prev_t * len(sides) + t) / (len(sides) + 1), sides + [side], prev_tos + tos)
        else:
            out.append((t, [side], tos))
    return out


def _assign_sides(merged) -> list[tuple[float, str]]:
    votes = [0, 0]                                  # parity 0 = even strikes are left
    for k, (_, sides, _) in enumerate(merged):
        for side in sides:
            if side not in ("left", "right"):          # unlabelled detection: no vote
                continue
            votes[0] += (side == "left") == (k % 2 == 0)
            votes[1] += (side == "left") != (k % 2 == 0)
    even_left = votes[0] >= votes[1]
    return [(t, "left" if (k % 2 == 0) == even_left else "right") for k, (t, _, _) in enumerate(merged)]


def cycles_from_events(hs: dict[str, list[float]], to: dict[str, list[float]], *, min_step_s: float,
                       max_step_s: float, trim_steady_state: bool = False, mad_k: float = 3.0,
                       mad_floor_s: float = 0.04, own_to: dict[tuple[float, str], float] | None = None) -> EventCycles:
    """`own_to`: optional toe off of the same stance for a strike, keyed by (time, detector side).
    `mad_floor_s`: smallest spread the outlier rule assumes (one frame at 25 fps), so steps
    that differ by a single frame are never called outliers."""
    labelled = [(t, side) for side, times in hs.items() for t in times]
    if len(labelled) < 2:
        return EventCycles([])
    merged = merge_strikes(labelled, min_step_s, own_to)
    strikes = _assign_sides(merged)
    paired = [float(np.median(tos)) if tos else None for _, _, tos in merged]
    offs = sorted(t for side in ("left", "right") for t in to.get(side, []))
    times = np.array([t for t, _ in strikes])

    # runs of plausible consecutive steps
    runs, cur = [], [0]
    for k in range(1, len(times)):
        if min_step_s <= times[k] - times[k - 1] <= max_step_s:
            cur.append(k)
        else:
            runs.append(cur)
            cur = [k]
    runs.append(cur)
    runs = [r for r in runs if len(r) >= 2]
    out = EventCycles(strikes, runs=len(runs))

    # candidate steps / strides per run, with steady-state trimming
    cand_steps, cand_sides, cand_strides = [], [], []
    for r in runs:
        idx = r[1:-1] if trim_steady_state and len(r) >= 4 else r
        lo, hi = (r[1], r[-2]) if trim_steady_state and len(r) >= 4 else (r[0], r[-1])
        for a, b in zip(idx, idx[1:]):
            cand_steps.append(times[b] - times[a])
            cand_sides.append(strikes[b][1])
        for k in range(lo, hi - 1):
            if k + 2 > hi:
                break
            t0, t1, t2 = times[k], times[k + 1], times[k + 2]
            if paired[k] is not None and t1 < paired[k] < t2:
                stance = (paired[k] - t0) / (t2 - t0) * 100
            else:
                between = [x for x in offs if t1 < x < t2]
                stance = (between[0] - t0) / (t2 - t0) * 100 if len(between) == 1 else None
            cand_strides.append((strikes[k][1], t2 - t0, stance, t0))
        if trim_steady_state and len(r) < 4:
            out.dropped.append(f"run of {len(r)} strikes at {times[r[0]]:.2f} s too short to trim")

    def keep(values):
        if len(values) < 3:
            return np.ones(len(values), bool)
        v = np.asarray(values)
        med = np.median(v)
        mad = max(np.median(np.abs(v - med)) * 1.4826, mad_floor_s)
        return np.abs(v - med) <= mad_k * mad

    ks = keep(cand_steps)
    out.steps = [s for s, k in zip(cand_steps, ks) if k]
    out.step_sides = [d for d, k in zip(cand_sides, ks) if k]
    out.dropped += [f"step of {s:.2f} s is an outlier" for s, k in zip(cand_steps, ks) if not k]
    kd = keep([c[1] for c in cand_strides])
    out.strides = [c for c, k in zip(cand_strides, kd) if k]
    out.dropped += [f"stride of {c[1]:.2f} s is an outlier" for c, k in zip(cand_strides, kd) if not k]
    return out
