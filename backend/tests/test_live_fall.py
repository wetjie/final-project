"""docs/live-fall-protocol.md (plan B, server side): live frames from the camera, the shipped fall detector on the
last seconds, one alert at once, merged with the later recorded alert. A fake pose estimator stands in for MediaPipe."""
from datetime import timedelta

import numpy as np
import pytest

from app.alerts import check_session
from app.analysis import store_result
from app.extensions import db
from app.models import MonitoringSession, Notification, utcnow
from conftest import fake_result, load_engine

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 2000 + b"\xff\xd9"
LIVE = "/api/v1/device/live-frame"


def pose(lying: bool) -> np.ndarray:
    """33 MediaPipe landmarks (x, y normalised, z, visibility): standing tall, or lying across the picture."""
    lm = np.zeros((33, 4))
    lm[:, 3] = 0.9
    for i in range(33):
        t = i / 32                                   # head (0) to feet (32)
        lm[i, 0], lm[i, 1] = (0.2 + 0.6 * t, 0.7) if lying else (0.5, 0.15 + 0.7 * t)
    lm[0, :2] = (0.18, 0.69) if lying else (0.5, 0.12)
    for j, k in ((23, 0.5), (24, 0.5), (25, 0.7), (26, 0.7), (27, 0.9), (28, 0.9), (11, 0.25), (12, 0.25)):
        lm[j, 0], lm[j, 1] = (0.2 + 0.6 * k, 0.7 + (0.01 if j % 2 else -0.01)) if lying else (0.5 + (0.02 if j % 2 else -0.02), 0.15 + 0.7 * k)
    return lm


class FakePose:
    def __init__(self):
        self.lying = False
        self.calls = 0

    def __call__(self, jpeg: bytes):
        self.calls += 1
        return pose(self.lying), 320, 240


@pytest.fixture()
def camera(client, user, elderly):
    r = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Corridor"}, headers=user["h"])
    return {"id": r.get_json()["data"]["id"], "h": {"X-Device-Key": r.get_json()["data"]["device_key"]}}


@pytest.fixture()
def live(app):
    from app import live_fall
    live_fall.reset()
    fake = FakePose()
    app.config["LIVE_FALL"] = True
    app.extensions["live_pose"] = fake
    yield fake
    app.extensions.pop("live_pose", None)


def send(client, camera, t_ms):
    return client.post(LIVE, data=JPEG, headers={**camera["h"], "Content-Type": "image/jpeg",
                                                "X-Frame-Time-Ms": str(t_ms)})


def falls():
    return Notification.query.filter_by(alert_type="possible_fall").all()


def test_needs_a_camera_key_and_a_jpeg(client, camera, live):
    assert client.post(LIVE, data=JPEG, headers={"Content-Type": "image/jpeg"}).status_code == 401
    bad = client.post(LIVE, data=b"not a jpeg", headers={**camera["h"], "Content-Type": "image/jpeg"})
    assert bad.status_code == 422
    big = client.post(LIVE, data=b"\xff\xd8" + b"\x00" * 300_000 + b"\xff\xd9",
                      headers={**camera["h"], "Content-Type": "image/jpeg"})
    assert big.status_code in (413, 422)


def test_switched_off_accepts_and_checks_nothing(app, client, camera):
    app.config["LIVE_FALL"] = False
    r = send(client, camera, 0)
    assert r.status_code == 202 and r.get_json()["data"] == {"accepted": True, "checked": False}


def test_standing_never_alerts(client, camera, live):
    for i in range(12):
        assert send(client, camera, i * 500).get_json()["data"]["checked"] is True
    assert falls() == []


def test_lying_down_alerts_once_and_at_once(client, camera, live):
    for i in range(6):
        send(client, camera, i * 500)
    live.lying = True
    for i in range(6, 30):                            # 12 s lying: one alert, not one per frame
        send(client, camera, i * 500)
    (n,) = falls()
    assert n.details["live"] is True and n.details["device_id"] == camera["id"] and n.session_id is None
    assert "live" in n.message.lower() and "experimental" in n.message.lower() and "not a diagnosis" in n.message


