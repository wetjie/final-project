"""Accounts: register, login, refresh, logout, profile and settings."""
from __future__ import annotations

from flask import g
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import Conflict, Unauthorized

from ..extensions import db
from ..models import Account, FamilyMember, PushToken, Setting, utcnow
from ..responses import ok
from ..security import find_refresh_token, hash_password, issue_tokens, require_auth, verify_password
from ..alert_texts import LANGUAGES
from ..validation import EMAIL_RE, Fields, ValidationError, json_body
from . import api_v1

PASSWORD_MIN = 8


@api_v1.post("/auth/register")
def register():
    v = (Fields(json_body())
         .string("email", required=True, max_len=254, pattern=EMAIL_RE, lower=True)
         .string("password", required=True, min_len=PASSWORD_MIN, max_len=128)
         .string("full_name", required=True)
         .string("phone_number", max_len=32)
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


@api_v1.get("/me")
@require_auth
def me():
    return ok(g.family_member.to_dict())


@api_v1.patch("/me")
@require_auth
def update_me():
    v = (Fields(json_body(), partial=True).string("full_name").string("phone_number", max_len=32)
         .string("relationship", max_len=64).done())
    if "full_name" in v and v["full_name"] is None:
        v.pop("full_name")
    for key, value in v.items():
        setattr(g.family_member, key, value)
    db.session.commit()
    return ok(g.family_member.to_dict())


@api_v1.get("/me/settings")
@require_auth
def get_settings():
    return ok(g.family_member.setting.to_dict())


@api_v1.put("/me/settings")
@require_auth
def put_settings():
    """Either setting or both; the other one is kept."""
    body = json_body()
    v = Fields(body).boolean("notification_enabled").string("language", choices=LANGUAGES).done()
    if not v:
        raise ValidationError({"body": "Send notification_enabled and/or language."})
    setting = g.family_member.setting
    if "notification_enabled" in v:
        setting.notification_enabled = v["notification_enabled"]
    if "language" in v:
        setting.language = v["language"]
    db.session.commit()
    return ok(g.family_member.setting.to_dict())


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
