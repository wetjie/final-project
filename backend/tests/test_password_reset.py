"""Forgot password by email (docs/app-issues.md U86, 19 Dec 2026).

A family member asks for a 6-digit code, which is emailed to the account's address (Azure Communication Services in
production). The code works once, for 15 minutes, and for at most 5 tries; only a keyed hash of it is stored. The
reply to "send me a code" is the same whether the email has an account or not, so accounts cannot be probed. A
successful reset signs out every phone of the account."""
import base64
import hashlib
import hmac
import json
import re
from datetime import timedelta

import pytest

from conftest import auth, register

REQUEST = "/api/v1/auth/password-reset/request"
CONFIRM = "/api/v1/auth/password-reset/confirm"
LOGIN = "/api/v1/auth/login"


@pytest.fixture()
def outbox(app, monkeypatch):
    """Emails the app sends, captured instead of delivered."""
    sent = []
    app.config["EMAIL_PROVIDER"] = "log"
    monkeypatch.setattr("app.api.auth.send_email", lambda to, subject, text: sent.append((to, subject, text)))
    return sent


def code_of(mail) -> str:
    found = re.findall(r"\b\d{6}\b", mail[2])
    assert len(found) == 1, mail[2]
    return found[0]


def login_status(client, password):
    return client.post(LOGIN, json={"email": "a@example.com", "password": password}).status_code


def test_a_code_is_emailed_and_resets_the_password(client, outbox):
    old = register(client)
    r = client.post(REQUEST, json={"email": "A@Example.com"})
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["data"] == {"sent": True}
    assert len(outbox) == 1 and outbox[0][0] == "a@example.com"
    code = code_of(outbox[0])
    assert code not in json.dumps(r.get_json())

    r = client.post(CONFIRM, json={"email": "a@example.com", "code": code, "new_password": "brand-new-pass"})
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["data"] == {"reset": True}
    assert login_status(client, "correct-horse") == 401
    assert login_status(client, "brand-new-pass") == 200
    # every phone signed in before must sign in again
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old["tokens"]["refresh_token"]}).status_code == 401
    # the code works once
    again = client.post(CONFIRM, json={"email": "a@example.com", "code": code, "new_password": "another-pass-1"})
    assert again.status_code == 400
    assert login_status(client, "brand-new-pass") == 200


def test_only_a_keyed_hash_of_the_code_is_stored(app, client, outbox):
    from app.models import PasswordReset
    register(client)
    client.post(REQUEST, json={"email": "a@example.com"})
    code = code_of(outbox[0])
    row = PasswordReset.query.one()
    assert code not in row.code_hash
    assert row.code_hash != hashlib.sha256(code.encode()).hexdigest()     # not guessable from the 1e6 codes alone


def test_an_unknown_email_gets_the_same_reply_and_no_email(client, outbox):
    register(client)
    known = client.post(REQUEST, json={"email": "a@example.com"})
    unknown = client.post(REQUEST, json={"email": "nobody@example.com"})
    assert unknown.status_code == known.status_code == 200
    assert unknown.get_json()["data"] == known.get_json()["data"]
    assert [m[0] for m in outbox] == ["a@example.com"]


def test_a_disabled_account_gets_no_email(app, client, outbox):
    from app.extensions import db
    from app.models import Account
    register(client)
    Account.query.one().status = "disabled"
    db.session.commit()
    assert client.post(REQUEST, json={"email": "a@example.com"}).status_code == 200
    assert outbox == []


def test_a_wrong_code_counts_and_five_wrong_tries_end_the_code(client, outbox):
    register(client)
    client.post(REQUEST, json={"email": "a@example.com"})
    code = code_of(outbox[0])
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        r = client.post(CONFIRM, json={"email": "a@example.com", "code": wrong, "new_password": "brand-new-pass"})
        assert r.status_code == 400
        assert r.get_json()["error"]["code"] == "bad_request"
    r = client.post(CONFIRM, json={"email": "a@example.com", "code": code, "new_password": "brand-new-pass"})
    assert r.status_code == 400
    assert login_status(client, "correct-horse") == 200


def test_an_expired_code_does_not_work(app, client, outbox):
    from app.extensions import db
    from app.models import PasswordReset, utcnow
    register(client)
    client.post(REQUEST, json={"email": "a@example.com"})
    PasswordReset.query.one().expires_at = utcnow() - timedelta(seconds=1)
    db.session.commit()
    r = client.post(CONFIRM, json={"email": "a@example.com", "code": code_of(outbox[0]), "new_password": "brand-new-pass"})
    assert r.status_code == 400
    assert login_status(client, "correct-horse") == 200


