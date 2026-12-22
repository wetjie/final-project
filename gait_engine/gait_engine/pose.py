"""Pose estimation with the MediaPipe Tasks PoseLandmarker (VIDEO mode).

Each frame gets the 33 MediaPipe landmarks of ONE person plus how many people
were detected. The landmarker runs with num_poses=2 so that a second person in
view can be reported by the quality checks.

MediaPipe sometimes returns poses that are not people, e.g. a towel on a hook,
or a "ghost" pose spanning the person and the background while they turn. A
pose only counts as a person when it is plausible (see `select_people`), and
the person followed is the one continuing from the previous frame, not simply
the largest pose.

When the landmarker finds nobody in a frame although the person was seen a
moment ago, that frame is tried once more on a crop around them
(`PoseSettings.retry_missed_with_crop`); frames that have a pose are never changed.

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
TILES = ((0.0, 0.6), (0.2, 0.8), (0.4, 1.0))   # x ranges (fractions of the width) for retry_tiles
SEG_PERSON = 15                                  # DeepLab-V3 (Pascal VOC) class "person", for retry_segmenter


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
    # (33, 3) MediaPipe world landmarks in metres, hip-centred; only with PoseSettings.keep_world_landmarks and only
    # for poses from the video landmarker (docs/accuracy-protocol.md, 3D experiment)
    world: np.ndarray | None = None
    # every other pose that is not a duplicate of `landmarks`, people or not (a person lying down is not counted
    # in `people`): for the fall check with two people and follow_walker (docs/two-people-protocol.md)
    others: tuple = ()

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
        self._retry = None
        if settings.retry_missed_with_crop:
            self._retry = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=model_path.read_bytes()),
                running_mode=RunningMode.IMAGE,
                num_poses=1,
                min_pose_detection_confidence=settings.min_pose_detection_confidence,
                min_pose_presence_confidence=settings.min_pose_presence_confidence,
                output_segmentation_masks=False,
            ))
        self._detector = None
        if settings.retry_detector:
            from mediapipe.tasks.python.vision import ObjectDetector, ObjectDetectorOptions
            self._detector = ObjectDetector.create_from_options(ObjectDetectorOptions(
                base_options=BaseOptions(model_asset_buffer=Path(settings.detector_model_path).read_bytes()),
                running_mode=RunningMode.IMAGE, max_results=settings.detector_max_people,
                score_threshold=settings.detector_min_score, category_allowlist=["person"]))
            if self._retry is None:
                raise ValueError("retry_detector needs retry_missed_with_crop (its IMAGE-mode landmarker)")
        self._segmenter = None
        if settings.retry_segmenter:
            from mediapipe.tasks.python.vision import ImageSegmenter, ImageSegmenterOptions
            self._segmenter = ImageSegmenter.create_from_options(ImageSegmenterOptions(
                base_options=BaseOptions(model_asset_buffer=Path(settings.segmenter_model_path).read_bytes()),
                running_mode=RunningMode.IMAGE, output_category_mask=True))
            if self._retry is None:
                raise ValueError("retry_segmenter needs retry_missed_with_crop (its IMAGE-mode landmarker)")
        self._tiles = None
        if settings.retry_tiles:
            self._tiles = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=model_path.read_bytes()),
                running_mode=RunningMode.IMAGE,
                num_poses=settings.num_poses,
                min_pose_detection_confidence=settings.min_pose_detection_confidence,
                min_pose_presence_confidence=settings.min_pose_presence_confidence,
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
        if self._retry is not None:
            self._retry.close()
            self._retry = None
        if self._tiles is not None:
            self._tiles.close()
            self._tiles = None
        if self._detector is not None:
            self._detector.close()
            self._detector = None
        if self._segmenter is not None:
            self._segmenter.close()
            self._segmenter = None

    def run(self, source: FrameSource) -> PoseSequence:
        seq = PoseSequence(source.info, model=self.model_name)
        prev = None                      # person followed in the previous frame
        prev_ms = None                   # when that person was last seen
        for frame in source.frames():
            if frame.rgb is None:
                seq.frames.append(PoseFrame(frame.index, frame.timestamp_ms, False, None, 0))
                continue
            rgb = self._fit(frame.rgb)
            luma = float(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).mean())
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
            result = self._landmarker.detect_for_video(image, frame.timestamp_ms)
            poses = [_array(pose) for pose in result.pose_landmarks]
            worlds = ([np.array([[p.x, p.y, p.z] for p in wl], np.float32) for wl in result.pose_world_landmarks]
                      if self.settings.keep_world_landmarks else [])
            video_poses = list(poses)
            h, w = rgb.shape[:2]
            recent = prev is not None and frame.timestamp_ms - prev_ms <= self.settings.retry_max_gap_s * 1000
            if not poses and recent and self._retry is not None:
                poses = self._retry_on_crop(rgb, prev)
            if not any(is_plausible_person(p, w / h, self.settings) for p in poses):
                if self._detector is not None:
                    poses = poses + self._detect_people(rgb)
                elif self._segmenter is not None:
                    poses = poses + self._segment_people(rgb)
                elif self._tiles is not None:
                    poses = poses + self._detect_on_tiles(rgb)
            main, people = select_people(poses, prev, w / h, self.settings)
            others = tuple(distinct_poses(poses, main, w / h, self.settings))
            if (self.settings.never_switch_to_non_person and main is not None and people == 0 and recent
                    and is_plausible_person(prev, w / h, self.settings) and _jumped(main, prev, w, h)):
                main = None                  # never switch from a person to a non-person (docs/placement-protocol.md)
            if main is not None:
                prev, prev_ms = main, frame.timestamp_ms
            world = next((wd for p, wd in zip(video_poses, worlds) if p is main), None) if main is not None else None
            seq.frames.append(PoseFrame(frame.index, frame.timestamp_ms, True, luma, people, main, world, others))
        return seq

    def _retry_on_crop(self, rgb: np.ndarray, prev: np.ndarray) -> list[np.ndarray]:
        """One more try on a square crop around the person last seen; landmarks back in full-image coords."""
        h, w = rgb.shape[:2]
        x0, x1 = float(prev[:, X].min()) * w, float(prev[:, X].max()) * w
        y0, y1 = float(prev[:, Y].min()) * h, float(prev[:, Y].max()) * h
        side = max(x1 - x0, y1 - y0) * (1 + self.settings.retry_crop_expand)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        a0, b0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
        a1, b1 = int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
        if a1 - a0 < 16 or b1 - b0 < 16:
            return []
        crop = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb[b0:b1, a0:a1]))
        out = []
        for pose in self._retry.detect(crop).pose_landmarks:
            p = _array(pose)
            p[:, X] = (p[:, X] * (a1 - a0) + a0) / w
            p[:, Y] = (p[:, Y] * (b1 - b0) + b0) / h
            out.append(p)
        return out

    def _detect_people(self, rgb: np.ndarray) -> list[np.ndarray]:
        """Plausible poses on enlarged crops around the object detector's "person" boxes (docs/placement-protocol.md,
        ninth change): the detector sees a whole body, so it finds people too far away for the face-based pose
        detector."""
        h, w = rgb.shape[:2]
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        out = []
        for det in self._detector.detect(image).detections:
            b = det.bounding_box
            box = np.array([[b.origin_x / w, b.origin_y / h, 0, 1], [(b.origin_x + b.width) / w,
                                                                    (b.origin_y + b.height) / h, 0, 1]], np.float32)
            for p in self._retry_on_crop(rgb, box):
                if is_plausible_person(p, w / h, self.settings):
                    out.append(p)
        return out

    def _segment_people(self, rgb: np.ndarray) -> list[np.ndarray]:
        """Plausible poses on a crop around the largest "person" region that DeepLab-V3 finds on the three tiles
        (docs/placement-protocol.md, thirteenth change); on the whole frame a far person is too small for it."""
        h, w = rgb.shape[:2]
        best = None                                   # (area, x0, y0, x1, y1) in pixels
        for t0, t1 in TILES:
            a0, a1 = int(t0 * w), int(t1 * w)
            image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb[:, a0:a1]))
            mask = self._segmenter.segment(image).category_mask.numpy_view()
            sx, sy = (a1 - a0) / mask.shape[1], h / mask.shape[0]
            n, _, stats, _ = cv2.connectedComponentsWithStats((mask == SEG_PERSON).astype(np.uint8))
            for i in range(1, n):
                x, y, bw, bh, area = stats[i]
                area = area * sx * sy
                if area >= self.settings.segmenter_min_region_px and (best is None or area > best[0]):
                    best = (area, a0 + x * sx, y * sy, a0 + (x + bw) * sx, (y + bh) * sy)
        if best is None:
            return []
        box = np.array([[best[1] / w, best[2] / h, 0, 1], [best[3] / w, best[4] / h, 0, 1]], np.float32)
        return [p for p in self._retry_on_crop(rgb, box) if is_plausible_person(p, w / h, self.settings)]

    def _detect_on_tiles(self, rgb: np.ndarray) -> list[np.ndarray]:
        """Plausible poses found on overlapping enlarged tiles (a far person the whole frame misses,
        docs/placement-protocol.md); landmarks back in full-image coordinates."""
        h, w = rgb.shape[:2]
        out = []
        for x0, x1 in TILES:
            a0, a1 = int(x0 * w), int(x1 * w)
            crop = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb[:, a0:a1]))
            for pose in self._tiles.detect(crop).pose_landmarks:
                p = _array(pose)
                p[:, X] = (p[:, X] * (a1 - a0) + a0) / w
                if is_plausible_person(p, w / h, self.settings):
                    out.append(p)
        return out

    def _fit(self, rgb: np.ndarray) -> np.ndarray:
        h, w = rgb.shape[:2]
        if max(h, w) <= self.settings.max_dimension:
            return rgb
        scale = self.settings.max_dimension / max(h, w)
        return cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def _jumped(pose: np.ndarray, prev: np.ndarray, w: int, h: int, limit: float = 0.5) -> bool:
    """The hip midpoint moved more than `limit` torso lengths: another object, not the same body."""
    px, pp = pose[:, :2] * [w, h], prev[:, :2] * [w, h]
    torso = np.linalg.norm(pp[[11, 12]].mean(0) - pp[[23, 24]].mean(0))
    return bool(np.linalg.norm(px[[23, 24]].mean(0) - pp[[23, 24]].mean(0)) > limit * max(torso, 1.0))


def _array(pose) -> np.ndarray:
    return np.array([[lm.x, lm.y, lm.z, lm.visibility] for lm in pose], dtype=np.float32)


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
    others = other_people(poses, main, aspect, s)
    return main, (1 if any(p is main for p in plausible) else 0) + len(others)   # identity: arrays have no truth value


def other_people(poses: list[np.ndarray], main: np.ndarray | None, aspect: float, s: PoseSettings) -> list:
    """The plausible poses that count as people besides `main` (not a duplicate box, at least half as tall)."""
    if main is None:
        return []
    mb = _box(main, aspect)
    main_h = mb[3] - mb[1]
    return [p for p in poses if p is not main and is_plausible_person(p, aspect, s)
            and _iou(_box(p, aspect), mb) < s.person_duplicate_iou
            and (_box(p, aspect)[3] - _box(p, aspect)[1]) >= s.person_min_height_ratio * main_h]


def distinct_poses(poses: list[np.ndarray], main: np.ndarray | None, aspect: float, s: PoseSettings) -> list:
    """Poses other than `main` whose box is not a duplicate of main's."""
    if main is None:
        return []
    mb = _box(main, aspect)
    return [p for p in poses if p is not main and _iou(_box(p, aspect), mb) < s.person_duplicate_iou]


