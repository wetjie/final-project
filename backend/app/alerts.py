"""Alerts, personal baseline and notifications (Milestone 8, docs/m8-protocol.md).

Awareness only: an alert never diagnoses, predicts or rules out a stroke, and no alert
never means "normal". Every rule is a configurable design choice, not a validated threshold.

- `check_session`: runs after a walk is analysed (gait_pattern_flag, _repeated, gait_change).
- `check_devices`: a camera that had been in contact stops (device_offline).
- `sweep`: failure recovery: walks whose alerts were never checked, device status, push retries.
Each alert becomes one notification per linked family member; `dedup_key` (unique per member)
makes every check safe to repeat.
"""
from __future__ import annotations

import logging
import statistics
from datetime import date, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy.exc import IntegrityError

from .daily import SIMULATED, daily_values, local_date
from .extensions import db
from .models import Assessment, Device, GaitAnalysis, MonitoringSession, Notification, utcnow

log = logging.getLogger(__name__)

FAST_ADVICE = ("If you ever notice sudden face drooping, arm weakness or speech difficulty, call 999 at once: "
               "this system cannot detect those signs.")
NOT_DIAGNOSIS = "This is not a diagnosis."
# Engine mean absolute cadence error on the GPJATK test set (docs/accuracy-protocol.md): a change smaller
# than the engine's own error never alerts. Front uses the larger front-towards value.
CADENCE_ERROR = {"side": 2.6, "front": 5.5}
ALERT_METRIC = "cadence"
# shown in the baseline view as information only; they never alert (docs/m8-protocol.md)
INFO_METRICS = {"stride_time": "high", "stance_time_symmetry_ratio": "high", "swing_time_symmetry_ratio": "high",
                "stride_time_variability": "high"}
MAX_PUSH_ATTEMPTS = 3
SWEEP_LOOKBACK_H = 24
SWEEP_MIN_AGE_S = 120          # leave walks the worker has just finished to the worker


def _cfg(name):
    return current_app.config[name]


def _local_time(dt) -> str:
    tz = ZoneInfo(_cfg("LOCAL_TIMEZONE"))
    return dt.replace(tzinfo=timezone.utc).astimezone(tz).strftime("%d %b %H:%M")


# ---------------------------------------------------------------- personal baseline

def baseline(elderly_id: str, metric: str, view: str, simulated: bool, day: date) -> dict:
    """The person's own range for one metric and view, from reliable days before `day`."""
    days = _cfg("BASELINE_DAYS")
    since = utcnow() - timedelta(days=(utcnow().date() - day).days + days + 2)
    daily = daily_values(elderly_id, metric, since, view=view, simulated=simulated, statuses=("measured",))
    first = day - timedelta(days=days)
    base = [d for d in daily if d["reliable"] and d["value"] is not None
            and first <= date.fromisoformat(d["date"]) < day]
    today = next((d for d in daily if d["date"] == day.isoformat()), None)
    out = {"metric": metric, "view": view, "simulated": simulated, "date": day.isoformat(),
           "baseline_days": len(base), "needed_days": _cfg("BASELINE_MIN_DAYS"),
           "today": today, "mean": None, "sd": None, "limit": None}
    if len(base) < _cfg("BASELINE_MIN_DAYS"):
        out["status"] = "building_baseline"
        return out
    values = [d["value"] for d in base]
    mean, sd = statistics.fmean(values), statistics.stdev(values)
    out["mean"], out["sd"] = round(mean, 3), round(sd, 3)
    if metric == ALERT_METRIC:
        out["limit"] = round(mean - max(3 * sd, CADENCE_ERROR.get(view, max(CADENCE_ERROR.values()))), 3)
        outside = lambda v: v < out["limit"]                                    # noqa: E731
    else:
        out["limit"] = round(mean + 3 * sd, 3) if INFO_METRICS.get(metric) == "high" else round(mean - 3 * sd, 3)
        outside = (lambda v: v > out["limit"]) if INFO_METRICS.get(metric) == "high" else (lambda v: v < out["limit"])
    if today is None or today["value"] is None:
        out["status"] = "no_data_today"
    elif not today["reliable"]:
        out["status"] = "too_few_cycles_today"
    elif outside(today["value"]):
        out["status"] = "changed" if metric == ALERT_METRIC else "outside_personal_range_info"
    else:
        out["status"] = "within_personal_range"
    return out


