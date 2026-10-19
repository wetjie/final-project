"""Gait measurements from a PoseSequence, via myogait (Milestone 3).

Pipeline (myogait 0.9.1, pinned): left/right label correction -> Butterworth
filter -> joint angles (needed for cycle segmentation) -> heel-strike / toe-off
detection (Zeni) -> gait cycles -> spatio-temporal statistics.

Only timing metrics are MEASURED: they come straight from detected gait events.
Distances (stride length, step width) and walking speed need metres, which one
uncalibrated camera cannot give, so they are always UNAVAILABLE here.
Sources for every formula: docs/metric-evidence.md.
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
LOW_RELIABILITY = ("fewer than {n} strides: low reliability "
                   "(about {n} are needed for a reliable mean; Commandeur et al. 2024)")
TIMING_METRICS = (
    "cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
    "swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "stride_time_variability",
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

    low = (LOW_RELIABILITY.format(n=settings.min_strides_reliable_mean)
           if n_cycles < settings.min_strides_reliable_mean else None)
    if low:
        warnings.append(low)

    def measured(name, value, note=low):
        metrics[name] = Measurement(round(float(value), 3), METRIC_UNITS[name], MeasurementStatus.MEASURED, note)

    measured("cadence", st["cadence_steps_per_min"])
    measured("stride_time", st["stride_time_mean_s"])
    measured("step_time", st["step_time_mean_s"])
    for side in ("left", "right"):
        name = f"stance_pct_{side}"
        if st.get(name) is not None:
            measured(name, st[name])
        else:
            metrics[name] = Measurement.unavailable("%", f"no {side} cycle with a plausible stance phase (35-80%)")

    phases = phase_times(cycles.get("cycles", []), settings)
    for phase in ("swing", "stance"):
        name = f"{phase}_time_symmetry_ratio"
        left, right = phases[phase]["left"], phases[phase]["right"]
        if min(len(left), len(right)) < settings.min_cycles_per_side_for_symmetry:
            metrics[name] = Measurement.unavailable(
                "ratio", f"fewer than {settings.min_cycles_per_side_for_symmetry} plausible cycles per side")
        else:
            measured(name, symmetry_ratio(float(np.mean(left)), float(np.mean(right))))

    if n_cycles >= settings.min_cycles_for_variability:
        measured("stride_time_variability", report["variability"]["cycle_duration_cv"], note=None)
    else:
        metrics["stride_time_variability"] = Measurement.unavailable(
            "%", f"{n_cycles} cycles; at least {settings.min_cycles_for_variability} needed for a reliable "
                 "variability value (Kroneberg et al. 2019; Commandeur et al. 2024)")

    warnings += [str(w) for w in report.get("warnings", [])]
    return GaitMeasurement(metrics, n_cycles, warnings, events)


def phase_times(cycles: list[dict], settings: GaitSettings) -> dict:
    """Stance and swing time (s) per side from myogait cycles, plausible cycles only.

    Stance time = stance % x cycle duration; swing time = duration - stance time
    (definitions as in Beauchet et al. 2017).
    """
    out = {"stance": {"left": [], "right": []}, "swing": {"left": [], "right": []}}
    for c in cycles:
        pct = c.get("stance_pct")
        if pct is None or not settings.min_stance_pct <= pct <= settings.max_stance_pct:
            continue
        stance = pct / 100 * c["duration"]
        out["stance"][c["side"]].append(stance)
        out["swing"][c["side"]].append(c["duration"] - stance)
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
