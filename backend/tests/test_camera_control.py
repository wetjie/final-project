"""Camera control from the app (docs/camera-control.md, C1-C6)."""
import os
import time
from datetime import timedelta

from conftest import auth, register
from app.extensions import db
from app import camera_control
from app.models import Device, utcnow

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200 + b"\xff\xd9"


def camera(client, user, elderly):
    d = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Hall"}, headers=user["h"]).get_json()["data"]
    return d, {"X-Device-Key": d["device_key"]}, f"/api/v1/elderly/{elderly['id']}/devices/{d['id']}"


def control(client, dh, **body):
    r = client.post("/api/v1/device/control", json={"detection_on": False, **body}, headers=dh)
    assert r.status_code == 200, r.get_json()
    return r.get_json()["data"]


def test_detection_switch_reaches_the_camera_and_its_report_comes_back(client, user, elderly):   # C1, C2
    d, dh, url = camera(client, user, elderly)
    assert d["detection_wanted"] is False and d["detection_on"] is None          # never reported: not invented
    assert control(client, dh) == {"detection_wanted": False, "preview": False}
    r = client.patch(url, json={"detection_wanted": True}, headers=user["h"])
    assert r.status_code == 200 and r.get_json()["data"]["detection_wanted"] is True
    assert control(client, dh)["detection_wanted"] is True
    control(client, dh, detection_on=True)
    listed = client.get(f"/api/v1/elderly/{elderly['id']}/devices", headers=user["h"]).get_json()["data"][0]
    assert listed["detection_on"] is True and listed["detection_reported_at"].endswith("Z")
    assert listed["status"] == "online"


def test_switch_validation_and_access(client, user, elderly):
    _, _, url = camera(client, user, elderly)
    assert client.patch(url, json={"detection_wanted": "yes"}, headers=user["h"]).status_code == 422
    other = auth(register(client, email="b@example.com", name="Bob"))
    assert client.patch(url, json={"detection_wanted": True}, headers=other).status_code == 404
    assert client.post(f"{url}/preview", headers=other).status_code == 404
    assert client.get(f"{url}/preview.jpg", headers=other).status_code == 404
    assert client.post("/api/v1/device/control", json={"detection_on": True}).status_code == 401
    assert client.post("/api/v1/device/control", json={"detection_on": "on"},
                       headers={"X-Device-Key": "x"}).status_code == 401


def test_a_switch_on_the_board_becomes_the_setting(client, user, elderly):     # C6
    _, dh, url = camera(client, user, elderly)
    control(client, dh, detection_on=True)                                         # just a report: setting stays
    assert control(client, dh)["detection_wanted"] is False
    assert control(client, dh, detection_on=True, local_change=True)["detection_wanted"] is True
    assert client.get(url.rsplit("/", 1)[0], headers=user["h"]).get_json()["data"][0]["detection_wanted"] is True


def test_picture_while_watched(client, user, elderly):                          # C3
    _, dh, url = camera(client, user, elderly)
    assert client.post("/api/v1/device/preview", data=JPEG, headers=dh).status_code == 409   # nobody watching
    r = client.post(f"{url}/preview", headers=user["h"])
    assert r.status_code == 200 and r.get_json()["data"]["preview_until"].endswith("Z")
    assert control(client, dh)["preview"] is True
    none = client.get(f"{url}/preview.jpg", headers=user["h"])
    assert none.status_code == 404 and none.get_json()["error"]["code"] == "no_frame"
    up = client.post("/api/v1/device/preview", data=JPEG, headers={**dh, "Content-Type": "image/jpeg"})
    assert up.status_code == 200 and up.get_json()["data"] == {"preview": True, "detection_wanted": False}
    img = client.get(f"{url}/preview.jpg", headers=user["h"])
    assert img.status_code == 200 and img.mimetype == "image/jpeg" and img.data == JPEG
    assert img.headers["Cache-Control"] == "no-store"


def test_picture_upload_must_be_one_small_jpeg(client, user, elderly):
    _, dh, url = camera(client, user, elderly)
    client.post(f"{url}/preview", headers=user["h"])
    assert client.post("/api/v1/device/preview", data=b"not a jpeg", headers=dh).status_code == 422
    big = b"\xff\xd8" + b"\x00" * 300_001 + b"\xff\xd9"
    assert client.post("/api/v1/device/preview", data=big, headers=dh).status_code == 413