def test_a_code_lasts_15_minutes(app, client, outbox):
    from app.models import PasswordReset
    register(client)
    client.post(REQUEST, json={"email": "a@example.com"})
    row = PasswordReset.query.one()
    assert timedelta(minutes=14, seconds=50) < row.expires_at - row.created_at <= timedelta(minutes=15)


def test_a_new_code_replaces_the_old_one(app, client, outbox):
    from app.extensions import db
    from app.models import PasswordReset, utcnow
    register(client)
    client.post(REQUEST, json={"email": "a@example.com"})
    first = code_of(outbox[0])
    PasswordReset.query.one().created_at = utcnow() - timedelta(minutes=2)    # past the resend wait
    db.session.commit()
    client.post(REQUEST, json={"email": "a@example.com"})
    assert len(outbox) == 2
    second = code_of(outbox[1])
    if first != second:
        r = client.post(CONFIRM, json={"email": "a@example.com", "code": first, "new_password": "brand-new-pass"})
        assert r.status_code == 400
    r = client.post(CONFIRM, json={"email": "a@example.com", "code": second, "new_password": "brand-new-pass"})
    assert r.status_code == 200


def test_asking_again_within_a_minute_sends_nothing_new(client, outbox):
    register(client)
    first = client.post(REQUEST, json={"email": "a@example.com"})
    second = client.post(REQUEST, json={"email": "a@example.com"})
    assert first.status_code == second.status_code == 200
    assert second.get_json()["data"] == first.get_json()["data"]
    assert len(outbox) == 1


def test_inputs_are_checked(client, outbox):
    register(client)
    assert client.post(REQUEST, json={"email": "not-an-email"}).status_code == 422
    assert client.post(REQUEST, json={}).status_code == 422
    client.post(REQUEST, json={"email": "a@example.com"})
    code = code_of(outbox[0])
    short = client.post(CONFIRM, json={"email": "a@example.com", "code": code, "new_password": "short"})
    assert short.status_code == 422
    for bad in ("12345", "1234567", "abcdef"):
        r = client.post(CONFIRM, json={"email": "a@example.com", "code": bad, "new_password": "brand-new-pass"})
        assert r.status_code == 422, bad
    # none of these used up a try: the right code still works
    r = client.post(CONFIRM, json={"email": "a@example.com", "code": code, "new_password": "brand-new-pass"})
    assert r.status_code == 200


def test_confirm_for_an_unknown_email_says_the_same_as_a_wrong_code(client, outbox):
    register(client)
    r = client.post(CONFIRM, json={"email": "nobody@example.com", "code": "123456", "new_password": "brand-new-pass"})
    assert r.status_code == 400
    client.post(REQUEST, json={"email": "a@example.com"})
    code = code_of(outbox[0])
    wrong = "000000" if code != "000000" else "111111"
    w = client.post(CONFIRM, json={"email": "a@example.com", "code": wrong, "new_password": "brand-new-pass"})
    assert w.get_json()["error"] == r.get_json()["error"]


def test_the_email_follows_the_members_language(client, outbox):
    data = register(client)
    client.put("/api/v1/me/settings", json={"language": "zh"}, headers=auth(data))
    client.post(REQUEST, json={"email": "a@example.com"})
    _, subject, text = outbox[0]
    assert "重设密码" in subject
    assert "15 分钟" in text
    code_of(outbox[0])


def test_the_email_in_english(client, outbox):
    register(client)
    client.post(REQUEST, json={"email": "a@example.com"})
    _, subject, text = outbox[0]
    assert subject == "GaitSafe AI password reset code"
    assert "15 minutes" in text and "ignore this email" in text


def test_without_an_email_service_the_app_is_told_plainly(app, client):
    from app.models import PasswordReset
    register(client)
    app.config["EMAIL_PROVIDER"] = "none"
    for email in ("a@example.com", "nobody@example.com"):          # the same for both, so nothing is revealed
        r = client.post(REQUEST, json={"email": email})
        assert r.status_code == 503
        assert r.get_json()["error"]["code"] == "email_unavailable"
    assert PasswordReset.query.count() == 0


