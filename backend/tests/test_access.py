"""Every record is checked against the requesting family account."""
from conftest import auth, register, video_upload


def setup_two_families(client, analyzer):
    a = auth(register(client, "a@example.com"))
    b = auth(register(client, "b@example.com", name="Bob"))
    e = client.post("/api/v1/elderly", json={"full_name": "Grandma"}, headers=a).get_json()["data"]
    rec = client.post(f"/api/v1/elderly/{e['id']}/recordings", data=video_upload(), headers=a).get_json()["data"]
    dev = client.post(f"/api/v1/elderly/{e['id']}/devices", json={"name": "cam"}, headers=a).get_json()["data"]
    return a, b, e, rec, dev


def test_other_family_sees_nothing(client, analyzer):
    a, b, e, rec, dev = setup_two_families(client, analyzer)
    assert client.get("/api/v1/elderly", headers=b).get_json()["data"] == []
    for method, url in [("get", f"/api/v1/elderly/{e['id']}"), ("patch", f"/api/v1/elderly/{e['id']}"),
                        ("delete", f"/api/v1/elderly/{e['id']}"), ("get", f"/api/v1/elderly/{e['id']}/recordings"),
                        ("get", f"/api/v1/elderly/{e['id']}/devices"), ("get", f"/api/v1/elderly/{e['id']}/trends"),
                        ("get", f"/api/v1/recordings/{rec['id']}"), ("delete", f"/api/v1/recordings/{rec['id']}"),
                        ("delete", f"/api/v1/elderly/{e['id']}/devices/{dev['id']}")]:
        kwargs = {"json": {}} if method == "patch" else {}
        r = getattr(client, method)(url, headers=b, **kwargs)
        assert r.status_code == 404, (method, url, r.status_code)       # 404, not 403: ids cannot be probed
    # owner still sees everything
    assert client.get(f"/api/v1/recordings/{rec['id']}", headers=a).status_code == 200


def test_sharing_with_another_family_member(client, analyzer):
    a, b, e, rec, _ = setup_two_families(client, analyzer)
    r = client.post(f"/api/v1/elderly/{e['id']}/members", json={"email": "b@example.com"}, headers=a)
    assert r.status_code == 201
    assert client.get(f"/api/v1/recordings/{rec['id']}", headers=b).status_code == 200
    assert client.post(f"/api/v1/elderly/{e['id']}/members", json={"email": "b@example.com"}, headers=a).status_code == 409
    assert client.post(f"/api/v1/elderly/{e['id']}/members", json={"email": "z@example.com"}, headers=a).status_code == 404
