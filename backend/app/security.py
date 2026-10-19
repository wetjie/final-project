"""Authentication and access control.

- Passwords: Werkzeug's generate_password_hash (scrypt by default).
- Access tokens: short-lived JWT (HS256, signed with SECRET_KEY), sent as
  "Authorization: Bearer <token>".
- Refresh tokens: random strings; only their SHA-256 hash is stored, so a
  database leak does not reveal usable tokens. Logout revokes them.
- Devices authenticate with "X-Device-Key"; only its hash is stored.
- Every elderly/record lookup goes through `elderly_for_current_user`, which
  returns 404 (not 403) when the family member is not linked, so ids of other
  families' data cannot be probed.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from functools import wraps

import jwt
from flask import current_app, g, request
from werkzeug.exceptions import NotFound, Unauthorized
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db
from .models import Account, Device, ElderlyUser, MonitoringSession, RefreshToken, utcnow

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def issue_tokens(account: Account) -> dict:
    now = utcnow()
    minutes = current_app.config["ACCESS_TOKEN_MINUTES"]
    access = jwt.encode(
        {"sub": account.id, "type": "access", "iat": now, "exp": now + timedelta(minutes=minutes)},
        current_app.config["SECRET_KEY"], algorithm=ALGORITHM,
    )
    refresh = secrets.token_urlsafe(48)
    db.session.add(RefreshToken(account_id=account.id, token_hash=sha256(refresh),
                                expires_at=now + timedelta(days=current_app.config["REFRESH_TOKEN_DAYS"])))
    return {"access_token": access, "token_type": "Bearer", "expires_in": minutes * 60, "refresh_token": refresh}


def find_refresh_token(token: str) -> RefreshToken | None:
    row = RefreshToken.query.filter_by(token_hash=sha256(token)).first()
    if row is None or row.revoked_at is not None or row.expires_at <= utcnow():
        return None
    return row


def require_auth(view):
    """Resolve the bearer token to g.account / g.family_member, or 401."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise Unauthorized("Missing bearer token.")
        try:
            claims = jwt.decode(header[7:], current_app.config["SECRET_KEY"], algorithms=[ALGORITHM])
        except jwt.ExpiredSignatureError:
            raise Unauthorized("Access token expired.")
        except jwt.InvalidTokenError:
            raise Unauthorized("Invalid access token.")
        if claims.get("type") != "access":
            raise Unauthorized("Invalid access token.")
        account = db.session.get(Account, claims.get("sub"))
        if account is None or account.status != "active" or account.family_member is None:
            raise Unauthorized("Account not available.")
        g.account = account
        g.family_member = account.family_member
        return view(*args, **kwargs)
    return wrapper


def require_device(view):
    """Resolve X-Device-Key to g.device, or 401."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        key = request.headers.get("X-Device-Key", "")
        device = Device.query.filter_by(key_hash=sha256(key)).first() if key else None
        if device is None:
            raise Unauthorized("Unknown device key.")
        g.device = device
        return view(*args, **kwargs)
    return wrapper


def elderly_for_current_user(elderly_id: str) -> ElderlyUser:
    elderly = db.session.get(ElderlyUser, elderly_id)
    if elderly is None or g.family_member not in elderly.family_members:
        raise NotFound("Elderly user not found.")
    return elderly


def session_for_current_user(session_id: str) -> MonitoringSession:
    session = db.session.get(MonitoringSession, session_id)
    if session is None or g.family_member not in session.elderly.family_members:
        raise NotFound("Recording not found.")
    return session


def new_device_key() -> str:
    return secrets.token_urlsafe(32)
