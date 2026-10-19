"""Elderly profiles and devices."""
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
