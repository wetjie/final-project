"""OpenAPI 3.0 description of /api/v1, served at /api/v1/openapi.json.

Kept in code next to the routes; tests/test_openapi.py fails if a route is
missing here. Export a static copy with:  python -m app.openapi > ../docs/openapi.json
"""
from __future__ import annotations

import json

from . import __version__

BEARER = [{"bearerAuth": []}]
DEVICE = [{"deviceKey": []}]


def _envelope(data_schema: dict | None = None) -> dict:
    return {"type": "object", "properties": {
        "data": data_schema or {}, "error": {"$ref": "#/components/schemas/Error"},
        "meta": {"type": "object", "properties": {"request_id": {"type": "string"},
                                                   "timestamp": {"type": "string", "format": "date-time"}}}}}


def _op(summary: str, *, auth=True, body=None, ok_status="200", data=None, params=None, multipart=None,
        errors=("401", "404", "422"), device=False, binary=False) -> dict:
    op = {"summary": summary, "responses": {ok_status: {"description": "Success", "content": {
        "application/json": {"schema": _envelope(data)}}}}}
    for code in errors:
        op["responses"][code] = {"$ref": f"#/components/responses/E{code}"}
    if device:
        op["security"] = DEVICE
    elif auth:
        op["security"] = BEARER
    if binary:
        op["requestBody"] = {"required": True, "content": {"application/octet-stream": {"schema": {
            "type": "string", "format": "binary",
            "description": "PGB1 chunk: b'PGB1' then per frame uint32-LE timestamp_ms, uint32-LE length, JPEG bytes"}}}}
    if body:
        op["requestBody"] = {"required": True, "content": {"application/json": {"schema": body}}}
    if multipart:
        op["requestBody"] = {"required": True, "content": {"multipart/form-data": {"schema": multipart}}}
    if params:
        op["parameters"] = params
    return op


def _ref(name):
    return {"$ref": f"#/components/schemas/{name}"}


def _q(name, schema, desc=""):
    return {"name": name, "in": "query", "required": False, "schema": schema, "description": desc}


