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
# Per language (the member's setting, docs/language-protocol.md).
TITLES = {
    "en": {
        "gait_change": "Walking change noticed",
        "sway_change": "Unusual side-to-side movement",
        "gait_pattern_flag": "Walking pattern flagged",
        "device_offline": "Camera offline",
        "device_online": "Camera back on",
        "day_result": "Daily walking check",
        "possible_fall": "Possible fall - check now",
        "fall_video_ready": "Fall video ready",
    },
    "zh": {
        "gait_change": "步行有变化",
        "sway_change": "左右摇晃比平时多",
        "gait_pattern_flag": "步态被标记，请留意",
        "device_offline": "摄像头离线",
        "device_online": "摄像头已恢复",
        "day_result": "每日步态检查",
        "possible_fall": "可能跌倒，请马上查看",
        "fall_video_ready": "跌倒录像可以查看了",
    },
}
# The phone shows a short, self-contained text; the full message (with its context and advice) is in the app.
# Cutting the full message could drop "This is not a diagnosis", so it is never truncated into the push.
NOT_DIAGNOSIS = {"en": "This is not a diagnosis.", "zh": "这不是诊断。"}
OPEN_APP = {"en": " Open GaitSafe AI for details.", "zh": "打开 GaitSafe AI 查看详情。"}
BODIES = {
    "en": {
        "gait_change": "{name} walked differently from usual.{open}",
        "sway_change": "{name} swayed more than usual on a walk.{open}",
        "gait_pattern_flag": "{name}'s walks today were flagged for a closer look. {nd}{open}",
        "device_offline": "A camera is offline. Walks are not being watched.",
        "device_online": "A camera is back online.",
        "day_result": "{name}'s daily walking check is ready.{open}",
        "day_result_none": "No walking check for {name} yesterday.{open}",
        "day_result_different": "{name} walked differently from usual yesterday.{open}",
        "fall_video_ready": "The video of {name}'s possible fall is ready.{open}",
        "possible_fall": "Possible fall: check on {name} now.{open}",
    },
    "zh": {
        "gait_change": "{name}走路和平时不一样。{open}",
        "sway_change": "{name}一次行走中左右摇晃比平时明显。{open}",
        "gait_pattern_flag": "{name}今天的行走被标记，需要多留意。{nd}{open}",
        "device_offline": "有一个摄像头离线，暂时看不到行走。",
        "device_online": "有一个摄像头已恢复连接。",
        "day_result": "{name}的每日步态检查结果已出。{open}",
        "day_result_none": "{name}昨天没有步态检查结果。{open}",
        "day_result_different": "{name}昨天走路和平时不一样。{open}",
        "fall_video_ready": "{name}可能跌倒的录像已可查看。{open}",
        "possible_fall": "可能跌倒：请马上联系或去看看{name}。{open}",
    },
}
DEFAULT_BODY = {"en": "New alert for {name}.{open}", "zh": "{name}有新的提醒。{open}"}
SOMEONE = {"en": "Your family member", "zh": "您的家人"}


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

    def message(self, n, token: str, lang: str = "en") -> dict:
        from .alert_texts import LANGUAGES, SIMULATED
        from .models import ElderlyUser
        lang = lang if lang in LANGUAGES else "en"
        person = db.session.get(ElderlyUser, n.elderly_id) if n.elderly_id else None
        name = person.full_name if person is not None else SOMEONE[lang]
        kind = n.alert_type
        if kind == "day_result":                # a day with no result is never "is ready"; a yellow day says so
            outcome = (getattr(n, "details", None) or {}).get("outcome")
            kind = {"not_assessed": "day_result_none", "different": "day_result_different"}.get(outcome, kind)
        template = BODIES[lang].get(kind, DEFAULT_BODY[lang])
        body = (SIMULATED[lang] if n.is_simulated else "") + template.format(
            name=name, nd=NOT_DIAGNOSIS[lang], open=OPEN_APP[lang])
        body = body if len(body) <= BODY_MAX else body[:BODY_MAX - 1].rstrip() + "…"
        return {"message": {
            "token": token,
            "notification": {"title": TITLES[lang].get(n.alert_type, "GaitSafe AI"), "body": body},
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
        from .alert_texts import language
        lang = language(member)
        for row in tokens:
            r = self.session.post(url, json=self.message(n, row.token, lang), headers=headers, timeout=self.timeout_s)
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
