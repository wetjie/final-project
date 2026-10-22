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
    metrics.update(side_distances(report, height, low))
    return GaitMeasurement(metrics, n_cycles, warnings, events, stride_records(c, settings))


def side_distances(report: dict, height_m: float | None, low_note: str | None) -> dict:
    """Stride length and walking speed ESTIMATED from the person's height (myogait's femur scaling)."""
    out = {"step_width": Measurement.unavailable("m", SIDE_NO_WIDTH)}
    if height_m is None:
        out["stride_length"] = Measurement.unavailable("m", NEED_HEIGHT)
        out["walking_speed"] = Measurement.unavailable("m/s", NEED_HEIGHT)
        return out
    sl, ws = report.get("step_length") or {}, report.get("walking_speed") or {}
    note = SIDE_DISTANCE_NOTE if not low_note else f"{SIDE_DISTANCE_NOTE}; {low_note}"
    strides = [v for v in (sl.get("stride_length_left"), sl.get("stride_length_right")) if v is not None]
    if sl.get("calibrated") and sl.get("unit") == "m" and strides and sl.get("valid_for_progression", True):
        out["stride_length"] = Measurement(round(float(np.mean(strides)), 3), "m", MeasurementStatus.ESTIMATED, note)
    else:
        out["stride_length"] = Measurement.unavailable("m", "myogait could not scale the stride length")
    if ws.get("unit") == "m/s" and ws.get("speed_mean") is not None and ws.get("valid_for_progression", True):
        out["walking_speed"] = Measurement(round(float(ws["speed_mean"]), 3), "m/s", MeasurementStatus.ESTIMATED, note)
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
