"""Small request-validation helpers. Invalid input -> 422 validation_error with per-field details."""
from __future__ import annotations

import re

from flask import request

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# 7 to 15 digits (ITU-T E.164: at most 15), optional leading +, spaces, dashes or brackets between (app-issues U65)
PHONE_RE = re.compile(r"^\+?(?:[ ()-]*\d){7,15}[ ()-]*$")


class ValidationError(Exception):
    def __init__(self, details: dict[str, str]):
        super().__init__("Invalid input.")
        self.details = details


def json_body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValidationError({"body": "Expected a JSON object."})
    return body


class Fields:
    """Collects field errors so the client gets all of them at once."""

    def __init__(self, body: dict, partial: bool = False):
        self.body = body
        self.partial = partial
        self.errors: dict[str, str] = {}
        self.values: dict = {}

    def string(self, name, *, required=False, max_len=120, min_len=1, pattern=None, choices=None, lower=False):
        if name not in self.body or self.body[name] is None:
            if required and not self.partial:
                self.errors[name] = "This field is required."
            elif name in self.body:
                self.values[name] = None
            return self
        value = self.body[name]
        if not isinstance(value, str):
            self.errors[name] = "Must be a string."
            return self
        value = value.strip()
        if lower:
            value = value.lower()
        if len(value) < min_len or len(value) > max_len:
            self.errors[name] = f"Must be {min_len}-{max_len} characters."
        elif pattern is not None and not pattern.match(value):
            self.errors[name] = "Invalid format."
        elif choices is not None and value not in choices:
            self.errors[name] = f"Must be one of: {', '.join(choices)}."
        else:
            self.values[name] = value
        return self

    def integer(self, name, *, required=False, minimum=None, maximum=None):
        if name not in self.body or self.body[name] is None:
            if required and not self.partial:
                self.errors[name] = "This field is required."
            elif name in self.body:
                self.values[name] = None
            return self
        value = self.body[name]
        if isinstance(value, bool) or not isinstance(value, int):
            self.errors[name] = "Must be an integer."
        elif (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
            self.errors[name] = f"Must be between {minimum} and {maximum}."
        else:
            self.values[name] = value
        return self

    def number(self, name, *, required=False, minimum=None, maximum=None):
        if name not in self.body or self.body[name] is None:
            if required and not self.partial:
                self.errors[name] = "This field is required."
            elif name in self.body:
                self.values[name] = None
            return self
        value = self.body[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            self.errors[name] = "Must be a number."
        elif (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
            self.errors[name] = f"Must be between {minimum} and {maximum}."
        else:
            self.values[name] = float(value)
        return self

    def boolean(self, name, *, required=False):
        if name not in self.body:
            if required and not self.partial:
                self.errors[name] = "This field is required."
            return self
        if not isinstance(self.body[name], bool):
            self.errors[name] = "Must be true or false."
        else:
            self.values[name] = self.body[name]
        return self

    def done(self) -> dict:
        if self.errors:
            raise ValidationError(self.errors)
        return self.values


def int_arg(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError({name: "Must be an integer."})
    if not minimum <= value <= maximum:
        raise ValidationError({name: f"Must be between {minimum} and {maximum}."})
    return value
