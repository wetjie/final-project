"""Data contract between the gait engine, the backend and the app.

Every measurement says *how* it was obtained, so the app can never show an
estimate or a missing value as if it were a measurement:

- MEASURED     derived directly from detected gait events (e.g. cadence)
- ESTIMATED    needs an assumption such as the user's height; unvalidated
- UNAVAILABLE  could not be computed from this recording (value is None)

An assessment never claims a gait is "normal": when no rule or model flags
it, the outcome is NO_FLAG_RAISED, which is not evidence of normal gait.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum

ENGINE_SCHEMA_VERSION = "10"  # 2: QualityReport.view; 3: symmetry ratios; 4: distances may be ESTIMATED;
                              # 5: GaitResult.strides (per-stride records) and Measurement.interval;
                              # 6: step_time_symmetry_ratio; 7: GaitResult.sway (front view, experimental);
                              # 8: GaitResult.steady_strides (front view, for the day's variability);
                              # 9: GaitResult.sway_windows (front view, personal sway anomaly, experimental)
                              # 10: GaitResult.fall (any recording with poses, experimental)

DISCLAIMER = (
    "Prototype for abnormal-gait awareness only. It does not diagnose, predict "
    "or rule out stroke or any medical condition. Consult a healthcare professional."
)


class MeasurementStatus(str, Enum):
    MEASURED = "measured"
    ESTIMATED = "estimated"
    UNAVAILABLE = "unavailable"


class AssessmentMethod(str, Enum):
    EXPERIMENTAL_RULES = "experimental_rules"
    RANDOM_FOREST = "random_forest"


class AssessmentOutcome(str, Enum):
    FLAGGED = "flagged"                    # a rule/model raised concern
    NO_FLAG_RAISED = "no_flag_raised"      # nothing flagged; NOT proof of normal gait
    NOT_ASSESSED = "not_assessed"          # input quality too poor to assess


class DataOrigin(str, Enum):
    DEVICE = "device"          # real ESP32-S3-CAM capture
    LOCAL_VIDEO = "local_video"  # developer-supplied recording
    SIMULATED = "simulated"    # mock device / synthetic test input


@dataclass(frozen=True)
class Measurement:
    value: float | None
    unit: str
    status: MeasurementStatus
    note: str | None = None
    # 95 % bootstrap interval over the walk's strides (how much the value could move
    # with other strides of the same walk); NOT an accuracy bound against a reference
    interval: tuple[float, float] | None = None

    def __post_init__(self):
        if not isinstance(self.status, MeasurementStatus):
            raise TypeError("status must be a MeasurementStatus")
        if self.interval is not None:
            if self.value is None or len(self.interval) != 2 or self.interval[0] > self.interval[1]:
                raise ValueError("interval must be (low, high) around a value")
        if self.status is MeasurementStatus.UNAVAILABLE and self.value is not None:
            raise ValueError("an unavailable measurement must have value=None")
        if self.status is not MeasurementStatus.UNAVAILABLE and self.value is None:
            raise ValueError(f"a {self.status.value} measurement needs a value")
        if self.status is MeasurementStatus.ESTIMATED and not self.note:
            raise ValueError("an estimated measurement must state its assumption in note")

    @classmethod
    def unavailable(cls, unit: str, reason: str) -> "Measurement":
        return cls(None, unit, MeasurementStatus.UNAVAILABLE, reason)


@dataclass(frozen=True)
class SubjectInfo:
    """What is known about the person and the camera, for distance ESTIMATES.

    One camera has no metric scale: stride length, step width and speed can only
    be estimated, using the person's height (and, in a front view, the camera's
    vertical field of view). Without them, those metrics stay UNAVAILABLE.
    """
    height_m: float | None = None
    camera_vfov_deg: float | None = None    # vertical field of view of the recorded frame

    def __post_init__(self):
        if self.height_m is not None and not 0.8 <= self.height_m <= 2.3:
            raise ValueError("height_m must be between 0.8 and 2.3")
        if self.camera_vfov_deg is not None and not 10 <= self.camera_vfov_deg <= 170:
            raise ValueError("camera_vfov_deg must be between 10 and 170")


@dataclass(frozen=True)
class QualityIssue:
    code: str      # machine-readable, e.g. "too_dark", "no_person", "multiple_people"
    message: str   # human-readable explanation for the app


@dataclass(frozen=True)
class QualityReport:
    passed: bool
    frames_total: int
    frames_with_pose: int
    fps: float | None
    duration_s: float | None
    mean_landmark_visibility: float | None
    issues: tuple[QualityIssue, ...] = ()
    view: str | None = None    # "side" | "front": which measurement method applies

    def __post_init__(self):
        if self.view not in (None, "side", "front"):
            raise ValueError("view must be 'side', 'front' or None")
        if self.frames_with_pose > self.frames_total:
            raise ValueError("frames_with_pose cannot exceed frames_total")
        if not self.passed and not self.issues:
            raise ValueError("a failed quality report must list at least one issue")

    @property
    def pose_coverage(self) -> float:
        return self.frames_with_pose / self.frames_total if self.frames_total else 0.0


@dataclass(frozen=True)
class StrideRecord:
    """One gait cycle (heel strike to the next heel strike of the same foot) that
    passed the engine's checks. Kept so strides from several short walks can be
    pooled (e.g. for stride-time variability, which needs ~20 strides)."""
    side: str                      # "left" | "right"
    start_s: float                 # heel-strike time in the recording
    duration_s: float
    stance_pct: float | None = None   # None when the toe off was not seen or was implausible

    def __post_init__(self):
        if self.side not in ("left", "right"):
            raise ValueError("side must be 'left' or 'right'")
        if not self.duration_s > 0:
            raise ValueError("duration_s must be positive")
        if self.stance_pct is not None and not 0 < self.stance_pct < 100:
            raise ValueError("stance_pct must be within (0, 100)")


# Metric names shared with the database and the app (ERD: GaitAnalysis).
METRIC_UNITS = {
    "cadence": "steps/min",
    "stride_time": "s",
    "step_time": "s",
    "stance_pct_left": "%",
    "stance_pct_right": "%",
    # Symmetry ratios (Patterson et al. 2010): larger side / smaller side, 1.0 = symmetric.
    "swing_time_symmetry_ratio": "ratio",
    "stance_time_symmetry_ratio": "ratio",
    # step time ending on one foot vs the other, larger / smaller (label-free: unequal steps)
    "step_time_symmetry_ratio": "ratio",
    "stride_time_variability": "%",   # coefficient of variation
    "stride_length": "m",
    "step_width": "m",
    "walking_speed": "m/s",
}


@dataclass(frozen=True)
class Sway:
    """Sideways hip sway of one front-view walk, in torso lengths (gait_engine.stability; experimental,
    docs/sway-alert-protocol.md). A relative image measure, not a distance."""
    peak: float | None          # second-highest stride (None below 4 strides)
    median: float | None        # median stride (None below 2 strides)
    strides: int


@dataclass(frozen=True)
class PossibleFall:
    """EXPERIMENTAL: the recording shows a fallen posture for at least a second (gait_engine.stability.detect_fall,
    frozen 26 Oct 2026). On its test (CAUCAFall, staged falls by young adults) it found 18 of 25 falls (sensitivity
    0.72) and alerted on 3 of 25 other activities (specificity 0.88), below the 0.90 / 0.90 bar of
    docs/stability-protocol.md; shipped on the owner's decision of 30 Nov 2026 with these numbers stated. Not a
    diagnosis, and no fall here never means the person did not fall."""
    time_s: float               # start of the first second spent in a fallen posture
    reason: str                 # which posture: lying across the picture, or head lower than the hips


@dataclass(frozen=True)
class GaitResult:
    origin: DataOrigin
    quality: QualityReport
    metrics: dict[str, Measurement]
    cycles_detected: int
    engine_versions: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    schema_version: str = ENGINE_SCHEMA_VERSION
    strides: tuple[StrideRecord, ...] = ()
    sway: Sway | None = None
    steady_strides: tuple[float, ...] = ()   # front view: durations (s) of steady strides, pooled per day
    # front view: 1 s feature windows for the personal sway anomaly score (gait_engine.sway_anomaly), each
    # {"t", "hip_range", "trunk_lean", "foot_spread", "hip_speed"}; experimental (docs/sway-anomaly-protocol.md)
    sway_windows: tuple[dict, ...] = ()
    fall: PossibleFall | None = None     # any recording with poses, even one that failed the gait checks

    def __post_init__(self):
        unknown = set(self.metrics) - set(METRIC_UNITS)
        if unknown:
            raise ValueError(f"unknown metrics: {sorted(unknown)}")
        for name, m in self.metrics.items():
            if m.unit != METRIC_UNITS[name]:
                raise ValueError(f"{name} must be in {METRIC_UNITS[name]}, got {m.unit}")
        if not self.quality.passed:
            measured = [n for n, m in self.metrics.items() if m.status is not MeasurementStatus.UNAVAILABLE]
            if measured or self.strides or self.sway is not None or self.sway_windows:
                raise ValueError("a recording that failed quality checks cannot carry measurements")

    def to_dict(self) -> dict:
        def convert(obj):
            if isinstance(obj, Enum):
                return obj.value
            if isinstance(obj, dict):
                return {k: convert(v) for k, v in obj.items()}
            if isinstance(obj, (list, tuple)):
                return [convert(v) for v in obj]
            return obj

        out = convert(asdict(self))
        out["quality"]["pose_coverage"] = round(self.quality.pose_coverage, 4)
        return out


@dataclass(frozen=True)
class AssessmentResult:
    method: AssessmentMethod
    outcome: AssessmentOutcome
    reasons: tuple[str, ...]
    model_version: str | None = None
    # Random Forest output only: a model score, NOT a clinical probability.
    model_score: float | None = None
    disclaimer: str = DISCLAIMER

    def __post_init__(self):
        if self.method is AssessmentMethod.RANDOM_FOREST and not self.model_version:
            raise ValueError("a Random Forest assessment must name its model version")
        if self.method is AssessmentMethod.EXPERIMENTAL_RULES and self.model_score is not None:
            raise ValueError("rule-based assessments have no model score")
        if self.model_score is not None and not 0.0 <= self.model_score <= 1.0:
            raise ValueError("model_score must be within [0, 1]")
        if self.outcome is AssessmentOutcome.FLAGGED and not self.reasons:
            raise ValueError("a flagged assessment must say why")
