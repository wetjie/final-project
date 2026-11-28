"""Watching an alert's walk (owner, 23 Nov 2026: "当出现异常时应该可以看到视频，确认老人有没有事").
GET /recordings/<id>/burst gives the kept frames of a camera walk (PGB1) to the family only."""
from conftest import auth, register
from app.burst_format import parse
from test_device_api import device, frames, send_burst  # noqa: F401  (fixture)


def test_a_kept_walk_can_be_watched_by_the_family_only(client, app, user, elderly, device, analyzer):  # noqa: F811
    app.config["FRAME_RETENTION_HOURS"] = 24 * 365          # frames kept (the owner's dev setting)
    _, dh = device()
    sid, total = send_burst(client, dh, [frames(0, 5), frames(1000, 5)])
    assert client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total}, headers=dh).status_code == 202
    r = client.get(f"/api/v1/recordings/{sid}/burst", headers=user["h"])
    assert r.status_code == 200 and r.mimetype == "application/octet-stream"
    assert r.headers["Cache-Control"] == "no-store"
    got = parse(r.data, 10_000, 2_000_000)
    assert [ts for ts, _ in got] == [ts for ts, _ in frames(0, 5) + frames(1000, 5)]
    other = auth(register(client, email="b@example.com", name="Bob"))
    assert client.get(f"/api/v1/recordings/{sid}/burst", headers=other).status_code == 404
    assert client.get(f"/api/v1/recordings/{sid}/burst").status_code == 401


def test_a_deleted_walk_says_so(client, app, user, elderly, device, analyzer):  # noqa: F811
    app.config["FRAME_RETENTION_HOURS"] = 0                 # the default: frames deleted after analysis
    _, dh = device()
    sid, total = send_burst(client, dh, [frames(0, 5)])
    client.post(f"/api/v1/device/sessions/{sid}/finish", json={"frames": total}, headers=dh)
    r = client.get(f"/api/v1/recordings/{sid}/burst", headers=user["h"])
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "no_recording"
