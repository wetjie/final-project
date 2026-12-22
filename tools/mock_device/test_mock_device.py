"""The mock device against a real HTTP server running the backend (fake analyser, in-memory DB).

Run from the project folder:  python -m pytest tools/mock_device
"""
import sys
import tempfile
import threading
from pathlib import Path

import cv2
import numpy as np
import pytest
import requests
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "tests"))
sys.path.insert(0, str(Path(__file__).parent))

import mock_device  # noqa: E402
from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from conftest import fake_result  # noqa: E402


@pytest.fixture()
def server(tmp_path):
    app = create_app({"APP_ENV": "test", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 't.db').as_posix()}",
                      "UPLOAD_DIR": str(tmp_path / "u"), "ANALYSIS_MODE": "sync", "DEMO_MODE": True})
    seen = {}

    def analyzer(path, origin, subject=None):
        from app.api.device import read_burst
        seen["frames"] = read_burst(path)
        return fake_result(origin=origin), {}
    app.extensions["gait_analyzer"] = analyzer
    with app.app_context():
        db.create_all()
    srv = make_server("127.0.0.1", 0, app, threaded=True)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_port}", seen
    srv.shutdown()


def walk_video(path, seconds=3, fps=30):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (1280, 720))
    for i in range(seconds * fps):
        img = np.zeros((720, 1280, 3), np.uint8)
        cv2.circle(img, (100 + i * 10, 360), 40, (255, 255, 255), -1)
        w.write(img)
    w.release()


def test_mock_device_end_to_end(server, tmp_path):
    base, seen = server
    api = base + "/api/v1"
    tok = requests.post(f"{api}/auth/register", json={"email": "m@example.com", "password": "mock-password",
                                                      "full_name": "Mock"}).json()["data"]["tokens"]["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    e = requests.post(f"{api}/elderly", json={"full_name": "Test"}, headers=h).json()["data"]
    d = requests.post(f"{api}/elderly/{e['id']}/devices", json={"name": "mock", "is_simulated": True},
                      headers=h).json()["data"]
    video = tmp_path / "walk.avi"
    walk_video(video)

    assert mock_device.main(["--server", base, "--key", d["device_key"], "--video", str(video),
                             "--fps", "20", "--chunk", "15"]) == 0

    recs = requests.get(f"{api}/elderly/{e['id']}/recordings", headers=h).json()["data"]
    assert len(recs) == 1 and recs[0]["status"] == "done" and recs[0]["origin"] == "simulated"
    frames = seen["frames"]
    assert len(frames) == 60                                    # 3 s resampled from 30 to 20 fps
    times = [t for t, _ in frames]
    assert times[:3] == [0, 50, 100] and all(b > a for a, b in zip(times, times[1:]))
    assert cv2.imdecode(np.frombuffer(frames[0][1], np.uint8), cv2.IMREAD_COLOR).shape == (360, 640, 3)
    dev = requests.get(f"{api}/elderly/{e['id']}/devices", headers=h).json()["data"][0]
    assert dev["status"] == "online" and dev["firmware_version"] == "mock-0.7.0"
    assert dev["last_heartbeat"]["last_burst_frames"] == 60 and dev["last_heartbeat"]["last_burst_fps"] == 20.0


def test_wrong_key_stops_with_a_clear_error(server):
    base, _ = server
    with pytest.raises(SystemExit) as exc:
        mock_device.main(["--server", base, "--key", "wrong", "--heartbeat-only"])
    assert "401" in str(exc.value)
