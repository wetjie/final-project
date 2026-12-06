"""Push notifications through Firebase Cloud Messaging (PUSH_PROVIDER=fcm). No request leaves the test: the FCM HTTP
calls go to a fake session and the service account is a fake file with fake credentials."""
from __future__ import annotations

import json

import pytest

from app.config import ConfigError, load_config
from app.extensions import db
from app.models import FamilyMember, PushToken
from app.push_fcm import SEND_URL, FcmSender
from conftest import auth, register
from test_alerts import final_day, notes

TOKEN = "phone-token-" + "x" * 140          # FCM registration tokens are long opaque strings


@pytest.fixture(autouse=True)
def model_flag_alerts_on(app):
    app.config["MODEL_FLAG_ALERTS"] = "on"       # the flagged test day is the alert these tests push; default is off


# ---------------------------------------------------------------- token API

def test_register_needs_sign_in(client):
    assert client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}).status_code == 401


@pytest.mark.parametrize("body", [{}, {"token": TOKEN}, {"token": TOKEN, "platform": "windows"},
                                  {"token": "", "platform": "android"}, {"token": "x" * 513, "platform": "android"}])
def test_register_validates(client, user, body):
    r = client.post("/api/v1/me/push-token", json=body, headers=user["h"])
    assert r.status_code == 422 and r.get_json()["error"]["code"] == "validation_error"


def test_register_is_idempotent_and_moves_between_accounts(client, user):
    for _ in range(2):
        r = client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
        assert r.status_code == 200 and r.get_json()["data"] == {"registered": True, "platform": "android"}
    assert PushToken.query.count() == 1
    bob = auth(register(client, email="b@example.com", name="Bob"))
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=bob)
    row = PushToken.query.one()                                  # the same phone, now signed in as Bob
    assert row.family_member.full_name == "Bob"


def test_register_survives_a_concurrent_registration(client, user, monkeypatch):
    """Real phone, 19 Nov 2026: the app sent the same new token twice at once; both requests found no row, the second
    insert broke the unique constraint and the server answered 500. Here the lookup misses once, as in that race."""
    from app.api import auth as auth_api
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    real, calls = auth_api._find_token, []

    def miss_once(token):
        calls.append(token)
        return None if len(calls) == 1 else real(token)

    monkeypatch.setattr(auth_api, "_find_token", miss_once)
    r = client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    assert r.status_code == 200 and r.get_json()["data"] == {"registered": True, "platform": "android"}
    assert PushToken.query.count() == 1


def test_remove_only_own_token(client, user):
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    bob = auth(register(client, email="b@example.com", name="Bob"))
    r = client.delete("/api/v1/me/push-token", json={"token": TOKEN}, headers=bob)
    assert r.get_json()["data"] == {"removed": False} and PushToken.query.count() == 1
    r = client.delete("/api/v1/me/push-token", json={"token": TOKEN}, headers=user["h"])
    assert r.get_json()["data"] == {"removed": True} and PushToken.query.count() == 0


def test_tokens_go_with_the_account(app, client, user):
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    db.session.delete(FamilyMember.query.one())
    db.session.commit()
    assert PushToken.query.count() == 0


# ---------------------------------------------------------------- sender

class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append({"url": url, "json": json, "headers": headers, "timeout": timeout})
        return self.responses.pop(0)


class FakeCredentials:
    valid, token = True, "fake-access-token"


@pytest.fixture()
def fcm(app, tmp_path):
    key = tmp_path / "service-account.json"
    key.write_text(json.dumps({"type": "service_account", "project_id": "gaitsafe-test"}), encoding="utf-8")
    app.config["PUSH_PROVIDER"] = "fcm"

    def make(*responses):
        session = FakeSession(*responses)
        app.extensions["push_sender"] = FcmSender(key, credentials=FakeCredentials(), session=session)
        return session
    yield make
    app.extensions.pop("push_sender", None)
    app.config["PUSH_PROVIDER"] = "none"


def test_push_reaches_every_registered_phone(client, user, elderly, fcm):
    for t in (TOKEN, TOKEN + "2"):
        client.post("/api/v1/me/push-token", json={"token": t, "platform": "android"}, headers=user["h"])
    session = fcm(*[FakeResponse(200, {"name": f"m{i}"}) for i in range(4)])   # the alert, then the day's result
    final_day(elderly["id"])
    n = notes("gait_pattern_flag")[0]
    assert n.push_status == "sent" and n.sent_at is not None
    calls = [c for c in session.calls if c["json"]["message"]["data"]["alert_type"] == "gait_pattern_flag"]
    assert [c["json"]["message"]["token"] for c in calls] == [TOKEN, TOKEN + "2"]
    assert session.calls[:2] == calls                            # the alert is pushed before the plain day result
    call = calls[0]
    assert call["url"] == SEND_URL.format(project="gaitsafe-test")
    assert call["headers"]["Authorization"] == "Bearer fake-access-token" and call["timeout"]
    msg = call["json"]["message"]
    assert msg["data"] == {"notification_id": n.id, "alert_type": "gait_pattern_flag", "elderly_id": elderly["id"]}
    assert msg["android"]["priority"] == "high"
    body = msg["notification"]["body"]                           # short and safe; the full text is in the app
    assert body.startswith("Grandpa's walks today were flagged") and "This is not a diagnosis." in body
    assert "stroke" not in body.lower() and "normal" not in body.lower()


