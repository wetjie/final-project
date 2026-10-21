"""Elderly users monitored by a family, and their devices."""
from __future__ import annotations

from flask import current_app, g
from werkzeug.exceptions import Conflict, Forbidden, NotFound

from ..extensions import db
from ..models import Account, Device, ElderlyUser
from ..responses import ok
from ..security import elderly_for_current_user, new_device_key, require_auth, sha256
from ..validation import EMAIL_RE, Fields, json_body
from . import api_v1

GENDERS = ("female", "male", "other")


@api_v1.post("/elderly")
@require_auth
def create_elderly():
    v = (Fields(json_body()).string("full_name", required=True).integer("age", minimum=0, maximum=130)
         .string("gender", choices=GENDERS).done())
    elderly = ElderlyUser(**v)
    elderly.family_members.append(g.family_member)
    db.session.add(elderly)
    db.session.commit()
    return ok(elderly.to_dict(), status=201)


@api_v1.get("/elderly")
@require_auth
def list_elderly():
    return ok([e.to_dict() for e in sorted(g.family_member.elderly, key=lambda e: e.created_at)])


@api_v1.get("/elderly/<elderly_id>")
@require_auth
def get_elderly(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    data = elderly.to_dict()
    data["family_members"] = [{"id": m.id, "full_name": m.full_name} for m in elderly.family_members]
    return ok(data)


@api_v1.patch("/elderly/<elderly_id>")
@require_auth
def update_elderly(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    v = (Fields(json_body(), partial=True).string("full_name").integer("age", minimum=0, maximum=130)
         .string("gender", choices=GENDERS).done())
    if "full_name" in v and v["full_name"] is None:
        v.pop("full_name")
    for key, value in v.items():
        setattr(elderly, key, value)
    db.session.commit()
    return ok(elderly.to_dict())


@api_v1.delete("/elderly/<elderly_id>")
@require_auth
def delete_elderly(elderly_id):
    """Deletes the profile and ALL its recordings, analyses and devices."""
    elderly = elderly_for_current_user(elderly_id)
    from ..analysis import delete_video_file
    for s in elderly.sessions:
        if s.video is not None:
            delete_video_file(s.video)
    db.session.delete(elderly)
    db.session.commit()
    return ok({"deleted": elderly_id})


@api_v1.post("/elderly/<elderly_id>/members")
@require_auth
def add_member(elderly_id):
    """Share an elderly profile with another registered family member (by email)."""
    elderly = elderly_for_current_user(elderly_id)
    v = Fields(json_body()).string("email", required=True, max_len=254, pattern=EMAIL_RE, lower=True).done()
    account = Account.query.filter_by(email=v["email"]).first()
    if account is None or account.family_member is None:
        raise NotFound("No registered family member with this email.")
    if account.family_member in elderly.family_members:
        raise Conflict("Already linked.")
    elderly.family_members.append(account.family_member)
    db.session.commit()
    return ok({"elderly_id": elderly.id, "family_member_id": account.family_member.id}, status=201)


@api_v1.post("/elderly/<elderly_id>/devices")
@require_auth
def create_device(elderly_id):
    """Register a camera. The device key is returned ONCE; only its hash is stored."""
    elderly = elderly_for_current_user(elderly_id)
    v = Fields(json_body()).string("name", required=True, max_len=64).boolean("is_simulated").done()
    if v.get("is_simulated") and not current_app.config["DEMO_MODE"]:
        raise Forbidden("Simulated devices are only allowed in demo mode.")
    key = new_device_key()
    device = Device(elderly=elderly, name=v["name"], key_hash=sha256(key), is_simulated=v.get("is_simulated", False))
    db.session.add(device)
    db.session.commit()
    data = device.to_dict(current_app.config["DEVICE_OFFLINE_AFTER_S"])
    data["device_key"] = key
    return ok(data, status=201)


@api_v1.get("/elderly/<elderly_id>/devices")
@require_auth
def list_devices(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    after = current_app.config["DEVICE_OFFLINE_AFTER_S"]
    return ok([d.to_dict(after) for d in sorted(elderly.devices, key=lambda d: d.created_at)])


@api_v1.delete("/elderly/<elderly_id>/devices/<device_id>")
@require_auth
def delete_device(elderly_id, device_id):
    elderly = elderly_for_current_user(elderly_id)
    device = db.session.get(Device, device_id)
    if device is None or device.elderly_id != elderly.id:
        raise NotFound("Device not found.")
    db.session.delete(device)
    db.session.commit()
    return ok({"deleted": device_id})
