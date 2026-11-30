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
        }
    )
    with application.app_context():
        db.create_all()
        yield application
        db.drop_all()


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
