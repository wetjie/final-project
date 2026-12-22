"""Gait-analysis engine for GaitSafe AI.

Milestone 1: data contract (`schemas`).
Milestone 2: recording input, MediaPipe pose estimation and quality checks
(`check_recording`).
Milestone 3: gait measurements via myogait; `analyse()` returns a GaitResult.

The pose and input modules need OpenCV/MediaPipe; they are imported lazily so
`gait_engine.schemas` stays importable on its own (e.g. by the backend).
"""
from .schemas import (  # noqa: F401
    DISCLAIMER,
    AssessmentMethod,
    AssessmentOutcome,
    AssessmentResult,
    DataOrigin,
    GaitResult,
    Measurement,
    MeasurementStatus,
    QualityIssue,
    QualityReport,
    StrideRecord,
    SubjectInfo,
)

__version__ = "0.3.14"  # 0.3.7: front view decision falls back to no head (docs/placement-protocol.md);
                        # front speed split at turns (docs/front-speed-protocol.md)
                        # 0.3.8: side speed = stride length / stride time (docs/side-distance-protocol.md)
                        # 0.3.9: side step = largest ankle gap near each strike (same doc)
                        # 0.3.10: front cadence not confirmed -> keep the stretches confirmed alone
                        #         (docs/placement-protocol.md, twelfth change)
                        # 0.3.11: front walks carry 1 s sway windows for the personal sway anomaly score
                        #         (docs/sway-anomaly-protocol.md; metrics unchanged)
                        # 0.3.12: a side view whose only cut-off part is the head passes the framing check
                        #         (docs/placement-protocol.md, sixteenth change)
                        # 0.3.13: side view: strides must last about two steps, else timing is withheld
                        #         (docs/placement-protocol.md, eighteenth change v3)
                        # 0.3.14: sway windows leave out implausible poses (docs/sway-anomaly-protocol.md,
                        #         iteration 9; metrics unchanged)


def check_recording(*args, **kwargs):
    """Pose estimation + quality checks for one recording; see `pipeline.check_recording`."""
    from .pipeline import check_recording as _check
    return _check(*args, **kwargs)


def analyse(*args, **kwargs):
    """Input -> pose -> quality -> gait measurements -> GaitResult; see `pipeline.analyse`."""
    from .pipeline import analyse as _analyse
    return _analyse(*args, **kwargs)
