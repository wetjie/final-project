"""Database models, based on the FYP1 ERD (Figure 4.5.1).

Deviations from the ERD, and why (see docs/api.md):
- Gait metrics are stored one row each with value, unit and status
  (measured / estimated / unavailable): stride length, step width and speed
  cannot be measured with one uncalibrated camera, so they cannot be plain
  numeric columns.
- StrokeRiskAssessment has no risk score or confidence: no validated model
  exists. `assessments` holds method / outcome / reasons / disclaimer.
- GaitRecord and HistoricalTrend are computed from stored metrics by the
  trends endpoint instead of being stored copies.
- Setting.alertThreshold is omitted: no validated threshold exists; the M8 alert rules are
  fixed design choices (docs/m8-protocol.md), not a per-user sensitivity.
- `devices` is added (not in the ERD) for the ESP32 camera (M7).
- `password_resets` is added (19 Dec 2026, docs/app-issues.md U86) for forgot-password codes sent by email; the FYP2
  report's ERD shows it as PasswordReset.

IDs are UUID4 strings; times are stored as naive UTC and serialised with "Z".
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa

from .extensions import db


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _front_note() -> str:
    """gait_engine.frontal.FRONT_NOTE (the engine is imported lazily, as in app.analysis)."""
    from .analysis import load_engine
    load_engine()
    from gait_engine.frontal import FRONT_NOTE
    return FRONT_NOTE


family_elderly = db.Table(
    "family_elderly",
    db.Column("family_member_id", db.String(36), db.ForeignKey("family_members.id", ondelete="CASCADE"), primary_key=True),
    db.Column("elderly_id", db.String(36), db.ForeignKey("elderly_users.id", ondelete="CASCADE"), primary_key=True),
    db.Column("created_at", db.DateTime, nullable=False, default=utcnow),
)


class Account(db.Model):
    __tablename__ = "accounts"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="active")   # active | disabled
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    family_member = db.relationship("FamilyMember", back_populates="account", uselist=False,
                                    cascade="all, delete-orphan")


class RefreshToken(db.Model):
    __tablename__ = "refresh_tokens"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    account_id = db.Column(db.String(36), db.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)    # sha256 of the token; token itself never stored
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class PasswordReset(db.Model):
    """A forgot-password code emailed to the account (docs/app-issues.md U86). Only a keyed hash of the code is kept;
    it works once (used_at), until expires_at, for at most a few tries (attempts). A newer code ends the older ones."""
    __tablename__ = "password_resets"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    account_id = db.Column(db.String(36), db.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    code_hash = db.Column(db.String(64), nullable=False)       # HMAC-SHA256(SECRET_KEY, account id + code)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    used_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class FamilyMember(db.Model):
    __tablename__ = "family_members"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    account_id = db.Column(db.String(36), db.ForeignKey("accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    phone_number = db.Column(db.String(32))
    relationship = db.Column(db.String(64))
    account = db.relationship("Account", back_populates="family_member")
    setting = db.relationship("Setting", back_populates="family_member", uselist=False, cascade="all, delete-orphan")
    elderly = db.relationship("ElderlyUser", secondary=family_elderly, back_populates="family_members")
    push_tokens = db.relationship("PushToken", back_populates="family_member", cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "email": self.account.email, "full_name": self.full_name,
                "phone_number": self.phone_number, "relationship": self.relationship}


class Setting(db.Model):
    __tablename__ = "settings"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    family_member_id = db.Column(db.String(36), db.ForeignKey("family_members.id", ondelete="CASCADE"),
                                 unique=True, nullable=False)
    notification_enabled = db.Column(db.Boolean, nullable=False, default=True)
    # en | zh: the app's language and the language of this member's alerts and pushes (docs/language-protocol.md)
    language = db.Column(db.String(8), nullable=False, default="en", server_default="en")
    # push each kind of alert to this member's phone (docs/app-issues.md U48); off = inbox only, and the camera
    # notices leave the inbox too (U97)
    alert_sway = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    alert_walking = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    alert_camera = db.Column(db.Boolean, nullable=False, default=True, server_default=sa.true())
    family_member = db.relationship("FamilyMember", back_populates="setting")

    def to_dict(self):
        return {"notification_enabled": self.notification_enabled, "language": self.language,
                "alert_sway": self.alert_sway, "alert_walking": self.alert_walking, "alert_camera": self.alert_camera}

    def pushes(self, alert_type: str) -> bool:
        """Whether this member wants a push for this kind of alert."""
        kind = ALERT_KINDS.get(alert_type)
        return self.notification_enabled and (kind is None or getattr(self, kind))


# which switch covers which alert type (U48); unknown types follow notification_enabled only
ALERT_KINDS = {"sway_change": "alert_sway", "gait_change": "alert_walking", "gait_pattern_flag": "alert_walking",
               "gait_pattern_flag_repeated": "alert_walking", "device_offline": "alert_camera",
               "device_online": "alert_camera"}


class PushToken(db.Model):
    """A phone that receives this family member's push notifications (Firebase Cloud Messaging registration token).
    A token belongs to one app install: when another account signs in on that phone it moves to that account."""
    __tablename__ = "push_tokens"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    family_member_id = db.Column(db.String(36), db.ForeignKey("family_members.id", ondelete="CASCADE"),
                                 nullable=False, index=True)
    token = db.Column(db.String(512), nullable=False, unique=True)
    platform = db.Column(db.String(16), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    family_member = db.relationship("FamilyMember", back_populates="push_tokens")


class ElderlyUser(db.Model):
    __tablename__ = "elderly_users"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    full_name = db.Column(db.String(120), nullable=False)
    age = db.Column(db.Integer)
    gender = db.Column(db.String(16))
    height_cm = db.Column(db.Integer)            # optional; lets the engine ESTIMATE distances (metres)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    family_members = db.relationship("FamilyMember", secondary=family_elderly, back_populates="elderly")
    sessions = db.relationship("MonitoringSession", back_populates="elderly", cascade="all, delete-orphan")
    devices = db.relationship("Device", back_populates="elderly", cascade="all, delete-orphan")
    # SQLite does not enforce ON DELETE CASCADE here (no PRAGMA foreign_keys), so deleting a profile
    # removes these through the ORM (privacy: nothing of the person is left behind)
    day_assessments = db.relationship("DayAssessment", cascade="all, delete-orphan", passive_deletes=False)
    notifications = db.relationship("Notification", cascade="all, delete-orphan", passive_deletes=False)

    def to_dict(self):
        return {"id": self.id, "full_name": self.full_name, "age": self.age, "gender": self.gender,
                "height_cm": self.height_cm, "created_at": iso(self.created_at)}


class Device(db.Model):
    __tablename__ = "devices"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    elderly_id = db.Column(db.String(36), db.ForeignKey("elderly_users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(64), nullable=False)
    key_hash = db.Column(db.String(64), unique=True, nullable=False)     # sha256 of the device key
    is_simulated = db.Column(db.Boolean, nullable=False, default=False)  # mock device (demo mode)
    last_seen_at = db.Column(db.DateTime)                                # set only when the device contacts us
    firmware_version = db.Column(db.String(32))
    last_heartbeat = db.Column(db.JSON)          # what the device last reported (rssi, uptime, fps ...)
    camera_vfov_deg = db.Column(db.Float)        # vertical field of view of the sent frames, entered by the owner
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    # when the family last said the camera was moved; per-walk baselines (sway) start again from here
    # (docs/sway-anomaly-protocol.md, baseline version 2). None = not moved since it was registered.
    placed_at = db.Column(db.DateTime)
    # camera control from the app (docs/camera-control.md): the family's switch, what the camera last reported,
    # and the end of the current live-picture lease (None = no picture)
    detection_wanted = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    detection_on = db.Column(db.Boolean)
    detection_reported_at = db.Column(db.DateTime)
    preview_until = db.Column(db.DateTime)
    # the last live frame (firmware 0.10+ sends one a second while it records): recording is measured from it
    # (docs/app-issues.md U53). None = this camera has never sent one (older firmware).
    live_frame_at = db.Column(db.DateTime)
    elderly = db.relationship("ElderlyUser", back_populates="devices")

    def preview_active(self) -> bool:
        return self.preview_until is not None and self.preview_until > utcnow()

    def status(self, offline_after_s: int) -> str:
        """never_seen / online / offline, from real contact times only (never invented)."""
        if self.last_seen_at is None:
            return "never_seen"
        return "online" if (utcnow() - self.last_seen_at).total_seconds() <= offline_after_s else "offline"

    # what the camera is doing now, from contact times only (supervisor's request, 4 Dec 2026). The board calls
    # every 5-10 s while it waits, makes no call while it records (at most 45 s), then uploads chunk by chunk.
    WAITING_GAP_S = 15          # a call within this: it is waiting (watching or idle)
    RECORDING_GAP_S = 60        # silent for longer than WAITING_GAP_S and up to this, with no upload: recording
    UPLOAD_RECENT_S = 30        # a receiving walk and a call within this: uploading
    LIVE_RECENT_S = 5           # a live frame within this and no upload: recording (frames come about 1 s apart)

    def activity(self, offline_after_s: int) -> dict:
        """never_seen / live_picture / uploading / recording (estimated) / watching / idle / not_responding /
        offline."""
        def say(state, note, estimated=False):
            return {"state": state, "estimated": estimated, "note": note, "since": iso(self.last_seen_at)}
        if self.last_seen_at is None:
            return say("never_seen", "The camera has not been in contact yet.")
        gap = (utcnow() - self.last_seen_at).total_seconds()
        if gap > offline_after_s:
            return say("offline", "No contact for longer than the offline time.")
        receiving = MonitoringSession.query.filter_by(device_id=self.id, status="receiving").first() is not None
        if receiving and gap <= self.UPLOAD_RECENT_S:
            return say("uploading", "A walk is being sent to the server.")
        live_gap = None if self.live_frame_at is None else (utcnow() - self.live_frame_at).total_seconds()
        if live_gap is not None and live_gap <= self.LIVE_RECENT_S:
            return say("recording", "Recording a walk: its live frames are arriving.")
        if self.preview_active() and gap <= self.WAITING_GAP_S:
            return say("live_picture", "Showing the live picture; walks are not recorded meanwhile.")
        if gap <= self.WAITING_GAP_S:
            return (say("watching", "Waiting for someone to walk past.") if self.detection_on
                    else say("idle", "Watching for walks is off."))
        # the silence guess only for a camera that never sends live frames, and never while detection is off (U53)
        if gap <= self.RECORDING_GAP_S and not receiving and self.live_frame_at is None and self.detection_on:
            return say("recording", "Estimated: the camera makes no call while it records (up to 45 s).", True)
        return say("not_responding", "No call for over a minute; it may be busy or losing Wi-Fi.")

    def to_dict(self, offline_after_s: int = 180):
        return {"id": self.id, "elderly_id": self.elderly_id, "name": self.name, "is_simulated": self.is_simulated,
                "activity": self.activity(offline_after_s),
                "status": self.status(offline_after_s), "last_seen_at": iso(self.last_seen_at),
                "firmware_version": self.firmware_version, "last_heartbeat": self.last_heartbeat,
                "camera_vfov_deg": self.camera_vfov_deg, "created_at": iso(self.created_at),
                "placed_at": iso(self.placed_at), "detection_wanted": bool(self.detection_wanted),
                "detection_on": self.detection_on, "detection_reported_at": iso(self.detection_reported_at),
                "preview_active": self.preview_active()}


class MonitoringSession(db.Model):
    """ERD GaitMonitoring: one captured walk and its processing state."""
    __tablename__ = "monitoring_sessions"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    elderly_id = db.Column(db.String(36), db.ForeignKey("elderly_users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id = db.Column(db.String(36), db.ForeignKey("devices.id", ondelete="SET NULL"))
    uploaded_by_id = db.Column(db.String(36), db.ForeignKey("family_members.id", ondelete="SET NULL"))
    origin = db.Column(db.String(16), nullable=False)          # device | local_video | simulated
    status = db.Column(db.String(16), nullable=False, default="queued")   # receiving | queued | processing | done | failed
    error_code = db.Column(db.String(64))
    error_message = db.Column(db.String(500))
    attempts = db.Column(db.Integer, nullable=False, default=0)
    motion_detected = db.Column(db.Boolean)                    # PIR trigger (device uploads, M7)
    camera_vfov_deg = db.Column(db.Float)      # upload form, or copied from the device; used for front-view distances
    captured_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    finished_at = db.Column(db.DateTime)
    alerts_checked_at = db.Column(db.DateTime)                 # M8: set once the alert rules ran on this walk
    # why this walk is left out of the day values, day results and personal baselines (e.g. an acted sway walk
    # of a test, a duplicate recording); the walk and its analysis are kept. None = counted as usual.
    excluded_reason = db.Column(db.String(200))
    elderly = db.relationship("ElderlyUser", back_populates="sessions")
    video = db.relationship("GaitVideo", back_populates="session", uselist=False, cascade="all, delete-orphan")
    analysis = db.relationship("GaitAnalysis", back_populates="session", uselist=False, cascade="all, delete-orphan")

    def summary(self):
        a = self.analysis
        return {
            "id": self.id, "elderly_id": self.elderly_id, "origin": self.origin, "status": self.status,
            "captured_at": iso(self.captured_at), "created_at": iso(self.created_at),
            "finished_at": iso(self.finished_at), "camera_vfov_deg": self.camera_vfov_deg,
            "excluded_reason": self.excluded_reason,
            "quality_passed": None if a is None else a.quality_passed,
            "view": None if a is None else a.view,
            "cycles_detected": None if a is None else a.cycles_detected,
            "sway_peak": None if a is None else a.sway_peak,
            "assessment_outcome": None if a is None or a.assessment is None else a.assessment.outcome,
            # yellow walk (docs/yellow-walk-plan.md): the level and the names of the metrics that are off
            "attention": None if a is None or a.attention is None else {
                "level": a.attention.get("level"), "basis": a.attention.get("basis"),
                "metrics": [m["metric"] for m in a.attention.get("metrics", [])],
                "baseline_days": a.attention.get("baseline_days"), "needed_days": a.attention.get("needed_days")},
            # why a walk has no result (docs/app-issues.md U22): the failure's code, or the first quality issue
            "error_code": self.error_code,
            "quality_issue": (None if a is None or a.quality_passed or not a.quality_issues
                              else {k: a.quality_issues[0].get(k) for k in ("code", "message")}),
        }


class GaitVideo(db.Model):
    __tablename__ = "gait_videos"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    session_id = db.Column(db.String(36), db.ForeignKey("monitoring_sessions.id", ondelete="CASCADE"),
                           unique=True, nullable=False)
    stored_path = db.Column(db.String(500))       # NULL once deleted (privacy)
    original_filename = db.Column(db.String(255))
    video_format = db.Column(db.String(16))       # mp4 ... or "jpeg_burst" (device chunks in a folder)
    frame_count = db.Column(db.Integer)
    file_size = db.Column(db.Integer)
    duration_s = db.Column(db.Float)
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    deleted_at = db.Column(db.DateTime)
    session = db.relationship("MonitoringSession", back_populates="video")

    def to_dict(self):
        return {"original_filename": self.original_filename, "video_format": self.video_format,
                "frame_count": self.frame_count,
                "file_size": self.file_size, "duration_s": self.duration_s, "width": self.width,
                "height": self.height, "stored": self.stored_path is not None, "deleted_at": iso(self.deleted_at)}


class GaitAnalysis(db.Model):
    __tablename__ = "gait_analyses"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    session_id = db.Column(db.String(36), db.ForeignKey("monitoring_sessions.id", ondelete="CASCADE"),
                           unique=True, nullable=False)
    schema_version = db.Column(db.String(8), nullable=False)
    quality_passed = db.Column(db.Boolean, nullable=False)
    view = db.Column(db.String(8))                 # side | front | NULL
    frames_total = db.Column(db.Integer, nullable=False)
    frames_with_pose = db.Column(db.Integer, nullable=False)
    fps = db.Column(db.Float)
    duration_s = db.Column(db.Float)
    mean_landmark_visibility = db.Column(db.Float)
    cycles_detected = db.Column(db.Integer, nullable=False, default=0)
    quality_issues = db.Column(db.JSON, nullable=False, default=list)   # [{code, message}]
    warnings = db.Column(db.JSON, nullable=False, default=list)
    engine_versions = db.Column(db.JSON, nullable=False, default=dict)
    analysed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    # front view only, experimental (docs/sway-alert-protocol.md): sideways hip sway in torso lengths
    sway_peak = db.Column(db.Float)
    sway_median = db.Column(db.Float)
    sway_strides = db.Column(db.Integer)
    # front view only: steady stride durations (s), pooled per day for variability (docs/front-older-protocol.md)
    steady_strides = db.Column(db.JSON)
    # front view only, experimental (docs/sway-anomaly-protocol.md): 1 s feature windows for the personal sway
    # anomaly score; None before engine schema 9
    sway_windows = db.Column(db.JSON)
    # any recording with poses, experimental (owner's decision 30 Nov 2026; docs/stability-protocol.md): the start
    # (s into the recording) and the posture of a possible fall; None = no fall seen, never "did not fall"
    fall_at_s = db.Column(db.Float)
    fall_reason = db.Column(db.String(120))
    # yellow walks (docs/yellow-walk-plan.md): {level: yellow | none | not_judged, basis, metrics, ...}; NULL = not
    # checked (walks before 7 Dec 2026, or YELLOW_WALKS off)
    attention = db.Column(db.JSON)
    session = db.relationship("MonitoringSession", back_populates="analysis")
    metrics = db.relationship("GaitMetric", back_populates="analysis", cascade="all, delete-orphan",
                              order_by="GaitMetric.name")
    assessment = db.relationship("Assessment", back_populates="analysis", uselist=False, cascade="all, delete-orphan")
    strides = db.relationship("GaitStride", back_populates="analysis", cascade="all, delete-orphan",
                              order_by="GaitStride.start_s")

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "quality": {"passed": self.quality_passed, "view": self.view, "frames_total": self.frames_total,
                        "frames_with_pose": self.frames_with_pose, "fps": self.fps, "duration_s": self.duration_s,
                        "mean_landmark_visibility": self.mean_landmark_visibility, "issues": self.quality_issues},
            "cycles_detected": self.cycles_detected,
            "metrics": {m.name: m.to_dict() for m in self.metrics},
            "strides": [s.to_dict() for s in self.strides],
            "steady_strides": None if self.steady_strides is None else len(self.steady_strides),
            "sway_windows": None if self.sway_windows is None else len(self.sway_windows),
            "sway": None if self.sway_strides is None else {
                "peak": self.sway_peak, "median": self.sway_median, "strides": self.sway_strides,
                "unit": "torso lengths",
                # the project rules: front-view values carry FRONT_NOTE (sway uses that detector's strides)
                "note": f"{_front_note()}; experimental sideways hip sway measure, not yet validated"},
            "fall": None if self.fall_at_s is None else {"time_s": self.fall_at_s, "reason": self.fall_reason},
            "warnings": self.warnings,
            "engine_versions": self.engine_versions,
            "analysed_at": iso(self.analysed_at),
            "assessment": None if self.assessment is None else self.assessment.to_dict(),
            "attention": self.attention,
        }


class GaitMetric(db.Model):
    __tablename__ = "gait_metrics"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    analysis_id = db.Column(db.String(36), db.ForeignKey("gait_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(48), nullable=False)
    value = db.Column(db.Float)
    unit = db.Column(db.String(16), nullable=False)
    status = db.Column(db.String(16), nullable=False)    # measured | estimated | unavailable
    note = db.Column(db.String(500))
    interval_low = db.Column(db.Float)     # 95 % bootstrap interval over the walk's strides (engine schema 5+)
    interval_high = db.Column(db.Float)
    analysis = db.relationship("GaitAnalysis", back_populates="metrics")
    __table_args__ = (db.UniqueConstraint("analysis_id", "name"),)

    def to_dict(self):
        interval = None if self.interval_low is None else [self.interval_low, self.interval_high]
        return {"value": self.value, "unit": self.unit, "status": self.status, "note": self.note,
                "interval": interval}


class GaitStride(db.Model):
    """One gait cycle that passed the engine's checks (engine schema 5+), so short
    walks on the same day can be pooled for variability and symmetry."""
    __tablename__ = "gait_strides"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    analysis_id = db.Column(db.String(36), db.ForeignKey("gait_analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    side = db.Column(db.String(8), nullable=False)        # left | right
    start_s = db.Column(db.Float, nullable=False)          # heel-strike time within the recording
    duration_s = db.Column(db.Float, nullable=False)
    stance_pct = db.Column(db.Float)                       # NULL when the toe off was not seen / implausible
    analysis = db.relationship("GaitAnalysis", back_populates="strides")

    def to_dict(self):
        return {"side": self.side, "start_s": self.start_s, "duration_s": self.duration_s,
                "stance_pct": self.stance_pct}


class Assessment(db.Model):
    """ERD StrokeRiskAssessment, without a risk score: awareness only, never a diagnosis."""
    __tablename__ = "assessments"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    analysis_id = db.Column(db.String(36), db.ForeignKey("gait_analyses.id", ondelete="CASCADE"), unique=True, nullable=False)
    method = db.Column(db.String(24), nullable=False)    # experimental_rules | random_forest
    outcome = db.Column(db.String(24), nullable=False)   # flagged | no_flag_raised | not_assessed
    reasons = db.Column(db.JSON, nullable=False, default=list)
    model_version = db.Column(db.String(64))
    model_score = db.Column(db.Float)                    # RF only; a model score, not a probability
    disclaimer = db.Column(db.String(300), nullable=False)
    assessed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    analysis = db.relationship("GaitAnalysis", back_populates="assessment")

    def to_dict(self):
        return {"method": self.method, "outcome": self.outcome, "reasons": self.reasons,
                "model_version": self.model_version, "model_score": self.model_score,
                "disclaimer": self.disclaimer, "assessed_at": iso(self.assessed_at)}


class DayAssessment(db.Model):
    """FINAL assessment of one person's day, one view, real or simulated (docs/m4-daily-protocol.md):
    the strides of that day's walks pooled and assessed once, after the local day has ended.
    Only these raise gait_pattern_flag alerts. The provisional "today so far" is never stored."""
    __tablename__ = "day_assessments"
    __table_args__ = (db.UniqueConstraint("elderly_id", "day", "view", "simulated", name="uq_day_assessment"),)
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    elderly_id = db.Column(db.String(36), db.ForeignKey("elderly_users.id", ondelete="CASCADE"), nullable=False,
                           index=True)
    day = db.Column(db.Date, nullable=False)                 # local day (LOCAL_TIMEZONE)
    view = db.Column(db.String(8), nullable=False)           # side | front
    simulated = db.Column(db.Boolean, nullable=False)
    walks = db.Column(db.Integer, nullable=False)
    strides = db.Column(db.Integer, nullable=False)
    method = db.Column(db.String(24), nullable=False)
    outcome = db.Column(db.String(24), nullable=False)       # flagged | no_flag_raised | not_assessed
    reasons = db.Column(db.JSON, nullable=False, default=list)
    model_version = db.Column(db.String(64))
    model_score = db.Column(db.Float)                        # RF only; a model score, not a probability
    disclaimer = db.Column(db.String(300), nullable=False)
    assessed_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    attention = db.Column(db.JSON)        # the day's yellow level (app.attention.day_attention); NULL = not yet

    def to_dict(self):
        return {"date": self.day.isoformat(), "view": self.view, "simulated": self.simulated, "final": True,
                "attention": self.attention,
                "walks": self.walks, "strides": self.strides, "method": self.method, "outcome": self.outcome,
                "reasons": self.reasons, "model_version": self.model_version, "model_score": self.model_score,
                "disclaimer": self.disclaimer, "assessed_at": iso(self.assessed_at)}


class Notification(db.Model):
    """ERD AlertNotification (Milestone 8, docs/m8-protocol.md). The row itself is the in-app
    inbox entry; `push_status` is the separate push channel."""
    __tablename__ = "notifications"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    family_member_id = db.Column(db.String(36), db.ForeignKey("family_members.id", ondelete="CASCADE"),
                                 nullable=False, index=True)
    elderly_id = db.Column(db.String(36), db.ForeignKey("elderly_users.id", ondelete="CASCADE"), index=True)
    session_id = db.Column(db.String(36), db.ForeignKey("monitoring_sessions.id", ondelete="SET NULL"))
    alert_type = db.Column(db.String(32), nullable=False)
    message = db.Column(db.String(1000), nullable=False)
    details = db.Column(db.JSON, nullable=False, default=dict)
    dedup_key = db.Column(db.String(160), nullable=False)
    is_simulated = db.Column(db.Boolean, nullable=False, default=False)
    # not_configured | muted | pending | sent | failed | no_device (push on, but no phone registered)
    push_status = db.Column(db.String(16), nullable=False, default="not_configured")
    push_attempts = db.Column(db.Integer, nullable=False, default=0)
    sent_at = db.Column(db.DateTime)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    __table_args__ = (db.UniqueConstraint("family_member_id", "dedup_key"),)

    def to_dict(self, lang: str | None = None):
        """`lang`: show the message in that language when the notification kept its text key (U73)."""
        from .alert_texts import TEXT_KEY, message_in
        details = {k: v for k, v in (self.details or {}).items() if k != TEXT_KEY}
        if lang is None:
            message = self.message
        else:
            from .alerts import text_spec
            message = message_in(self.message, text_spec(self), self.is_simulated, lang)
        return {"id": self.id, "elderly_id": self.elderly_id, "session_id": self.session_id,
                "alert_type": self.alert_type, "message": message, "details": details,
                "is_simulated": self.is_simulated, "push_status": self.push_status, "sent_at": iso(self.sent_at),
                "is_read": self.is_read, "created_at": iso(self.created_at)}
