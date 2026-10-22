"""Elderly profiles and devices."""
from conftest import video_upload
from app.models import Device
from app.security import sha256


def test_elderly_crud_and_validation(client, user):
    h = user["h"]
    assert client.post("/api/v1/elderly", json={"full_name": "", "age": 200, "gender": "x"}, headers=h).status_code == 422
    e = client.post("/api/v1/elderly", json={"full_name": "Grandpa", "age": 78}, headers=h).get_json()["data"]
    assert client.get("/api/v1/elderly", headers=h).get_json()["data"][0]["id"] == e["id"]
    r = client.patch(f"/api/v1/elderly/{e['id']}", json={"age": 79, "gender": "male"}, headers=h)
    assert r.get_json()["data"]["age"] == 79
    detail = client.get(f"/api/v1/elderly/{e['id']}", headers=h).get_json()["data"]
    assert detail["family_members"][0]["full_name"] == "Alice"
    assert client.delete(f"/api/v1/elderly/{e['id']}", headers=h).status_code == 200
    assert client.get(f"/api/v1/elderly/{e['id']}", headers=h).status_code == 404


def test_device_key_shown_once_and_stored_hashed(client, user, elderly):
    h = user["h"]
    r = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Hall camera"}, headers=h)
    assert r.status_code == 201
    created = r.get_json()["data"]
    key = created["device_key"]
    assert created["status"] == "never_seen" and created["last_seen_at"] is None   # no invented status
    stored = Device.query.one()
    assert stored.key_hash == sha256(key) and key not in stored.key_hash
    listed = client.get(f"/api/v1/elderly/{elderly['id']}/devices", headers=h).get_json()["data"]
    assert "device_key" not in listed[0]
    assert client.delete(f"/api/v1/elderly/{elderly['id']}/devices/{created['id']}", headers=h).status_code == 200


def test_simulated_device_needs_demo_mode(client, app, user, elderly):
    url = f"/api/v1/elderly/{elderly['id']}/devices"
    app.config["DEMO_MODE"] = False
    assert client.post(url, json={"name": "mock", "is_simulated": True}, headers=user["h"]).status_code == 403
    app.config["DEMO_MODE"] = True
    r = client.post(url, json={"name": "mock", "is_simulated": True}, headers=user["h"])
    assert r.status_code == 201 and r.get_json()["data"]["is_simulated"] is True


def test_height_and_camera_fov_reach_the_engine(client, user, elderly, analyzer):
    eid = elderly["id"]
    assert client.patch(f"/api/v1/elderly/{eid}", json={"height_cm": 90}, headers=user["h"]).status_code == 422
    r = client.patch(f"/api/v1/elderly/{eid}", json={"height_cm": 165}, headers=user["h"])
    assert r.status_code == 200 and r.get_json()["data"]["height_cm"] == 165
    up = client.post(f"/api/v1/elderly/{eid}/recordings", data={**video_upload(), "camera_vfov_deg": "200"},
                     headers=user["h"])
    assert up.status_code == 422 and "camera_vfov_deg" in up.get_json()["error"]["details"]
    up = client.post(f"/api/v1/elderly/{eid}/recordings", data={**video_upload(), "camera_vfov_deg": "48.5"},
                     headers=user["h"])
    assert up.status_code == 202 and up.get_json()["data"]["camera_vfov_deg"] == 48.5
    assert analyzer.subject.height_m == 1.65 and analyzer.subject.camera_vfov_deg == 48.5


def test_device_fov_is_used_for_its_sessions(client, user, elderly, analyzer):
    eid = elderly["id"]
    d = client.post(f"/api/v1/elderly/{eid}/devices", json={"name": "cam", "camera_vfov_deg": 41.0},
                    headers=user["h"]).get_json()["data"]
    assert d["camera_vfov_deg"] == 41.0
    r = client.patch(f"/api/v1/elderly/{eid}/devices/{d['id']}", json={"camera_vfov_deg": 43.5}, headers=user["h"])
    assert r.status_code == 200 and r.get_json()["data"]["camera_vfov_deg"] == 43.5
    assert client.patch(f"/api/v1/elderly/{eid}/devices/{d['id']}", json={"camera_vfov_deg": "x"},
                        headers=user["h"]).status_code == 422
    sid = client.post("/api/v1/device/sessions", json={}, headers={"X-Device-Key": d["device_key"]}
                      ).get_json()["data"]["session_id"]
    assert client.get(f"/api/v1/recordings/{sid}", headers=user["h"]).get_json()["data"]["camera_vfov_deg"] == 43.5


def test_no_height_or_fov_means_no_subject(client, user, elderly, analyzer):
    client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(), headers=user["h"])
    assert analyzer.subject is None
