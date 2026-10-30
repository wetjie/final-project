"""Gait-analysis engine for Papa Go v2.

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

__version__ = "0.3.1"   # 0.3.1: front-view pixel floor for far frames (docs/front-coverage-protocol.md)


def check_recording(*args, **kwargs):
    """Pose estimation + quality checks for one recording; see `pipeline.check_recording`."""
    from .pipeline import check_recording as _check
    return _check(*args, **kwargs)


def analyse(*args, **kwargs):
    """Input -> pose -> quality -> gait measurements -> GaitResult; see `pipeline.analyse`."""
    from .pipeline import analyse as _analyse
    return _analyse(*args, **kwargs)
