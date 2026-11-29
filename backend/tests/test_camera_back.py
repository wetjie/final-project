"""docs/app-issues.md U44 (found on the owner's phone, 29 Nov 2026): only "Camera off" alerts came, never one saying
the camera was back. A camera that was reported offline now gets one "back on" alert when it next contacts us. A
short gap that never raised "Camera off" raises nothing."""
from datetime import timedelta

from app.alerts import check_devices
from app.extensions import db
from app.models import Device, Notification, utcnow
from app.security import sha256

HEARTBEAT = "/api/v1/device/heartbeat"


def _device(eid, key, seen_s_ago):
    d = Device(elderly_id=eid, name="Corridor", key_hash=sha256(key), last_seen_at=utcnow() - timedelta(seconds=seen_s_ago))
    db.session.add(d)
    db.session.commit()
    return d


def _notes(kind):
    return Notification.query.filter_by(alert_type=kind).all()


def test_a_camera_reported_offline_says_once_that_it_is_back(client, app, user, elderly):
    _device(elderly["id"], "key-back", 3600)
    check_devices()
    assert len(_notes("device_offline")) == 1
    h = {"X-Device-Key": "key-back"}
    assert client.post(HEARTBEAT, headers=h, json={}).status_code == 200
    back = _notes("device_online")
    assert len(back) == 1
    assert "Corridor" in back[0].message and "back" in back[0].message
    assert client.post(HEARTBEAT, headers=h, json={}).status_code == 200
    assert len(_notes("device_online")) == 1


def test_a_short_gap_without_an_offline_alert_raises_nothing(client, app, user, elderly):
    _device(elderly["id"], "key-short", 60)
    check_devices()
    assert client.post(HEARTBEAT, headers={"X-Device-Key": "key-short"}, json={}).status_code == 200
    assert _notes("device_offline") == [] and _notes("device_online") == []


def test_back_on_follows_the_camera_alert_switch(app):
    from app.models import Setting
    assert Setting(notification_enabled=True, alert_camera=False).pushes("device_online") is False
    assert Setting(notification_enabled=True, alert_camera=True).pushes("device_online") is True
