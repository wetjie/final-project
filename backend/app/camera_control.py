"""Camera control from the app (docs/camera-control.md): the live picture's lease and its one latest frame.

The latest frame is kept in memory only, one per camera, replaced by each upload and dropped as soon as the picture
stops or its lease runs out (C5); it never touches the disk. (The first version used a file: on Windows, replacing
it while the app was reading it failed with "access denied" at 7-8 frames a second, 22 Nov 2026.) Memory is per
server process, so the server must run one process for the picture (the dev server and the Azure setup do: one
gunicorn worker).
"""
from __future__ import annotations

import threading
import time
from datetime import timedelta

from .models import Device, utcnow

LEASE_S = 15                # the app renews every 5 s; without a renewal the picture stops after this (C4)
FRAME_MAX_AGE_S = 5         # an older frame is not shown (C3)
FRAME_MAX_BYTES = 300_000
TOUCH_EVERY_S = 5          # last_seen while frames stream in: at most this often (a DB write per frame is slow)

_frames: dict[str, tuple[bytes, float]] = {}    # device id -> (JPEG, time.monotonic() when it arrived)
_lock = threading.Lock()


def start(device: Device) -> None:
    device.preview_until = utcnow() + timedelta(seconds=LEASE_S)


def stop(device: Device) -> None:
    device.preview_until = None
    drop_frame(device)


def drop_frame(device: Device) -> None:
    with _lock:
        _frames.pop(device.id, None)


def has_frame(device: Device) -> bool:
    with _lock:
        return device.id in _frames


def active(device: Device) -> bool:
    """True while the lease runs; an ended lease is cleared and its frame dropped."""
    if device.preview_active():
        return True
    if device.preview_until is not None:
        device.preview_until = None
    drop_frame(device)
    return False


def store(device: Device, jpeg: bytes, at: float | None = None) -> None:
    with _lock:
        _frames[device.id] = (jpeg, time.monotonic() if at is None else at)


def latest(device: Device) -> bytes | None:
    """The latest frame if the picture is on and the frame is at most FRAME_MAX_AGE_S old."""
    if not active(device):
        return None
    with _lock:
        frame = _frames.get(device.id)
    if frame is None or time.monotonic() - frame[1] > FRAME_MAX_AGE_S:
        return None
    return frame[0]