# ---------------------------------------------------------------- alert rules

def check_session(session: MonitoringSession) -> list[Notification]:
    """Alert rules for one analysed walk. Idempotent (dedup keys). Commits."""
    created = []
    a = session.analysis
    if session.status == "done" and a is not None and a.quality_passed:
        simulated = session.origin == SIMULATED
        day = local_date(session.captured_at)
        name = session.elderly.full_name
        if a.assessment is not None and a.assessment.outcome == "flagged":
            created += _notify(session.elderly, "gait_pattern_flag", (
                f"{name}'s walk at {_local_time(session.captured_at)} was flagged by the gait model: the walking-timing "
                "pattern looks more like people after a stroke than like healthy adults of this age. "
                f"{NOT_DIAGNOSIS} Other conditions, such as joint pain, give similar patterns. Watch whether it "
                f"happens again on other days. {FAST_ADVICE}"),
                {"model_version": a.assessment.model_version, "model_score": a.assessment.model_score,
                 "reasons": a.assessment.reasons[1:], "date": day.isoformat()},
                f"gait_pattern_flag:{session.elderly_id}:{day.isoformat()}", session, simulated)
            created += _repeated_flags(session, day, simulated)
        if a.view in CADENCE_ERROR:
            b = baseline(session.elderly_id, ALERT_METRIC, a.view, simulated, day)
            if b["status"] == "changed":
                t = b["today"]
                created += _notify(session.elderly, "gait_change", (
                    f"{name}'s walking cadence today ({t['value']:.0f} steps/min over {t['cycles']} cycles) is clearly "
                    f"lower than their usual range ({b['mean']:.0f} ± {b['sd']:.1f} steps/min over {b['baseline_days']} "
                    "days). A sudden change can have many causes, such as tiredness, illness, pain or a new medicine. "
                    f"Consider checking in with {name}. {NOT_DIAGNOSIS} {FAST_ADVICE}"),
                    {"baseline": b}, f"gait_change:{session.elderly_id}:{a.view}:{day.isoformat()}", session, simulated)
    session.alerts_checked_at = utcnow()
    db.session.commit()
    return created


def _repeated_flags(session, day, simulated):
    window = _cfg("ALERT_REPEAT_WINDOW_DAYS")
    since = utcnow() - timedelta(days=(utcnow().date() - day).days + window + 1)
    q = (db.session.query(MonitoringSession.captured_at)
         .join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
         .join(Assessment, Assessment.analysis_id == GaitAnalysis.id)
         .filter(MonitoringSession.elderly_id == session.elderly_id, MonitoringSession.status == "done",
                 MonitoringSession.captured_at >= since, Assessment.outcome == "flagged"))
    q = q.filter(MonitoringSession.origin == SIMULATED) if simulated else q.filter(MonitoringSession.origin != SIMULATED)
    first = day - timedelta(days=window - 1)
    flag_days = sorted({d for (t,) in q.all() if first <= (d := local_date(t)) <= day})
    if len(flag_days) < _cfg("ALERT_REPEAT_DAYS"):
        return []
    recent = Notification.query.filter(
        Notification.elderly_id == session.elderly_id, Notification.alert_type == "gait_pattern_flag_repeated",
        Notification.is_simulated.is_(simulated),
        Notification.created_at >= utcnow() - timedelta(days=window)).first()
    if recent is not None:                                 # once per window
        return []
    name = session.elderly.full_name
    return _notify(session.elderly, "gait_pattern_flag_repeated", (
        f"{name}'s walks were flagged by the gait model on {len(flag_days)} different days in the last {window} days. "
        f"Consider checking in with {name} and, if it continues, with a health professional. {NOT_DIAGNOSIS} "
        f"{FAST_ADVICE}"), {"flag_days": [d.isoformat() for d in flag_days], "window_days": window},
        f"gait_pattern_flag_repeated:{session.elderly_id}:{day.isoformat()}", session, simulated)


