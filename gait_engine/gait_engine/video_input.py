"""Recording input: a video file, or a timestamped JPEG burst from the camera.

Both are exposed as a `FrameSource` that yields RGB frames one at a time, so a
60-second recording never has to sit in memory as decoded frames.

Problems that make a recording impossible to read (not a video, invalid
timestamps, too long) raise `InputError` with a machine-readable code. An empty
recording is not an error here: it reaches the quality checks and fails there
with `no_frames`, like any other unusable recording.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .config import InputLimits

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


class InputError(Exception):
    """The recording cannot be read at all."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Frame:
    index: int
    timestamp_ms: int
    rgb: np.ndarray | None   # None when the frame could not be decoded


@dataclass(frozen=True)
class SourceInfo:
    kind: str                # "video" | "frame_burst" | "image_folder"
    name: str
    fps: float | None        # mean frame rate; None when it cannot be determined
    frame_count: int | None  # as declared by the container / burst
    width: int | None
    height: int | None

    @property
    def duration_s(self) -> float | None:
        if self.fps and self.frame_count is not None:
            return self.frame_count / self.fps
        return None


@dataclass(frozen=True)
class FrameSource:
    info: SourceInfo
    _frames: Callable[[], Iterator[Frame]]

    def frames(self) -> Iterator[Frame]:
        return self._frames()


def open_video(path: str | Path, limits: InputLimits = InputLimits()) -> FrameSource:
    """Open a video file (mp4, avi, mov ...) readable by OpenCV."""
    path = Path(path)
    if not path.is_file():
        raise InputError("input_not_found", f"Recording not found: {path.name}")
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise InputError("unreadable_input", f"{path.name} is not a readable video")
        fps = cap.get(cv2.CAP_PROP_FPS)
        fps = float(fps) if fps and math.isfinite(fps) and fps > 0 else None
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        info = SourceInfo(
            "video", path.name, fps, count if count > 0 else None,
            int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or None,
            int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or None,
        )
    finally:
        cap.release()
    if info.duration_s is not None and info.duration_s > limits.max_duration_s:
        raise _too_long(limits)

    def frames() -> Iterator[Frame]:
        cap = cv2.VideoCapture(str(path))
        try:
            index = 0
            last_ts = -1
            while True:
                ok, bgr = cap.read()
                if not ok:
                    return
                if index >= limits.max_frames:
                    raise _too_long(limits)
                if fps:
                    ts = round(index * 1000 / fps)
                else:
                    ts = int(cap.get(cv2.CAP_PROP_POS_MSEC))
                ts = max(ts, last_ts + 1)   # MediaPipe VIDEO mode needs strictly increasing times
                if ts > limits.max_duration_s * 1000:
                    raise _too_long(limits)
                last_ts = ts
                yield Frame(index, ts, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
                index += 1
        finally:
            cap.release()

    return FrameSource(info, frames)


def open_frame_burst(
    frames: Sequence[tuple[int, bytes]],
    limits: InputLimits = InputLimits(),
    name: str = "burst",
) -> FrameSource:
    """A burst of (capture timestamp in ms, JPEG bytes) pairs, as the camera uploads them.

    Timestamps must be strictly increasing; the frame rate is the mean rate over
    the burst, so an uneven capture rate is allowed.
    """
    frames = list(frames)
    if len(frames) > limits.max_frames:
        raise _too_long(limits)
    last = None
    for ts, data in frames:
        if not isinstance(ts, int) or ts < 0 or (last is not None and ts <= last):
            raise InputError("invalid_timestamps", "Frame timestamps must be whole milliseconds, strictly increasing")
        if not isinstance(data, (bytes, bytearray)) or len(data) > limits.max_frame_bytes:
            raise InputError("frame_too_large", f"Each frame must be at most {limits.max_frame_bytes} bytes")
        last = ts
    fps = None
    if len(frames) >= 2:
        fps = (len(frames) - 1) * 1000 / (frames[-1][0] - frames[0][0])
        if (frames[-1][0] - frames[0][0]) / 1000 > limits.max_duration_s:
            raise _too_long(limits)

    first = _decode(frames[0][1]) if frames else None
    h, w = first.shape[:2] if first is not None else (None, None)
    info = SourceInfo("frame_burst", name, fps, len(frames), w, h)
    t0 = frames[0][0] if frames else 0

    def gen() -> Iterator[Frame]:
        for i, (ts, data) in enumerate(frames):
            yield Frame(i, ts - t0, _decode(data))

    return FrameSource(info, gen)


def open_image_folder(path: str | Path, fps: float, limits: InputLimits = InputLimits()) -> FrameSource:
    """Development helper: a folder of numbered JPEG/PNG frames captured at a known fps."""
    path = Path(path)
    if not path.is_dir():
        raise InputError("input_not_found", f"Folder not found: {path.name}")
    if fps <= 0:
        raise ValueError("fps must be positive")
    files = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    if len(files) > limits.max_frames or len(files) / fps > limits.max_duration_s:
        raise _too_long(limits)
    first = _read_image(files[0]) if files else None
    h, w = first.shape[:2] if first is not None else (None, None)
    info = SourceInfo("image_folder", path.name, fps, len(files), w, h)

    def gen() -> Iterator[Frame]:
        for i, f in enumerate(files):
            yield Frame(i, round(i * 1000 / fps), _read_image(f))

    return FrameSource(info, gen)


def _decode(data: bytes) -> np.ndarray | None:
    arr = np.frombuffer(data, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR) if arr.size else None
    return None if bgr is None else cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _read_image(path: Path) -> np.ndarray | None:
    # imdecode instead of imread: imread cannot open non-ASCII paths on Windows
    return _decode(path.read_bytes())


def _too_long(limits: InputLimits) -> InputError:
    return InputError(
        "too_long",
        f"Recording is longer than {limits.max_duration_s:g} s or {limits.max_frames} frames",
    )
