"""EXPERIMENTAL front-view gait events: walking towards or away from the camera.

Idea: with a fixed camera, a foot planted on the floor does not move in the
image, whatever its distance from the camera; a swinging foot does. So each
foot's image speed (scaled by torso length, so distance does not matter)
separates stance from swing:

    stance starts  = heel strike (HS)      stance ends = toe off (TO)

Frames are used when the torso and feet are in the frame (the head may be cut off), the person is not turning
(`views.turning_mask`) and is near enough for stable landmarks (torso >= 8 % of
the image height or >= 43.2 px; farther away MediaPipe's feet jitter by tens of pixels).

Heel strikes are the extrema of the vertical distance between the ankles (the
front-view method of Stenum et al. 2024, re-implemented from the paper), with
the side taken from the nearest still-foot stance; `events.cycles_from_events`
builds steps and strides without trusting the left/right labels (MediaPipe
swaps the legs now and then). Stance % = median duration of whole still-foot
stances / stride time, so it does not depend on ordering the contacts.

Publication check: the cadence must agree within 10 % with at least one
independent estimate over the same frames: the stride period of the ankle
signal by autocorrelation (`periodicity`), or the still-foot stance onsets.
Walking away is less precise (Stenum et al. 2024); results that include it
carry FRONT_AWAY_NOTE.

Checked against motion capture on the GPJATK development set
(docs/accuracy-protocol.md); until that check passes on the held-out test set,
and on real recordings with a reference, every value carries FRONT_NOTE.
Stance %, symmetry ratios and variability are also labelled FRONT_UNVALIDATED
(published front-view studies support cadence and step time only).
Stride length, step width and walking speed are ESTIMATED with a pinhole camera
model (see `front_distances`) when the person's height (and, for speed and
stride length, the camera's field of view) is known.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.signal import butter, filtfilt, find_peaks

from .config import GaitSettings, QualityThresholds
from .gait import (LOW_RELIABILITY, NEED_HEIGHT, NO_METRES, TIMING_METRICS, GaitMeasurement, cycles, events_dict,
                   stride_records, symmetry_ratio, timing_metrics)
from .periodicity import stride_period
from .pose import X, Y, PoseSequence
from .schemas import METRIC_UNITS, Measurement, MeasurementStatus
from .pose import FRONT_FRAME_LANDMARKS
from .views import WalkSegment, in_frame_mask, runs, standing_mask, torso_lengths, turning_mask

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


def front_stretches(seq: PoseSequence, t: QualityThresholds, s: GaitSettings) -> list[WalkSegment]:
    """Runs of usable frames: body in frame, not turning, near enough. Direction from the size trend."""
    fps = seq.source.fps
    if not fps:
        return []
    torso = torso_lengths(seq)
    h = seq.source.height or 1
    min_torso = s.front_min_torso_fraction * h
    if s.front_min_torso_px > 0:
        min_torso = min(min_torso, s.front_min_torso_px)
    usable = in_frame_mask(seq, FRONT_FRAME_LANDMARKS) & ~turning_mask(seq, t) & (np.nan_to_num(torso) >= min_torso)
    if s.front_reversal_margin_s > 0:
        usable &= ~_near_reversals(seq, torso, s.front_reversal_margin_s, s.front_reversal_min_pass_s)
    if s.front_min_still_s > 0:
        usable &= ~standing_mask(seq, s.front_min_still_s, s.front_still_size_rate, s.front_still_sideways,
                                 s.front_edge_min_still_s)
    out = []
    for a, b in runs(usable):
        if (b - a) / fps < t.front_min_segment_s:
            continue
        tt = np.array([seq.frames[i].timestamp_ms / 1000 for i in range(a, b)])
        slope = float(np.polyfit(tt, np.log(torso[a:b]), 1)[0])       # relative size change per second
        out.append(WalkSegment(a, b, "towards" if slope > 0 else "away"))
    return out


def reversal_times(seq: PoseSequence, torso: np.ndarray, min_pass_s: float) -> list[float]:
    """Times of the reversals between walking towards and away from the camera: clear peaks or dips of
    the slowly varying body size. Close to the camera the torso is cut off during a turn, so one turn can
    give a peak, a dip and a peak: extrema less than `min_pass_s` apart are one turn, at their middle."""
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    ok = ~np.isnan(torso) & (np.nan_to_num(torso) > 0)
    fps = seq.source.fps
    if ok.sum() < 3 * fps:
        return []
    x = np.interp(t, t[ok], np.log(torso[ok]))
    b, a = butter(2, min(0.3 / (fps / 2), 0.99))
    xs = filtfilt(b, a, x)
    found = sorted(float(t[k]) for sign in (1, -1) for k in find_peaks(sign * xs, prominence=0.3)[0])
    groups: list[list[float]] = []
    for time in found:
        if groups and time - groups[-1][-1] < min_pass_s:
            groups[-1].append(time)
        else:
            groups.append([time])
    return [(g[0] + g[-1]) / 2 for g in groups]


def _near_reversals(seq: PoseSequence, torso: np.ndarray, margin_s: float, min_pass_s: float) -> np.ndarray:
    """Frames within `margin_s` of a reversal: the person is turning there, with short pivoting steps
    that are not walking steps. The shoulder-width turn test misses turns made close to the camera,
    where the shoulders are cut off or foreshortened (Toronto older adults), and some at home."""
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    out = np.zeros(len(t), bool)
    for time in reversal_times(seq, torso, min_pass_s):
        out |= np.abs(t - time) <= margin_s
    return out


def detect_stances(seq: PoseSequence, segments: list[WalkSegment], s: GaitSettings) -> list[Stance]:
    fps = seq.source.fps
    w, h = seq.source.width or 1, seq.source.height or 1
    torso = torso_lengths(seq)
    times = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    b, a = butter(2, min(s.front_foot_filter_hz / (fps / 2), 0.99))
    b_size, a_size = butter(2, min(1.0 / (fps / 2), 0.99))
    pad = 3 * max(len(a), len(b))
    stances = []
    for k, seg in enumerate(segments):
        if seg.end - seg.start <= pad:
            continue
        lm = np.stack([seq.frames[i].landmarks for i in range(seg.start, seg.end)])
        # per-frame scale: the body grows as it approaches, so a fixed scale would
        # make far and near steps look different
        scale = np.exp(filtfilt(b_size, a_size, np.log(torso[seg.start:seg.end])))
        t = times[seg.start:seg.end]
        points = {side: (idx[1],) if s.front_stance_foot == "heel" else idx for side, idx in FOOT.items()}
        feet = {side: lm[:, list(idx)][:, :, [X, Y]].mean(axis=1) * [w, h] for side, idx in points.items()}
        for side, foot in feet.items():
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


def _ankle_difference(seq: PoseSequence, seg: WalkSegment, s: GaitSettings) -> np.ndarray | None:
    """Vertical left-minus-right ankle distance, scaled by torso length and low-passed."""
    fps = seq.source.fps
    b, a = butter(2, min(s.front_ankle_filter_hz / (fps / 2), 0.99))
    bs, as_ = butter(2, min(1.0 / (fps / 2), 0.99))
    if seg.end - seg.start <= 3 * max(len(a), len(b), len(as_), len(bs)):
        return None
    h = seq.source.height or 1
    lm = np.stack([seq.frames[i].landmarks for i in range(seg.start, seg.end)])
    scale = np.exp(filtfilt(bs, as_, np.log(torso_lengths(seq)[seg.start:seg.end])))
    return filtfilt(b, a, (lm[:, 27, Y] - lm[:, 28, Y]) * h / scale)


def ankle_distance_strikes(seq: PoseSequence, seg: WalkSegment, s: GaitSettings) -> list[float]:
    """Second, independent detector: heel strikes at the extrema of the vertical distance
    between the ankles (Stenum et al. 2024, front view). Returns strike times (s)."""
    d = _ankle_difference(seq, seg, s)
    if d is None:
        return []
    fps = seq.source.fps
    prom = s.front_peak_prominence * float(np.percentile(np.abs(d), 95))
    dist = max(1, int(round(s.front_min_step_s * fps)))
    times = np.array([seq.frames[i].timestamp_ms / 1000 for i in range(seg.start, seg.end)])
    out = []
    found = sorted((int(i), sign) for sign in (1, -1) for i in find_peaks(sign * d, prominence=prom, distance=dist)[0])
    if s.front_strike_alternation:
        found = _alternating(found, d, dist)
    for i, sign in found:
        # sub-frame peak position (parabola through 3 samples): without it, steps of
        # e.g. 16.5 frames alternate 16 / 17 frames and fake a 6 % step asymmetry
        shift = 0.0
        if 0 < i < len(d) - 1:
            y0, y1, y2 = sign * d[i - 1], sign * d[i], sign * d[i + 1]
            den = y0 - 2 * y1 + y2
            shift = max(-0.5, min(0.5, 0.5 * (y0 - y2) / den)) if den != 0 else 0.0
        j = int(i + np.sign(shift)) if shift else int(i)
        out.append(float(times[i] + abs(shift) * (times[j] - times[i])))
    return sorted(out)


def _alternating(found: list[tuple[int, int]], d: np.ndarray, min_gap: int) -> list[tuple[int, int]]:
    """Keep a strictly alternating max / min sequence: the vertical ankle distance changes sign at
    every step. Two extrema of the same sign in a row, or of opposite sign closer than `min_gap`
    frames, are one step plus noise: the more extreme one is kept."""
    out: list[tuple[int, int]] = []
    for i, sign in found:
        if out and (out[-1][1] == sign or i - out[-1][0] < min_gap):
            j, sj = out[-1]
            if abs(d[i]) > abs(d[j]):
                out[-1] = (i, sign)
            continue
        out.append((i, sign))
    return out


def independent_cadences(seq: PoseSequence, segs: list[WalkSegment], s: GaitSettings,
                         stances: list[Stance]) -> dict[str, float]:
    """Cadence from (a) autocorrelation of the ankle signal and (b) the still-foot stance onsets,
    over the same stretches; each is independent of the ankle-distance extrema."""
    out = {}
    periods, weights = [], []
    for g in segs:
        d = _ankle_difference(seq, g, s)
        if d is None:
            continue
        p = stride_period(d, seq.source.fps, s.min_cycle_s, min(s.max_cycle_s, 2 * s.max_step_s))
        if p is not None:
            periods.append(p)
            weights.append(g.end - g.start)
    if periods:
        out["autocorrelation"] = 120.0 / float(np.average(periods, weights=weights))
    hs = {side: [st.start_s for st in stances if st.side == side and not st.cut_start] for side in ("left", "right")}
    c = cycles(hs, {}, s)
    if len(c.steps) >= 2:
        out["still_foot"] = 60.0 / float(np.mean(c.steps))
    return out


def measure_front(seq: PoseSequence, segments: list[WalkSegment], s: GaitSettings = GaitSettings(),
                  subject=None) -> GaitMeasurement:
    """`segments`: usable stretches from `front_stretches`.

    Heel strikes: extrema of the vertical ankle distance (Stenum et al. 2024),
    sides from the nearest still-foot stance. Cadence must be confirmed within
    10 % by autocorrelation or by the still-foot detector. Stance % = median
    still-foot stance duration / stride time (each stance seen whole).
    """
    metrics = {name: Measurement.unavailable(METRIC_UNITS[name], NO_METRES)
               for name in ("stride_length", "step_width", "walking_speed")}
    if s.front_min_step_s != s.min_step_s:
        # the front view merges strikes with its own limit (docs/placement-protocol.md, fifteenth change)
        s = replace(s, min_step_s=s.front_min_step_s)
    fps = seq.source.fps
    if not fps or not segments:
        return _no_timing(metrics, 0, ["no usable front-view walking found"])
    if s.front_directions == "towards":
        used = [g for g in segments if g.direction == "towards"]
        if not used:
            return _no_timing(metrics, 0, [
                "only walking away from the camera was found; walk towards the camera "
                "(walking away is less precise: Stenum et al. 2024)"])
    else:
        used = list(segments)

    stances = detect_stances(seq, used, s)
    onsets = [(st.start_s, st.side) for st in stances if not st.cut_start]
    hs: dict[str, list[float]] = {"left": [], "right": [], "unknown": []}
    for g in used:
        for t in ankle_distance_strikes(seq, g, s):
            near = [o for o in onsets if abs(o[0] - t) <= s.front_label_match_s]
            hs[min(near, key=lambda o: abs(o[0] - t))[1] if near else "unknown"].append(t)
    c = cycles(hs, {}, s)
    events = _snapped_events(c, onsets, s)
    events["segments"] = [{"start": g.start, "end": g.end, "direction": g.direction} for g in used]
    warnings = [FRONT_NOTE] + c.dropped
    if len(c.strides) < s.min_cycles or not c.steps:
        return _no_timing(metrics, len(c.strides), warnings + [
            f"only {len(c.strides)} gait cycle(s) found in the usable front-view frames"], events)

    cadence = 60.0 / float(np.mean(c.steps))
    others = independent_cadences(seq, used, s, stances)
    events["cross_check"] = {"cadence_ankle_distance": round(cadence, 1),
                             **{f"cadence_{k}": round(v, 1) for k, v in others.items()}}
    tol = s.front_max_disagreement
    agree = {k: v for k, v in others.items() if abs(cadence - v) / ((cadence + v) / 2) <= tol}
    if not agree:
        detail = ", ".join(f"{k} {v:.1f}" for k, v in others.items()) or "no independent estimate"
        return _no_timing(metrics, len(c.strides), warnings + [
            f"cadence {cadence:.1f} steps/min not confirmed by an independent method within {tol:.0%} "
            f"({detail})"], events)
    warnings.append("cadence confirmed: " + ", ".join(f"{k} {v:.1f}" for k, v in agree.items())
                    + f" vs {cadence:.1f} steps/min")

    note = FRONT_NOTE
    if any(g.direction == "away" for g in used):
        note = f"{note}; {FRONT_AWAY_NOTE}"
        warnings.append(FRONT_AWAY_NOTE)
    if len(c.strides) < s.min_strides_reliable_mean:
        low = LOW_RELIABILITY.format(n=s.min_strides_reliable_mean)
        note = f"{note}; {low}"
        warnings.append(low)
    metrics.update(timing_metrics(c, s, note, FRONT_UNVALIDATED))
    if s.front_cadence_source != "mean":
        metrics.update(_robust_timing(metrics, [x[1] for x in c.strides], others, s))
    stride = float(np.mean([x[1] for x in c.strides]))
    metrics.update(_stance_from_durations(stances, stride, s, f"{note}; {FRONT_UNVALIDATED}"))
    metrics["step_time_symmetry_ratio"] = _step_ratio_from_onsets(stances, s, f"{note}; {FRONT_UNVALIDATED}")
    turns = None
    if s.front_speed_split == "turns":
        turns = reversal_times(seq, torso_lengths(seq), s.front_reversal_min_pass_s)
    metrics.update(front_distances(seq, used, stances, metrics["stride_time"].value, note, subject,
                                   s.front_speed_split == "sign", turns=turns))
    return GaitMeasurement(metrics, len(c.strides), warnings, events, stride_records(_with_stance(c, stances, s), s))


def _with_stance(c, stances: list[Stance], s: GaitSettings):
    """Each stride gets the stance % of the whole still-foot stance of the same foot that starts
    within `front_event_snap_s` of it (ankle-distance strikes come up to ~0.2 s after the heel
    strike walking towards the camera), so front-view strides can be pooled per day like side-view
    ones. Strides without such a stance keep None."""
    whole = [st for st in stances if not st.cut_start and not st.cut_end]
    strides = []
    for side, duration, pct, t0 in c.strides:
        near = [st for st in whole if st.side == side and abs(st.start_s - t0) <= s.front_event_snap_s]
        if near and duration > 0:
            st = min(near, key=lambda x: abs(x.start_s - t0))
            pct = (st.end_s - st.start_s) / duration * 100
        strides.append((side, duration, pct, t0))
    return replace(c, strides=strides)


def _snapped_events(c, onsets, s: GaitSettings) -> dict:
    """Events for viewers. Ankle-distance extrema give the step timing, but walking towards the
    camera they come ~0.2 s after the heel strike (GPJATK dev set), so each shown strike is moved
    to the nearest still-foot stance onset of the same side when one is within 0.3 s. Metrics
    are not affected (they use the gaps between strikes and the stance durations)."""
    events = events_dict(c, "front ankle-distance strikes + still-foot stances (experimental)")
    for side in ("left", "right"):
        mine = [t for t, sd in onsets if sd == side]
        for e in events[f"{side}_hs"]:
            near = [t for t in mine if abs(t - e["time"]) <= s.front_event_snap_s]
            if near:
                e["time"] = round(float(min(near, key=lambda t: abs(t - e["time"]))), 4)
    return events


def _step_ratio_from_onsets(stances: list[Stance], s: GaitSettings, note: str) -> Measurement:
    """Step-time symmetry from consecutive still-foot onsets of opposite feet. The ankle-distance
    extrema time the cadence well but blur unequal steps (simulated 0.6 / 0.5 s steps: 1.11 vs 1.24
    from the onsets, truth 1.2), so the onsets are used for this ratio."""
    onsets = sorted((st.start_s, st.side) for st in stances if not st.cut_start)
    steps = {"left": [], "right": []}
    for (t0, a), (t1, b) in zip(onsets, onsets[1:]):
        if a != b and s.min_step_s <= t1 - t0 <= s.max_step_s:
            steps[b].append(t1 - t0)
    need = s.min_cycles_per_side_for_symmetry
    if min(len(v) for v in steps.values()) < need:
        return Measurement.unavailable("ratio", f"fewer than {need} steps ending on each foot")
    return Measurement(round(symmetry_ratio(float(np.mean(steps["left"])), float(np.mean(steps["right"]))), 3),
                       "ratio", MeasurementStatus.MEASURED, note)


def _stance_from_durations(stances: list[Stance], stride_s: float, s: GaitSettings, note: str) -> dict:
    """Stance % per side = median duration of whole still-foot stances / stride time, and the
    stance / swing symmetry ratios from the same durations (Beauchet et al. 2017)."""
    out, stance_s = {}, {}
    for side in ("left", "right"):
        pct = [(st.end_s - st.start_s) / stride_s * 100 for st in stances
               if st.side == side and not st.cut_start and not st.cut_end]
        pct = [x for x in pct if s.min_stance_pct <= x <= s.max_stance_pct]
        name = f"stance_pct_{side}"
        if pct:
            out[name] = Measurement(round(float(np.median(pct)), 3), "%", MeasurementStatus.MEASURED, note)
            stance_s[side] = (float(np.median(pct)) / 100 * stride_s, len(pct))
        else:
            out[name] = Measurement.unavailable("%", f"no whole {side} stance phase in the usable frames")
    need = s.min_cycles_per_side_for_symmetry
    if all(side in stance_s and stance_s[side][1] >= need for side in ("left", "right")):
        st_l, st_r = stance_s["left"][0], stance_s["right"][0]
        out["stance_time_symmetry_ratio"] = Measurement(round(symmetry_ratio(st_l, st_r), 3), "ratio",
                                                        MeasurementStatus.MEASURED, note)
        out["swing_time_symmetry_ratio"] = Measurement(round(symmetry_ratio(stride_s - st_l, stride_s - st_r), 3),
                                                       "ratio", MeasurementStatus.MEASURED, note)
    else:
        for name in ("stance_time_symmetry_ratio", "swing_time_symmetry_ratio"):
            out[name] = Measurement.unavailable("ratio", f"fewer than {need} whole stance phases per side")
    return out


def front_distances(seq: PoseSequence, segs, stances, stride_s: float, note: str, subject,
                    split_reversals: bool = False, min_piece_s: float = 1.0, turns=None) -> dict:
    """Walking speed, stride length and step width ESTIMATED with a pinhole camera model.

    Distance to the camera Z = f * torso_m / torso_px, where f (pixels) comes from
    the vertical field of view and torso_m = 0.288 x height. Speed = |dZ/dt| over
    each straight stretch; stride length = speed x stride time (both need the
    field of view). Step width = the sideways gap between the ankles at heel
    strikes, in metres via torso_m / torso_px (needs only the height).
    `split_reversals`: fit each piece of at least `min_piece_s` where Z only falls or only rises
    (docs/front-speed-protocol.md: a stretch holding a turn fits ~0 m/s); `turns`: times (s) to split
    at instead, from `reversal_times`.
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
    for k, g in enumerate(segs):
        if g.end - g.start <= 3 * max(len(as_), len(bs)):
            continue
        tt = np.array([seq.frames[i].timestamp_ms / 1000 for i in range(g.start, g.end)])
        size = np.exp(filtfilt(bs, as_, np.log(torso_px[g.start:g.end])))
        if f_px is not None:                       # distance to the camera, Z = f * torso_m / torso_px
            z = f_px * torso_m / size
            if split_reversals:
                pieces = runs(np.gradient(z, tt) > 0) + runs(np.gradient(z, tt) <= 0)
            elif turns is not None:
                cuts = [int(np.searchsorted(tt, x)) for x in turns if tt[0] < x < tt[-1]]
                pieces = list(zip([0, *cuts], [*cuts, len(tt)]))
            else:
                pieces = [(0, len(tt))]
            split = split_reversals or turns is not None
            for a, b in pieces:
                if b - a >= 2 and (not split or tt[b - 1] - tt[a] >= min_piece_s):
                    speeds.append(abs(float(np.polyfit(tt[a:b], z[a:b], 1)[0])))
                    weights.append(tt[b - 1] - tt[a])
        for st in stances:                         # sideways metres = pixels * torso_m / torso_px (f cancels)
            if st.segment == k and not st.cut_start:
                lm = seq.frames[st.start].landmarks
                widths.append(abs(float(lm[27, X] - lm[28, X])) * w * torso_m / size[st.start - g.start])
    dist_note = f"{FRONT_DISTANCE_NOTE}; {note}"
    width_note = (f"estimated from the person's height (torso = 0.288 x height, Winter 2009); "
                  f"did NOT pass the motion-capture check (60 % accuracy, ~5 cm too wide; "
                  f"docs/accuracy-protocol.md); {note}")
    out = {"step_width": (Measurement(round(float(np.mean(widths)), 3), "m", MeasurementStatus.ESTIMATED, width_note)
                          if widths else Measurement.unavailable("m", "no heel strikes to measure step width"))}
    if f_px is None:
        need = "add the camera's vertical field of view to estimate front-view speed and stride length"
        out["walking_speed"] = Measurement.unavailable("m/s", need)
        out["stride_length"] = Measurement.unavailable("m", need)
    elif not speeds:
        out["walking_speed"] = Measurement.unavailable("m/s", "no stretch long enough to estimate speed")
        out["stride_length"] = Measurement.unavailable("m", "no stretch long enough to estimate speed")
    else:
        speed = float(np.average(speeds, weights=weights))
        out["walking_speed"] = Measurement(round(speed, 3), "m/s", MeasurementStatus.ESTIMATED, dist_note)
        out["stride_length"] = Measurement(round(speed * stride_s, 3), "m", MeasurementStatus.ESTIMATED, dist_note)
    return out


def _robust_timing(metrics: dict, strides: list[float], others: dict[str, float], s: GaitSettings) -> dict:
    """Cadence, stride and step time from the median stride, or also from the independent estimates:
    one false stride moves a mean, as slow walkers show (docs/front-older-protocol.md)."""
    cadence = 120.0 / float(np.median(strides))
    if s.front_cadence_source == "consensus":
        cadence = float(np.median([cadence, *others.values()]))
    return {"cadence": replace(metrics["cadence"], value=round(cadence, 3)),
            "stride_time": replace(metrics["stride_time"], value=round(120.0 / cadence, 3)),
            "step_time": replace(metrics["step_time"], value=round(60.0 / cadence, 3))}


def _no_timing(metrics, n_cycles, warnings, events=None) -> GaitMeasurement:
    reason = "; ".join(w for w in warnings if w != FRONT_NOTE) or "no gait cycles detected"
    for name in TIMING_METRICS:
        metrics[name] = Measurement.unavailable(METRIC_UNITS[name], reason)
    return GaitMeasurement(metrics, n_cycles, warnings, events)
