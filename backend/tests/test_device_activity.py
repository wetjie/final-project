"""The supervisor's request (owner, 4 Dec 2026): show what the camera is doing now - recording, uploading or idle.
The board is not changed: it calls every 10 s (5 s with detection off) while it waits, makes no call while it
records (at most RECORD_MAX_MS = 45 s), then uploads chunk by chunk. So the server can tell:
uploading (a receiving walk with recent contact), recording (a 15-60 s silence and no upload; ESTIMATED),
watching or idle (recent contact), not responding (60-180 s), offline (> 180 s).

U53 (owner, 7 Dec 2026, phone: "Recording a walk" while Watch for walks was off): since firmware 0.10 the board sends a
live frame every second while it records, so the silence rule showed a real recording as "watching" and a server
outage as "recording". Now recording is measured from the live frames; the silence guess stays only for a camera that
has never sent a live frame (older firmware), and never while detection is off."""
from datetime import timedelta

from app.extensions import db
from app.models import Device, MonitoringSession, new_id, utcnow
from app.security import sha256


def device(elderly_id, seen_s_ago, detection_on=True, key="k", live_s_ago=None):
    d = Device(elderly_id=elderly_id, name="Corridor", key_hash=sha256(key + new_id()),
               last_seen_at=None if seen_s_ago is None else utcnow() - timedelta(seconds=seen_s_ago),
               live_frame_at=None if live_s_ago is None else utcnow() - timedelta(seconds=live_s_ago),
               detection_on=detection_on, detection_wanted=detection_on)
    db.session.add(d)
    db.session.commit()
    return d


def activity(client, user, elderly):
    data = client.get(f"/api/v1/elderly/{elderly['id']}/devices", headers=user["h"]).get_json()["data"]
    return [d["activity"] for d in data]


def test_each_state_from_real_contact_times(client, user, elderly):
    e = elderly["id"]
    device(e, None)
    device(e, 5, detection_on=True)
    device(e, 5, detection_on=False)
    device(e, 30)
    device(e, 90)
    device(e, 400)
    states = [a["state"] for a in activity(client, user, elderly)]
    assert states == ["never_seen", "watching", "idle", "recording", "not_responding", "offline"]


def test_recording_is_marked_as_estimated(client, user, elderly):
    device(elderly["id"], 30)
    (a,) = activity(client, user, elderly)
    assert a["state"] == "recording" and a["estimated"] is True
    assert "estimated" in a["note"].lower()


def test_a_receiving_walk_means_uploading(client, user, elderly):
    d = device(elderly["id"], 20)
    db.session.add(MonitoringSession(elderly_id=elderly["id"], device_id=d.id, origin="device", status="receiving",
                                     captured_at=utcnow() - timedelta(seconds=40)))
    db.session.commit()
    (a,) = activity(client, user, elderly)
    assert a["state"] == "uploading" and a["estimated"] is False


def test_the_live_picture_is_its_own_state(client, user, elderly):
    d = device(elderly["id"], 3)
    d.preview_until = utcnow() + timedelta(seconds=10)
    db.session.commit()
    assert activity(client, user, elderly)[0]["state"] == "live_picture"


def test_live_frames_arriving_mean_recording_measured_not_estimated(client, user, elderly):
    device(elderly["id"], 1, live_s_ago=1)
    (a,) = activity(client, user, elderly)
    assert a["state"] == "recording" and a["estimated"] is False


def test_live_frames_during_an_upload_mean_uploading(client, user, elderly):
    d = device(elderly["id"], 1, live_s_ago=1)
    db.session.add(MonitoringSession(elderly_id=elderly["id"], device_id=d.id, origin="device", status="receiving",
                                     captured_at=utcnow() - timedelta(seconds=20)))
    db.session.commit()
    assert activity(client, user, elderly)[0]["state"] == "uploading"


def test_after_the_live_frames_stop_the_camera_is_watching_again(client, user, elderly):
    device(elderly["id"], 4, live_s_ago=60)
    assert activity(client, user, elderly)[0]["state"] == "watching"


def test_a_silence_is_not_a_recording_for_a_camera_that_sends_live_frames(client, user, elderly):
    device(elderly["id"], 30, live_s_ago=600)
    assert activity(client, user, elderly)[0]["state"] == "not_responding"


def test_never_recording_while_watching_for_walks_is_off(client, user, elderly):
    device(elderly["id"], 30, detection_on=False)
    assert activity(client, user, elderly)[0]["state"] != "recording"


def test_a_live_frame_is_remembered_as_the_recording_sign(client, user, elderly):
    r = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Corridor"}, headers=user["h"])
    key = r.get_json()["data"]["device_key"]
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 200 + b"\xff\xd9"
    sent = client.post("/api/v1/device/live-frame", data=jpeg, headers={"X-Device-Key": key, "Content-Type": "image/jpeg"})
    assert sent.status_code == 202
    (a,) = activity(client, user, elderly)
    assert a["state"] == "recording" and a["estimated"] is False