def test_no_live_frame_is_written_to_disk(app, client, camera, live, tmp_path):
    import os
    before = sum(len(f) for _, _, f in os.walk(app.config["UPLOAD_DIR"]))
    for i in range(5):
        send(client, camera, i * 500)
    assert sum(len(f) for _, _, f in os.walk(app.config["UPLOAD_DIR"])) == before


def test_the_recorded_fall_joins_the_live_alert(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    live.lying = True
    for i in range(12):
        send(client, camera, i * 500)
    assert len(falls()) == 1
    load_engine()
    from gait_engine.schemas import PossibleFall
    t = utcnow() - timedelta(seconds=20)
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=t, finished_at=utcnow())
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device", fall=PossibleFall(15.0, "lying across the picture")), {})
    db.session.commit()
    check_session(s)
    (n,) = falls()
    assert n.session_id == s.id                         # the replay of the live alert's walk


# ---------------------------------------------------------------- LF-08, LF-09 (owner, 5 Dec 2026, option A)

def raise_live_alert(client, camera, live):
    live.lying = True
    for i in range(12):
        send(client, camera, i * 500)
    (n,) = falls()
    return n


def test_the_frame_that_raised_the_alert_is_kept_and_only_its_family_sees_it(client, user, camera, live):
    n = raise_live_alert(client, camera, live)
    assert n.details.get("snapshot")
    r = client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=user["h"])
    assert r.status_code == 200 and r.mimetype == "image/jpeg" and r.data == JPEG
    from conftest import auth, register
    other = auth(register(client, email="c@example.com", name="Carol"))
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=other).status_code == 404
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot").status_code == 401


def test_frames_without_a_fall_leave_no_file(app, client, camera, live):
    import os
    for i in range(8):
        send(client, camera, i * 500)
    folder = os.path.join(app.config["UPLOAD_DIR"], "alert_snapshots")
    assert not os.path.isdir(folder) or os.listdir(folder) == []


def test_the_push_carries_no_picture(app, client, camera, live, tmp_path):
    """Option A: the snapshot never reaches the lock screen; the push is text only."""
    import json
    n = raise_live_alert(client, camera, live)
    from app.push_fcm import FcmSender
    key = tmp_path / "k.json"
    key.write_text(json.dumps({"project_id": "p"}), encoding="utf-8")
    msg = FcmSender(key, credentials=object(), session=object()).message(n, "token")
    text = json.dumps(msg)
    assert "image" not in text and "snapshot" not in text and "http" not in text.lower()


def test_an_old_snapshot_is_deleted_with_the_recordings(app, client, user, camera, live):
    import os
    import time
    n = raise_live_alert(client, camera, live)
    path = os.path.join(app.config["UPLOAD_DIR"], "alert_snapshots", f"{n.details['snapshot']}.jpg")
    assert os.path.isfile(path)
    app.config["FRAME_RETENTION_HOURS"] = 1
    old = time.time() - 2 * 3600
    os.utime(path, (old, old))
    from app.analysis import purge_alert_snapshots
    assert purge_alert_snapshots() == 1 and not os.path.exists(path)
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=user["h"]).status_code == 404


def test_the_family_is_told_when_the_video_is_ready(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    raise_live_alert(client, camera, live)
    load_engine()
    from gait_engine.schemas import PossibleFall
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=utcnow() - timedelta(seconds=20), finished_at=utcnow())
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device", fall=PossibleFall(15.0, "lying across the picture")), {})
    db.session.commit()
    check_session(s)
    check_session(s)                                  # the sweep may look again: still one
    ready = Notification.query.filter_by(alert_type="fall_video_ready").all()
    assert len(ready) == 1 and ready[0].session_id == s.id
    assert "video" in ready[0].message.lower() and "GaitSafe AI" in ready[0].message
    assert len(falls()) == 1
