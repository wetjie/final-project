"""docs/app-issues.md U48 (29 Nov 2026): the app's switches for each kind of alert changed nothing on the server.
Each family member can now turn off the push for sway, walking-change and camera alerts; the inbox entry stays.
The settings also report the server's real camera-offline time and recording retention (U41)."""
from __future__ import annotations

import pytest

from app.alerts import check_devices
from test_alerts import final_day, make_device, notes


@pytest.fixture(autouse=True)
def model_alerts_on(app):
    app.config["MODEL_FLAG_ALERTS"] = "on"         # the day flag's own alert, as in test_alerts


def settings(client, user):
    return client.get("/api/v1/me/settings", headers=user["h"]).get_json()["data"]


def test_every_kind_is_on_by_default_and_the_server_says_its_real_times(app, client, user):
    s = settings(client, user)
    assert s["alert_sway"] is True and s["alert_walking"] is True and s["alert_camera"] is True
    assert s["camera_offline_after_s"] == app.config["DEVICE_OFFLINE_AFTER_S"]
    assert s["recording_retention_hours"] == app.config["FRAME_RETENTION_HOURS"]


def test_a_kind_turned_off_is_not_pushed_but_stays_in_the_inbox(client, user, elderly):
    r = client.put("/api/v1/me/settings", json={"alert_camera": False}, headers=user["h"])
    assert r.status_code == 200 and r.get_json()["data"]["alert_camera"] is False
    make_device(elderly["id"], 3600)
    check_devices()
    off = notes("device_offline")
    assert len(off) == 1 and off[0].push_status == "muted"


def test_other_kinds_still_push(client, user, elderly):
    client.put("/api/v1/me/settings", json={"alert_camera": False}, headers=user["h"])
    final_day(elderly["id"])
    assert notes("gait_pattern_flag")[0].push_status != "muted"


def test_walking_switch_covers_the_day_flag(client, user, elderly):
    client.put("/api/v1/me/settings", json={"alert_walking": False}, headers=user["h"])
    final_day(elderly["id"])
    assert notes("gait_pattern_flag")[0].push_status == "muted"


def test_settings_are_validated_and_kept(client, user):
    assert client.put("/api/v1/me/settings", json={"alert_sway": "yes"}, headers=user["h"]).status_code == 422
    client.put("/api/v1/me/settings", json={"alert_sway": False}, headers=user["h"])
    client.put("/api/v1/me/settings", json={"language": "zh"}, headers=user["h"])
    s = settings(client, user)
    assert s["alert_sway"] is False and s["language"] == "zh"
