"""EXPERIMENTAL front-view gait events: walking towards or away from the camera.

Idea: with a fixed camera, a foot planted on the floor does not move in the
image, whatever its distance from the camera; a swinging foot does. So each
foot's image speed (scaled by torso length, so distance does not matter)
separates stance from swing:

    stance starts  = heel strike (HS)      stance ends = toe off (TO)

Only straight walking stretches from `views.front_segments` are used. A stance
that touches the start or end of a stretch is cut off, so its start or end is
not an event. Cycles (HS to the next HS of the same foot) never cross
stretches.

This method has NOT been validated against a reference system or manual
counts. Every value it produces carries FRONT_NOTE.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, filtfilt

from .config import GaitSettings
from .gait import NO_METRES, TIMING_METRICS, GaitMeasurement, symmetry_index
from .pose import X, Y, PoseSequence
from .schemas import METRIC_UNITS, Measurement, MeasurementStatus
from .views import WalkSegment, runs, torso_lengths

FRONT_NOTE = "front view: experimental event detector, not yet validated"
FOOT = {"left": (27, 29, 31), "right": (28, 30, 32)}   # ankle, heel, toe


@dataclass(frozen=True)
class Stance:
    side: str
    start: int            # first still frame
    end: int              # first moving frame after the stance (exclusive end)
    segment: int
    cut_start: bool       # stance began before the stretch: start is not a heel strike
    cut_end: bool         # stance continues after the stretch: end is not a toe off
    start_s: float = 0.0  # heel-strike time, interpolated between frames
    end_s: float = 0.0    # toe-off time, interpolated between frames


def detect_stances(seq: PoseSequence, segments: list[WalkSegment], s: GaitSettings) -> list[Stance]:
    fps = seq.source.fps
    w, h = seq.source.width or 1, seq.source.height or 1
    torso = torso_lengths(seq)
    times = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    b, a = butter(2, min(s.front_foot_filter_hz / (fps / 2), 0.99))
    b_size, a_size = butter(2, min(1.0 / (fps / 2), 0.99))
    stances = []
    for k, seg in enumerate(segments):
        lm = np.stack([seq.frames[i].landmarks for i in range(seg.start, seg.end)])
        # per-frame scale: the body grows as it approaches, so a fixed scale would
        # make far and near steps look different
        scale = np.exp(filtfilt(b_size, a_size, np.log(torso[seg.start:seg.end])))
        t = times[seg.start:seg.end]
        for side, idx in FOOT.items():
            foot = lm[:, list(idx)][:, :, [X, Y]].mean(axis=1) * [w, h]
            foot = np.stack([filtfilt(b, a, foot[:, c]) for c in range(2)], axis=1)
            speed = np.linalg.norm(np.gradient(foot, t, axis=0), axis=1) / scale
            threshold = s.front_stance_speed_fraction * np.percentile(speed, 90)
            still = speed < threshold
            for r0, r1 in runs(still):
                if (r1 - r0) / fps >= s.front_min_stance_s:
                    stances.append(Stance(
                        side, seg.start + r0, seg.start + r1, k, cut_start=r0 == 0, cut_end=r1 == len(speed),
                        start_s=_crossing(t, speed, threshold, r0), end_s=_crossing(t, speed, threshold, r1)))
    return sorted(stances, key=lambda st: st.start)


def _crossing(t, speed, threshold, i) -> float:
    """Time at which speed crosses the threshold between frames i-1 and i (linear)."""
    if i <= 0 or i >= len(t):
        return float(t[min(max(i, 0), len(t) - 1)])
    v0, v1 = speed[i - 1], speed[i]
    frac = (v0 - threshold) / (v0 - v1) if v0 != v1 else 0.0
    return float(t[i - 1] + min(max(frac, 0.0), 1.0) * (t[i] - t[i - 1]))


def events_from_stances(stances: list[Stance], seq: PoseSequence) -> dict:
    """Events in myogait's layout (frame + time) so viewers can treat both views alike."""
    last = len(seq.frames) - 1
    out = {"method": "front_still_foot (experimental)"}
    for side in ("left", "right"):
        out[f"{side}_hs"] = [{"frame": st.start, "time": round(st.start_s, 4)}
                             for st in stances if st.side == side and not st.cut_start]
        out[f"{side}_to"] = [{"frame": min(st.end, last), "time": round(st.end_s, 4)}
                             for st in stances if st.side == side and not st.cut_end]
    return out