def test_no_phone_means_no_device_not_retried(client, user, elderly, fcm):
    session = fcm()
    final_day(elderly["id"])
    n = notes("gait_pattern_flag")[0]
    assert n.push_status == "no_device" and session.calls == []


def test_unregistered_phone_is_forgotten(client, user, elderly, fcm):
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    fcm(FakeResponse(404, {"error": {"status": "NOT_FOUND", "details": [
        {"@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError", "errorCode": "UNREGISTERED"}]}}))
    final_day(elderly["id"])
    assert notes("gait_pattern_flag")[0].push_status == "no_device" and PushToken.query.count() == 0


def test_server_error_is_retried_and_keeps_the_token(client, user, elderly, fcm):
    from app.alerts import retry_pushes
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    # the alert fails, the plain day result goes, then the alert's retry goes
    fcm(FakeResponse(503, {"error": {"status": "UNAVAILABLE"}}), FakeResponse(200, {"name": "m0"}),
        FakeResponse(200, {"name": "m1"}))
    final_day(elderly["id"])
    n = notes("gait_pattern_flag")[0]
    assert n.push_status == "failed" and PushToken.query.count() == 1
    retry_pushes()
    assert n.push_status == "sent" and n.push_attempts == 2


def test_muted_member_gets_no_push(client, user, elderly, fcm):
    client.post("/api/v1/me/push-token", json={"token": TOKEN, "platform": "android"}, headers=user["h"])
    client.put("/api/v1/me/settings", json={"notification_enabled": False}, headers=user["h"])
    session = fcm()
    final_day(elderly["id"])
    assert notes("gait_pattern_flag")[0].push_status == "muted" and session.calls == []


@pytest.mark.parametrize("alert_type", ["gait_change", "sway_change", "gait_pattern_flag", "device_offline", "device_online",
                                        "day_result", "possible_fall", "new"])
def test_push_texts_never_diagnose_and_mark_simulated(app, tmp_path, alert_type):
    from types import SimpleNamespace as S
    key = tmp_path / "k.json"
    key.write_text(json.dumps({"project_id": "p"}), encoding="utf-8")
    sender = FcmSender(key, credentials=FakeCredentials(), session=FakeSession())
    with app.app_context():
        for simulated in (False, True):
            n = S(id="n1", alert_type=alert_type, elderly_id=None, is_simulated=simulated, message="x " * 500)
            note = sender.message(n, "t")["message"]["notification"]
            assert len(note["body"]) <= 240 and "stroke" not in note["body"].lower()
            assert "normal" not in note["body"].lower() and "x x" not in note["body"]   # not the in-app text
            assert note["body"].startswith("[Simulated] ") == simulated
            if alert_type not in ("device_offline", "device_online"):   # camera notes name no one, as before
                assert "Your family member" in note["body"] or "Open GaitSafe AI" in note["body"]
            if alert_type == "new":
                assert note["title"] == "GaitSafe AI"


# ---------------------------------------------------------------- configuration

def test_fcm_needs_the_service_account_file(tmp_path, monkeypatch):
    monkeypatch.setenv("PUSH_PROVIDER", "fcm")
    monkeypatch.setenv("FCM_SERVICE_ACCOUNT_FILE", str(tmp_path / "missing.json"))
    with pytest.raises(ConfigError, match="FCM_SERVICE_ACCOUNT_FILE"):
        load_config(str(tmp_path), {"APP_ENV": "test"})


def test_a_day_without_a_result_is_never_called_ready(app, tmp_path):
    """docs/m8-protocol.md `day_result` (not assessed): the short text must not say the check is ready."""
    from types import SimpleNamespace as S
    key = tmp_path / "k.json"
    key.write_text(json.dumps({"project_id": "p"}), encoding="utf-8")
    sender = FcmSender(key, credentials=FakeCredentials(), session=FakeSession())
    with app.app_context():
        for lang, word in (("en", "No walking check"), ("zh", "没有步态检查结果")):
            n = S(id="n1", alert_type="day_result", elderly_id=None, is_simulated=False, message="x",
                  details={"outcome": "not_assessed"})
            body = sender.message(n, "t", lang)["message"]["notification"]["body"]
            assert word in body and "ready" not in body and "已出" not in body
