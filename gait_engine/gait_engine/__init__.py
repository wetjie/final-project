"""Gait-analysis engine for Papa Go v2.

Milestone 1: data contract (`schemas`).
Milestone 2: recording input, MediaPipe pose estimation and quality checks
(`check_recording`). Gait measurement (via myogait) arrives in Milestone 3,
behind `analyse()`.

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
)

__version__ = "0.2.0"


def check_recording(*args, **kwargs):
    """Pose estimation + quality checks for one recording; see `pipeline.check_recording`."""
    from .pipeline import check_recording as _check
    return _check(*args, **kwargs)


def analyse(*_args, **_kwargs):
    """Analyse a recording and return a GaitResult (gait measurements: Milestone 3)."""
    raise NotImplementedError("gait_engine.analyse is completed in Milestone 3; use check_recording for now")
