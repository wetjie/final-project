"""EXPERIMENTAL front-view gait events: walking towards or away from the camera.

Idea: with a fixed camera, a foot planted on the floor does not move in the
image, whatever its distance from the camera; a swinging foot does. So each
foot's image speed (scaled by torso length, so distance does not matter)
separates stance from swing:

    stance starts  = heel strike (HS)      stance ends = toe off (TO)

Only straight walking stretches from `views.front_segments` are used (turns and
too-close frames excluded), walking towards AND away from the camera (owner's
decision). A stance that touches the start or end of a stretch is cut off, so
its start or end is not an event. Cycles (HS to the next HS of the same foot)
never cross stretches.

Each stretch is kept only if (a) all its events are plausible (cycle length,
stance %, left/right alternation) and (b) its cadence agrees within 10 % with
an independent second method: heel strikes at the peaks of the vertical
distance between the two ankles (the front-view method of Stenum et al. 2024,
re-implemented from the paper). Walking away is less precise (Stenum et al.
2024), so this per-stretch check matters most there, and results that include
walking away carry FRONT_AWAY_NOTE.

Over the kept stretches, stride time must also be ~2 x step time (within 10 %).
Cadence is 60 / mean step time: in a short corridor pass there are more steps
than complete strides.

This method has NOT been validated against a reference system or manual
counts. Every value it produces carries FRONT_NOTE.

Cadence, stride time and step time are the measures published front-view
studies support (Stenum et al. 2024; Mehdizadeh et al. 2021). On the owner's
request, stance %, the symmetry ratios and stride-time variability are computed
too, labelled FRONT_UNVALIDATED. Stride length, step width and walking speed
are ESTIMATED with a pinhole camera model (see `front_distances`) when the
person's height (and, for speed and stride length, the camera's field of view)
is known.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, filtfilt, find_peaks

from .config import GaitSettings
from .gait import LOW_RELIABILITY, LOW_VARIABILITY, NEED_HEIGHT, NO_METRES, TIMING_METRICS, GaitMeasurement, symmetry_ratio
from .pose import X, Y, PoseSequence
from .schemas import METRIC_UNITS, Measurement, MeasurementStatus
from .views import WalkSegment, runs, torso_lengths

FRONT_NOTE = "front view: experimental event detector, not yet validated"
FRONT_METRICS = ("cadence", "stride_time", "step_time")   # the ones published studies support (Stenum 2024)
FRONT_UNVALIDATED = ("not validated for the front view in published studies "
                     "(Stenum et al. 2024 and Mehdizadeh et al. 2021 support cadence and step time only)")
TORSO_HEIGHT_RATIO = 0.288   # shoulder (0.818 H) to hip (0.530 H), Winter 2009 anthropometric proportions
FRONT_DISTANCE_NOTE = ("estimated with a pinhole camera model from the person's height (torso = 0.288 x height, "
                       "Winter 2009) and the camera's field of view; front-view distances are imprecise "
                       "(Stenum et al. 2024)")
FRONT_AWAY_NOTE = "includes walking away from the camera, which is less precise (Stenum et al. 2024)"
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
            found = []
            for r0, r1 in runs(still):
                if (r1 - r0) / fps >= s.front_min_stance_s:
                    found.append(Stance(
                        side, seg.start + r0, seg.start + r1, k, cut_start=r0 == 0, cut_end=r1 == len(speed),
                        start_s=_crossing(t, speed, threshold, r0), end_s=_crossing(t, speed, threshold, r1)))
            stances += merge_split_stances(found, s.front_min_swing_s)
    return sorted(stances, key=lambda st: st.start)


def merge_split_stances(stances: list[Stance], min_swing_s: float) -> list[Stance]:
    """One foot's still periods less than `min_swing_s` apart are one stance.

    A real swing takes longer, so such a gap is a jitter inside one stance
    (seen from behind, the heel lifts before the toes leave the floor, and the
    legs hide each other). Without this, walking away was counted as ~1.5x the
    real number of steps.
    """
    out: list[Stance] = []
    for st in stances:                      # one foot, one stretch, in time order
        if out and st.start_s - out[-1].end_s < min_swing_s:
            prev = out[-1]
            out[-1] = Stance(prev.side, prev.start, st.end, prev.segment, prev.cut_start, st.cut_end,
                             prev.start_s, st.end_s)
        else:
            out.append(st)
    return out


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


def ankle_distance_strikes(seq: PoseSequence, seg: WalkSegment, s: GaitSettings) -> list[float]:
    """Second, independent detector: heel strikes at the extrema of the vertical distance
    between the ankles (Stenum et al. 2024, front view). Returns strike times (s)."""
    fps = seq.source.fps
    if seg.end - seg.start < 15:
        return []
    h = seq.source.height or 1
    lm = np.stack([seq.frames[i].landmarks for i in range(seg.start, seg.end)])
    torso = torso_lengths(seq)[seg.start:seg.end]
    b, a = butter(2, min(s.front_foot_filter_hz / (fps / 2), 0.99))
    bs, as_ = butter(2, min(1.0 / (fps / 2), 0.99))
    scale = np.exp(filtfilt(bs, as_, np.log(torso)))
    d = filtfilt(b, a, (lm[:, 27, Y] - lm[:, 28, Y]) * h / scale)
    prom = s.front_peak_prominence * float(np.percentile(np.abs(d), 95))
    dist = max(1, int(round(s.front_min_step_s * fps)))
    peaks = np.concatenate([find_peaks(d, prominence=prom, distance=dist)[0],
                            find_peaks(-d, prominence=prom, distance=dist)[0]])
    return sorted(seq.frames[seg.start + int(i)].timestamp_ms / 1000 for i in peaks)


def _stretch_events(stances: list[Stance], k: int, s: GaitSettings):
    """Strides and steps of one stretch, and the reasons it is implausible (empty = clean)."""
    own = [st for st in stances if st.segment == k and not st.cut_start]
    strides, steps, problems = [], [], []
    for side in ("left", "right"):
        mine = [st for st in own if st.side == side]
        for a, b in zip(mine, mine[1:]):
            duration = b.start_s - a.start_s
            stance_pct = None if a.cut_end else (a.end_s - a.start_s) / duration * 100
            if not s.min_cycle_s <= duration <= s.max_cycle_s:
                problems.append(f"{side} cycle at {a.start_s:.2f} s lasts {duration:.2f} s")
            elif stance_pct is not None and not s.min_stance_pct <= stance_pct <= s.max_stance_pct:
                problems.append(f"{side} cycle at {a.start_s:.2f} s has stance {stance_pct:.0f} %")
            else:
                strides.append((side, duration, stance_pct))
    for a, b in zip(own, own[1:]):
        if a.side == b.side:
            problems.append(f"heel strikes at {a.start_s:.2f} and {b.start_s:.2f} s not alternating")
        else:
            steps.append(b.start_s - a.start_s)
    return strides, steps, problems


def measure_front(seq: PoseSequence, segments: list[WalkSegment], s: GaitSettings = GaitSettings(),
                  subject=None) -> GaitMeasurement:
    metrics = {name: Measurement.unavailable(METRIC_UNITS[name], NO_METRES)
               for name in ("stride_length", "step_width", "walking_speed")}
    fps = seq.source.fps
    if not fps or not segments:
        return _no_timing(metrics, 0, ["no straight front-view walking found"])
    if s.front_directions == "towards":
        used = [g for g in segments if g.direction == "towards"]
        if not used:
            return _no_timing(metrics, 0, [
                "only walking away from the camera was found; walk towards the camera "
                "(walking away is less precise: Stenum et al. 2024)"])
    else:
        used = list(segments)

    def t(i):
        return seq.frames[i].timestamp_ms / 1000

    stances = detect_stances(seq, used, s)
    events = events_from_stances(stances, seq)
    warnings = [FRONT_NOTE]
    strides, steps, second, kept, kept_dirs, kept_segs = [], [], [], [], set(), []
    tol = s.front_max_disagreement
    for k, g in enumerate(used):
        st, sp, problems = _stretch_events(stances, k, s)
        label = f"{t(g.start):.2f}-{t(g.end - 1):.2f} s ({g.direction})"
        if problems and s.require_valid_events:
            warnings.append(f"stretch {label} dropped: " + "; ".join(problems))
            continue
        hs = ankle_distance_strikes(seq, g, s)
        gaps = [b - a for a, b in zip(hs, hs[1:])]
        if not sp or not gaps:
            warnings.append(f"stretch {label} dropped: too few steps to cross-check")
            continue
        c1, c2 = 60.0 / float(np.mean(sp)), 60.0 / float(np.mean(gaps))
        if abs(c1 - c2) / ((c1 + c2) / 2) > tol:
            warnings.append(f"stretch {label} dropped: the two methods disagree ({c1:.1f} vs {c2:.1f} steps/min)")
            continue
        strides += st
        steps += sp
        second += gaps
        kept.append(label)
        kept_dirs.add(g.direction)
        kept_segs.append((k, g))
    events["segments"] = [{"start": g.start, "end": g.end, "direction": g.direction} for g in used]
    events["kept_stretches"] = kept

    if len(strides) < s.min_cycles or not steps:
        return _no_timing(metrics, len(strides), warnings + [
            f"only {len(strides)} gait cycle(s) in stretches that passed the checks"], events)
    step = float(np.mean(steps))
    durations = [c[1] for c in strides]
    stride = float(np.mean(durations))
    cadence = 60.0 / step
    if abs(stride - 2 * step) / stride > tol:
        return _no_timing(metrics, len(strides), warnings + [
            f"stride time {stride:.2f} s and 2 x step time {2 * step:.2f} s disagree by more than {tol:.0%}"], events)
    if len(second) < 2:
        return _no_timing(metrics, len(strides), warnings + [
            "the second method (ankle distance) found too few steps to confirm the cadence"], events)
    cadence2 = 60.0 / float(np.mean(second))
    events["cross_check"] = {"cadence_still_foot": round(cadence, 1), "cadence_ankle_distance": round(cadence2, 1)}
    if abs(cadence - cadence2) / ((cadence + cadence2) / 2) > tol:
        return _no_timing(metrics, len(strides), warnings + [
            f"the two front-view methods disagree: cadence {cadence:.1f} vs {cadence2:.1f} steps/min"], events)
    warnings.append(f"cadence confirmed by a second method: {cadence:.1f} vs {cadence2:.1f} steps/min")

    note = FRONT_NOTE
    if "away" in kept_dirs:
        note = f"{note}; {FRONT_AWAY_NOTE}"
        warnings.append(FRONT_AWAY_NOTE)
    if len(strides) < s.min_strides_reliable_mean:
        low = LOW_RELIABILITY.format(n=s.min_strides_reliable_mean)
        note = f"{note}; {low}"
        warnings.append(low)

    def measured(name, value):
        metrics[name] = Measurement(round(float(value), 3), METRIC_UNITS[name], MeasurementStatus.MEASURED, note)

    measured("stride_time", stride)
    measured("step_time", step)
    measured("cadence", cadence)
    metrics.update(_front_extra(strides, note, s))
    metrics.update(front_distances(seq, kept_segs, stances, stride, note, subject))
    return GaitMeasurement(metrics, len(strides), warnings, events)


def _front_extra(strides, note, s: GaitSettings) -> dict:
    """Stance %, symmetry ratios and variability: computed on request, labelled as not validated."""
    out = {}
    extra = f"{note}; {FRONT_UNVALIDATED}"
    for side in ("left", "right"):
        pcts = [c[2] for c in strides if c[0] == side and c[2] is not None]
        name = f"stance_pct_{side}"
        out[name] = (Measurement(round(float(np.mean(pcts)), 3), "%", MeasurementStatus.MEASURED, extra) if pcts
                     else Measurement.unavailable("%", f"no complete {side} stance phase in the kept stretches"))
    phases = {"stance": {"left": [], "right": []}, "swing": {"left": [], "right": []}}
    for side, duration, pct in strides:
        if pct is not None:
            phases["stance"][side].append(pct / 100 * duration)
            phases["swing"][side].append(duration - pct / 100 * duration)
    for phase in ("swing", "stance"):
        name = f"{phase}_time_symmetry_ratio"
        left, right = phases[phase]["left"], phases[phase]["right"]
        if min(len(left), len(right)) >= s.min_cycles_per_side_for_symmetry:
            out[name] = Measurement(round(symmetry_ratio(float(np.mean(left)), float(np.mean(right))), 3), "ratio",
                                    MeasurementStatus.MEASURED, extra)
        else:
            out[name] = Measurement.unavailable(
                "ratio", f"fewer than {s.min_cycles_per_side_for_symmetry} complete cycles per side in the kept stretches")
    durations = [c[1] for c in strides]
    if len(durations) >= s.min_cycles_variability_any:
        var_note = extra if len(durations) >= s.min_cycles_for_variability else \
            f"{extra}; {LOW_VARIABILITY.format(n=s.min_cycles_for_variability)}"
        cv = float(np.std(durations) / np.mean(durations) * 100)
        out["stride_time_variability"] = Measurement(round(cv, 3), "%", MeasurementStatus.MEASURED, var_note)
    else:
        out["stride_time_variability"] = Measurement.unavailable(
            "%", f"{len(durations)} cycles; at least {s.min_cycles_variability_any} are needed for any variability value")
    return out


def front_distances(seq: PoseSequence, kept_segs, stances, stride_s: float, note: str, subject) -> dict:
    """Walking speed, stride length and step width ESTIMATED with a pinhole camera model.

    Distance to the camera Z = f * torso_m / torso_px, where f (pixels) comes from
    the vertical field of view and torso_m = 0.288 x height. Speed = |dZ/dt| over
    each straight stretch; stride length = speed x stride time (both need the
    field of view). Step width = the sideways gap between the ankles at heel
    strikes, in metres via torso_m / torso_px (needs only the height).
    """
    height = getattr(subject, "height_m", None)
    fov = getattr(subject, "camera_vfov_deg", None)
    if height is None:
        return {name: Measurement.unavailable(unit, NEED_HEIGHT)
                for name, unit in (("stride_length", "m"), ("step_width", "m"), ("walking_speed", "m/s"))}
    w = seq.source.width or 1
    torso_m = TORSO_HEIGHT_RATIO * height
    torso_px = torso_lengths(seq)
    fps = seq.source.fps
    bs, as_ = butter(2, min(1.0 / (fps / 2), 0.99))
    f_px = None if fov is None else ((seq.source.height or 1) / 2) / np.tan(np.radians(fov) / 2)
    speeds, weights, widths = [], [], []
    for k, g in kept_segs:
        tt = np.array([seq.frames[i].timestamp_ms / 1000 for i in range(g.start, g.end)])
        size = np.exp(filtfilt(bs, as_, np.log(torso_px[g.start:g.end])))
        if f_px is not None:                       # distance to the camera, Z = f * torso_m / torso_px
            speeds.append(abs(float(np.polyfit(tt, f_px * torso_m / size, 1)[0])))
            weights.append(tt[-1] - tt[0])
        for st in stances:                         # sideways metres = pixels * torso_m / torso_px (f cancels)
            if st.segment == k and not st.cut_start:
                lm = seq.frames[st.start].landmarks
                widths.append(abs(float(lm[27, X] - lm[28, X])) * w * torso_m / size[st.start - g.start])
    dist_note = f"{FRONT_DISTANCE_NOTE}; {note}"
    width_note = (f"estimated from the person's height (torso = 0.288 x height, Winter 2009); "
                  f"front-view distances are imprecise (Stenum et al. 2024); {note}")
    out = {"step_width": (Measurement(round(float(np.mean(widths)), 3), "m", MeasurementStatus.ESTIMATED, width_note)
                          if widths else Measurement.unavailable("m", "no heel strikes to measure step width"))}
    if f_px is None:
        need = "add the camera's vertical field of view to estimate front-view speed and stride length"
        out["walking_speed"] = Measurement.unavailable("m/s", need)
        out["stride_length"] = Measurement.unavailable("m", need)
    else:
        speed = float(np.average(speeds, weights=weights))
        out["walking_speed"] = Measurement(round(speed, 3), "m/s", MeasurementStatus.ESTIMATED, dist_note)
        out["stride_length"] = Measurement(round(speed * stride_s, 3), "m", MeasurementStatus.ESTIMATED, dist_note)
    return out


def _no_timing(metrics, n_cycles, warnings, events=None) -> GaitMeasurement:
    reason = "; ".join(w for w in warnings if w != FRONT_NOTE) or "no gait cycles detected"
    for name in TIMING_METRICS:
        metrics[name] = Measurement.unavailable(METRIC_UNITS[name], reason)
    return GaitMeasurement(metrics, n_cycles, warnings, events)
