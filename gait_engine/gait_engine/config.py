"""Engine settings: input limits, pose model and quality thresholds.

The quality thresholds below are ENGINEERING DEFAULTS chosen so that a
recording has enough frames, light and leg visibility for the gait-event
detection in Milestone 3. They are not clinical thresholds, they have not
been validated, and they should be tuned on real clips from the installed
camera. Each one can be overridden in code or through an environment
variable named in `from_env`.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, fields, replace
from pathlib import Path

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "pose_landmarker_heavy.task"


@dataclass(frozen=True)
class InputLimits:
    max_duration_s: float = 60.0         # longer uploads are rejected, not analysed in part
    max_frames: int = 1800               # hard cap for frame bursts (60 s at 30 fps)
    max_frame_bytes: int = 2_000_000     # one JPEG frame; VGA JPEGs from the ESP32 are ~30-60 kB


@dataclass(frozen=True)
class PoseSettings:
    model_path: Path = DEFAULT_MODEL_PATH
    num_poses: int = 2                   # 2 so a second person in view can be reported
    min_pose_detection_confidence: float = 0.5   # MediaPipe defaults
    min_pose_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    max_dimension: int = 1080            # larger frames are downscaled before inference


@dataclass(frozen=True)
class QualityThresholds:
    min_duration_s: float = 3.0          # >= ~2 strides at slow walking (stride ~0.8-1.6 s)
    min_fps: float = 10.0                # event timing resolution ~100 ms or better
    dark_luma: float = 40.0              # mean luma (0-255) below this = dark frame
    bright_luma: float = 235.0           # mean luma above this = washed-out frame
    max_bad_light_fraction: float = 0.5  # fail when more than half the frames are dark/washed out
    min_pose_coverage: float = 0.6       # fraction of frames with a detected person
    min_leg_visibility: float = 0.5      # mean MediaPipe visibility of hip-to-foot landmarks
    max_multi_person_fraction: float = 0.1  # fail when >10% of frames show two or more people
    max_out_of_frame_fraction: float = 0.1  # fail when >10% of pose frames put a key landmark outside the image
    max_corrupt_fraction: float = 0.1    # undecodable frames in a burst


@dataclass(frozen=True)
class EngineConfig:
    limits: InputLimits = InputLimits()
    pose: PoseSettings = PoseSettings()
    quality: QualityThresholds = QualityThresholds()

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> "EngineConfig":
        """Read overrides such as GAIT_POSE_MODEL_PATH or GAIT_QUALITY_MIN_FPS."""
        env = os.environ if environ is None else environ
        cfg = cls()
        pose = cfg.pose
        if env.get("GAIT_POSE_MODEL_PATH"):
            pose = replace(pose, model_path=Path(env["GAIT_POSE_MODEL_PATH"]))
        return cls(
            limits=_override(cfg.limits, env, "GAIT_LIMIT_"),
            pose=pose,
            quality=_override(cfg.quality, env, "GAIT_QUALITY_"),
        )


def _override(obj, env, prefix):
    changes = {}
    for f in fields(obj):
        key = prefix + f.name.upper()
        if key in env:
            try:
                changes[f.name] = type(getattr(obj, f.name))(env[key])
            except ValueError as exc:
                raise ValueError(f"{key} must be a number, got {env[key]!r}") from exc
    return replace(obj, **changes)
