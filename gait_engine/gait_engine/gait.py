"""Gait measurements from a PoseSequence, via myogait (Milestone 3).

Pipeline (myogait 0.9.1, pinned): left/right label correction -> Butterworth
filter -> joint angles (needed for cycle segmentation) -> heel-strike / toe-off
detection (Zeni) -> gait cycles -> spatio-temporal statistics.

Only timing metrics are MEASURED: they come straight from detected gait events.
Distances (stride length, step width) and walking speed need metres, which one
uncalibrated camera cannot give, so they are always UNAVAILABLE here.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

from .config import GaitSettings
from .pose import PoseSequence
from .schemas import METRIC_UNITS, Measurement, MeasurementStatus

log = logging.getLogger(__name__)

NO_METRES = "single uncalibrated camera: distances in metres cannot be measured"
TIMING_METRICS = (
    "cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
    "step_time_asymmetry", "stride_time_variability",
)


@dataclass
class GaitMeasurement:
    metrics: dict[str, Measurement]
    cycles_detected: int
    warnings: list[str] = field(default_factory=list)
    events: dict | None = None   # myogait events, for inspection / regression tests


def measure(seq: PoseSequence, settings: GaitSettings = GaitSettings()) -> GaitMeasurement:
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
        cycles = myogait.segment_cycles(data)
        report = myogait.analyze_gait(data, cycles)
    except (ValueError, KeyError, IndexError) as exc:   # e.g. no events found
        log.info("gait analysis failed: %s", exc)
        return _no_timing(metrics, 0, [f"gait events could not be detected ({exc})"])

    events = data["events"]
    st = report["spatiotemporal"]
    n_cycles = int(st.get("n_cycles_total") or 0)
    validation = myogait.validate_events(data)
    warnings += [f"event check: {issue}" for issue in validation.get("issues", [])]

    if settings.require_valid_events and not validation.get("valid", False):
        return _no_timing(metrics, n_cycles, ["detected gait events failed the plausibility check"] + warnings, events)
    if n_cycles < settings.min_cycles:
        return _no_timing(metrics, n_cycles, warnings + [f"only {n_cycles} gait cycle(s) detected"], events)

    def measured(name, value):
        metrics[name] = Measurement(round(float(value), 3), METRIC_UNITS[name], MeasurementStatus.MEASURED)

    measured("cadence", st["cadence_steps_per_min"])
    measured("stride_time", st["stride_time_mean_s"])
    measured("step_time", st["step_time_mean_s"])
    for side in ("left", "right"):
        name = f"stance_pct_{side}"
        if st.get(name) is not None:
            measured(name, st[name])
        else:
            metrics[name] = Measurement.unavailable("%", f"no {side} cycle with a plausible stance phase (35-80%)")

    asym = step_time_asymmetry(events, seq.source.fps, settings.min_steps_per_side)
    if asym is None:
        metrics["step_time_asymmetry"] = Measurement.unavailable(
            "%", f"fewer than {settings.min_steps_per_side} alternating steps per side")
    else:
        measured("step_time_asymmetry", asym)

    if n_cycles >= settings.min_cycles_for_variability:
        measured("stride_time_variability", report["variability"]["cycle_duration_cv"])
    else:
        metrics["stride_time_variability"] = Measurement.unavailable(
            "%", f"{n_cycles} cycles; at least {settings.min_cycles_for_variability} needed for a variability value")

    warnings += [str(w) for w in report.get("warnings", [])]
    return GaitMeasurement(metrics, n_cycles, warnings, events)


def step_time_asymmetry(events: dict, fps: float, min_steps_per_side: int) -> float | None:
    """Step-time symmetry index in %: |L - R| / ((L + R) / 2) * 100.

    A left step runs from a right heel strike to the next left heel strike, and
    vice versa (Robinson et al. 1987 symmetry index). 0 = perfectly symmetric.
    """
    strikes = sorted(
        [(e["frame"], "left") for e in events.get("left_hs", [])]
        + [(e["frame"], "right") for e in events.get("right_hs", [])]
    )
    steps = {"left": [], "right": []}
    for (f0, s0), (f1, s1) in zip(strikes, strikes[1:]):
        if s0 != s1:
            steps[s1].append((f1 - f0) / fps)
    if min(len(steps["left"]), len(steps["right"])) < min_steps_per_side:
        return None
    return symmetry_index(float(np.mean(steps["left"])), float(np.mean(steps["right"])))


def symmetry_index(left: float, right: float) -> float:
    """|L - R| / ((L + R) / 2) * 100 (Robinson et al. 1987); 0 = symmetric."""
    return abs(left - right) / ((left + right) / 2) * 100


def _no_timing(metrics, n_cycles, warnings, events=None) -> GaitMeasurement:
    reason = "; ".join(warnings) or "no gait cycles detected"
    for name in TIMING_METRICS:
        metrics[name] = Measurement.unavailable(METRIC_UNITS[name], reason)
    return GaitMeasurement(metrics, n_cycles, warnings, events)
