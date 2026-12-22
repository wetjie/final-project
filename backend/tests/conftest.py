import io

import pytest

from app import create_app
from app.analysis import load_engine
from app.extensions import db


@pytest.fixture()
def app(tmp_path, monkeypatch):
    # Isolate every test: its own instance dir, in-memory DB, no real .env values.
    for name in ("SECRET_KEY", "DATABASE_URL", "UPLOAD_DIR", "DEMO_MODE", "ANALYSIS_MODE", "FRAME_RETENTION_HOURS"):
        monkeypatch.delenv(name, raising=False)
    application = create_app(
        {
            "APP_ENV": "test",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "ANALYSIS_MODE": "sync",
            "GAIT_MODEL_PATHS": [],         # tests never depend on a locally trained model
            # the older day-level walking alerts are what most alert tests check; tests/test_yellow_walks.py turns
            # the yellow walks on (the shipped default, docs/yellow-walk-plan.md)
            "YELLOW_WALKS": False,
        }
    )
    with application.app_context():
        db.create_all()
        yield application
        db.session.rollback()
        rebuilt_texts_match()
        db.drop_all()


# the time of these comes from created_at when rebuilt (the alert itself used "now"), so they are checked apart
_REBUILT_FROM_CREATED = ("possible_fall_live", "device_online")


def rebuilt_texts_match():
    """U73: every alert a test made can be shown again in either language from what an alert made before U73 also
    stored (its details, walk, camera and dedup key): the rebuilt text equals the text the alert was made with."""
    from app.alert_texts import TEXT_KEY, legacy_spec, message_in, unpack
    from app.alerts import DAY_CASES, _local_time
    from app.models import Device, ElderlyUser, MonitoringSession, Notification
    for n in Notification.query.all():
        spec = unpack((n.details or {}).get(TEXT_KEY))
        if spec is None or spec["kind"] in _REBUILT_FROM_CREATED:
            continue
        details = {k: v for k, v in n.details.items() if k != TEXT_KEY}
        walk = db.session.get(MonitoringSession, n.session_id) if n.session_id else None
        device = db.session.get(Device, details["device_id"]) if isinstance(details.get("device_id"), str) else None
        person = db.session.get(ElderlyUser, n.elderly_id)
        old = legacy_spec(n.dedup_key, details, n.created_at, walk.captured_at if walk else None,
                          device.name if device else None, person.full_name, _local_time, DAY_CASES)
        assert old is not None, (n.dedup_key, sorted(details))
        for lang in ("en", "zh"):
            assert message_in("", old, n.is_simulated, lang) == message_in("", spec, n.is_simulated, lang), n.dedup_key


@pytest.fixture()
def client(app):
    return app.test_client()


def fake_result(passed=True, cycles=12, cadence=104.5, origin="simulated", view="side", speed=None, strides=(),
                fall=None):
    """A GaitResult built with the real contract (SIMULATED test data, not a measurement)."""
    load_engine()
    from gait_engine.schemas import (METRIC_UNITS, DataOrigin, GaitResult, Measurement, MeasurementStatus,
                                     QualityIssue, QualityReport)
    issues = () if passed else (QualityIssue("too_dark", "Too dark."),)
    quality = QualityReport(passed, 200, 190 if passed else 10, 20.0, 10.0, 0.8, issues, view=view if passed else None)
    metrics = {name: Measurement.unavailable(unit, "test: not measured") for name, unit in METRIC_UNITS.items()}
    if passed:
        metrics["cadence"] = Measurement(cadence, "steps/min", MeasurementStatus.MEASURED)
        metrics["stride_time"] = Measurement(round(120 / cadence, 3), "s", MeasurementStatus.MEASURED)
        if speed is not None:
            metrics["walking_speed"] = Measurement(speed, "m/s", MeasurementStatus.ESTIMATED, "test: estimated")
    from gait_engine.schemas import StrideRecord
    records = tuple(StrideRecord(side, 1.0 + i, d, pct) for i, (side, d, pct) in enumerate(strides))
    return GaitResult(DataOrigin(origin), quality, metrics, cycles if passed else 0,
                      {"gait_engine": "test"}, ("test warning",) if passed else (), strides=records, fall=fall)


@pytest.fixture()
def analyzer(app):
    """Replace the gait engine with a controllable fake. Set .result or .error per test."""
    class Fake:
        result = None
        error = None
        calls = 0

        subject = None

        def __call__(self, path, origin, subject=None):
            Fake.calls += 1
            Fake.subject = subject
            if self.error is not None:
                raise self.error
            return (self.result or fake_result(origin=origin)), {"width": 640, "height": 480, "duration_s": 10.0}

    fake = Fake()
    app.extensions["gait_analyzer"] = fake
    return fake


def register(client, email="a@example.com", password="correct-horse", name="Alice"):
    r = client.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": name})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["data"]


def auth(tokens_or_data) -> dict:
    tokens = tokens_or_data.get("tokens", tokens_or_data)
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture()
def user(client):
    data = register(client)
    return {"data": data, "h": auth(data)}


@pytest.fixture()
def elderly(client, user):
    r = client.post("/api/v1/elderly", json={"full_name": "Grandpa", "age": 78, "gender": "male"}, headers=user["h"])
    assert r.status_code == 201
    return r.get_json()["data"]


def video_upload(name="walk.mp4", origin="simulated"):
    return {"video": (io.BytesIO(b"\x00" * 1024), name), "origin": origin}
