"""Gait measurements from a PoseSequence (side view), via myogait (Milestone 3).

Pipeline (myogait 0.9.1, pinned): left/right label correction -> Butterworth
filter -> joint angles -> heel-strike / toe-off detection (Zeni). The timing
statistics are then built by `events.cycles_from_events`, which does not trust
the left/right labels: checked against motion capture (docs/accuracy-protocol.md)
the pose estimator's leg swaps, not missed contacts, caused most side-view
errors, and myogait's own statistics counted a swapped contact twice.

Distances (stride length, speed) are ESTIMATED by myogait from the person's
height; step width cannot be seen from the side.
Sources for every formula: docs/metric-evidence.md.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

from .config import GaitSettings
from .events import EventCycles, cycles_from_events
from .pose import PoseSequence
from .schemas import METRIC_UNITS, Measurement, MeasurementStatus, StrideRecord

log = logging.getLogger(__name__)

NO_METRES = "single uncalibrated camera: distances in metres cannot be measured"
LOW_RELIABILITY = ("fewer than {n} strides: low reliability "
                   "(about {n} are needed for a reliable mean; Commandeur et al. 2024)")
LOW_VARIABILITY = ("fewer than {n} strides: low reliability "
                   "(stride-time CV needs about 15-20 strides; Kroneberg et al. 2019)")
NEED_HEIGHT = ("add the person's height to estimate distances "
               "(one uncalibrated camera has no metric scale)")
SIDE_DISTANCE_NOTE = ("estimated from the person's height (femur = 0.245 x height, Winter 2009, via myogait); "
                      "single uncalibrated camera, not measured")
SIDE_NO_WIDTH = "a side view cannot see step width (it needs a front view)"
TIMING_METRICS = (
    "cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
    "swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "step_time_symmetry_ratio",
    "stride_time_variability",
)


@dataclass
class GaitMeasurement:
    metrics: dict[str, Measurement]
    cycles_detected: int
    warnings: list[str] = field(default_factory=list)
    events: dict | None = None   # events for viewers / regression tests
    strides: list[StrideRecord] = field(default_factory=list)   # only when metrics were published
    steady: list[float] = field(default_factory=list)   # front view: steady stride durations for the day's CV


def cycles(hs: dict, to: dict, s: GaitSettings, own_to=None) -> EventCycles:
    return cycles_from_events(hs, to, min_step_s=s.min_step_s, max_step_s=s.max_step_s,
                              trim_steady_state=s.trim_steady_state, mad_k=s.outlier_mad_k, own_to=own_to)


def timing_metrics(c: EventCycles, s: GaitSettings, note: str | None, extra_note: str | None = None) -> dict:
    """Cadence, stride / step time, stance %, symmetry ratios and stride-time CV from EventCycles.

    `extra_note` is appended to the metrics beyond cadence / stride / step time
    (used by the front view, where those are not validated in published studies).
    """
    out = {}

    def put(name, value, n=note):
        out[name] = Measurement(round(float(value), 3), METRIC_UNITS[name], MeasurementStatus.MEASURED, n)

    step = float(np.mean(c.steps))
    put("step_time", step)
    put("cadence", 60.0 / step)
    put("stride_time", float(np.mean([x[1] for x in c.strides])))
    other = "; ".join(x for x in (note, extra_note) if x) or None
    plausible = [x for x in c.strides if x[2] is not None and s.min_stance_pct <= x[2] <= s.max_stance_pct]
    for side in ("left", "right"):
        p = [x[2] for x in plausible if x[0] == side]
        name = f"stance_pct_{side}"
        if p:
            put(name, float(np.mean(p)), other)
        else:
            out[name] = Measurement.unavailable("%", f"no {side} cycle with a plausible stance phase "
                                                     f"({s.min_stance_pct:g}-{s.max_stance_pct:g} %)")
    phases = {"stance": {"left": [], "right": []}, "swing": {"left": [], "right": []}}
    for side, duration, pct, _ in plausible:
        phases["stance"][side].append(pct / 100 * duration)          # Beauchet et al. 2017
        phases["swing"][side].append(duration - pct / 100 * duration)
    for phase in ("swing", "stance"):
        name = f"{phase}_time_symmetry_ratio"
        left, right = phases[phase]["left"], phases[phase]["right"]
        if min(len(left), len(right)) >= s.min_cycles_per_side_for_symmetry:
            put(name, symmetry_ratio(float(np.mean(left)), float(np.mean(right))), other)
        else:
            out[name] = Measurement.unavailable(
                "ratio", f"fewer than {s.min_cycles_per_side_for_symmetry} plausible cycles per side")
    by_side = {side: [d for d, sd in zip(c.steps, c.step_sides) if sd == side] for side in ("left", "right")}
    if min(len(v) for v in by_side.values()) >= s.min_cycles_per_side_for_symmetry:
        put("step_time_symmetry_ratio",
            symmetry_ratio(float(np.mean(by_side["left"])), float(np.mean(by_side["right"]))), other)
    else:
        out["step_time_symmetry_ratio"] = Measurement.unavailable(
            "ratio", f"fewer than {s.min_cycles_per_side_for_symmetry} steps ending on each foot")
    durations = [x[1] for x in c.strides]
    if len(durations) >= s.min_cycles_variability_any:
        var_note = other if len(durations) >= s.min_cycles_for_variability else \
            "; ".join(x for x in (other, LOW_VARIABILITY.format(n=s.min_cycles_for_variability)) if x)
        put("stride_time_variability", float(np.std(durations) / np.mean(durations) * 100), var_note)
    else:
        out["stride_time_variability"] = Measurement.unavailable(
            "%", f"{len(durations)} cycles; at least {s.min_cycles_variability_any} are needed for any variability value")
    return out


def stride_records(c: EventCycles, s: GaitSettings) -> list[StrideRecord]:
    out = []
    for side, duration, pct, t0 in sorted(c.strides, key=lambda x: x[3]):
        if pct is not None and not s.min_stance_pct <= pct <= s.max_stance_pct:
            pct = None
        out.append(StrideRecord(side, round(t0, 4), round(duration, 4), None if pct is None else round(pct, 2)))
    return out


def events_dict(c: EventCycles, method: str) -> dict:
    """Assigned events in the layout viewers use: {side_hs: [{time}], ...}."""
    out = {"method": method, "left_hs": [], "right_hs": [], "left_to": [], "right_to": []}
    for t, side in c.strikes:
        out[f"{side}_hs"].append({"time": round(float(t), 4)})
    for side, duration, pct, t0 in c.strides:
        if pct is not None:
            out[f"{side}_to"].append({"time": round(float(t0 + pct / 100 * duration), 4)})
    return out


def measure(seq: PoseSequence, settings: GaitSettings = GaitSettings(), subject=None) -> GaitMeasurement:
    import myogait

    metrics = {name: Measurement.unavailable(METRIC_UNITS[name], NO_METRES)
               for name in ("stride_length", "step_width", "walking_speed")}
    warnings: list[str] = []
    if not seq.source.fps:
        return _no_timing(metrics, 0, ["frame rate unknown: event timing impossible"])

    data = seq.to_myogait_pivot()
    data["meta"]["fps"] = seq.source.fps
    try:
        data = myogait.correct_lateral_labels(data)
        data = myogait.normalize(data, filters=["butterworth"])
        data = myogait.compute_angles(data)
        data = myogait.detect_events(data, method=settings.event_method)
    except (ValueError, KeyError, IndexError) as exc:   # e.g. no events found
        log.info("gait event detection failed: %s", exc)
        return _no_timing(metrics, 0, [f"gait events could not be detected ({exc})"])

    raw = data["events"]
    hs = {side: [float(e["time"]) for e in raw.get(f"{side}_hs", [])] for side in ("left", "right")}
    to = {side: [float(e["time"]) for e in raw.get(f"{side}_to", [])] for side in ("left", "right")}
    c = cycles(hs, to, settings)
    events = events_dict(c, f"myogait {settings.event_method} + label-free cycles")
    n_cycles = len(c.strides)
    warnings += c.dropped
    if n_cycles < settings.min_cycles or not c.steps:
        return _no_timing(metrics, n_cycles, warnings + [f"only {n_cycles} gait cycle(s) detected"], events)

    if settings.side_stride_step_guard > 0 and c.strides:   # docs/placement-protocol.md, eighteenth change v3
        mismatch, stride, step = stride_step_mismatch(c)
        if mismatch > settings.side_stride_step_guard:
            return _no_timing(metrics, n_cycles, warnings + [
                f"strides ({stride:.2f} s) do not last two steps ({step:.2f} s): contacts were probably counted twice "
                "or missed (left and right legs mixed up)"], events)
    if settings.side_cadence_check:                      # docs/placement-protocol.md, eighteenth change (v1/v2, failed)
        cadence = 60.0 / float(np.mean(c.steps))
        other = ankle_gap_cadence(seq, settings)
        if other is None:
            warnings.append("cadence not cross-checked: the ankle-distance signal was not clearly periodic")
        elif abs(cadence - other) / ((cadence + other) / 2) > settings.front_max_disagreement:
            return _no_timing(metrics, n_cycles, warnings + [
                f"cadence {cadence:.1f} steps/min not confirmed by the ankle-distance rhythm ({other:.1f}) within "
                f"{settings.front_max_disagreement:.0%}"], events)
        else:
            warnings.append(f"cadence confirmed: ankle-distance rhythm {other:.1f} vs {cadence:.1f} steps/min")

    low = (LOW_RELIABILITY.format(n=settings.min_strides_reliable_mean)
           if n_cycles < settings.min_strides_reliable_mean else None)
    if low:
        warnings.append(low)
    metrics.update(timing_metrics(c, settings, low))

    height = getattr(subject, "height_m", None)
    report = {}
    if height is not None:
        try:
            report = myogait.analyze_gait(data, myogait.segment_cycles(data), height_m=height)
            warnings += [str(w) for w in report.get("warnings", [])]
        except (ValueError, KeyError, IndexError) as exc:
            log.info("myogait distance scaling failed: %s", exc)
    if report and settings.side_step_window_s > 0:
        stride = _peak_gap_stride(data, c.strikes, settings.side_step_window_s, height)
        if stride is not None:
            report["step_length"] = {**(report.get("step_length") or {}), "stride_length_left": stride,
                                     "stride_length_right": stride, "calibrated": True, "unit": "m"}
    metrics.update(side_distances(report, height, low, _side_scale_factor(data, height, settings.side_scale),
                                  metrics["stride_time"].value if settings.side_speed_from_stride else None))
    return GaitMeasurement(metrics, n_cycles, warnings, events, stride_records(c, settings))


def stride_step_mismatch(c: EventCycles) -> tuple[float, float, float]:
    """(|mean stride - 2 x mean step| / mean stride, mean stride, mean step). A stride lasts about two steps whatever
    the left/right labels; a doubled or halved contact count breaks that (docs/placement-protocol.md, eighteenth
    change v3)."""
    step = float(np.mean(c.steps))
    stride = float(np.mean([d for _, d, _, _ in c.strides]))
    return abs(stride - 2 * step) / stride, stride, step


def ankle_gap_cadence(seq: PoseSequence, settings: GaitSettings) -> float | None:
    """Cadence (steps/min) from the rhythm of the horizontal distance between the ankles, which peaks once per step
    whichever ankle is labelled left (docs/placement-protocol.md, eighteenth change); None if not clearly periodic."""
    from .config import QualityThresholds
    from .periodicity import step_period
    from .views import side_stretches
    fps = seq.source.fps
    w = seq.source.width or 1
    if not fps:
        return None
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames], float)
    gap = np.array([abs(f.landmarks[27, 0] - f.landmarks[28, 0]) * w if f.landmarks is not None else np.nan
                    for f in seq.frames])
    periods, weights = [], []
    # version 2: only inside the stretches walked across the picture (turns, standing, entering and leaving the
    # picture slowed the whole recording's rhythm)
    for s, e in side_stretches(seq, QualityThresholds()):
        ok = ~np.isnan(gap[s:e])
        if ok.sum() < 4:
            continue
        tt, gg = t[s:e], gap[s:e]
        first, last = np.flatnonzero(ok)[[0, -1]]
        x = np.interp(tt[first:last + 1], tt[ok], gg[ok])
        p = step_period(x, fps, settings.min_step_s, settings.max_step_s)
        if p is not None:
            periods.append(p)
            weights.append(e - s)
    return None if not periods else 60.0 / float(np.average(periods, weights=weights))


def _peak_gap_stride(data: dict, strikes, window_s: float, height_m: float) -> float | None:
    """Stride length (m) = 2 x the mean of the largest ankle gap within `window_s` of each foot strike,
    with myogait's thigh scale (docs/side-distance-protocol.md, second change)."""
    from myogait.analysis import _estimate_pixel_to_meter_scale
    w, h = float(data["meta"].get("width") or 1.0), float(data["meta"].get("height") or 1.0)
    scale = _estimate_pixel_to_meter_scale(data["frames"], height_m=height_m, width=w, height=h)
    times = np.array([f.get("time_s", np.nan) for f in data["frames"]], dtype=float)
    gaps = np.full(len(times), np.nan)
    for i, f in enumerate(data["frames"]):
        lm = f.get("landmarks", {})
        la, ra = lm.get("LEFT_ANKLE"), lm.get("RIGHT_ANKLE")
        if la and ra and la.get("x") is not None and ra.get("x") is not None:
            gaps[i] = abs(la["x"] - ra["x"]) * w * scale
    steps = []
    for t, _ in strikes:
        near = gaps[np.abs(times - t) <= window_s]
        if np.isfinite(near).any():
            steps.append(float(np.nanmax(near)))
    return 2 * float(np.mean(steps)) if steps and scale != 1.0 else None