def test_a_failed_send_is_reported_and_leaves_no_working_code(app, client, monkeypatch):
    from app.mailer import EmailUnavailable
    from app.models import PasswordReset
    register(client)
    app.config["EMAIL_PROVIDER"] = "log"

    def boom(to, subject, text):
        raise EmailUnavailable("service said 429")
    monkeypatch.setattr("app.api.auth.send_email", boom)
    r = client.post(REQUEST, json={"email": "a@example.com"})
    assert r.status_code == 503
    assert r.get_json()["error"]["code"] == "email_unavailable"
    assert PasswordReset.query.count() == 0


# --- the Azure Communication Services sender ---------------------------------------------------------------------

KEY = base64.b64encode(b"k" * 32).decode()
CONN = f"endpoint=https://demo-acs.asiapacific.communication.azure.com/;accesskey={KEY}"


class FakeResponse:
    def __init__(self, status):
        self.status_code = status
        self.text = "{}"


def test_acs_sender_signs_the_request_with_the_access_key(app, monkeypatch):
    from app import mailer
    app.config.update(EMAIL_PROVIDER="acs", ACS_CONNECTION_STRING=CONN, EMAIL_SENDER="DoNotReply@x.azurecomm.net")
    seen = {}

    def post(url, data, headers, timeout):
        seen.update(url=url, data=data, headers=headers, timeout=timeout)
        return FakeResponse(202)
    monkeypatch.setattr(mailer.requests, "post", post)
    mailer.send_email("a@example.com", "Subject", "Body 123456")

    assert seen["url"] == "https://demo-acs.asiapacific.communication.azure.com/emails:send?api-version=2023-03-31"
    body = json.loads(seen["data"])
    assert body["senderAddress"] == "DoNotReply@x.azurecomm.net"
    assert body["recipients"]["to"] == [{"address": "a@example.com"}]
    assert body["content"] == {"subject": "Subject", "plainText": "Body 123456"}
    h = seen["headers"]
    digest = base64.b64encode(hashlib.sha256(seen["data"]).digest()).decode()
    assert h["x-ms-content-sha256"] == digest
    to_sign = (f"POST\n/emails:send?api-version=2023-03-31\n"
               f"{h['x-ms-date']};demo-acs.asiapacific.communication.azure.com;{digest}")
    sig = base64.b64encode(hmac.new(base64.b64decode(KEY), to_sign.encode(), hashlib.sha256).digest()).decode()
    assert h["Authorization"] == f"HMAC-SHA256 SignedHeaders=x-ms-date;host;x-ms-content-sha256&Signature={sig}"
    assert KEY not in json.dumps(h) and KEY not in seen["data"].decode()
    assert seen["timeout"] <= 20


@pytest.mark.parametrize("status", [400, 401, 429, 500])
def test_acs_sender_raises_when_the_service_refuses(app, monkeypatch, status):
    from app import mailer
    app.config.update(EMAIL_PROVIDER="acs", ACS_CONNECTION_STRING=CONN, EMAIL_SENDER="DoNotReply@x.azurecomm.net")
    monkeypatch.setattr(mailer.requests, "post", lambda *a, **k: FakeResponse(status))
    with pytest.raises(mailer.EmailUnavailable):
        mailer.send_email("a@example.com", "Subject", "Body")


def test_acs_sender_raises_when_the_network_fails(app, monkeypatch):
    from app import mailer
    app.config.update(EMAIL_PROVIDER="acs", ACS_CONNECTION_STRING=CONN, EMAIL_SENDER="DoNotReply@x.azurecomm.net")

    def post(*a, **k):
        raise mailer.requests.ConnectionError("down")
    monkeypatch.setattr(mailer.requests, "post", post)
    with pytest.raises(mailer.EmailUnavailable):
        mailer.send_email("a@example.com", "Subject", "Body")


def test_config_needs_the_connection_string_and_sender_for_acs(monkeypatch, tmp_path):
    from app.config import ConfigError, load_config
    monkeypatch.setenv("EMAIL_PROVIDER", "acs")
    monkeypatch.delenv("ACS_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("EMAIL_SENDER", raising=False)
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})
    monkeypatch.setenv("ACS_CONNECTION_STRING", CONN)
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})
    monkeypatch.setenv("EMAIL_SENDER", "DoNotReply@x.azurecomm.net")
    assert load_config(tmp_path, {"APP_ENV": "test"})["EMAIL_PROVIDER"] == "acs"
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})
