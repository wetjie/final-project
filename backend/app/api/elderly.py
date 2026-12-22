"""Elderly users monitored by a family, and their devices."""
from __future__ import annotations

from flask import Response, current_app, g
from werkzeug.exceptions import Conflict, Forbidden, NotFound

from .. import camera_control
from ..extensions import db
from ..models import Account, Device, ElderlyUser, Notification, iso
from ..responses import fail, ok
from ..security import elderly_for_current_user, new_device_key, require_auth, sha256
from ..validation import EMAIL_RE, Fields, json_body
from . import api_v1

GENDERS = ("female", "male", "other")
HEIGHT_CM = (100, 220)      # matches gait_engine SubjectInfo (0.8-2.3 m), narrowed to adults
VFOV_DEG = (10, 170)        # matches gait_engine SubjectInfo


@api_v1.post("/elderly")
@require_auth
def create_elderly():
    v = (Fields(json_body()).string("full_name", required=True).integer("age", minimum=0, maximum=130)
         .string("gender", choices=GENDERS).integer("height_cm", minimum=HEIGHT_CM[0], maximum=HEIGHT_CM[1])
         .done())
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
         .string("gender", choices=GENDERS).integer("height_cm", minimum=HEIGHT_CM[0], maximum=HEIGHT_CM[1])
         .done())
    if "full_name" in v and v["full_name"] is None:
        v.pop("full_name")
    for key, value in v.items():
        setattr(elderly, key, value)
    db.session.commit()
    return ok(elderly.to_dict())


@api_v1.delete("/elderly/<elderly_id>")
@require_auth
def delete_elderly(elderly_id):
    """Removes the person from the requesting member's family (owner's decision, docs/app-issues.md U47).

    While other family members are linked, only the requester's link and their own alerts about this person go;
    the others keep everything. The last linked member's removal deletes the profile and ALL its recordings,
    analyses and devices."""
    elderly = elderly_for_current_user(elderly_id)
    me = g.family_member
    if any(m.id != me.id for m in elderly.family_members):
        elderly.family_members.remove(me)
        Notification.query.filter_by(family_member_id=me.id, elderly_id=elderly.id).delete()
        db.session.commit()
        return ok({"unlinked": elderly_id, "scope": "your_link"})
    from ..analysis import delete_video_file
    for s in elderly.sessions:
        if s.video is not None:
            delete_video_file(s.video)
    db.session.delete(elderly)
    db.session.commit()
    return ok({"deleted": elderly_id, "scope": "everything"})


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
    v = (Fields(json_body()).string("name", required=True, max_len=64).boolean("is_simulated")
         .number("camera_vfov_deg", minimum=VFOV_DEG[0], maximum=VFOV_DEG[1]).done())
    if v.get("is_simulated") and not current_app.config["DEMO_MODE"]:
        raise Forbidden("Simulated devices are only allowed in demo mode.")
    key = new_device_key()
    device = Device(elderly=elderly, name=v["name"], key_hash=sha256(key), is_simulated=v.get("is_simulated", False),
                    camera_vfov_deg=v.get("camera_vfov_deg"))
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


@api_v1.patch("/elderly/<elderly_id>/devices/<device_id>")
@require_auth
def update_device(elderly_id, device_id):
    """Rename a camera, set the vertical field of view of the frames it sends, or switch its detection."""
    elderly = elderly_for_current_user(elderly_id)
    device = db.session.get(Device, device_id)
    if device is None or device.elderly_id != elderly.id:
        raise NotFound("Device not found.")
    v = (Fields(json_body(), partial=True).string("name", max_len=64)
         .number("camera_vfov_deg", minimum=VFOV_DEG[0], maximum=VFOV_DEG[1]).boolean("detection_wanted").done())
    if v.get("name"):
        device.name = v["name"]
    if "camera_vfov_deg" in v:
        device.camera_vfov_deg = v["camera_vfov_deg"]
    if "detection_wanted" in v:                      # the camera follows on its next control call (docs/camera-control.md)
        device.detection_wanted = v["detection_wanted"]
    db.session.commit()
    return ok(device.to_dict(current_app.config["DEVICE_OFFLINE_AFTER_S"]))


@api_v1.post("/elderly/<elderly_id>/devices/<device_id>/moved")
@require_auth
def device_moved(elderly_id, device_id):
    """The camera was moved: its per-walk baselines (sway) start again from now (docs/sway-anomaly-protocol.md)."""
    elderly = elderly_for_current_user(elderly_id)
    device = db.session.get(Device, device_id)
    if device is None or device.elderly_id != elderly.id:
        raise NotFound("Device not found.")
    from ..models import utcnow
    device.placed_at = utcnow()
    db.session.commit()
    return ok(device.to_dict(current_app.config["DEVICE_OFFLINE_AFTER_S"]))


def _own_device(elderly_id, device_id) -> Device:
    elderly = elderly_for_current_user(elderly_id)
    device = db.session.get(Device, device_id)
    if device is None or device.elderly_id != elderly.id:
        raise NotFound("Device not found.")
    return device


@api_v1.post("/elderly/<elderly_id>/devices/<device_id>/key")
@require_auth
def new_device_key_for(elderly_id, device_id):
    """Bind the camera again (docs/camera-control.md, B4): a new device key, returned once; the old one stops working."""
    device = _own_device(elderly_id, device_id)
    key = new_device_key()
    device.key_hash = sha256(key)
    db.session.commit()
    return ok({**device.to_dict(current_app.config["DEVICE_OFFLINE_AFTER_S"]), "device_key": key})


@api_v1.post("/elderly/<elderly_id>/devices/<device_id>/preview")
@require_auth
def start_preview(elderly_id, device_id):
    """Start or renew the live picture ("still watching"); it stops 15 s after the last call (docs/camera-control.md)."""
    device = _own_device(elderly_id, device_id)
    camera_control.start(device)
    db.session.commit()
    return ok({"preview_until": iso(device.preview_until)})


@api_v1.delete("/elderly/<elderly_id>/devices/<device_id>/preview")
@require_auth
def stop_preview(elderly_id, device_id):
    """Stop the live picture; its frame is deleted."""
    device = _own_device(elderly_id, device_id)
    camera_control.stop(device)
    db.session.commit()
    return ok({"preview_until": None})


@api_v1.get("/elderly/<elderly_id>/devices/<device_id>/preview.jpg")
@require_auth
def preview_image(elderly_id, device_id):
    """The latest live-picture frame (image/jpeg), at most 5 s old; never cached."""
    device = _own_device(elderly_id, device_id)
    jpeg = camera_control.latest(device)
    if db.session.dirty:                             # only when the lease just ended
        db.session.commit()
    if jpeg is None:
        return fail("no_frame", "No recent picture from the camera.", 404)
    return Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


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
