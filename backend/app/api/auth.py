"""Accounts: register, login, refresh, logout, profile and settings."""
from __future__ import annotations

from flask import current_app, g
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import Conflict, Unauthorized

from ..extensions import db
from ..models import Account, FamilyMember, PushToken, RefreshToken, Setting, utcnow
from ..responses import ok
from ..security import find_refresh_token, hash_password, issue_tokens, require_auth, verify_password
from ..alert_texts import LANGUAGES
from ..validation import EMAIL_RE, PHONE_RE, Fields, ValidationError, json_body
from . import api_v1

PASSWORD_MIN = 8


@api_v1.post("/auth/register")
def register():
    v = (Fields(json_body())
         .string("email", required=True, max_len=254, pattern=EMAIL_RE, lower=True)
         .string("password", required=True, min_len=PASSWORD_MIN, max_len=128)
         .string("full_name", required=True)
         .string("phone_number", max_len=32, pattern=PHONE_RE)
         .string("relationship", max_len=64)
         .done())
    if Account.query.filter_by(email=v["email"]).first():
        raise Conflict("An account with this email already exists.")
    account = Account(email=v["email"], password_hash=hash_password(v["password"]))
    member = FamilyMember(account=account, full_name=v["full_name"], phone_number=v.get("phone_number"),
                          relationship=v.get("relationship"))
    member.setting = Setting()
    db.session.add_all([account, member])
    db.session.flush()
    tokens = issue_tokens(account)
    db.session.commit()
    return ok({"family_member": member.to_dict(), "tokens": tokens}, status=201)


@api_v1.post("/auth/login")
def login():
    v = Fields(json_body()).string("email", required=True, max_len=254, lower=True) \
        .string("password", required=True, max_len=128).done()
    account = Account.query.filter_by(email=v["email"]).first()
    # same message for unknown email and wrong password
    if account is None or not verify_password(account.password_hash, v["password"]) or account.status != "active":
        raise Unauthorized("Email or password is incorrect.")
    tokens = issue_tokens(account)
    db.session.commit()
    return ok({"family_member": account.family_member.to_dict(), "tokens": tokens})


@api_v1.post("/auth/refresh")
def refresh():
    v = Fields(json_body()).string("refresh_token", required=True, max_len=200).done()
    row = find_refresh_token(v["refresh_token"])
    if row is None:
        raise Unauthorized("Refresh token is invalid, expired or revoked.")
    row.revoked_at = utcnow()                 # rotate: each refresh token works once
    account = db.session.get(Account, row.account_id)
    if account is None or account.status != "active":
        raise Unauthorized("Account not available.")
    tokens = issue_tokens(account)
    db.session.commit()
    return ok({"tokens": tokens})


@api_v1.post("/auth/logout")
@require_auth
def logout():
    v = Fields(json_body()).string("refresh_token", required=True, max_len=200).done()
    row = find_refresh_token(v["refresh_token"])
    if row is not None and row.account_id == g.account.id:
        row.revoked_at = utcnow()
        db.session.commit()
    return ok({"logged_out": True})


@api_v1.post("/me/password")
@require_auth
def change_password():
    """Change the password (docs/app-issues.md U49). The current one must be right; the new one follows the sign-up
    rule and is hashed the same way. Every refresh token of the account is ended, so other signed-in phones must sign
    in again; this request's access token stays valid until it expires."""
    v = (Fields(json_body())
         .string("current_password", required=True, max_len=128)
         .string("new_password", required=True, min_len=PASSWORD_MIN, max_len=128)
         .done())
    account = g.account
    if not verify_password(account.password_hash, v["current_password"]):
        raise Unauthorized("The current password is not right.")
    account.password_hash = hash_password(v["new_password"])
    now = utcnow()
    for row in RefreshToken.query.filter_by(account_id=account.id, revoked_at=None):
        row.revoked_at = now
    tokens = issue_tokens(account)                 # this phone stays signed in with new tokens
    db.session.commit()
    return ok({"changed": True, "tokens": tokens})


@api_v1.get("/me")
@require_auth
def me():
    return ok(g.family_member.to_dict())


@api_v1.patch("/me")
@require_auth
def update_me():
    v = (Fields(json_body(), partial=True).string("full_name").string("phone_number", max_len=32, pattern=PHONE_RE)
         .string("relationship", max_len=64).done())
    if "full_name" in v and v["full_name"] is None:
        v.pop("full_name")
    for key, value in v.items():
        setattr(g.family_member, key, value)
    db.session.commit()
    return ok(g.family_member.to_dict())


def _settings_out():
    """The member's settings, plus what the server really does, so the app can say it (docs/app-issues.md U41)."""
    return {**g.family_member.setting.to_dict(),
            "camera_offline_after_s": current_app.config["DEVICE_OFFLINE_AFTER_S"],
            "recording_retention_hours": current_app.config["FRAME_RETENTION_HOURS"]}


@api_v1.get("/me/settings")
@require_auth
def get_settings():
    return ok(_settings_out())


SWITCHES = ("notification_enabled", "alert_sway", "alert_walking", "alert_camera")


@api_v1.put("/me/settings")
@require_auth
def put_settings():
    """Any of the settings; the others are kept."""
    body = json_body()
    f = Fields(body)
    for name in SWITCHES:
        f = f.boolean(name)
    v = f.string("language", choices=LANGUAGES).done()
    if not v:
        raise ValidationError({"body": f"Send at least one of: {', '.join(SWITCHES)}, language."})
    setting = g.family_member.setting
    for name, value in v.items():
        setattr(setting, name, value)
    db.session.commit()
    return ok(_settings_out())


PUSH_PLATFORMS = ("android", "ios")


@api_v1.post("/me/push-token")
@require_auth
def register_push_token():
    """This phone receives the signed-in member's push notifications. A token already registered to another account
    (someone else signed in on this phone before) moves to this account."""
    v = (Fields(json_body()).string("token", required=True, max_len=512)
         .string("platform", required=True, choices=PUSH_PLATFORMS).done())
    row = _find_token(v["token"])
    if row is None:
        db.session.add(PushToken(token=v["token"], family_member=g.family_member, platform=v["platform"]))
        try:
            db.session.commit()
            return ok({"registered": True, "platform": v["platform"]})
        except IntegrityError:          # the same token registered concurrently (real phone, 19 Nov 2026)
            db.session.rollback()
            row = _find_token(v["token"])
    row.family_member, row.platform, row.updated_at = g.family_member, v["platform"], utcnow()
    db.session.commit()
    return ok({"registered": True, "platform": row.platform})


def _find_token(token: str):
    return PushToken.query.filter_by(token=token).first()


@api_v1.delete("/me/push-token")
@require_auth
def remove_push_token():
    """Stop pushing to this phone (sign-out). Only the member's own token can be removed."""
    v = Fields(json_body()).string("token", required=True, max_len=512).done()
    row = PushToken.query.filter_by(token=v["token"], family_member_id=g.family_member.id).first()
    if row is not None:
        db.session.delete(row)
        db.session.commit()
    return ok({"removed": row is not None})