def test_stopping_drops_the_frame_and_nothing_is_written_to_disk(client, app, user, elderly):   # C4, C5
    d, dh, url = camera(client, user, elderly)
    client.post(f"{url}/preview", headers=user["h"])
    client.post("/api/v1/device/preview", data=JPEG, headers=dh)
    dev = db.session.get(Device, d["id"])
    assert camera_control.has_frame(dev)
    upload_dir = app.config["UPLOAD_DIR"]
    assert not any("preview" in f for f in (os.listdir(upload_dir) if os.path.isdir(upload_dir) else []))
    assert client.delete(f"{url}/preview", headers=user["h"]).status_code == 200
    assert not camera_control.has_frame(dev)
    assert control(client, dh)["preview"] is False
    assert client.post("/api/v1/device/preview", data=JPEG, headers=dh).status_code == 409


def test_an_unrenewed_picture_ends_by_itself(client, app, user, elderly):       # C4, C5
    d, dh, url = camera(client, user, elderly)
    client.post(f"{url}/preview", headers=user["h"])
    client.post("/api/v1/device/preview", data=JPEG, headers=dh)
    dev = db.session.get(Device, d["id"])
    dev.preview_until = utcnow() - timedelta(seconds=1)                           # 15 s without "still watching"
    db.session.commit()
    assert control(client, dh)["preview"] is False
    assert not camera_control.has_frame(dev)
    assert client.get(f"{url}/preview.jpg", headers=user["h"]).status_code == 404


def test_a_stale_frame_is_not_shown(client, app, user, elderly):                # C3: frame older than 5 s
    d, dh, url = camera(client, user, elderly)
    client.post(f"{url}/preview", headers=user["h"])
    camera_control.store(db.session.get(Device, d["id"]), JPEG, at=time.monotonic() - 6)
    assert client.get(f"{url}/preview.jpg", headers=user["h"]).status_code == 404


def test_reading_while_frames_arrive_never_fails(client, app, user, elderly):
    # 22 Nov 2026, on the board at 7-8 frames a second: the file version failed with "access denied" on Windows
    # when the app read the frame while the next one replaced it
    import threading
    d, dh, url = camera(client, user, elderly)
    client.post(f"{url}/preview", headers=user["h"])
    dev = db.session.get(Device, d["id"])
    errors = []

    def write():
        for i in range(500):
            camera_control.store(dev, JPEG[:-2] + bytes([i % 256]) + JPEG[-2:])

    w = threading.Thread(target=write)
    w.start()
    for _ in range(200):
        r = client.get(f"{url}/preview.jpg", headers=user["h"])
        if r.status_code not in (200, 404):
            errors.append(r.status_code)
    w.join()
    assert errors == []


def test_binding_again_issues_a_new_key(client, user, elderly):                 # B4
    d, old, url = camera(client, user, elderly)
    other = auth(register(client, email="b@example.com", name="Bob"))
    assert client.post(f"{url}/key", headers=other).status_code == 404
    r = client.post(f"{url}/key", headers=user["h"])
    assert r.status_code == 200
    new = r.get_json()["data"]["device_key"]
    assert new != old["X-Device-Key"] and len(new) >= 32
    assert client.post("/api/v1/device/control", json={"detection_on": False}, headers=old).status_code == 401
    assert control(client, {"X-Device-Key": new}) == {"detection_wanted": False, "preview": False}
    listed = client.get(f"/api/v1/elderly/{elderly['id']}/devices", headers=user["h"]).get_json()["data"]
    assert "device_key" not in listed[0]


def test_streaming_frames_do_not_write_last_seen_each_time(client, user, elderly):
    d, dh, url = camera(client, user, elderly)
    client.post(f"{url}/preview", headers=user["h"])
    client.post("/api/v1/device/preview", data=JPEG, headers=dh)
    first = db.session.get(Device, d["id"]).last_seen_at
    for _ in range(5):
        assert client.post("/api/v1/device/preview", data=JPEG, headers=dh).status_code == 200
    db.session.expire_all()
    assert db.session.get(Device, d["id"]).last_seen_at == first          # within TOUCH_EVERY_S: unchanged
