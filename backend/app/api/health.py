"""Health check: reports real status only (never a fabricated "ok")."""
from flask import current_app
from sqlalchemy import text

from .. import __version__
from ..extensions import db
from ..responses import ok
from . import api_v1


@api_v1.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # report the failure instead of hiding it
        current_app.logger.exception("Database health check failed")
        database = "error"
    status = "ok" if database == "ok" else "degraded"
    return ok(
        {
            "status": status,
            "version": __version__,
            "environment": current_app.config["APP_ENV"],
            "demo_mode": current_app.config["DEMO_MODE"],
            "database": database,
        },
        status=200 if status == "ok" else 503,
    )


@api_v1.get("/openapi.json")
def openapi():
    from flask import jsonify

    from ..openapi import spec
    return jsonify(spec())