def person_tracks(seq: PoseSequence, s: PoseSettings, plausible_only: bool = False) -> list[dict]:
    """Everyone seen (`landmarks` and `others`), linked frame to frame by the nearest hips within
    max(walker_max_jump, track_max_speed x the time since the track was last seen).
    Each track: {"poses": {frame position: landmarks}, "path": hip path length, ...}."""
    w, h = seq.source.width or 1, seq.source.height or 1
    aspect = w / h

    def hip(p):
        return np.array([p[[23, 24], X].mean() * aspect, p[[23, 24], Y].mean()])

    tracks: list[dict] = []
    for k, f in enumerate(seq.frames):
        cands = ([f.landmarks] if f.landmarks is not None else []) + list(f.others)
        if plausible_only:
            cands = [c for c in cands if is_plausible_person(c, aspect, s)]
        used = set()
        for c in cands:
            hp = hip(c)
            best = None
            for ti, tr in enumerate(tracks):
                if ti in used:
                    continue
                dt = (f.timestamp_ms - tr["ms"]) / 1000
                limit = max(s.walker_max_jump, s.track_max_speed * dt)
                d = float(np.linalg.norm(hp - tr["last"]))
                if d <= limit and (best is None or d < best[1]):
                    best = (ti, d)
            if best is None:
                tracks.append({"last": hp, "ms": f.timestamp_ms, "poses": {k: c}, "path": 0.0})
                used.add(len(tracks) - 1)
            else:
                tr = tracks[best[0]]
                tr["path"] += best[1]
                tr["last"], tr["ms"] = hp, f.timestamp_ms
                tr["poses"][k] = c
                used.add(best[0])
    return tracks


