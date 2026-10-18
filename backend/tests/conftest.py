import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def app(tmp_path, monkeypatch):
    # Isolate every test: its own instance dir, in-memory DB, no real .env values.
    for name in ("SECRET_KEY", "DATABASE_URL", "UPLOAD_DIR", "DEMO_MODE"):
        monkeypatch.delenv(name, raising=False)
    application = create_app(
        {
            "APP_ENV": "test",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "UPLOAD_DIR": str(tmp_path / "uploads"),
        }
    )
    with application.app_context():
        db.create_all()
        yield application
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
