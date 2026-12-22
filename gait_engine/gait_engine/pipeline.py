"""Recording analysis: input -> pose -> quality (M2) -> gait measurements (M3, side or front view).

`check_recording()` stops after the quality checks. `analyse()` adds the gait
measurements, only when the recording passed them, and returns a GaitResult.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from . import quality
from .config import EngineConfig
from .pose import PoseEstimator, PoseSequence
from .schemas import METRIC_UNITS, DataOrigin, GaitResult, Measurement, QualityReport
from .video_input import FrameSource, InputError


@dataclass(frozen=True)
class RecordingCheck:
    quality: QualityReport
    pose: PoseSequence | None   # None when the recording could not be read
    walker: str | None = None   # pose.follow_walker's outcome (docs/two-people-protocol.md); None = one person


def check_recording(open_source, config: EngineConfig | None = None) -> RecordingCheck:
    """Run pose estimation and quality checks on one recording.

    `open_source` is a FrameSource, or a zero-argument callable returning one
    (so an InputError raised while opening is reported the same way as one
    raised while reading). Unreadable input becomes a failed QualityReport,
    never an exception; a missing pose model still raises, because that is a
    deployment fault, not a property of the recording.
    """
    config = config or EngineConfig.from_env()
    try:
        source: FrameSource = open_source() if callable(open_source) else open_source
        with PoseEstimator(config.pose) as estimator:
            seq = estimator.run(source)
    except InputError as err:
        return RecordingCheck(quality.from_input_error(err), None)
    from .pose import follow_walker
    seq, walker = follow_walker(seq, config.pose, config.quality.max_multi_person_fraction)
    return RecordingCheck(quality.assess(seq, config.quality, walker_followed=walker == "followed"), seq, walker)


@dataclass(frozen=True)
class AnalysisDetail:
    result: GaitResult
    check: RecordingCheck            # quality report + pose frames
    measurement: object | None       # gait.GaitMeasurement (with events); None when quality failed


def analyse(open_source, origin: DataOrigin, config: EngineConfig | None = None, subject=None) -> GaitResult:
    """Full analysis of one recording. Never raises for a bad recording: it comes
    back with quality.passed = False and every metric UNAVAILABLE.

    `subject` (schemas.SubjectInfo) enables distance ESTIMATES (height; front view
    also the camera's field of view)."""
    return analyse_detailed(open_source, origin, config, subject).result


def analyse_detailed(open_source, origin: DataOrigin, config: EngineConfig | None = None,
                     subject=None) -> AnalysisDetail:
    """`analyse()` plus the intermediate pose frames and gait events (for viewers and debugging)."""
    from . import __version__

    if not isinstance(origin, DataOrigin):
        raise TypeError("origin must be a DataOrigin")
    config = config or EngineConfig.from_env()
    check = check_recording(open_source, config)
    versions = {"gait_engine": __version__, **_library_versions()}
    if check.pose is not None:
        versions["pose_model"] = check.pose.model

    fall = possible_fall(check.pose)                             # experimental; also for failed walks
    if not check.quality.passed:
        reason = "recording failed quality checks: " + ", ".join(i.code for i in check.quality.issues)
        metrics = {name: Measurement.unavailable(unit, reason) for name, unit in METRIC_UNITS.items()}
        return AnalysisDetail(GaitResult(origin, check.quality, metrics, 0, versions, fall=fall), check, None)

    view = check.quality.view
    segments = _front_segments(check.pose, view, config)          # computed once, for timing and sway
    m, segments = _measure(check.pose, view, config, subject, segments)
    from .uncertainty import add_intervals
    m.metrics = add_intervals(m.metrics, m.strides)
    sway_windows = ()
    from .views import FRONT
    if view == FRONT:                                            # docs/sway-anomaly-protocol.md (experimental)
        from .sway_anomaly import windows
        sway_windows = tuple(windows(check.pose, config))
    warnings = tuple(m.warnings)
    if check.walker == "followed":
        warnings += (WALKER_NOTE,)
    result = GaitResult(origin, check.quality, m.metrics, m.cycles_detected, versions, warnings,
                        strides=tuple(m.strides), sway=front_sway(check.pose, view, config, m.strides, segments),
                        steady_strides=tuple(m.steady), sway_windows=sway_windows, fall=fall)
    return AnalysisDetail(result, check, m)


WALKER_NOTE = ("Another person was in view. The person who walked was analysed; the system cannot tell who "
               "a person is.")


def possible_fall(seq: PoseSequence | None):
    """The experimental fall detector's first event as a schemas.PossibleFall, or None (no poses, or no fall).
    Owner's decision, 30 Nov 2026: shipped below its validation bar, with its accuracy stated."""
    from . import stability
    from .schemas import PossibleFall

    if seq is None:
        return None
    # the followed person only: stability.detect_fall_people (everyone in view) is not used (owner, 6 Dec 2026:
    # "不用两个先"; docs/two-people-protocol.md)
    event = stability.detect_fall(seq)
    return None if event is None else PossibleFall(round(event.time_s, 2), event.reason)


def _front_segments(seq: PoseSequence, view: str | None, config: EngineConfig):
    """The straight front-view walking stretches (frontal.front_stretches); None for other views."""
    from .frontal import front_stretches
    from .views import FRONT

    return front_stretches(seq, config.quality, config.gait) if view == FRONT else None


def front_sway(seq: PoseSequence, view: str | None, config: EngineConfig, strides, segments=None):
    """Sideways sway of a front-view walk (experimental, docs/sway-alert-protocol.md); None for other views.
    `segments`: the walk's front stretches if already computed."""
    from .schemas import Sway
    from .frontal import reversal_times
    from .stability import peak_sway, sway_ranges
    from .views import FRONT, torso_lengths

    if view != FRONT:
        return None
    if segments is None:
        segments = _front_segments(seq, view, config)
    margin = config.gait.front_sway_turn_margin_s
    turns = reversal_times(seq, torso_lengths(seq), config.gait.front_reversal_min_pass_s) if margin > 0 else ()
    ranges = sway_ranges(seq, segments, strides, turns, margin, config.gait.front_sway_skip_end_strides)
    return Sway(peak_sway(ranges), float(np.median(ranges)) if len(ranges) >= 2 else None, len(ranges))


def measure_for_view(seq: PoseSequence, view: str | None, config: EngineConfig, subject=None, segments=None):
    """Side view (or unknown): myogait's Zeni pipeline. Front view: the experimental detector
    (`segments`: its front stretches if already computed)."""
    return _measure(seq, view, config, subject, segments)[0]


def _measure(seq: PoseSequence, view: str | None, config: EngineConfig, subject, segments):
    """`measure_for_view`, also returning the front stretches the measurement used (for sway)."""
    from .gait import measure
    from .views import FRONT

    if config.gait.occlusion_max_leg_visibility > 0:
        seq = hide_occluded_legs(seq, config.gait.occlusion_max_leg_visibility)
    if view == FRONT:
        from .frontal import measure_front
        if segments is None:
            segments = _front_segments(seq, view, config)
        m = measure_front(seq, segments, config.gait, subject)
        if not m.strides and config.gait.front_min_torso_px > 0:
            # the farther frames the pixel floor adds can break the cadence cross-check of a walk
            # the fraction alone measures: then the walk is measured as without the floor
            strict = replace(config, gait=replace(config.gait, front_min_torso_px=0.0))
            strict_segments = _front_segments(seq, view, strict)
            fallback = measure_front(seq, strict_segments, strict.gait, subject)
            if fallback.strides:
                fallback.warnings.append("measured without the farther frames (front_min_torso_px): with them "
                                         "the cadence was not confirmed")
                m, segments = fallback, strict_segments
        if not m.strides and config.gait.front_per_stretch_check and len(segments) > 1:
            # one stretch with doubtful strikes should not withhold the others (docs/placement-protocol.md)
            kept = [g for g in segments if measure_front(seq, [g], config.gait, subject).strides]
            if 0 < len(kept) < len(segments):
                alone = measure_front(seq, kept, config.gait, subject)
                if alone.strides:
                    alone.warnings.append(f"measured on {len(kept)} of {len(segments)} walking stretches: with all "
                                          "of them the cadence was not confirmed")
                    m, segments = alone, kept
        if config.gait.mixed_view_strides:
            m = _with_side_stretches(seq, m, config, subject)
        if m.strides and config.gait.front_cv_turn_margin_s > 0 and "stride_time_variability" in m.metrics:
            from .schemas import Measurement
            m.steady = _steady_durations(seq, view, config, subject)
            m.metrics["stride_time_variability"] = Measurement.unavailable(
                "%", "front view: computed per day from steady strides, not per walk")
    else:
        m = measure(seq, config.gait, subject)
    fps = seq.source.fps
    # nominal "30 fps" cameras report 29.6-30 fps, so a 5 % tolerance (28.5 fps) is allowed
    if fps and fps < config.quality.validated_min_fps * 0.95:
        m.warnings.append(
            f"frame rate {fps:.1f} fps is below the {config.quality.validated_min_fps:g} fps used in the "
            "validation studies (Stenum et al. 2024; Mehdizadeh et al. 2021): event timing is less certain")
    return m, segments


LEFT_LEG, RIGHT_LEG = [25, 27, 29, 31], [26, 28, 30, 32]   # knee, ankle, heel, toe


def hide_occluded_legs(seq: PoseSequence, max_visibility: float) -> PoseSequence:
    """docs/livingroom-freewalk-protocol.md change 2: frames whose legs are BOTH below `max_visibility` (mean of knee,
    ankle, heel, toe) lose their pose, so guessed legs behind furniture do not become gait events."""
    from dataclasses import replace as dc_replace
    from .pose import PoseSequence as Seq

    frames = []
    for f in seq.frames:
        if f.landmarks is not None and max(float(f.landmarks[LEFT_LEG, 3].mean()),
                                           float(f.landmarks[RIGHT_LEG, 3].mean())) < max_visibility:
            f = dc_replace(f, landmarks=None, world=None)
        frames.append(f)
    return Seq(seq.source, frames, seq.model)


def _with_side_stretches(seq: PoseSequence, m, config: EngineConfig, subject):
    """docs/livingroom-freewalk-protocol.md, change 1: strides from stretches walked across the picture (side method)
    join a front-view walk's strides; cadence, stride and step time then come from the median of all of them."""
    from .gait import measure
    from .pose import PoseSequence as Seq
    from .views import side_stretches
    side = []
    best = None
    for s, e in side_stretches(seq, config.quality):
        sm = measure(Seq(seq.source, seq.frames[s:e], seq.model), config.gait, subject)
        side += sm.strides
        if sm.strides and (best is None or len(sm.strides) > len(best.strides)):
            best = sm
    if not side:
        return m
    if not m.strides:
        if len(side) < config.gait.min_cycles:
            return m
        m = best
    strides = sorted(list(m.strides) + [x for x in side if x not in m.strides], key=lambda x: x.start_s)
    stride = float(np.median([x.duration_s for x in strides]))
    note = f"includes {len(side)} side-view strides from stretches walked across the picture"
    for name, value in (("cadence", 120.0 / stride), ("stride_time", stride), ("step_time", stride / 2)):
        if m.metrics.get(name) is not None and m.metrics[name].value is not None:
            mm = m.metrics[name]
            m.metrics[name] = replace(mm, value=round(value, 3), note=f"{mm.note}; {note}" if mm.note else note)
    m.strides = strides
    m.cycles_detected = len(strides)
    m.warnings.append(note)
    return m


def _steady_durations(seq: PoseSequence, view: str | None, config: EngineConfig, subject) -> list[float]:
    """Durations of a front-view walk's steady strides, from a stricter second measurement: turns and
    stretch ends leave (docs/front-older-protocol.md: all strides gave about 3 times the Xsens variability
    on older adults; turns inflate this metric, Kroneberg et al. 2019). Pooled per day, as one short walk
    has too few for a variability value."""
    from .frontal import measure_front

    g = config.gait
    strict = replace(config, gait=replace(g, front_ankle_filter_hz=g.front_cv_ankle_filter_hz, front_strike_alternation=True,
                                          front_reversal_margin_s=g.front_cv_turn_margin_s))
    segments = _front_segments(seq, view, strict)
    strides = measure_front(seq, segments, strict.gait, subject).strides
    kept = []
    for seg in segments:
        a, b = seq.frames[seg.start].timestamp_ms / 1000, seq.frames[seg.end - 1].timestamp_ms / 1000
        inside = sorted((s.start_s, s.duration_s) for s in strides if a <= s.start_s and s.start_s + s.duration_s <= b)
        skip = g.front_cv_skip_end_strides
        kept += [d for _, d in (inside[skip:len(inside) - skip] if skip else inside)]
    return kept


def _library_versions() -> dict[str, str]:
    out = {}
    for name in ("mediapipe", "myogait"):
        try:
            out[name] = __import__(name).__version__
        except (ImportError, AttributeError):
            pass
    return out