def check_devices() -> list[Notification]:
    """device_offline, once per offline episode (keyed by the last contact time). Commits."""
    created = []
    offline_after = _cfg("DEVICE_OFFLINE_AFTER_S")
    for d in Device.query.filter(Device.last_seen_at.isnot(None)).all():
        if d.status(offline_after) != "offline":
            continue
        created += _notify(d.elderly, "device_offline", (
            f"The camera '{d.name}' for {d.elderly.full_name} has not been in contact since "
            f"{_local_time(d.last_seen_at)}. Walks are not being monitored until it reconnects."),
            {"device_id": d.id, "last_seen_at": d.last_seen_at.isoformat()},
            f"device_offline:{d.id}:{d.last_seen_at.isoformat()}", None, d.is_simulated)
    db.session.commit()
    return created


# ---------------------------------------------------------------- notifications

def _notify(elderly, alert_type, message, details, dedup_key, session, simulated) -> list[Notification]:
    created = []
    for member in elderly.family_members:
        if Notification.query.filter_by(family_member_id=member.id, dedup_key=dedup_key).first() is not None:
            continue
        n = Notification(family_member_id=member.id, elderly_id=elderly.id,
                         session_id=None if session is None else session.id, alert_type=alert_type,
                         message=("[Simulated] " if simulated else "") + message, details=details,
                         dedup_key=dedup_key, is_simulated=simulated)
        try:
            with db.session.begin_nested():
                db.session.add(n)
        except IntegrityError:                     # created concurrently by the sweep: already there
            continue
        _push(n, member)
        created.append(n)
    return created


def _push(n: Notification, member) -> None:
    """Push channel. The inbox row exists whatever happens here."""
    if member.setting is not None and not member.setting.notification_enabled:
        n.push_status = "muted"
        return
    provider = _cfg("PUSH_PROVIDER")
    if provider == "none":
        n.push_status = "not_configured"
        return
    n.push_attempts += 1
    try:
        sender = current_app.extensions.get("push_sender") or _log_sender
        sender(member, n)
        n.push_status, n.sent_at = "sent", utcnow()
    except Exception as exc:                       # retried by the sweep
        log.warning("push for notification %s failed: %s", n.id, exc)
        n.push_status = "failed"


def _log_sender(member, n):
    log.info("PUSH to family member %s: [%s] %s", member.id, n.alert_type, n.message[:120])


def retry_pushes() -> int:
    rows = Notification.query.filter(Notification.push_status.in_(("pending", "failed")),
                                     Notification.push_attempts < MAX_PUSH_ATTEMPTS).all()
    for n in rows:
        from .models import FamilyMember
        _push(n, db.session.get(FamilyMember, n.family_member_id))
    db.session.commit()
    return len(rows)


def sweep(started_at=None) -> dict:
    """Failure recovery (docs/m8-protocol.md). `started_at`: process start; device checks wait one
    offline interval after it, so a server restart does not report every camera as offline."""
    now = utcnow()
    unchecked = MonitoringSession.query.filter(
        MonitoringSession.status == "done", MonitoringSession.alerts_checked_at.is_(None),
        MonitoringSession.finished_at >= now - timedelta(hours=SWEEP_LOOKBACK_H),
        MonitoringSession.finished_at <= now - timedelta(seconds=SWEEP_MIN_AGE_S)).all()
    for s in unchecked:
        check_session(s)
    devices = []
    if started_at is None or (now - started_at).total_seconds() >= _cfg("DEVICE_OFFLINE_AFTER_S"):
        devices = check_devices()
    return {"sessions_checked": len(unchecked), "device_alerts": len(devices), "pushes_retried": retry_pushes()}