def spec() -> dict:
    s = {"type": "string"}
    fov = {"type": "number", "minimum": 10, "maximum": 170, "description": "vertical field of view of the frames (degrees)"}
    page = [_q("limit", {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}),
            _q("offset", {"type": "integer", "minimum": 0, "default": 0})]
    paths = {
        "/health": {"get": _op("Service and database status (never a fabricated ok)", auth=False, errors=())},
        "/openapi.json": {"get": _op("This document", auth=False, errors=())},
        "/auth/register": {"post": _op("Create a family-member account", auth=False, ok_status="201", body=_ref("Register"),
                                       errors=("409", "422"))},
        "/auth/login": {"post": _op("Log in; returns access + refresh tokens", auth=False, body=_ref("Login"),
                                    errors=("401", "422"))},
        "/auth/refresh": {"post": _op("Exchange a refresh token (single use) for new tokens", auth=False,
                                      body=_ref("RefreshBody"), errors=("401", "422"))},
        "/auth/logout": {"post": _op("Revoke a refresh token", body=_ref("RefreshBody"), errors=("401", "422"))},
        "/auth/password-reset/request": {"post": _op(
            "Forgot password: email a 6-digit code (15 minutes, 5 tries). The same reply for every email; asking again "
            "within a minute sends nothing new", auth=False,
            body={"type": "object", "required": ["email"], "properties": {"email": {"type": "string", "format": "email"}}},
            errors=("422", "503"))},
        "/auth/password-reset/confirm": {"post": _op(
            "Set a new password with the emailed code; every signed-in phone of the account must sign in again",
            auth=False,
            body={"type": "object", "required": ["email", "code", "new_password"], "properties": {
                "email": {"type": "string", "format": "email"}, "code": {"type": "string", "pattern": "^[0-9]{6}$"},
                "new_password": {"type": "string", "minLength": 8}}},
            errors=("400", "422"))},
        "/me": {"get": _op("Signed-in family member", errors=("401",)),
                "patch": _op("Update name / phone / relationship", body=_ref("FamilyMemberUpdate"), errors=("401", "422"))},
        "/me/settings": {"get": _op("Settings", errors=("401",)),
                         "put": _op("Update settings", body=_ref("Settings"), errors=("401", "422"))},
        "/me/password": {
            "post": _op("Change the password; other signed-in sessions end, this one gets new tokens",
                        body={"type": "object", "required": ["current_password", "new_password"],
                              "properties": {"current_password": s, "new_password": {"type": "string", "minLength": 8}}},
                        errors=("401", "422"))},
        "/me/push-token": {
            "post": _op("Register this phone for push notifications (Firebase Cloud Messaging token); a token already "
                        "registered to another account moves to this one",
                        body={"type": "object", "required": ["token", "platform"],
                              "properties": {"token": s, "platform": {"type": "string", "enum": ["android", "ios"]}}},
                        errors=("401", "422")),
            "delete": _op("Stop push notifications to this phone (sign-out); only the member's own token",
                          body={"type": "object", "required": ["token"], "properties": {"token": s}},
                          errors=("401", "422"))},
        "/elderly": {"get": _op("Elderly users linked to me", errors=("401",)),
                     "post": _op("Create an elderly profile (linked to me)", ok_status="201", body=_ref("Elderly"),
                                 errors=("401", "422"))},
        "/elderly/{elderly_id}": {"get": _op("Elderly profile"), "patch": _op("Update", body=_ref("Elderly")),
                                  "delete": _op("Remove the person: only unlinks you while other family members are linked; the last member's delete removes ALL its recordings and devices")},
        "/elderly/{elderly_id}/members": {"post": _op("Share with another registered family member", ok_status="201",
                                                      body={"type": "object", "required": ["email"],
                                                            "properties": {"email": s}},
                                                      errors=("401", "404", "409", "422"))},
        "/elderly/{elderly_id}/devices": {
            "get": _op("Devices; status never_seen / online / offline from real contact times only"),
            "post": _op("Register a camera; the device_key is returned once", ok_status="201", body=_ref("DeviceCreate"),
                        errors=("401", "403", "404", "422"))},
        "/elderly/{elderly_id}/devices/{device_id}": {
            "patch": _op("Rename a camera, set its vertical field of view or switch its detection", body=_ref("DeviceUpdate"),
                         errors=("401", "404", "422")),
            "delete": _op("Remove a device")},
        "/recordings/{session_id}/burst": {"get": {**_op(
            "The kept frames of a camera walk (PGB1: b'PGB1', then per frame uint32-LE ms, uint32-LE length, JPEG); "
            "404 no_recording when not kept", errors=("401", "404")),
            "responses": {"200": {"description": "PGB1 frames", "content": {"application/octet-stream": {"schema": {
                "type": "string", "format": "binary"}}}},
                          "401": {"$ref": "#/components/responses/E401"},
                          "404": {"$ref": "#/components/responses/E404"}}}},
        "/elderly/{elderly_id}/devices/{device_id}/key": {
            "post": _op("Bind the camera again: a new device_key, returned once; the old key stops working",
                        errors=("401", "404"))},
        "/elderly/{elderly_id}/devices/{device_id}/preview": {
            "post": _op("Start or renew the live picture; it stops 15 s after the last call (docs/camera-control.md)",
                        errors=("401", "404")),
            "delete": _op("Stop the live picture; its frame is deleted", errors=("401", "404"))},
        "/elderly/{elderly_id}/devices/{device_id}/preview.jpg": {
            "get": {**_op("Latest live-picture frame, at most 5 s old (image/jpeg; 404 no_frame)", errors=("401", "404")),
                    "responses": {"200": {"description": "JPEG", "content": {"image/jpeg": {"schema": {
                        "type": "string", "format": "binary"}}}},
                                  "401": {"$ref": "#/components/responses/E401"},
                                  "404": {"$ref": "#/components/responses/E404"}}}},
        "/elderly/{elderly_id}/devices/{device_id}/moved": {
            "post": _op("The camera was moved: per-walk baselines (sway) start again from now",
                        errors=("401", "404"))},
        "/elderly/{elderly_id}/recordings": {
            "get": _op("Recordings, newest first", params=page + [_q("status", {"type": "string",
                       "enum": ["receiving", "queued", "processing", "done", "failed"]})]),
            "post": _op("Upload a walking video; analysed in the background (202)", ok_status="202",
                        multipart={"type": "object", "required": ["video"], "properties": {
                            "video": {"type": "string", "format": "binary",
                                      "description": "mp4 / mov / avi / webm / mkv, up to MAX_UPLOAD_MB"},
                            "origin": {"type": "string", "enum": ["local_video", "simulated"], "default": "local_video"},
                            "camera_vfov_deg": {"type": "number", "minimum": 10, "maximum": 170,
                                                "description": "optional: vertical field of view of the video, "
                                                               "for front-view speed / stride length estimates"},
                            "captured_at": {"type": "string", "format": "date-time",
                                            "description": "optional: when the video was filmed (UTC, ending in Z; "
                                                           "not in the future, at most 3 days ago, the days the sweep "
                                                           "still assesses); default: upload time"}}})},
        "/recordings/{session_id}": {
            "get": _op("Recording with quality report, metrics (measured / estimated / unavailable) and assessment"),
            "delete": _op("Delete a recording and its results", errors=("401", "404", "409"))},
        "/recordings/{session_id}/retry": {"post": _op("Retry a failed analysis (only if the video is still stored)",
                                                       ok_status="202", errors=("401", "404", "409"))},
        "/elderly/{elderly_id}/trends": {"get": _op(
            "Measured values per walk, and walks pooled per day (reliable when >= 10 cycles)",
            params=[_q("metric", {"type": "string", "default": "cadence", "enum": [
                "cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
                "swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "step_time_symmetry_ratio",
                         "stride_time_variability"]}),
                _q("days", {"type": "integer", "minimum": 1, "maximum": 365, "default": 30})])},
        "/device/heartbeat": {"post": _op("Camera heartbeat (every 60 s); updates last_seen and status", device=True,
                                          body=_ref("Heartbeat"), errors=("401", "422"))},
        "/device/live-frame": {"post": _op(
            "Camera, while it records: one JPEG for the live fall check (docs/live-fall-protocol.md); never stored",
            device=True, errors=("401", "422"))},
        "/device/control": {"post": _op(
            "Camera, every 5 s: report detection; get the family's switch and whether the live picture is wanted",
            device=True, body={"type": "object", "required": ["detection_on"], "properties": {
                "detection_on": {"type": "boolean"},
                "local_change": {"type": "boolean", "description": "switched on the board: becomes the setting"}}},
            errors=("401", "422"))},
        "/device/preview": {"post": {**_op("Camera: one JPEG of the live picture (409 preview_off when nobody watches)",
                                           device=True, errors=("401", "409", "413", "422")),
                                     "requestBody": {"required": True, "content": {"image/jpeg": {"schema": {
                                         "type": "string", "format": "binary", "description": "at most 300 KB"}}}}}},
        "/device/sessions": {"post": _op("Camera: PIR fired, open a recording", device=True, ok_status="201",
                                         body={"type": "object", "properties": {"motion_detected": {"type": "boolean"}}},
                                         errors=("401", "422"))},
        "/device/sessions/{session_id}/frames": {"post": _op(
            "Camera: upload one chunk of frames (same index again replaces it)", device=True, binary=True,
            params=[{"name": "index", "in": "query", "required": True, "schema": {"type": "integer", "minimum": 0,
                                                                                  "maximum": 9999}}],
            errors=("401", "404", "409", "422"))},
        "/device/sessions/{session_id}/finish": {"post": _op(
            "Camera: all chunks sent; frame count is checked, then queued for analysis (202)", device=True,
            ok_status="202", body={"type": "object", "required": ["frames"],
                                   "properties": {"frames": {"type": "integer", "minimum": 1}}},
            errors=("401", "404", "409", "422"))},
        "/elderly/{elderly_id}/baseline": {"get": _op(
            "Today's pooled values against the person's own baseline (only cadence can alert; docs/m8-protocol.md)",
            params=[_q("view", {"type": "string", "enum": ["side", "front"], "default": "side"}),
                    _q("simulated", {"type": "boolean", "default": False})])},
        "/elderly/{elderly_id}/day-assessments": {"get": _op(
            "Daily pooled gait assessment: today so far (provisional, never alerts) and final past days "
            "(docs/m4-daily-protocol.md)",
            params=[_q("days", {"type": "integer", "minimum": 1, "maximum": 90, "default": 14})])},
        "/notifications": {"get": _op("My notifications (alert rules, Milestone 8): inbox + push status", params=page,
                                      errors=("401", "422"))},
        "/notifications/{notification_id}/read": {"post": _op("Mark a notification as read")},
        "/notifications/{notification_id}/snapshot": {"get": _op(
            "The frame that raised a fall alert (JPEG), for the alert's own family member only", binary=True,
            errors=("401", "404"))},
        "/notifications/read-all": {"post": _op("Mark all my notifications as read", errors=("401",))},
    }
    for path, ops in paths.items():
        names = [p.strip("{}") for p in path.split("/") if p.startswith("{")]
        for op in ops.values():
            op.setdefault("parameters", [])
            op["parameters"] = [{"name": n, "in": "path", "required": True, "schema": s} for n in names] + op["parameters"]

    def err(code, desc):
        return {"description": desc, "content": {"application/json": {"schema": _envelope()}}}

    return {
        "openapi": "3.0.3",
        "info": {"title": "GaitSafe AI API", "version": __version__,
                 "description": "Abnormal-gait awareness prototype. It does not diagnose, predict or rule out stroke. "
                                "Every response uses the envelope {data, error, meta}; timestamps are UTC ISO 8601 "
                                "with 'Z'; ids are UUID4 strings. Metrics carry status measured / estimated / "
                                "unavailable; distances and speed are always unavailable (one uncalibrated camera)."},
        "servers": [{"url": "/api/v1"}],
        "paths": paths,
        "components": {
            "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
                                "deviceKey": {"type": "apiKey", "in": "header", "name": "X-Device-Key"}},
            "responses": {"E401": err(401, "Missing, invalid or expired token"), "E403": err(403, "Not allowed"),
                          "E404": err(404, "Not found, or not linked to your account"),
                          "E409": err(409, "Conflict with the current state"),
                          "E422": err(422, "Validation error; error.details lists each field"),
                          "E400": err(400, "The reset code is wrong, used, expired or out of tries"),
                          "E503": err(503, "No email could be sent (error.code email_unavailable)")},
            "schemas": {
                "Error": {"type": "object", "nullable": True, "properties": {
                    "code": {"type": "string", "example": "validation_error"}, "message": s,
                    "details": {"type": "object", "additionalProperties": s}}},
                "Register": {"type": "object", "required": ["email", "password", "full_name"], "properties": {
                    "email": {"type": "string", "format": "email"}, "password": {"type": "string", "minLength": 8},
                    "full_name": s, "phone_number": s, "relationship": s}},
                "Login": {"type": "object", "required": ["email", "password"], "properties": {"email": s, "password": s}},
                "RefreshBody": {"type": "object", "required": ["refresh_token"], "properties": {"refresh_token": s}},
                "FamilyMemberUpdate": {"type": "object", "properties": {"full_name": s, "phone_number": s,
                                                                         "relationship": s}},
                "Settings": {"type": "object",       # any of them; the others are kept (app-issues U48)
                             "properties": {"notification_enabled": {"type": "boolean"},
                                            "language": {"type": "string", "enum": ["en", "zh"]},
                                            "alert_sway": {"type": "boolean"}, "alert_walking": {"type": "boolean"},
                                            "alert_camera": {"type": "boolean"}}},
                "Elderly": {"type": "object", "properties": {"full_name": s, "age": {"type": "integer", "minimum": 0,
                                                                                      "maximum": 130},
                                                              "gender": {"type": "string",
                                                                         "enum": ["female", "male", "other"]},
                                                              "height_cm": {"type": "integer", "minimum": 100,
                                                                            "maximum": 220, "description":
                                                                            "optional: lets distances be ESTIMATED"}}},
                "Heartbeat": {"type": "object", "properties": {
                    "firmware_version": s, "uptime_s": {"type": "integer"}, "rssi_dbm": {"type": "integer"},
                    "free_heap": {"type": "integer"}, "free_psram": {"type": "integer"},
                    "last_burst_frames": {"type": "integer"}, "last_burst_fps": {"type": "number"},
                    "temperature_c": {"type": "number"}}},
                "DeviceCreate": {"type": "object", "required": ["name"], "properties": {
                    "name": s, "is_simulated": {"type": "boolean", "description": "demo mode only"}, "camera_vfov_deg": fov}},
                "DeviceUpdate": {"type": "object", "properties": {"name": s, "camera_vfov_deg": fov,
                                                                 "detection_wanted": {"type": "boolean"}}},
            },
        },
    }


if __name__ == "__main__":
    print(json.dumps(spec(), indent=2))
