"""Configuration loaded from environment variables.

Nothing machine-specific or secret is hard-coded here. Copy `.env.example`
to `.env` (never commit `.env`) and edit the values.
"""
from __future__ import annotations

import os
import secrets
import warnings
from pathlib import Path

VALID_ENVS = {"development", "test", "production"}


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{name} must be true/false, got {raw!r}")


def _int(name: str, default: int, minimum: int = 0) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got {value}")
    return value


def load_config(instance_path: str | os.PathLike, overrides: dict | None = None) -> dict:
    """Build the Flask config dict from the environment.

    `overrides` lets tests inject values without touching the environment.
    """
    overrides = dict(overrides or {})
    app_env = overrides.pop("APP_ENV", None) or os.environ.get("APP_ENV", "development")
    app_env = app_env.strip().lower()
    if app_env not in VALID_ENVS:
        raise ConfigError(f"APP_ENV must be one of {sorted(VALID_ENVS)}, got {app_env!r}")

    instance = Path(instance_path)

    secret_key = os.environ.get("SECRET_KEY", "").strip()
    if not secret_key:
        if app_env == "production":
            raise ConfigError("SECRET_KEY must be set in production.")
        # Development/test only: an ephemeral key. Sessions and tokens signed
        # with it stop working when the server restarts.
        secret_key = secrets.token_urlsafe(48)
        if app_env == "development":
            warnings.warn(
                "SECRET_KEY is not set; using a temporary key for this run only.",
                RuntimeWarning,
                stacklevel=2,
            )
    elif app_env == "production" and len(secret_key) < 32:
        raise ConfigError("SECRET_KEY must be at least 32 characters in production.")

    default_db = f"sqlite:///{(instance / 'papa_go.db').as_posix()}"
    database_url = os.environ.get("DATABASE_URL", "").strip() or default_db
    if app_env == "production" and database_url.startswith("sqlite"):
        warnings.warn("Production is using SQLite; use MySQL/PostgreSQL on Azure.", RuntimeWarning, stacklevel=2)

    upload_dir = os.environ.get("UPLOAD_DIR", "").strip() or str(instance / "uploads")

    config = {
        "APP_ENV": app_env,
        "TESTING": app_env == "test",
        "SECRET_KEY": secret_key,
        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_ENGINE_OPTIONS": {"pool_pre_ping": True},
        "UPLOAD_DIR": upload_dir,
        # Hard request size cap (bytes); protects the multipart parser.
        "MAX_CONTENT_LENGTH": _int("MAX_UPLOAD_MB", 25, minimum=1) * 1024 * 1024,
        # 0 = delete captured frames as soon as analysis finishes.
        "FRAME_RETENTION_HOURS": _int("FRAME_RETENTION_HOURS", 0),
        # Random Forests (Milestone 4), tried in order: v2 needs the person's age, v2_noage does not.
        # Each is used only if its .card.json is next to it and passed its protocol.
        "GAIT_MODEL_PATHS": [x for x in os.environ.get("GAIT_MODEL_PATHS", ";".join(
            str(Path(__file__).resolve().parents[2] / "training" / "models" / f"{v}.joblib")
            for v in ("gait_rf_v2", "gait_rf_v2_noage"))).split(";") if x],
        # Demo mode enables the mock device and labels all its data SIMULATED.
        "DEMO_MODE": _bool("DEMO_MODE", app_env != "production"),
        "ACCESS_TOKEN_MINUTES": _int("ACCESS_TOKEN_MINUTES", 60, minimum=1),
        "REFRESH_TOKEN_DAYS": _int("REFRESH_TOKEN_DAYS", 7, minimum=1),
        # A device is "offline" when it has not been in contact for this long (3 missed 60 s heartbeats).
        "DEVICE_OFFLINE_AFTER_S": _int("DEVICE_OFFLINE_AFTER_S", 180, minimum=10),
        # A device session that has not been finished after this long is marked failed (upload_incomplete).
        "DEVICE_SESSION_TIMEOUT_MIN": _int("DEVICE_SESSION_TIMEOUT_MIN", 10, minimum=1),
        # thread = background worker (uploads return 202); sync = analyse inside the request; queue = put the walk on
        # an Azure Storage queue for the Azure Function, which also runs the sweep (docs/azure-functions.md)
        "ANALYSIS_MODE": os.environ.get("ANALYSIS_MODE", "thread").strip().lower(),
        # queue mode: the storage account's connection string (a secret: app setting only) and the queue's name
        "ANALYSIS_QUEUE_CONNECTION": os.environ.get("ANALYSIS_QUEUE_CONNECTION", "").strip(),
        "ANALYSIS_QUEUE_NAME": os.environ.get("ANALYSIS_QUEUE_NAME", "").strip() or "walk-analysis",
        # Alerts (Milestone 8, docs/m8-protocol.md): design choices, not clinically validated thresholds.
        "LOCAL_TIMEZONE": os.environ.get("LOCAL_TIMEZONE", "").strip() or "Asia/Kuala_Lumpur",
        "ALERT_REPEAT_DAYS": _int("ALERT_REPEAT_DAYS", 2, minimum=2),
        "ALERT_REPEAT_WINDOW_DAYS": _int("ALERT_REPEAT_WINDOW_DAYS", 7, minimum=2),
        "BASELINE_DAYS": _int("BASELINE_DAYS", 28, minimum=7),
        "BASELINE_MIN_DAYS": _int("BASELINE_MIN_DAYS", 7, minimum=3),
        # docs/home-baseline-protocol.md: experimental, off until its home test passes
        "BASELINE_ASYMMETRY_ALERT": _bool("BASELINE_ASYMMETRY_ALERT", False),
        # docs/sway-alert-protocol.md: per-walk sudden-sway alert, experimental, off until its home test passes
        "SWAY_ALERT": _bool("SWAY_ALERT", False),
        # docs/yellow-walk-plan.md (owner, 7 Dec 2026): yellow walks and days; a push only after RUN_LENGTH yellow
        # walks in a row; the day-level walking alerts (gait_change, gait_pattern_flag) become a yellow day instead
        "YELLOW_WALKS": _bool("YELLOW_WALKS", True),
        # experimental possible-fall alert, shipped below its validation bar on the owner's decision (30 Nov 2026;
        # docs/stability-protocol.md); off unless set
        "FALL_ALERT": _bool("FALL_ALERT", False),
        # plan B, live fall check while the camera records (docs/live-fall-protocol.md); off unless set
        "LIVE_FALL": _bool("LIVE_FALL", False),
        "LIVE_FALL_ASYNC": _bool("LIVE_FALL_ASYNC", True),   # the check runs beside the request, newest frame only
        # web: the check runs in this app; queue: frames go to the Storage queue LIVE_QUEUE_NAME and the Azure
        # Function runs the check (owner, 6 Dec 2026), so the pose model does not share the web app's CPU
        "LIVE_FALL_MODE": os.environ.get("LIVE_FALL_MODE", "").strip().lower() or "web",
        "LIVE_QUEUE_NAME": os.environ.get("LIVE_QUEUE_NAME", "").strip() or "live-frames",
        # LF-14: follow the person from one live frame to the next; off = each picture alone (before 20 Dec 2026)
        "LIVE_TRACK": _bool("LIVE_TRACK", True),
        "LIVE_WINDOW_S": _int("LIVE_WINDOW_S", 15, minimum=5),
        "LIVE_ALERT_GAP_S": _int("LIVE_ALERT_GAP_S", 120, minimum=10),
        "LIVE_FALL_FLAG_S": _int("LIVE_FALL_FLAG_S", 60, minimum=5),   # LF-10
        "LIVE_FRAME_MAX_BYTES": _int("LIVE_FRAME_MAX_BYTES", 200_000, minimum=10_000),
        # device IDs (comma-separated) whose walks form ONE sway baseline although they are different cameras; empty =
        # every camera placement has its own baseline (docs/sway-anomaly-protocol.md rule 2)
        "SWAY_SHARED_BASELINE_DEVICES": [d.strip() for d in os.environ.get("SWAY_SHARED_BASELINE_DEVICES", "").split(",")
                                         if d.strip()],
        # docs/home-baseline-protocol.md, seventeenth change: the day's stance-based model inputs from the stances of
        # the last N local days (median per side, >= 20 per side); 0 = off (the day's own stances) until it passes
        "DAY_STANCE_WINDOW_DAYS": _int("DAY_STANCE_WINDOW_DAYS", 0, minimum=0),
        # docs/home-baseline-protocol.md, nineteenth change: the day's own stance features only with at least this many
        # plausible stances on each side (6 = a lab training row's usual count); on since 13 Nov 2026 (owner); 0 = off
        "DAY_MIN_STANCES_PER_SIDE": _int("DAY_MIN_STANCES_PER_SIDE", 6, minimum=0),
        # gait model day flags: on (alert), off (information only), with_baseline_change (alert only when the same
        # day also has a personal-baseline change). off since 1 Nov 2026 (owner): repeated false flags on a healthy
        # adult's home front-view walks. Supervisor still to confirm (docs/home-baseline-protocol.md item 4)
        "MODEL_FLAG_ALERTS": os.environ.get("MODEL_FLAG_ALERTS", "").strip().lower() or "off",
        "ALERT_SWEEP_S": _int("ALERT_SWEEP_S", 300, minimum=30),
        # none = in-app inbox only; log = write pushes to the log (demo); fcm = Firebase Cloud Messaging (app.push_fcm)
        "PUSH_PROVIDER": os.environ.get("PUSH_PROVIDER", "none").strip().lower(),
        # fcm: path of the Firebase service account JSON (a secret: keep it git-ignored, e.g. under backend/instance/)
        "FCM_SERVICE_ACCOUNT_FILE": os.environ.get("FCM_SERVICE_ACCOUNT_FILE", "").strip(),
        # Forgot-password emails (docs/app-issues.md U86): none = not available (the app says so); log = write them to
        # the log (development only: the log then holds the code); acs = Azure Communication Services Email (app.mailer)
        "EMAIL_PROVIDER": os.environ.get("EMAIL_PROVIDER", "none").strip().lower(),
        # acs: the Communication Services resource's connection string (a secret: app setting, never in the repo)
        "ACS_CONNECTION_STRING": os.environ.get("ACS_CONNECTION_STRING", "").strip(),
        # acs: the sender address of the linked email domain, e.g. DoNotReply@<id>.azurecomm.net
        "EMAIL_SENDER": os.environ.get("EMAIL_SENDER", "").strip(),
        # Browser origins allowed to call the API (the Flutter web build during development, M6).
        # Empty = no CORS headers at all. The Android app is not a browser and does not need this.
        "CORS_ORIGINS": [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()],
        "JSON_SORT_KEYS": False,
    }
    config.update(overrides)
    if config["ANALYSIS_MODE"] not in ("thread", "sync", "queue"):
        raise ConfigError(f"ANALYSIS_MODE must be 'thread', 'sync' or 'queue', got {config['ANALYSIS_MODE']!r}")
    if config["LIVE_FALL_MODE"] not in ("web", "queue"):
        raise ConfigError("LIVE_FALL_MODE must be web or queue.")
    if config["LIVE_FALL_MODE"] == "queue" and not config["ANALYSIS_QUEUE_CONNECTION"]:
        raise ConfigError("LIVE_FALL_MODE=queue needs ANALYSIS_QUEUE_CONNECTION: the storage account's connection string.")
    if config["ANALYSIS_MODE"] == "queue" and not config["ANALYSIS_QUEUE_CONNECTION"]:
        raise ConfigError("ANALYSIS_MODE=queue needs ANALYSIS_QUEUE_CONNECTION: the storage account's connection string.")
    if config["PUSH_PROVIDER"] not in ("none", "log", "fcm"):
        raise ConfigError(f"PUSH_PROVIDER must be 'none', 'log' or 'fcm', got {config['PUSH_PROVIDER']!r}")
    if config["PUSH_PROVIDER"] == "fcm" and not os.path.isfile(config["FCM_SERVICE_ACCOUNT_FILE"]):
        raise ConfigError("PUSH_PROVIDER=fcm needs FCM_SERVICE_ACCOUNT_FILE: the path of the Firebase service account JSON.")
    if config["EMAIL_PROVIDER"] not in ("none", "log", "acs"):
        raise ConfigError(f"EMAIL_PROVIDER must be 'none', 'log' or 'acs', got {config['EMAIL_PROVIDER']!r}")
    if config["EMAIL_PROVIDER"] == "acs" and not (config["ACS_CONNECTION_STRING"] and config["EMAIL_SENDER"]):
        raise ConfigError("EMAIL_PROVIDER=acs needs ACS_CONNECTION_STRING and EMAIL_SENDER.")
    if config["MODEL_FLAG_ALERTS"] not in ("on", "off", "with_baseline_change"):
        raise ConfigError(f"MODEL_FLAG_ALERTS must be on, off or with_baseline_change, got {config['MODEL_FLAG_ALERTS']!r}")
    if "*" in config["CORS_ORIGINS"]:
        raise ConfigError("CORS_ORIGINS must list exact origins, not '*'.")
    try:
        from zoneinfo import ZoneInfo
        ZoneInfo(config["LOCAL_TIMEZONE"])
    except Exception as exc:
        raise ConfigError(f"LOCAL_TIMEZONE is not a known time zone: {config['LOCAL_TIMEZONE']!r}") from exc
    return config
