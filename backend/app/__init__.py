"""GaitSafe AI backend: Flask application factory."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from flask import Flask

__version__ = "0.1.0"


def create_app(overrides: dict | None = None) -> Flask:
    """Create the Flask app. `overrides` is for tests (e.g. APP_ENV, DB URL)."""
    from dotenv import load_dotenv

    from .api import api_v1
    from .config import load_config
    from .errors import register_error_handlers
    from .extensions import db, migrate

    # Load backend/.env if present; real environment variables win.
    # Tests never read .env, so a developer's local settings cannot leak in.
    if (overrides or {}).get("APP_ENV") != "test":
        load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

    # INSTANCE_DIR: a writable folder where the code folder is read-only (the Azure Function: docs/azure-functions.md)
    app = Flask(__name__, instance_relative_config=True, instance_path=os.environ.get("INSTANCE_DIR") or None)
    app.config.update(load_config(app.instance_path, overrides))

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db.init_app(app)
    migrate.init_app(app, db, directory=str(Path(__file__).resolve().parents[2] / "migrations"))

    register_error_handlers(app)
    app.register_blueprint(api_v1)
    from .cli import register_cli
    register_cli(app)
    _enable_cors(app)

    from . import models  # noqa: F401  (register tables with SQLAlchemy / Alembic)
    if app.config["PUSH_PROVIDER"] == "fcm" and "push_sender" not in app.extensions:
        from .push_fcm import FcmSender
        app.extensions["push_sender"] = FcmSender(app.config["FCM_SERVICE_ACCOUNT_FILE"])
    if app.config["ANALYSIS_MODE"] == "thread" and not app.config["TESTING"]:
        from .analysis import start_worker
        from sqlalchemy import inspect
        # the worker needs the current schema; during `flask db upgrade` it is not there yet
        with app.app_context():
            insp = inspect(db.engine)
            ready = all(insp.has_table(t.name) and {c.name for c in t.columns} <= {c["name"] for c in insp.get_columns(t.name)}
                        for t in (models.MonitoringSession.__table__, models.Notification.__table__))
        if ready:
            start_worker(app)
        else:
            app.logger.warning("Database schema is not up to date: run `flask --app wsgi db upgrade`. "
                               "Analysis worker not started.")
    return app


def _enable_cors(app: Flask) -> None:
    """CORS for the exact origins in CORS_ORIGINS only. Preflight (OPTIONS) answers come from
    Flask's automatic OPTIONS handling, which never runs the view or its auth check."""
    origins = set(app.config["CORS_ORIGINS"])
    if not origins:
        return

    @app.after_request
    def add_cors_headers(response):
        from flask import request
        origin = request.headers.get("Origin")
        if origin in origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response.headers["Access-Control-Max-Age"] = "600"
        return response
