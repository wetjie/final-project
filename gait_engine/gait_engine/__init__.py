"""Gait-analysis engine for Papa Go v2.

Milestone 1 provides only the data contract (`schemas`). Pose estimation
(MediaPipe PoseLandmarker) arrives in Milestone 2 and gait measurement
(via myogait) in Milestone 3, both behind `analyse()`.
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

__version__ = "0.1.0"


def analyse(*_args, **_kwargs):
    """Analyse a recording and return a GaitResult (implemented in Milestones 2-3)."""
    raise NotImplementedError("gait_engine.analyse is implemented in Milestones 2-3")
