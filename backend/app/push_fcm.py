"""Push notifications through Firebase Cloud Messaging, HTTP v1 API (PUSH_PROVIDER=fcm).

The backend signs in with a Firebase service account (FCM_SERVICE_ACCOUNT_FILE, a git-ignored JSON file) via
google-auth (Apache-2.0) and sends one message per registered phone of the family member:
https://firebase.google.com/docs/cloud-messaging/send-message (POST .../v1/projects/<id>/messages:send).

The in-app inbox entry exists whatever happens here (app.alerts._push). Tokens that Firebase reports as no longer
registered are deleted. Registration tokens and the service account are never logged.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import requests

from .extensions import db
from .models import PushToken

log = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
BODY_MAX = 240                      # characters shown in the phone's notification; the full text is in the app
TITLES = {
    "gait_change": "Walking change noticed",
    "sway_change": "Unusual side-to-side movement",
    "gait_pattern_flag": "Walking pattern flagged",
    "device_offline": "Camera offline",
}
# The phone shows a short, self-contained text; the full message (with its context and advice) is in the app.
# Cutting the full message could drop "This is not a diagnosis", so it is never truncated into the push.
NOT_DIAGNOSIS = "This is not a diagnosis."
BODIES = {
    "gait_change": "{name}'s walking changed from their usual range. " + NOT_DIAGNOSIS + " Open GaitSafe AI for details.",
    "sway_change": "{name} moved from side to side more than usual on a walk. " + NOT_DIAGNOSIS
                   + " Open GaitSafe AI for details.",
    "gait_pattern_flag": "{name}'s walks today were flagged for a closer look. " + NOT_DIAGNOSIS
                         + " Open GaitSafe AI for details.",
    "device_offline": "A camera stopped sending. Walks are not being monitored until it reconnects.",
}
DEFAULT_BODY = "New alert for {name}. Open GaitSafe AI for details."


class NoDevice(Exception):
    """Push is on, but the member has no phone registered (not retried)."""


class FcmSender:
    """Callable push sender: `sender(member, notification)` returns the number of phones Firebase accepted."""

    def __init__(self, service_account_file: str | Path, *, credentials=None, session=None, timeout_s: float = 10.0):
        info = json.loads(Path(service_account_file).read_text(encoding="utf-8"))
        self.project = info["project_id"]
        if credentials is None:
            from google.oauth2 import service_account
            credentials = service_account.Credentials.from_service_account_info(info, scopes=[SCOPE])
        self.credentials = credentials
        self.session = session or requests.Session()
        self.timeout_s = timeout_s

    def _access_token(self) -> str:
        if not self.credentials.valid:
            from google.auth.transport.requests import Request
            self.credentials.refresh(Request(self.session))
        return self.credentials.token

    def message(self, n, token: str) -> dict:
        from .models import ElderlyUser
        person = db.session.get(ElderlyUser, n.elderly_id) if n.elderly_id else None
        name = person.full_name if person is not None else "Your family member"
        body = ("[Simulated] " if n.is_simulated else "") + BODIES.get(n.alert_type, DEFAULT_BODY).format(name=name)
        body = body if len(body) <= BODY_MAX else body[:BODY_MAX - 1].rstrip() + "…"
        return {"message": {
            "token": token,
            "notification": {"title": TITLES.get(n.alert_type, "GaitSafe AI"), "body": body},
            "data": {"notification_id": n.id, "alert_type": n.alert_type, "elderly_id": n.elderly_id or ""},
            "android": {"priority": "high", "notification": {"channel_id": "gaitsafe_alerts"}},
        }}

    def __call__(self, member, n) -> int:
        tokens = PushToken.query.filter_by(family_member_id=member.id).all()
        if not tokens:
            raise NoDevice()
        url = SEND_URL.format(project=self.project)
        headers = {"Authorization": f"Bearer {self._access_token()}", "Content-Type": "application/json"}
        sent, gone, errors = 0, [], []
        for row in tokens:
            r = self.session.post(url, json=self.message(n, row.token), headers=headers, timeout=self.timeout_s)
            if r.status_code == 200:
                sent += 1
            elif _unregistered(r):
                gone.append(row)
            else:
                errors.append(r.status_code)
        for row in gone:                    # uninstalled app or expired token: never send to it again
            db.session.delete(row)
        log.info("FCM push %s to member %s: %d sent, %d unregistered removed, errors %s",
                 n.id, member.id, sent, len(gone), errors or "none")
        if sent:
            return sent
        if errors:
            raise RuntimeError(f"FCM rejected the push: HTTP {errors}")   # retried by the alert sweep
        raise NoDevice()


def _unregistered(r) -> bool:
    """FCM error code UNREGISTERED (HTTP 404): the app instance is no longer registered, and Firebase's error-code
    reference says to remove the token. INVALID_ARGUMENT is not treated so: the token may only be malformed."""
    if r.status_code != 404:
        return False
    try:
        err = r.json().get("error", {})
    except ValueError:
        return False
    return any(isinstance(d, dict) and d.get("errorCode") == "UNREGISTERED" for d in err.get("details", []))