def track_sequence(seq: PoseSequence, poses: dict) -> PoseSequence:
    """`seq` with only one tracked person's poses (None where they are not seen)."""
    frames = [PoseFrame(f.index, f.timestamp_ms, f.decoded, f.mean_luma, 1 if k in poses else 0, poses.get(k))
              for k, f in enumerate(seq.frames)]
    return PoseSequence(seq.source, frames, seq.model)


def follow_walker(seq: PoseSequence, s: PoseSettings, max_multi_fraction: float):
    """(sequence, outcome) for two people in view (docs/two-people-protocol.md).

    Only a recording that would fail `multiple_people` (second person in more than `max_multi_fraction` of frames)
    is looked at, and only with `s.follow_walker`. The people are linked frame to frame by their hips; the walker is
    the one with the longest hip path. outcome "followed": every frame now holds the walker (None where the walker
    is not seen). "unclear": the longest path is not `walker_path_ratio` times the next one. "crossed": the walker's
    hips came within `walker_min_gap` of another person's. With "unclear" / "crossed" / None the sequence is
    returned unchanged."""
    decoded = [f for f in seq.frames if f.decoded]
    if not s.follow_walker or not decoded or sum(f.people >= 2 for f in decoded) / len(decoded) <= max_multi_fraction:
        return seq, None
    w, h = seq.source.width or 1, seq.source.height or 1
    aspect = w / h

    def hip(p):
        return np.array([p[[23, 24], X].mean() * aspect, p[[23, 24], Y].mean()])

    tracks = person_tracks(seq, s, plausible_only=True)
    close = False
    pair_frames = []                         # per frame: (landmarks, hip) of every person seen
    for f in seq.frames:
        cands = ([f.landmarks] if f.landmarks is not None else []) + list(f.others)
        pair_frames.append([(c, hip(c)) for c in cands if is_plausible_person(c, aspect, s)])
    ranked = sorted(tracks, key=lambda tr: tr["path"], reverse=True)
    walker = ranked[0]
    if len(ranked) > 1 and walker["path"] < s.walker_path_ratio * ranked[1]["path"]:
        return seq, "unclear"
    for k, seen in enumerate(pair_frames):
        if k in walker["poses"] and len(seen) >= 2:
            mine = walker["poses"][k]
            me = hip(mine)
            if any(c is not mine and float(np.linalg.norm(me - o)) < s.walker_min_gap for c, o in seen):
                close = True
                break
    if close:
        return seq, "crossed"
    frames = [PoseFrame(f.index, f.timestamp_ms, f.decoded, f.mean_luma, f.people, walker["poses"].get(k),
                        f.world if walker["poses"].get(k) is f.landmarks else None, f.others)
              for k, f in enumerate(seq.frames)]
    return PoseSequence(seq.source, frames, seq.model), "followed"
