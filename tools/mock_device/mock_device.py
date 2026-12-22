"""Mock ESP32-S3-CAM: sends heartbeats and PIR-triggered frame bursts to the
backend with a real device key, using exactly the camera's protocol.

Register the device in the API with "is_simulated": true, so every recording it
sends is stored and shown as origin = simulated (demo mode only).

    python tools/mock_device/mock_device.py --key <device_key> --video walk.mp4
    python tools/mock_device/mock_device.py --key <device_key> --heartbeat-only

The device key can also come from the GAITSAFE_DEVICE_KEY environment variable.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import time

import cv2
import requests

FIRMWARE_VERSION = "mock-0.7.0"
MAGIC = b"PGB1"


def pack(frames: list[tuple[int, bytes]]) -> bytes:
    """PGB1 chunk: magic, then per frame uint32-LE timestamp_ms, uint32-LE length, JPEG bytes."""
    return MAGIC + b"".join(struct.pack("<II", ts, len(data)) + data for ts, data in frames)


def video_frames(path: str, fps: float, max_width: int = 640, quality: int = 80, max_seconds: float = 60.0):
    """Frames resampled to `fps`, resized like the camera's VGA output, as (timestamp_ms, jpeg)."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video: {path}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step_ms, next_ms, out, i = 1000.0 / fps, 0.0, [], 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t_ms = i * 1000.0 / src_fps
        i += 1
        if t_ms + 1e-6 < next_ms:
            continue
        if t_ms > max_seconds * 1000:
            break
        h, w = frame.shape[:2]
        if w > max_width:
            frame = cv2.resize(frame, (max_width, round(h * max_width / w)), interpolation=cv2.INTER_AREA)
        out.append((round(next_ms), cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()))
        next_ms += step_ms
    cap.release()
    return out


class MockDevice:
    def __init__(self, server: str, key: str, timeout: float = 30.0, retries: int = 3):
        self.base = server.rstrip("/") + "/api/v1/device"
        self.http = requests.Session()
        self.http.headers["X-Device-Key"] = key
        self.timeout, self.retries = timeout, retries
        self.started = time.monotonic()
        self.last_burst = {}

    def _post(self, path, **kw):
        """POST with retries and back-off, like the firmware (Wi-Fi or server hiccups)."""
        for attempt in range(1, self.retries + 1):
            try:
                r = self.http.post(self.base + path, timeout=self.timeout, **kw)
            except requests.RequestException as exc:
                if attempt == self.retries:
                    raise SystemExit(f"Server unreachable: {exc}")
                time.sleep(2 ** attempt)
                continue
            if r.status_code >= 500 and attempt < self.retries:
                time.sleep(2 ** attempt)
                continue
            if r.status_code >= 400:
                err = (r.json().get("error") or {}) if r.headers.get("content-type", "").startswith("application/json") else {}
                raise SystemExit(f"{path}: HTTP {r.status_code} {err.get('code', '')} {err.get('message', r.text[:200])}"
                                 f" {err.get('details', '')}")
            return r.json()["data"]

    def heartbeat(self) -> dict:
        body = {"firmware_version": FIRMWARE_VERSION, "uptime_s": int(time.monotonic() - self.started)}
        body.update(self.last_burst)
        return self._post("/heartbeat", json=body)

    def send_burst(self, frames: list[tuple[int, bytes]], chunk: int = 20) -> dict:
        session = self._post("/sessions", json={"motion_detected": True})      # simulated PIR trigger
        sid = session["session_id"]
        chunk = min(chunk, session["chunk_max_frames"])
        for index, start in enumerate(range(0, len(frames), chunk)):
            self._post(f"/sessions/{sid}/frames", params={"index": index}, data=pack(frames[start:start + chunk]),
                       headers={"Content-Type": "application/octet-stream"})
        result = self._post(f"/sessions/{sid}/finish", json={"frames": len(frames)})
        span = (frames[-1][0] - frames[0][0]) / 1000 if len(frames) > 1 else 0
        self.last_burst = {"last_burst_frames": len(frames),
                           "last_burst_fps": round((len(frames) - 1) / span, 2) if span else None}
        return result


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Mock GaitSafe AI camera (simulated data).")
    p.add_argument("--server", default="http://127.0.0.1:5000")
    p.add_argument("--key", default=os.environ.get("GAITSAFE_DEVICE_KEY"), help="device key from the API")
    p.add_argument("--video", help="walking video to send as one PIR-triggered burst")
    p.add_argument("--fps", type=float, default=20.0, help="capture rate to imitate (ESP32 preview runs ~18-20 fps)")
    p.add_argument("--chunk", type=int, default=20, help="frames per upload chunk")
    p.add_argument("--heartbeat-only", action="store_true")
    p.add_argument("--repeat", type=int, default=1, help="heartbeats to send (60 s apart) with --heartbeat-only")
    a = p.parse_args(argv)
    if not a.key:
        p.error("--key (or GAITSAFE_DEVICE_KEY) is required")
    dev = MockDevice(a.server, a.key)

    print("heartbeat:", dev.heartbeat())
    if a.heartbeat_only:
        for _ in range(a.repeat - 1):
            time.sleep(60)
            print("heartbeat:", dev.heartbeat())
        return 0
    if not a.video:
        p.error("--video is required unless --heartbeat-only")
    frames = video_frames(a.video, a.fps)
    print(f"sending {len(frames)} frames at {a.fps:g} fps in chunks of {a.chunk} ...")
    result = dev.send_burst(frames, a.chunk)
    print("recording:", result)
    if result.get("origin") != "simulated":
        print("WARNING: this device is not registered as simulated, so its data is stored as real device data. "
              "Register mock devices with \"is_simulated\": true.", file=sys.stderr)
    print("heartbeat:", dev.heartbeat())
    return 0


if __name__ == "__main__":
    sys.exit(main())
