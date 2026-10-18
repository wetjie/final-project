"""One response envelope for every endpoint: {"data", "error", "meta"}.

Timestamps are always UTC ISO 8601 with a trailing "Z".
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import g, jsonify


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def request_id() -> str:
    rid = getattr(g, "request_id", None)
    if rid is None:
        rid = uuid.uuid4().hex
        g.request_id = rid
    return rid


def _meta(extra: dict | None = None) -> dict:
    meta = {"request_id": request_id(), "timestamp": utc_now_iso()}
    if extra:
        meta.update(extra)
    return meta


def ok(data, status: int = 200, meta: dict | None = None):
    return jsonify({"data": data, "error": None, "meta": _meta(meta)}), status


def fail(code: str, message: str, status: int, details: dict | None = None):
    error = {"code": code, "message": message}
    if details:
        error["details"] = details
    return jsonify({"data": None, "error": error, "meta": _meta()}), status
