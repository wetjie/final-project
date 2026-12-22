"""docs/app-issues.md U49 (29 Nov 2026): Change password did nothing; the server had no endpoint for it.
POST /me/password with the current and the new password; the new one is hashed as at sign-up, and every other
signed-in session (refresh token) is ended so a stolen token stops working."""
from __future__ import annotations

URL = "/api/v1/me/password"


def login(client, password, email="a@example.com"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_the_new_password_works_and_the_old_one_does_not(client, user):
    r = client.post(URL, json={"current_password": "correct-horse", "new_password": "battery-staple"}, headers=user["h"])
    assert r.status_code == 200
    assert login(client, "battery-staple").status_code == 200
    assert login(client, "correct-horse").status_code == 401


def test_a_wrong_current_password_changes_nothing(client, user):
    r = client.post(URL, json={"current_password": "wrong-one", "new_password": "battery-staple"}, headers=user["h"])
    assert r.status_code == 401 and r.get_json()["error"]["code"] == "unauthorized"
    assert login(client, "correct-horse").status_code == 200


def test_the_new_password_follows_the_sign_up_rule(client, user):
    r = client.post(URL, json={"current_password": "correct-horse", "new_password": "short"}, headers=user["h"])
    assert r.status_code == 422
    assert client.post(URL, json={"new_password": "battery-staple"}, headers=user["h"]).status_code == 422


def test_other_sessions_are_ended(client, user):
    refresh = user["data"]["tokens"]["refresh_token"]
    client.post(URL, json={"current_password": "correct-horse", "new_password": "battery-staple"}, headers=user["h"])
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401


def test_it_needs_a_signed_in_member(client):
    assert client.post(URL, json={"current_password": "a", "new_password": "battery-staple"}).status_code == 401


def test_this_phone_gets_new_tokens(client, user):
    r = client.post(URL, json={"current_password": "correct-horse", "new_password": "battery-staple"}, headers=user["h"])
    fresh = r.get_json()["data"]["tokens"]["refresh_token"]
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": fresh}).status_code == 200
