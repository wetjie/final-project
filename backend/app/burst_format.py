"""The frame-chunk format the camera uploads ("PGB1").

    magic   4 bytes  b"PGB1"
    then, per frame:
      timestamp_ms  uint32 little-endian  (ms since the burst started, from the device clock)
      length        uint32 little-endian  (JPEG size in bytes)
      jpeg          `length` bytes

Simple to stream from the ESP32 without a multipart encoder, and frames keep
their real capture times, so an uneven frame rate is measured, not assumed.
"""
from __future__ import annotations

import struct

MAGIC = b"PGB1"
_HEADER = struct.Struct("<II")
JPEG_SOI = b"\xff\xd8"


class BurstFormatError(ValueError):
    pass


def pack(frames: list[tuple[int, bytes]]) -> bytes:
    out = [MAGIC]
    for ts, data in frames:
        out.append(_HEADER.pack(ts, len(data)))
        out.append(data)
    return b"".join(out)


def parse(body: bytes, max_frames: int, max_frame_bytes: int) -> list[tuple[int, bytes]]:
    if not body.startswith(MAGIC):
        raise BurstFormatError("Body must start with the PGB1 magic bytes.")
    frames, pos = [], len(MAGIC)
    while pos < len(body):
        if pos + _HEADER.size > len(body):
            raise BurstFormatError("Truncated frame header.")
        ts, length = _HEADER.unpack_from(body, pos)
        pos += _HEADER.size
        if length == 0 or length > max_frame_bytes:
            raise BurstFormatError(f"Frame of {length} bytes (allowed 1-{max_frame_bytes}).")
        if pos + length > len(body):
            raise BurstFormatError("Truncated frame data.")
        data = body[pos:pos + length]
        if not data.startswith(JPEG_SOI):
            raise BurstFormatError("Frame is not a JPEG.")
        frames.append((ts, data))
        pos += length
        if len(frames) > max_frames:
            raise BurstFormatError(f"More than {max_frames} frames in one chunk.")
    if not frames:
        raise BurstFormatError("Chunk contains no frames.")
    return frames
