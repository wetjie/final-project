"""JSON error handlers so clients never receive HTML error pages."""
from __future__ import annotations

import logging

from werkzeug.exceptions import HTTPException

from .responses import fail

log = logging.getLogger(__name__)

_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "too_many_requests",
}


def register_error_handlers(app) -> None:
    from .mailer import EmailUnavailable
    from .validation import ValidationError

    @app.errorhandler(ValidationError)
    def handle_validation(exc: ValidationError):
        return fail("validation_error", "Some fields are invalid.", 422, exc.details)

    @app.errorhandler(EmailUnavailable)
    def handle_email_unavailable(exc: EmailUnavailable):
        # the detail (provider, HTTP status) stays in the log; the app shows its own "try again later" text
        return fail("email_unavailable", "The code cannot be emailed right now. Please try again later.", 503)

    @app.errorhandler(HTTPException)
    def handle_http(exc: HTTPException):
        status = exc.code or 500
        return fail(_CODES.get(status, "http_error"), exc.description or exc.name, status)

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):  # pragma: no cover - safety net
        log.exception("Unhandled error")
        return fail("internal_error", "An unexpected error occurred.", 500)
