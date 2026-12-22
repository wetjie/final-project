"""Camera protocol: heartbeat / device status, chunked frame bursts, finish -> analysis."""
import os
from datetime import timedelta
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.burst_format import pack
from app.extensions import db
from app.models import Device, MonitoringSession, utcnow

_JPEG = cv2.imencode(".jpg", np.full((48, 64, 3), 120, np.uint8))[1].tobytes()


def frames(start, n, step=50):
    return [(start + i * step, _JPEG) for i in range(n)]


@pytest.fixture()
def device(client, user, elderly):
    def make(simulated=False):
        r = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Hall cam", "is_simulated": simulated},
                        headers=user["h"])
        d = r.get_json()["data"]
        return d, {"X-Device-Key": d["device_key"]}
    return make


def device_list(client, user, elderly):
    return client.get(f"/api/v1/elderly/{elderly['id']}/devices", headers=user["h"]).get_json()["data"]


def send_burst(client, dh, chunks):
    sid = client.post("/api/v1/device/sessions", json={"motion_detected": True}, headers=dh).get_json()["data"]["session_id"]
    total = 0
    for i, ch in enumerate(chunks):
        r = client.post(f"/api/v1/device/sessions/{sid}/frames?index={i}", data=pack(ch), headers=dh,
                        content_type="application/octet-stream")
        assert r.status_code == 200, r.get_json()
        total += len(ch)
    return sid, total


def test_device_key_is_required(client):
    assert client.post("/api/v1/device/heartbeat", json={}).status_code == 401
    assert client.post("/api/v1/device/heartbeat", json={}, headers={"X-Device-Key": "nope"}).status_code == 401


def test_heartbeat_sets_real_status(client, user, elderly, device):
    d, dh = device()
    assert device_list(client, user, elderly)[0]["status"] == "never_seen"
    r = client.post("/api/v1/device/heartbeat", headers=dh, json={
        "firmware_version": "0.7.0", "uptime_s": 120, "rssi_dbm": -61, "free_heap": 150000,
        "last_burst_fps": 18.7, "temperature_c": 41.5})
    assert r.status_code == 200
    listed = device_list(client, user, elderly)[0]
    assert listed["status"] == "online" and listed["firmware_version"] == "0.7.0"
    assert listed["last_heartbeat"]["last_burst_fps"] == 18.7 and listed["last_heartbeat"]["rssi_dbm"] == -61
    # no contact for longer than DEVICE_OFFLINE_AFTER_S -> offline
    row = db.session.get(Device, d["id"])
    row.last_seen_at = utcnow() - timedelta(seconds=181)
    db.session.commit()
    assert device_list(client, user, elderly)[0]["status"] == "offline"
    assert client.post("/api/v1/device/heartbeat", headers=dh, json={"rssi_dbm": "strong"}).status_code == 422
    assert client.post("/api/v1/device/heartbeat", headers=dh, json={"last_burst_fps": "fast"}).status_code == 422


def test_full_burst_is_analysed(client, user, elderly, device, analyzer, app):
    d, dh = device()
    sid, total = send_burst(client, dh, [frames(0, 20), frames(1000, 20)])
    seen = {}
    real = analyzer.__class__.__call__

    def spy(self, path, origin, subject=None):
        seen["path"], seen["origin"], seen["chunks"] = path, origin, sorted(os.listdir(path))
        return real(self, path, origin, subject)
    analyzer.__class__.__call__ = spy
    r = client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total}, headers=dh)
    assert r.status_code == 202 and r.get_json()["data"]["status"] == "done"
    assert seen["origin"] == "device" and seen["chunks"] == ["chunk_00000.pgb", "chunk_00001.pgb"]
    assert not os.path.exists(seen["path"])                        # burst deleted after analysis
    detail = client.get(f"/api/v1/recordings/{sid}", headers=user["h"]).get_json()["data"]
    assert detail["origin"] == "device" and detail["video"]["frame_count"] == 40
    assert detail["video"]["video_format"] == "jpeg_burst"


def test_simulated_device_sessions_are_labelled(client, device, analyzer):
    _, dh = device(simulated=True)
    sid, total = send_burst(client, dh, [frames(0, 10)])
    r = client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total}, headers=dh)
    assert r.get_json()["data"]["origin"] == "simulated"


def test_resending_a_chunk_replaces_it(client, device, analyzer):
    _, dh = device()
    sid, _ = send_burst(client, dh, [frames(0, 10)])
    client.post(f"/api/v1/device/sessions/{sid}/frames?index=0", data=pack(frames(0, 10)), headers=dh)   # retry
    r = client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": 10}, headers=dh)
    assert r.status_code == 202


def test_finish_checks_frames_and_timestamps(client, device, analyzer):
    _, dh = device()
    sid, total = send_burst(client, dh, [frames(0, 10)])
    r = client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total + 5}, headers=dh)
    assert r.status_code == 422 and "frames" in r.get_json()["error"]["details"]
    sid2, total2 = send_burst(client, dh, [frames(1000, 5), frames(0, 5)])          # time goes backwards
    r = client.post(f"/api/v1/device/sessions/{sid2}/finish", json={"frames": total2}, headers=dh)
    assert r.status_code == 422 and "timestamps" in r.get_json()["error"]["details"]


