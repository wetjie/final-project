import pytest

from app import create_app
from app.config import ConfigError, load_config


def _app(tmp_path, origins):
    return create_app({"APP_ENV": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "UPLOAD_DIR": str(tmp_path),
                       "ANALYSIS_MODE": "sync", "GAIT_MODEL_PATHS": [], "CORS_ORIGINS": origins})


def test_no_cors_headers_by_default(client):
    r = client.get("/api/v1/health", headers={"Origin": "http://localhost:8080"})
    assert "Access-Control-Allow-Origin" not in r.headers


def test_listed_origin_gets_headers_and_preflight_skips_auth(tmp_path):
    c = _app(tmp_path, ["http://localhost:8080"]).test_client()
    pre = c.options("/api/v1/me", headers={"Origin": "http://localhost:8080", "Access-Control-Request-Method": "GET",
                                           "Access-Control-Request-Headers": "authorization"})
    assert pre.status_code == 200
    assert pre.headers["Access-Control-Allow-Origin"] == "http://localhost:8080"
    assert "Authorization" in pre.headers["Access-Control-Allow-Headers"]
    r = c.get("/api/v1/me", headers={"Origin": "http://localhost:8080"})
    assert r.status_code == 401                                   # auth still enforced on the real request
    assert r.headers["Access-Control-Allow-Origin"] == "http://localhost:8080"


def test_other_origin_gets_no_headers(tmp_path):
    c = _app(tmp_path, ["http://localhost:8080"]).test_client()
    r = c.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert "Access-Control-Allow-Origin" not in r.headers


def test_wildcard_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})
