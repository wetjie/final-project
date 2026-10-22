"""Pose estimation with the MediaPipe Tasks PoseLandmarker (VIDEO mode).

Each frame gets the 33 MediaPipe landmarks of ONE person plus how many people
were detected. The landmarker runs with num_poses=2 so that a second person in
view can be reported by the quality checks.

MediaPipe sometimes returns poses that are not people, e.g. a towel on a hook,
or a "ghost" pose spanning the person and the background while they turn. A
pose only counts as a person when it is plausible (see `select_people`), and
the person followed is the one continuing from the previous frame, not simply
the largest pose.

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
# Front view: the head is not needed (torso scale + feet), and walking towards the camera
# it leaves the top of the picture first, while the feet are still in view.
FRONT_FRAME_LANDMARKS = (11, 12, 23, 24, 27, 28)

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
        prev = None                      # person followed in the previous frame
        for frame in source.frames():
            if frame.rgb is None:
                seq.frames.append(PoseFrame(frame.index, frame.timestamp_ms, False, None, 0))
                continue
            rgb = self._fit(frame.rgb)
            luma = float(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).mean())
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
            result = self._landmarker.detect_for_video(image, frame.timestamp_ms)
            poses = [
                np.array([[lm.x, lm.y, lm.z, lm.visibility] for lm in pose], dtype=np.float32)
                for pose in result.pose_landmarks
            ]
            h, w = rgb.shape[:2]
            main, people = select_people(poses, prev, w / h, self.settings)
            if main is not None:
                prev = main
            seq.frames.append(PoseFrame(frame.index, frame.timestamp_ms, True, luma, people, main))
        return seq

    def _fit(self, rgb: np.ndarray) -> np.ndarray:
        h, w = rgb.shape[:2]
        if max(h, w) <= self.settings.max_dimension:
            return rgb
        scale = self.settings.max_dimension / max(h, w)
        return cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def _box(lm: np.ndarray, aspect: float) -> tuple[float, float, float, float]:
    """Bounding box in units of image height (x scaled by width/height, so boxes are in true proportion)."""
    xs, ys = lm[:, X] * aspect, lm[:, Y]
    return float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())


def _iou(a, b) -> float:
    inter = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def is_plausible_person(lm: np.ndarray, aspect: float, s: PoseSettings) -> bool:
    """Legs reasonably visible, and the body no wider than tall (a standing / walking person)."""
    x0, y0, x1, y1 = _box(lm, aspect)
    return (float(lm[LEG_LANDMARKS, VIS].mean()) >= s.person_min_leg_visibility
            and (x1 - x0) <= s.person_max_width_to_height * (y1 - y0))


def select_people(poses: list[np.ndarray], prev: np.ndarray | None, aspect: float,
                  s: PoseSettings) -> tuple[np.ndarray | None, int]:
    """(landmarks of the person to follow, number of distinct plausible people)."""
    if not poses:
        return None, 0
    plausible = [p for p in poses if is_plausible_person(p, aspect, s)]
    candidates = plausible or poses       # nothing plausible: still follow something, but count no people
    if prev is not None:
        hip = lambda p: np.array([p[[23, 24], X].mean() * aspect, p[[23, 24], Y].mean()])  # noqa: E731
        main = min(candidates, key=lambda p: float(np.linalg.norm(hip(p) - hip(prev))))
    else:
        main = max(candidates, key=lambda p: _box(p, aspect)[3] - _box(p, aspect)[1])
    if not plausible:
        return main, 0
    mb = _box(main, aspect)
    main_h = mb[3] - mb[1]
    others = [p for p in plausible if p is not main
              and _iou(_box(p, aspect), mb) < s.person_duplicate_iou
              and (_box(p, aspect)[3] - _box(p, aspect)[1]) >= s.person_min_height_ratio * main_h]
    return main, (1 if any(p is main for p in plausible) else 0) + len(others)   # identity: arrays have no truth value
