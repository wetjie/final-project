"""Pose estimation with the MediaPipe Tasks PoseLandmarker (VIDEO mode).

Each frame gets the 33 MediaPipe landmarks of ONE person plus how many people
were detected. The landmarker runs with num_poses=2 only so that a second
person in view can be reported by the quality checks; when two people are
found, the larger (usually nearer) one is kept.

`PoseSequence.to_myogait_pivot()` converts the result into myogait's pivot
format, which the gait measurements in Milestone 3 consume.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .config import PoseSettings
from .video_input import FrameSource, SourceInfo

LANDMARK_NAMES = (
    "NOSE", "LEFT_EYE_INNER", "LEFT_EYE", "LEFT_EYE_OUTER", "RIGHT_EYE_INNER",
    "RIGHT_EYE", "RIGHT_EYE_OUTER", "LEFT_EAR", "RIGHT_EAR", "MOUTH_LEFT",
    "MOUTH_RIGHT", "LEFT_SHOULDER", "RIGHT_SHOULDER", "LEFT_ELBOW", "RIGHT_ELBOW",
    "LEFT_WRIST", "RIGHT_WRIST", "LEFT_PINKY", "RIGHT_PINKY", "LEFT_INDEX",
    "RIGHT_INDEX", "LEFT_THUMB", "RIGHT_THUMB", "LEFT_HIP", "RIGHT_HIP",
    "LEFT_KNEE", "RIGHT_KNEE", "LEFT_ANKLE", "RIGHT_ANKLE", "LEFT_HEEL",
    "RIGHT_HEEL", "LEFT_FOOT_INDEX", "RIGHT_FOOT_INDEX",
)
# Hip-to-foot landmarks: the ones gait events are detected from.
LEG_LANDMARKS = tuple(range(23, 33))
# Nose, shoulders, hips, ankles: all must be inside the image for a whole-body view.
FRAME_CHECK_LANDMARKS = (0, 11, 12, 23, 24, 27, 28)

X, Y, Z, VIS = range(4)


class ModelNotFoundError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class PoseFrame:
    index: int
    timestamp_ms: int
    decoded: bool                      # False: the frame could not be decoded
    mean_luma: float | None            # 0-255, None when not decoded
    people: int                        # people detected in this frame
    landmarks: np.ndarray | None = None  # (33, 4): x, y (normalised image coords), z, visibility

    @property
    def has_pose(self) -> bool:
        return self.landmarks is not None


@dataclass
class PoseSequence:
    source: SourceInfo
    frames: list[PoseFrame] = field(default_factory=list)
    model: str = ""

    def to_myogait_pivot(self) -> dict:
        """Frames in myogait's pivot JSON layout (extract() output, MediaPipe 33 keypoints).

        Frames without a pose keep an empty landmark dict, as myogait does.
        Times are the real capture times, so uneven burst timing is preserved.
        """
        fps = self.source.fps or 0.0
        frames = []
        for f in self.frames:
            entry = {"frame_idx": f.index, "time_s": round(f.timestamp_ms / 1000, 4), "landmarks": {}, "confidence": 0.0}
            if f.landmarks is not None:
                entry["confidence"] = float(np.mean(f.landmarks[:, VIS]))
                entry["landmarks"] = {
                    name: {"x": float(lm[X]), "y": float(lm[Y]), "visibility": float(lm[VIS])}
                    for name, lm in zip(LANDMARK_NAMES, f.landmarks)
                }
            frames.append(entry)
        n = len(self.frames)
        return {
            "meta": {
                "source": self.source.kind,
                "video_path": self.source.name,
                "fps": fps,
                "width": self.source.width or 0,
                "height": self.source.height or 0,
                "n_frames": n,
                "duration_s": round(n / fps, 3) if fps else 0.0,
            },
            "subject": None,
            "extraction": {
                "model": "mediapipe",
                "model_detail": self.model,
                "keypoint_format": "mediapipe33",
                "n_landmarks": 33,
                "landmark_names": list(LANDMARK_NAMES),
                "direction_detected": None,
                "was_flipped": False,
                "inversions_corrected": False,
            },
            "frames": frames,
            "normalization": None,
            "angles": None,
            "events": None,
        }


class PoseEstimator:
    """Wraps one PoseLandmarker. Use as a context manager; one instance per recording."""

    def __init__(self, settings: PoseSettings = PoseSettings()):
        self.settings = settings
        model_path = Path(settings.model_path)
        if not model_path.is_file():
            raise ModelNotFoundError(
                f"Pose model not found at {model_path}. "
                "Run `python scripts/download_pose_model.py` in gait_engine/."
            )
        # Imported here so the rest of the package works without MediaPipe installed.
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode

        self._mp = mp
        self.model_name = model_path.stem
        self._landmarker = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
            # loaded from bytes so file paths are handled by Python, not MediaPipe
            base_options=BaseOptions(model_asset_buffer=model_path.read_bytes()),
            running_mode=RunningMode.VIDEO,
            num_poses=settings.num_poses,
            min_pose_detection_confidence=settings.min_pose_detection_confidence,
            min_pose_presence_confidence=settings.min_pose_presence_confidence,
            min_tracking_confidence=settings.min_tracking_confidence,
            output_segmentation_masks=False,
        ))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def run(self, source: FrameSource) -> PoseSequence:
        seq = PoseSequence(source.info, model=self.model_name)
        for frame in source.frames():
            if frame.rgb is None:
                seq.frames.append(PoseFrame(frame.index, frame.timestamp_ms, False, None, 0))
                continue
            rgb = self._fit(frame.rgb)
            luma = float(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).mean())
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
            result = self._landmarker.detect_for_video(image, frame.timestamp_ms)
            people = [
                np.array([[lm.x, lm.y, lm.z, lm.visibility] for lm in pose], dtype=np.float32)
                for pose in result.pose_landmarks
            ]
            main = max(people, key=_body_area) if people else None
            seq.frames.append(PoseFrame(frame.index, frame.timestamp_ms, True, luma, len(people), main))
        return seq

    def _fit(self, rgb: np.ndarray) -> np.ndarray:
        h, w = rgb.shape[:2]
        if max(h, w) <= self.settings.max_dimension:
            return rgb
        scale = self.settings.max_dimension / max(h, w)
        return cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def _body_area(landmarks: np.ndarray) -> float:
    xs, ys = landmarks[:, X], landmarks[:, Y]
    return float((xs.max() - xs.min()) * (ys.max() - ys.min()))