def test_bad_chunks_are_rejected(client, device):
    _, dh = device()
    sid = client.post("/api/v1/device/sessions", json={}, headers=dh).get_json()["data"]["session_id"]
    url = f"/api/v1/device/sessions/{sid}/frames"
    assert client.post(url, data=pack(frames(0, 2)), headers=dh).status_code == 422                 # no index
    assert client.post(url + "?index=0", data=b"JUNKJUNK", headers=dh).status_code == 422           # no magic
    not_jpeg = pack([(0, b"hello")])
    r = client.post(url + "?index=0", data=not_jpeg, headers=dh)
    assert r.status_code == 422 and "JPEG" in r.get_json()["error"]["details"]["body"]
    assert client.post(url + "?index=0", data=pack(frames(0, 2))[:-10], headers=dh).status_code == 422   # truncated


def test_sessions_belong_to_their_device(client, device, analyzer):
    _, dh1 = device()
    _, dh2 = device()
    sid, total = send_burst(client, dh1, [frames(0, 5)])
    assert client.post(f"/api/v1/device/sessions/{sid}/frames?index=1", data=pack(frames(500, 5)), headers=dh2).status_code == 404
    client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total}, headers=dh1)
    r = client.post(f"/api/v1/device/sessions/{sid}/frames?index=1", data=pack(frames(500, 5)), headers=dh1)
    assert r.status_code == 409                                     # finished: no more frames


def test_unfinished_upload_expires(client, user, elderly, device, app):
    _, dh = device()
    sid, _ = send_burst(client, dh, [frames(0, 5)])
    s = db.session.get(MonitoringSession, sid)
    folder = s.video.stored_path
    s.created_at = utcnow() - timedelta(minutes=11)
    db.session.commit()
    client.post("/api/v1/device/sessions", json={}, headers=dh)     # any new session triggers the clean-up
    d = client.get(f"/api/v1/recordings/{sid}", headers=user["h"]).get_json()["data"]
    assert d["status"] == "failed" and d["error"]["code"] == "upload_incomplete"
    assert not Path(folder).exists()


def test_device_recordings_appear_for_the_family(client, user, elderly, device, analyzer):
    _, dh = device()
    sid, total = send_burst(client, dh, [frames(0, 5)])
    client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total}, headers=dh)
    listed = client.get(f"/api/v1/elderly/{elderly['id']}/recordings", headers=user["h"]).get_json()["data"]
    assert listed[0]["id"] == sid and listed[0]["origin"] == "device"


def test_heartbeat_keeps_recording_length_and_stop_reason(client, user, elderly, device):
    d, dh = device()
    r = client.post("/api/v1/device/heartbeat", json={"firmware_version": "0.8.0", "last_burst_frames": 480,
                                                      "last_burst_seconds": 41.3, "last_stop_reason": "still"},
                    headers=dh)
    assert r.status_code == 200
    hb = device_list(client, user, elderly)[0]["last_heartbeat"]
    assert hb["last_burst_seconds"] == 41.3 and hb["last_stop_reason"] == "still"
    bad = client.post("/api/v1/device/heartbeat", json={"last_burst_seconds": "long"}, headers=dh)
    assert bad.status_code == 422


def test_heartbeat_keeps_the_last_upload_outcome(client, user, elderly, device):
    """firmware/README.md "Upload resume" rule 4: where an upload stopped is visible without a USB cable."""
    d, dh = device()
    r = client.post("/api/v1/device/heartbeat", json={"firmware_version": "0.9.9",
                                                      "last_upload": "chunk 3/9 failed -11, round 2"}, headers=dh)
    assert r.status_code == 200
    hb = device_list(client, user, elderly)[0]["last_heartbeat"]
    assert hb["last_upload"] == "chunk 3/9 failed -11, round 2"
    too_long = client.post("/api/v1/device/heartbeat", json={"last_upload": "x" * 81}, headers=dh)
    assert too_long.status_code == 422


# Azure, 6 Dec 2026 22:59-23:07: every camera call waited 50 s and failed with MySQL "Lock wait timeout" on
# UPDATE devices SET last_seen_at. A request that has written to the database must not then wait on the recordings
# share (Azure Files): the row stays locked for as long as the share takes.
@pytest.fixture()
def file_io_outside_transactions(app, monkeypatch):
    from sqlalchemy import event
    from app.api import device as device_api
    state = {"pending": False, "bad": []}

    def flushed(session, ctx):
        state["pending"] = True

    def ended(session):
        state["pending"] = False

    event.listen(db.session, "after_flush", flushed)
    event.listen(db.session, "after_commit", ended)
    event.listen(db.session, "after_rollback", ended)
    real_makedirs, real_open = os.makedirs, open

    def makedirs(*a, **k):
        if state["pending"]:
            state["bad"].append("makedirs")
        return real_makedirs(*a, **k)

    def opened(path, mode="r", *a, **k):
        if "w" in mode and state["pending"]:
            state["bad"].append(f"write {Path(path).name}")
        return real_open(path, mode, *a, **k)

    monkeypatch.setattr(device_api.os, "makedirs", makedirs)
    monkeypatch.setattr(device_api, "open", opened, raising=False)
    yield state
    event.remove(db.session, "after_flush", flushed)
    event.remove(db.session, "after_commit", ended)
    event.remove(db.session, "after_rollback", ended)


def test_the_share_is_never_used_inside_a_database_write(client, device, analyzer, file_io_outside_transactions):
    _, dh = device()
    send_burst(client, dh, [frames(0, 5), frames(250, 5)])
    assert file_io_outside_transactions["bad"] == []
