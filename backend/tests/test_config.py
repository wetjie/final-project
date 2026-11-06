import pytest

from app.config import ConfigError, load_config


def test_production_requires_secret_key(tmp_path, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "production"})


def test_production_rejects_short_secret_key(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "too-short")
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "production"})


def test_invalid_app_env_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "staging"})


def test_defaults_are_relative_to_instance_path(tmp_path, monkeypatch):
    for name in ("DATABASE_URL", "UPLOAD_DIR", "SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    cfg = load_config(tmp_path, {"APP_ENV": "test"})
    assert cfg["SQLALCHEMY_DATABASE_URI"].endswith("papa_go.db")
    assert str(tmp_path.as_posix()) in cfg["SQLALCHEMY_DATABASE_URI"]
    assert cfg["FRAME_RETENTION_HOURS"] == 0  # delete frames after analysis by default


def test_bad_integer_env_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "lots")
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})


def test_demo_mode_off_by_default_in_production(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    monkeypatch.delenv("DEMO_MODE", raising=False)
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://u:p@h/db")
    cfg = load_config(tmp_path, {"APP_ENV": "production"})
    assert cfg["DEMO_MODE"] is False


def test_model_flag_alerts_ignores_case(tmp_path, monkeypatch):
    monkeypatch.delenv("MODEL_FLAG_ALERTS", raising=False)
    assert load_config(tmp_path, {"APP_ENV": "test"})["MODEL_FLAG_ALERTS"] == "off"
    monkeypatch.setenv("MODEL_FLAG_ALERTS", "Off")
    assert load_config(tmp_path, {"APP_ENV": "test"})["MODEL_FLAG_ALERTS"] == "off"
    monkeypatch.setenv("MODEL_FLAG_ALERTS", "sometimes")
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})
