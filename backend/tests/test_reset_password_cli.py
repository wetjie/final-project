"""docs/app-issues.md U45: there is no reset by email, so the app says to ask the GaitSafe AI team. This is what the
team runs: `flask --app wsgi reset-password <email>`. The new password follows the sign-up rule and is hashed like any
other; every signed-in phone of that account must sign in again."""
from conftest import register

LOGIN = "/api/v1/auth/login"


def test_reset_sets_a_new_password_and_signs_out_every_phone(app, client):
    data = register(client)
    refresh = data["tokens"]["refresh_token"]
    r = app.test_cli_runner().invoke(args=["reset-password", "a@example.com"], input="brand-new-pass\nbrand-new-pass\n")
    assert r.exit_code == 0, r.output
    assert "brand-new-pass" not in r.output
    assert client.post(LOGIN, json={"email": "a@example.com", "password": "correct-horse"}).status_code == 401
    assert client.post(LOGIN, json={"email": "a@example.com", "password": "brand-new-pass"}).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401


def test_reset_refuses_a_short_password_and_an_unknown_email(app, client):
    register(client)
    runner = app.test_cli_runner()
    short = runner.invoke(args=["reset-password", "a@example.com"], input="short\nshort\n")
    assert short.exit_code != 0
    assert client.post(LOGIN, json={"email": "a@example.com", "password": "correct-horse"}).status_code == 200
    unknown = runner.invoke(args=["reset-password", "nobody@example.com"], input="brand-new-pass\nbrand-new-pass\n")
    assert unknown.exit_code != 0
