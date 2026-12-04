"""Notifications for the signed-in family member (created by the alert rules, Milestone 8)."""
from __future__ import annotations

import os

from flask import g, send_file
from werkzeug.exceptions import NotFound

from ..extensions import db
from ..models import Notification
from ..responses import ok
from ..security import require_auth
from ..validation import int_arg
from . import api_v1


@api_v1.get("/notifications")
@require_auth
def list_notifications():
    limit = int_arg("limit", 20, 1, 100)
    offset = int_arg("offset", 0, 0, 1_000_000)
    q = Notification.query.filter_by(family_member_id=g.family_member.id)
    total = q.count()
    unread = q.filter_by(is_read=False).count()
    rows = q.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()
    return ok([n.to_dict() for n in rows], meta={"total": total, "unread": unread, "limit": limit, "offset": offset})


@api_v1.post("/notifications/<notification_id>/read")
@require_auth
def mark_read(notification_id):
    n = db.session.get(Notification, notification_id)
    if n is None or n.family_member_id != g.family_member.id:
        raise NotFound("Notification not found.")
    n.is_read = True
    db.session.commit()
    return ok(n.to_dict())


@api_v1.get("/notifications/<notification_id>/snapshot")
@require_auth
def notification_snapshot(notification_id):
    """The frame that raised a live fall alert, for the alert's own family member only (docs/live-fall-protocol.md
    LF-08, owner's option A: shown in the app, never in the push)."""
    from ..alerts import snapshot_path
    n = db.session.get(Notification, notification_id)
    if n is None or n.family_member_id != g.family_member.id:
        raise NotFound("Notification not found.")
    event = (n.details or {}).get("snapshot")
    if not event or not os.path.isfile(snapshot_path(event)):
        raise NotFound("No picture for this alert.")
    return send_file(snapshot_path(event), mimetype="image/jpeg", max_age=0)


@api_v1.post("/notifications/read-all")
@require_auth
def mark_all_read():
    count = Notification.query.filter_by(family_member_id=g.family_member.id, is_read=False) \
        .update({"is_read": True})
    db.session.commit()
    return ok({"marked_read": count})