def measure_front(seq: PoseSequence, segments: list[WalkSegment], s: GaitSettings = GaitSettings()) -> GaitMeasurement:
    metrics = {name: Measurement.unavailable(METRIC_UNITS[name], NO_METRES)
               for name in ("stride_length", "step_width", "walking_speed")}
    fps = seq.source.fps
    if not fps or not segments:
        return _no_timing(metrics, 0, ["no straight front-view walking found"])

    stances = detect_stances(seq, segments, s)
    events = events_from_stances(stances, seq)
    events["segments"] = [{"start": g.start, "end": g.end, "direction": g.direction} for g in segments]

    cycles, dropped, steps = [], [], {"left": [], "right": []}
    alternation_breaks = 0
    for k in range(len(segments)):
        seg_stances = [st for st in stances if st.segment == k and not st.cut_start]
        for side in ("left", "right"):
            own = [st for st in seg_stances if st.side == side]
            for a, b in zip(own, own[1:]):
                duration = b.start_s - a.start_s
                if not s.min_cycle_s <= duration <= s.max_cycle_s:
                    dropped.append(f"{side} cycle at {a.start_s:.2f} s lasts {duration:.2f} s")
                    continue
                stance_pct = None if a.cut_end else (a.end_s - a.start_s) / duration * 100
                if stance_pct is not None and not s.min_stance_pct <= stance_pct <= s.max_stance_pct:
                    dropped.append(f"{side} cycle at {a.start_s:.2f} s has stance {stance_pct:.0f} %")
                    continue
                cycles.append((side, duration, stance_pct))
        for a, b in zip(seg_stances, seg_stances[1:]):
            if a.side == b.side:
                alternation_breaks += 1
            else:
                steps[b.side].append(b.start_s - a.start_s)

    warnings = [FRONT_NOTE] + [f"dropped {d}" for d in dropped]
    if alternation_breaks:
        warnings.append(f"{alternation_breaks} heel strike(s) not alternating left/right")
    if s.require_valid_events and (dropped or alternation_breaks):
        return _no_timing(metrics, len(cycles),
                          ["detected gait events failed the plausibility check"] + warnings, events)
    if len(cycles) < s.min_cycles:
        return _no_timing(metrics, len(cycles), warnings + [f"only {len(cycles)} gait cycle(s) detected"], events)

    def measured(name, value):
        metrics[name] = Measurement(round(float(value), 3), METRIC_UNITS[name], MeasurementStatus.MEASURED, FRONT_NOTE)

    durations = [c[1] for c in cycles]
    stride = float(np.mean(durations))
    measured("stride_time", stride)
    measured("cadence", 120.0 / stride)      # 2 steps per stride, as myogait computes it
    all_steps = steps["left"] + steps["right"]
    if all_steps:
        measured("step_time", np.mean(all_steps))
    else:
        metrics["step_time"] = Measurement.unavailable("s", "no alternating steps detected")
    for side in ("left", "right"):
        pcts = [c[2] for c in cycles if c[0] == side and c[2] is not None]
        name = f"stance_pct_{side}"
        if pcts:
            measured(name, np.mean(pcts))
        else:
            metrics[name] = Measurement.unavailable("%", f"no complete {side} stance phase")
    if min(len(steps["left"]), len(steps["right"])) >= s.min_steps_per_side:
        measured("step_time_asymmetry", symmetry_index(np.mean(steps["left"]), np.mean(steps["right"])))
    else:
        metrics["step_time_asymmetry"] = Measurement.unavailable(
            "%", f"fewer than {s.min_steps_per_side} alternating steps per side")
    if len(cycles) >= s.min_cycles_for_variability:
        measured("stride_time_variability", np.std(durations) / stride * 100)
    else:
        metrics["stride_time_variability"] = Measurement.unavailable(
            "%", f"{len(cycles)} cycles; at least {s.min_cycles_for_variability} needed for a variability value")
    return GaitMeasurement(metrics, len(cycles), warnings, events)


def _no_timing(metrics, n_cycles, warnings, events=None) -> GaitMeasurement:
    reason = "; ".join(warnings)
    for name in TIMING_METRICS:
        metrics[name] = Measurement.unavailable(METRIC_UNITS[name], reason)
    return GaitMeasurement(metrics, n_cycles, warnings, events)
