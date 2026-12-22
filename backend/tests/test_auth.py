"""Registration, login, tokens and profile."""
from datetime import timedelta

import jwt

from app.models import Account, RefreshToken, utcnow
from conftest import auth, register


def test_register_returns_tokens_and_hides_password(client, app):
    data = register(client, email="Bob@Example.com")
    assert data["family_member"]["email"] == "bob@example.com"      # normalised
    assert set(data["tokens"]) == {"access_token", "token_type", "expires_in", "refresh_token"}
    assert "password" not in str(data).lower().replace("password_hash", "")
    account = Account.query.filter_by(email="bob@example.com").one()
    assert account.password_hash != "correct-horse" and account.password_hash.startswith("scrypt:")
    # only the hash of the refresh token is stored
    assert RefreshToken.query.one().token_hash != data["tokens"]["refresh_token"]


def test_register_validation_and_duplicates(client):
    r = client.post("/api/v1/auth/register", json={"email": "nope", "password": "short"})
    body = r.get_json()
    assert r.status_code == 422 and body["error"]["code"] == "validation_error"
    assert set(body["error"]["details"]) == {"email", "password", "full_name"}
    register(client)
    r = client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "another-pass", "full_name": "X"})
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "conflict"
    assert client.post("/api/v1/auth/register", data="not json").status_code == 422


def test_login(client):
    register(client)
    ok = client.post("/api/v1/auth/login", json={"email": "A@example.com", "password": "correct-horse"})
    assert ok.status_code == 200 and ok.get_json()["data"]["tokens"]["access_token"]
    wrong = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong-pass"})
    unknown = client.post("/api/v1/auth/login", json={"email": "z@example.com", "password": "wrong-pass"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json()["error"]["message"] == unknown.get_json()["error"]["message"]


def test_protected_routes_need_a_valid_token(client, app):
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    data = register(client)
    assert client.get("/api/v1/me", headers=auth(data)).get_json()["data"]["full_name"] == "Alice"
    expired = jwt.encode({"sub": "x", "type": "access", "exp": utcnow() - timedelta(minutes=1)},
                         app.config["SECRET_KEY"], algorithm="HS256")
    r = client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and "expired" in r.get_json()["error"]["message"]
    forged = jwt.encode({"sub": "x", "type": "access", "exp": utcnow() + timedelta(minutes=5)}, "a-different-secret-key-of-32-plus-bytes", algorithm="HS256")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_refresh_rotates_and_logout_revokes(client):
    data = register(client)
    old = data["tokens"]["refresh_token"]
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": old})
    assert r.status_code == 200
    new = r.get_json()["data"]["tokens"]
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old}).status_code == 401   # used once
    assert client.post("/api/v1/auth/logout", json={"refresh_token": new["refresh_token"]}, headers=auth(new)).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 401


def test_profile_and_settings(client, user):
    r = client.patch("/api/v1/me", json={"phone_number": "+60 12-345 6789", "relationship": "daughter"}, headers=user["h"])
    assert r.get_json()["data"]["relationship"] == "daughter"
    data = client.get("/api/v1/me/settings", headers=user["h"]).get_json()["data"]
    assert {k: data[k] for k in ("notification_enabled", "language")} == {
        "notification_enabled": True, "language": "en"}                     # docs/language-protocol.md, LG-02
    assert data["alert_sway"] and data["alert_walking"] and data["alert_camera"]   # app-issues U48
    r = client.put("/api/v1/me/settings", json={"notification_enabled": False}, headers=user["h"])
    assert r.get_json()["data"]["notification_enabled"] is False
    assert client.put("/api/v1/me/settings", json={"notification_enabled": "no"}, headers=user["h"]).status_code == 422


def test_phone_number_must_look_like_one(client, user):
    """docs/app-issues.md U65 (owner, 7 Dec 2026): sign-up took "1" as a phone number. 7 to 15 digits (ITU-T E.164
    allows at most 15), with an optional leading + and spaces, dashes or brackets; the field stays optional."""
    base = {"email": "p@example.com", "password": "correct-horse", "full_name": "P"}
    for bad in ("1", "123456", "12345678901234567", "abc1234567", "+60 12-345 678x"):
        r = client.post("/api/v1/auth/register", json={**base, "phone_number": bad})
        assert r.status_code == 422 and "phone_number" in r.get_json()["error"]["details"], bad
        r = client.patch("/api/v1/me", json={"phone_number": bad}, headers=user["h"])
        assert r.status_code == 422 and "phone_number" in r.get_json()["error"]["details"], bad
    for good in ("+60 12-345 6789", "0123456789", "(03) 1234 5678", "1234567", "123456789012345"):
        assert client.patch("/api/v1/me", json={"phone_number": good}, headers=user["h"]).status_code == 200, good
    assert client.patch("/api/v1/me", json={"phone_number": None}, headers=user["h"]).status_code == 200
    assert client.post("/api/v1/auth/register", json=base).status_code == 201
