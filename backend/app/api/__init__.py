"""Versioned REST API. All routes live under /api/v1."""
from flask import Blueprint

api_v1 = Blueprint("api_v1", __name__, url_prefix="/api/v1")

from . import auth, baseline, days, device, elderly, health, notifications, recordings, trends  # noqa: E402,F401  (registers routes)
