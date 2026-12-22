"""Gait viewer server tests. Run from the project folder:  python -m pytest tools/gait_viewer"""
import importlib.util
import io
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import cv2
import numpy as np

# Loaded by file path under its own name: "app" would clash with the backend's app package.
_spec = importlib.util.spec_from_file_location("gait_viewer_app", Path(__file__).parent / "app.py")
viewer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(viewer)


def dark_video_bytes(frames=60, fps=20) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "v.avi"
        w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (320, 240))
        for _ in range(frames):
            w.write(np.full((240, 320, 3), 8, np.uint8))
        w.release()
        return path.read_bytes()


class ViewerTests(unittest.TestCase):
    def setUp(self):
        self.client = viewer.app.test_client()

    def test_page(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("步态查看器".encode(), r.data)

    def test_rejects_bad_requests(self):
        self.assertEqual(self.client.post("/api/analyse").get_json()["error"]["code"], "no_file")
        r = self.client.post("/api/analyse", data={"video": (io.BytesIO(b"x"), "notes.txt")})
        self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (400, "unsupported_type"))
        r = self.client.post("/api/analyse", data={"video": (io.BytesIO(b"x"), "a.mp4"), "origin": "camera"})
        self.assertEqual(r.get_json()["error"]["code"], "invalid_origin")

    def test_rejects_bad_subject(self):
        data = {"video": (io.BytesIO(b"x"), "a.mp4"), "height_cm": "50"}
        r = self.client.post("/api/analyse", data=data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "invalid_subject")

    def test_events_and_errors_are_json(self):
        """Events carry only times (engine schema 5); an unexpected error is a JSON 500."""
        import types
        from unittest import mock
        seq = types.SimpleNamespace(frames=[], source=types.SimpleNamespace(fps=30, width=640, height=480))
        m = types.SimpleNamespace(events={"left_hs": [{"time": 1.2}], "right_hs": [{"time": 1.8}]}, metrics={})
        result = types.SimpleNamespace(to_dict=lambda: {}, quality=types.SimpleNamespace(view="front"))
        detail = types.SimpleNamespace(check=types.SimpleNamespace(pose=seq), measurement=m, result=result)
        data = {"video": (io.BytesIO(b"x"), "a.mp4")}
        with mock.patch.object(viewer, "analyse_detailed", return_value=detail):
            r = self.client.post("/api/analyse", data=data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["events"]["left_hs"], [1.2])
        with mock.patch.object(viewer, "analyse_detailed", side_effect=RuntimeError("boom")):
            r = self.client.post("/api/analyse", data={"video": (io.BytesIO(b"x"), "a.mp4")},
                                 content_type="multipart/form-data")
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.get_json()["error"]["code"], "internal_error")

    def test_video_names_cannot_escape_upload_folder(self):
        self.assertEqual(self.client.get("/video/..%2F..%2Fapp.py").status_code, 404)

    @unittest.skipUnless(viewer.CONFIG.pose.model_path.is_file(), "pose model missing")
    def test_analyse_dark_video(self):
        r = self.client.post("/api/analyse", data={
            "video": (io.BytesIO(dark_video_bytes()), "dark.avi"), "origin": "simulated", "diagnostic": "1"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual(d["result"]["origin"], "simulated")
        self.assertFalse(d["result"]["quality"]["passed"])
        self.assertIn("too_dark", {i["code"] for i in d["result"]["quality"]["issues"]})
        self.assertEqual(len(d["pose"]["frames"]), 60)
        self.assertIsNone(d["diagnostic_metrics"])          # no person, nothing to measure
        self.assertEqual(self.client.get(d["video_url"]).status_code, 200)
        self.client.delete(f"/api/video/{d['id']}")
        self.assertEqual(self.client.get(d["video_url"]).status_code, 404)


if __name__ == "__main__":
    unittest.main()


class DeviceRecordingTests(unittest.TestCase):
    def setUp(self):
        self.client = viewer.app.test_client()

    def test_latest_device_burst_is_replayed(self):
        import struct
        import cv2
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "abc123_burst"
            folder.mkdir()
            jpg = cv2.imencode(".jpg", np.full((240, 320, 3), 8, np.uint8))[1].tobytes()
            body = b"PGB1" + b"".join(struct.pack("<II", k * 100, len(jpg)) + jpg for k in range(30))
            chunk = folder / "chunk_00000.pgb"
            chunk.write_bytes(body)
            old = viewer.DEVICE_UPLOADS
            viewer.DEVICE_UPLOADS = Path(tmp)
            # a burst still being uploaded (just written) is not shown yet
            self.assertEqual(self.client.get("/api/device/latest").status_code, 404)
            import os, time
            past = time.time() - 10
            os.utime(chunk, (past, past))
            viewer.DEVICE_UPLOADS = Path(tmp)
            try:
                r = self.client.get("/api/device/latest")
                self.assertEqual(r.status_code, 200, r.get_json())
                d = r.get_json()
                self.assertTrue(d["new"])
                self.assertEqual(d["device"]["frames"], 30)
                self.assertAlmostEqual(d["device"]["fps"], 10.0, places=1)
                self.assertEqual(d["result"]["origin"], "device")
                self.assertTrue(d["video_url"].endswith(".webm"))
                self.assertEqual(self.client.get(d["video_url"]).status_code, 200)
                again = self.client.get("/api/device/latest?after=" + d["id"]).get_json()
                self.assertFalse(again["new"])
            finally:
                viewer.DEVICE_UPLOADS = old

    def test_no_device_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = viewer.DEVICE_UPLOADS
            viewer.DEVICE_UPLOADS = Path(tmp) / "missing"
            try:
                r = self.client.get("/api/device/latest")
                self.assertEqual(r.status_code, 404)
                self.assertEqual(r.get_json()["error"]["code"], "no_device_recording")
            finally:
                viewer.DEVICE_UPLOADS = old


class WebcamTests(unittest.TestCase):
    def setUp(self):
        self.client = viewer.app.test_client()

    def test_browser_frames_are_analysed(self):
        import struct
        jpg = cv2.imencode(".jpg", np.full((240, 320, 3), 8, np.uint8))[1].tobytes()
        body = b"PGB1" + b"".join(struct.pack("<II", 5000 + k * 33, len(jpg)) + jpg for k in range(60))
        r = self.client.post("/api/webcam", data=body, content_type="application/octet-stream")
        self.assertEqual(r.status_code, 200, r.get_json())
        d = r.get_json()
        self.assertEqual(d["device"]["frames"], 60)
        self.assertAlmostEqual(d["device"]["fps"], 30.3, delta=0.2)
        self.assertEqual(d["result"]["origin"], "local_video")
        self.assertEqual(d["pose"]["frames"][0]["t"], 0.0)          # times start at 0

    def test_board_switch_only_reaches_lan_addresses(self):
        for ip, code in (("8.8.8.8", 400), ("127.0.0.1", 400), ("nonsense", 400)):
            r = self.client.post(f"/api/board/detect?ip={ip}&on=1")
            self.assertEqual(r.status_code, code)
            self.assertEqual(r.get_json()["error"]["code"], "bad_ip")
            self.assertEqual(self.client.get(f"/api/board/frame?ip={ip}").status_code, code)

    def test_board_frame_passes_the_jpeg_through(self):
        with mock.patch("urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = io.BytesIO(b"\xff\xd8jpeg")
            r = self.client.get("/api/board/frame?ip=192.168.1.20")
        self.assertEqual((r.status_code, r.mimetype, r.data), (200, "image/jpeg", b"\xff\xd8jpeg"))

    def test_bad_body_is_rejected(self):
        r = self.client.post("/api/webcam", data=b"nope", content_type="application/octet-stream")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "bad_frames")