def _side_scale_factor(data: dict, height_m: float | None, how: str) -> float:
    """Ratio of the chosen pixel-to-metre scale to myogait's thigh scale (docs/side-distance-protocol.md)."""
    if how == "femur" or height_m is None:
        return 1.0
    from myogait.analysis import _estimate_pixel_to_meter_scale

    from .frontal import TORSO_HEIGHT_RATIO
    w, h = float(data["meta"].get("width") or 1.0), float(data["meta"].get("height") or 1.0)
    femur = _estimate_pixel_to_meter_scale(data["frames"], height_m=height_m, width=w, height=h)
    torso_px = []
    for f in data["frames"]:
        lm = f.get("landmarks", {})
        pts = [lm.get(n) for n in ("LEFT_SHOULDER", "RIGHT_SHOULDER", "LEFT_HIP", "RIGHT_HIP")]
        if all(p and p.get("x") is not None for p in pts):
            sx = (pts[0]["x"] + pts[1]["x"]) / 2 - (pts[2]["x"] + pts[3]["x"]) / 2
            sy = (pts[0]["y"] + pts[1]["y"]) / 2 - (pts[2]["y"] + pts[3]["y"]) / 2
            torso_px.append(float(np.hypot(sx * w, sy * h)))
    if not torso_px or femur == 1.0:
        return 1.0
    torso = TORSO_HEIGHT_RATIO * height_m / float(np.median(torso_px))
    return torso / femur if how == "torso" else (torso + femur) / 2 / femur


