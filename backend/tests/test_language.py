"""Chinese language for alerts and push notifications (docs/language-protocol.md, LG-02, LG-05, LG-06)."""
from __future__ import annotations

import json

import pytest

from app.alert_texts import TEXTS, render
from app.push_fcm import FcmSender
from conftest import auth, register
from test_alerts import BASE, baseline_days, final_day, make_device, notes, walk
from test_push import TOKEN, FakeCredentials, FakeResponse, FakeSession

SETTINGS = "/api/v1/me/settings"
# words the Chinese texts must never use: "normal", "diagnosed as", "stroke risk", "predict"
BANNED_ZH = ("正常", "诊断为", "中风风险", "预测")


@pytest.fixture(autouse=True)
def model_flag_alerts_on(app):
    app.config["MODEL_FLAG_ALERTS"] = "on"


def chinese(client, headers):
    r = client.put(SETTINGS, json={"language": "zh"}, headers=headers)
    assert r.status_code == 200, r.get_json()


# ---------------------------------------------------------------- the setting (LG-02)

def test_language_defaults_to_english_and_can_be_changed(client, user):
    assert client.get(SETTINGS, headers=user["h"]).get_json()["data"]["language"] == "en"
    chinese(client, user["h"])
    data = client.get(SETTINGS, headers=user["h"]).get_json()["data"]
    assert {k: data[k] for k in ("notification_enabled", "language")} == {"notification_enabled": True, "language": "zh"}
    assert data["alert_sway"] is True                                   # the other settings are unchanged


def test_settings_accept_either_field_and_validate(client, user):
    r = client.put(SETTINGS, json={"notification_enabled": False}, headers=user["h"])
    data = r.get_json()["data"]          # plus the alert kinds and server facts since 29 Nov (app-issues U41, U48)
    assert {k: data[k] for k in ("notification_enabled", "language")} == {"notification_enabled": False, "language": "en"}
    assert {"alert_sway", "alert_walking", "alert_camera", "camera_offline_after_s"} <= set(data)
    for body in ({"language": "fr"}, {"language": ""}, {}):
        r = client.put(SETTINGS, json=body, headers=user["h"])
        assert r.status_code == 422 and r.get_json()["error"]["code"] == "validation_error"


# ---------------------------------------------------------------- alerts in each member's language (LG-05)

def test_each_member_gets_the_alert_in_their_language(client, user, elderly):
    bob = auth(register(client, email="b@example.com", name="Bob"))
    client.post(f"/api/v1/elderly/{elderly['id']}/members", json={"email": "b@example.com"}, headers=user["h"])
    chinese(client, bob)
    final_day(elderly["id"])
    from app.extensions import db
    from app.models import FamilyMember
    by_member = {db.session.get(FamilyMember, n.family_member_id).full_name: n.message
                 for n in notes("gait_pattern_flag")}
    assert len(by_member) == 2
    zh = by_member["Bob"]
    en = next(m for name, m in by_member.items() if name != "Bob")
    assert "not a diagnosis" in en and "这不是诊断" not in en
    assert "Grandpa" in zh and "这不是诊断。" in zh and "999" in zh
    assert not any(w in zh for w in BANNED_ZH)


def test_cadence_and_device_alerts_in_chinese(client, user, elderly):
    chinese(client, user["h"])
    baseline_days(elderly["id"], BASE)
    walk(elderly["id"], cadence=90.0)
    change = notes("gait_change")[0].message
    assert "走路比平时慢" in change and "每分钟 90 步" in change
    make_device(elderly["id"], 3600)
    from app.alerts import check_devices
    check_devices()
    off = notes("device_offline")[0].message
    assert "Corridor" in off and "摄像头" in off


def test_simulated_alerts_are_marked_in_chinese(client, user, elderly):
    chinese(client, user["h"])
    final_day(elderly["id"], simulated=True)
    assert notes("gait_pattern_flag")[0].message.startswith("[模拟] ")


@pytest.mark.parametrize("kind", sorted(TEXTS))
def test_every_alert_text_has_both_languages_and_the_safety_lines(kind):
    v = {"name": "Grandpa", "today": 90, "cycles": 12, "mean": 100, "sd": 1.3, "days": 7, "time": "19 Nov 10:00",
         "score": 4.2, "limit": 3.1, "walks": 9, "date": "19 Nov", "view": "front", "value": 1.31, "strides": 14,
         "flag_days": 2, "window": 7, "camera": "Corridor", "at": 4, "recordings": 3, "usable": 1,
         "reason": "too_dark"}
    en, zh = render(kind, "en", **v), render(kind, "zh", **v)
    assert en != zh and "Grandpa" in zh
    assert ("This is not a diagnosis." in en) == ("这不是诊断。" in zh)
    assert ("999" in en) == ("999" in zh)
    assert "normal" not in en.lower() and not any(w in zh for w in BANNED_ZH)


# ---------------------------------------------------------------- push in each member's language (LG-05, LG-06)

def test_push_is_sent_in_the_members_language(app, client, user, elderly, tmp_path):
    key = tmp_path / "k.json"
    key.write_text(json.dumps({"project_id": "p"}), encoding="utf-8")
    session = FakeSession(FakeResponse(200, {"name": "m1"}), FakeResponse(200, {"name": "m2"}))
    app.config["PUSH_PROVIDER"] = "fcm"
    app.extensions["push_sender"] = FcmSender(key, credentials=FakeCredentials(), session=session)
    try:
        client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
        chinese(client, user["h"])
        final_day(elderly["id"], simulated=True)
        note = session.calls[0]["json"]["message"]["notification"]
        assert note["title"] == "步态被标记，请留意"
        assert note["body"].startswith("[模拟] ") and "这不是诊断。" in note["body"] and "Grandpa" in note["body"]
        assert len(note["body"]) <= 240 and not any(w in note["body"] for w in BANNED_ZH)
        assert "中风" not in note["body"]                       # the push never mentions stroke (as in English)
    finally:
        app.extensions.pop("push_sender", None)
        app.config["PUSH_PROVIDER"] = "none"
