"""Sending an email (forgot-password codes, docs/app-issues.md U86).

EMAIL_PROVIDER=acs uses Azure Communication Services Email through its REST API, signed with the resource's access key
(HMAC-SHA256), so no extra package is needed:
https://learn.microsoft.com/rest/api/communication/dataplane/email/send and
https://learn.microsoft.com/azure/communication-services/tutorials/hmac-header-tutorial
The access key, the recipient's code and the email text are never logged in this mode.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from email.utils import formatdate
from urllib.parse import urlparse

import requests
from flask import current_app

log = logging.getLogger(__name__)

API_VERSION = "2023-03-31"
TIMEOUT_S = 15


class EmailUnavailable(Exception):
    """The email could not be sent (no provider set up, or the service refused or did not answer)."""


def send_email(to: str, subject: str, text: str) -> None:
    provider = current_app.config.get("EMAIL_PROVIDER", "none")
    if provider == "acs":
        _send_acs(to, subject, text)
    elif provider == "log":
        log.info("Email (EMAIL_PROVIDER=log, development) to %s: %s\n%s", to, subject, text)
    else:
        raise EmailUnavailable("No email service is set up (EMAIL_PROVIDER=none).")


def _connection(conn: str) -> tuple[str, bytes]:
    parts = dict(p.split("=", 1) for p in conn.split(";") if "=" in p)
    try:
        return parts["endpoint"].rstrip("/"), base64.b64decode(parts["accesskey"])
    except (KeyError, ValueError) as exc:
        raise EmailUnavailable("ACS_CONNECTION_STRING is not a Communication Services connection string.") from exc


def _send_acs(to: str, subject: str, text: str) -> None:
    endpoint, key = _connection(current_app.config["ACS_CONNECTION_STRING"])
    path = f"/emails:send?api-version={API_VERSION}"
    body = json.dumps({
        "senderAddress": current_app.config["EMAIL_SENDER"],
        "recipients": {"to": [{"address": to}]},
        "content": {"subject": subject, "plainText": text},
    }).encode()
    date = formatdate(usegmt=True)
    digest = base64.b64encode(hashlib.sha256(body).digest()).decode()
    host = urlparse(endpoint).netloc
    signed = f"POST\n{path}\n{date};{host};{digest}"
    signature = base64.b64encode(hmac.new(key, signed.encode(), hashlib.sha256).digest()).decode()
    headers = {
        "Content-Type": "application/json",
        "x-ms-date": date,
        "x-ms-content-sha256": digest,
        "Authorization": f"HMAC-SHA256 SignedHeaders=x-ms-date;host;x-ms-content-sha256&Signature={signature}",
    }
    try:
        r = requests.post(endpoint + path, data=body, headers=headers, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        log.warning("Email service did not answer: %s", type(exc).__name__)
        raise EmailUnavailable("The email service did not answer.") from exc
    if r.status_code != 202:
        # 429 = over the sending limit (Azure-managed domain: 5 a minute, 10 an hour)
        log.warning("Email service refused the email: HTTP %s", r.status_code)
        raise EmailUnavailable(f"The email service answered HTTP {r.status_code}.")