def side_distances(report: dict, height_m: float | None, low_note: str | None, factor: float = 1.0,
                   stride_time: float | None = None) -> dict:
    """Stride length and walking speed ESTIMATED from the person's height (myogait's femur scaling, times
    `factor` for another scale); with `stride_time`, speed = stride length / stride time."""
    out = {"step_width": Measurement.unavailable("m", SIDE_NO_WIDTH)}
    if height_m is None:
        out["stride_length"] = Measurement.unavailable("m", NEED_HEIGHT)
        out["walking_speed"] = Measurement.unavailable("m/s", NEED_HEIGHT)
        return out
    sl, ws = report.get("step_length") or {}, report.get("walking_speed") or {}
    note = SIDE_DISTANCE_NOTE if not low_note else f"{SIDE_DISTANCE_NOTE}; {low_note}"
    strides = [v for v in (sl.get("stride_length_left"), sl.get("stride_length_right")) if v is not None]
    if sl.get("calibrated") and sl.get("unit") == "m" and strides and sl.get("valid_for_progression", True):
        out["stride_length"] = Measurement(round(float(np.mean(strides)) * factor, 3), "m",
                                           MeasurementStatus.ESTIMATED, note)
    else:
        out["stride_length"] = Measurement.unavailable("m", "myogait could not scale the stride length")
    if stride_time and out["stride_length"].value is not None:
        out["walking_speed"] = Measurement(round(out["stride_length"].value / stride_time, 3), "m/s",
                                           MeasurementStatus.ESTIMATED, note)
    elif ws.get("unit") == "m/s" and ws.get("speed_mean") is not None and ws.get("valid_for_progression", True):
        out["walking_speed"] = Measurement(round(float(ws["speed_mean"]) * factor, 3), "m/s",
                                           MeasurementStatus.ESTIMATED, note)
    else:
        out["walking_speed"] = Measurement.unavailable("m/s", "myogait could not scale the walking speed")
    return out


def symmetry_ratio(left: float, right: float) -> float:
    """Symmetry ratio (Patterson et al. 2010), as larger / smaller so it does not
    depend on which side is affected (unknown here); 1.0 = symmetric."""
    lo, hi = sorted((left, right))
    return hi / lo


def _no_timing(metrics, n_cycles, warnings, events=None) -> GaitMeasurement:
    reason = "; ".join(warnings) or "no gait cycles detected"
    for name in TIMING_METRICS:
        metrics[name] = Measurement.unavailable(METRIC_UNITS[name], reason)
    return GaitMeasurement(metrics, n_cycles, warnings, events)
