"""Alerts, personal baseline and notifications (Milestone 8, docs/m8-protocol.md).

Awareness only: an alert never diagnoses, predicts or rules out a stroke, and no alert
never means "normal". Every rule is a configurable design choice, not a validated threshold.

- `check_session`: runs after a walk is analysed (gait_change).
- `check_day`: runs on a FINAL day assessment (gait_pattern_flag, _repeated; docs/m4-daily-protocol.md).
- `check_devices`: a camera that had been in contact stops (device_offline).
- `sweep`: failure recovery: walks whose alerts were never checked, days to finalize, device status,
  push retries.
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
from .models import Device, MonitoringSession, Notification, utcnow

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
                "step_time_symmetry_ratio": "high", "stride_time_variability": "high"}
# docs/home-baseline-protocol.md: the one asymmetry metric the front-view pilot could see change; experimental
ASYMMETRY_METRIC = "step_time_symmetry_ratio"
# docs/sway-anomaly-protocol.md drives sway_change now (sway_anomaly); the older peak rule below failed its real test
# (3/10) and is kept for the record and training/evaluation/sway_home_score.py.
# docs/sway-alert-protocol.md: a walk's peak sway must pass the person's own mean + 3 SD over their recent walks
# AND the healthy floor: the 99th percentile on GPJATK development front walks (17 walks with a value,
# training/evaluation/results/sway_peak_reference_dev.json, frozen 28 Oct 2026)
SWAY_FLOOR = 0.2177
SWAY_BASELINE_WALKS = (20, 60)      # at least, at most (peak rule)
# docs/sway-anomaly-protocol.md, baseline version 2: the size of the real test's baselines (each held-out day was
# scored against the other five days, 41-50 walks)
SWAY_ANOMALY_WALKS = (40, 60)       # at least, at most
SWAY_BASELINE_DAYS = 5
MAX_PUSH_ATTEMPTS = 3
LATE_UPLOAD = timedelta(hours=1)    # filmed this long before the upload: no per-walk alert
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
    out["previous_days"] = [d for d in base if date.fromisoformat(d["date"]) >= day - timedelta(days=2)]
    if today is None or today["value"] is None:
        out["status"] = "no_data_today"
    elif not today["reliable"]:
        out["status"] = "too_few_cycles_today"
    elif outside(today["value"]):
        out["status"] = "changed" if metric == ALERT_METRIC else "outside_personal_range_info"
    else:
        out["status"] = "within_personal_range"
    return out


def asymmetry_change(elderly_id: str, view: str, simulated: bool, day: date) -> dict:
    """Step-time asymmetry against the person's own range (docs/home-baseline-protocol.md). Statistical process
    control limits, not medical thresholds: `rule` is "3sd" (today > mean + 3 SD, Western Electric rule 1),
    "2_of_3_beyond_2sd" (today and one of the 2 days before > mean + 2 SD, rule 5), or None. The limits of all three
    days are today's baseline mean and SD."""
    b = baseline(elderly_id, ASYMMETRY_METRIC, view, simulated, day)
    b["rule"] = None
    t = b["today"]
    if b["mean"] is None or t is None or t["value"] is None or not t["reliable"]:
        return b
    two_sd = b["mean"] + 2 * b["sd"]
    if t["value"] > b["mean"] + 3 * b["sd"]:
        b["rule"] = "3sd"
    elif t["value"] > two_sd and any(d["value"] > two_sd for d in b.get("previous_days", [])):
        b["rule"] = "2_of_3_beyond_2sd"
    return b


def sway_baseline(session: MonitoringSession) -> dict:
    """This walk's peak sway against the person's own earlier front-view walks (docs/sway-alert-protocol.md)."""
    from .models import GaitAnalysis
    a = session.analysis
    simulated = session.origin == SIMULATED
    q = (db.session.query(GaitAnalysis.sway_peak)
         .join(MonitoringSession, GaitAnalysis.session_id == MonitoringSession.id)
         .filter(MonitoringSession.elderly_id == session.elderly_id, MonitoringSession.id != session.id,
                 MonitoringSession.status == "done", MonitoringSession.captured_at < session.captured_at,
                 MonitoringSession.excluded_reason.is_(None), GaitAnalysis.view == "front", GaitAnalysis.quality_passed.is_(True), GaitAnalysis.sway_peak.isnot(None)))
    q = q.filter(MonitoringSession.origin == SIMULATED) if simulated else q.filter(MonitoringSession.origin != SIMULATED)
    values = [v for (v,) in q.order_by(MonitoringSession.captured_at.desc()).limit(SWAY_BASELINE_WALKS[1]).all()]
    return sway_limit(a.sway_peak, values)


def sway_anomaly(session: MonitoringSession) -> dict:
    """This walk's sway anomaly score against the person's own earlier front-view walks (docs/sway-anomaly-protocol.md):
    the frozen detector's robust z-scores on 1 s windows; threshold = the highest score among the baseline walks.
    Baseline: walks on EARLIER local days (an unsteady day does not raise its own threshold), real and simulated
    apart, excluded walks left out, the most recent SWAY_ANOMALY_WALKS[1], at least SWAY_ANOMALY_WALKS[0] walks
    from SWAY_BASELINE_DAYS days (the validated baselines' size), and one camera placement (version 2)."""
    from .analysis import load_engine
    from .models import GaitAnalysis
    load_engine()
    from gait_engine.sway_anomaly import fit, threshold, walk_score
    a = session.analysis
    simulated = session.origin == SIMULATED
    day = local_date(session.captured_at)
    from .day_assessment import _utc_range
    day_start, _ = _utc_range(day)
    q = (db.session.query(GaitAnalysis.sway_windows, MonitoringSession.captured_at)
         .join(MonitoringSession, GaitAnalysis.session_id == MonitoringSession.id)
         .filter(MonitoringSession.elderly_id == session.elderly_id, MonitoringSession.status == "done",
                 MonitoringSession.captured_at < day_start, MonitoringSession.excluded_reason.is_(None),
                 GaitAnalysis.view == "front", GaitAnalysis.quality_passed.is_(True),
                 GaitAnalysis.sway_windows.isnot(None)))
    q = q.filter(MonitoringSession.origin == SIMULATED) if simulated else q.filter(MonitoringSession.origin != SIMULATED)
    # baseline version 2: one camera placement (same device, after its latest move). Devices listed together in
    # SWAY_SHARED_BASELINE_DEVICES share one baseline (owner's decision 10 Nov 2026); a move of any of them restarts it
    shared = set(_cfg("SWAY_SHARED_BASELINE_DEVICES") or ())
    group = sorted(shared) if session.device_id in shared else [session.device_id] if session.device_id else []
    q = q.filter(MonitoringSession.device_id.in_(group)) if group else q.filter(MonitoringSession.device_id.is_(None))
    moves = [d.placed_at for d in (db.session.get(Device, i) for i in group) if d is not None and d.placed_at]
    placed = max(moves) if moves else None
    if placed is not None:
        q = q.filter(MonitoringSession.captured_at >= placed)
    rows = q.order_by(MonitoringSession.captured_at.desc()).limit(SWAY_ANOMALY_WALKS[1]).all()
    base = [w for w, _ in rows if w]                      # walks with at least one usable window
    days = len({local_date(t) for w, t in rows if w})
    out = {"walks": len(base), "needed_walks": SWAY_ANOMALY_WALKS[0], "days": days,
           "needed_days": SWAY_BASELINE_DAYS, "score": None, "at_s": None, "limit": None, "changed": False,
           "windows": len(a.sway_windows or [])}
    if not a.sway_windows or len(base) < SWAY_ANOMALY_WALKS[0] or days < SWAY_BASELINE_DAYS:
        return out
    try:
        limit = threshold(base)
    except ValueError:                                    # no baseline walk had enough consecutive windows
        return out
    score, at = walk_score(a.sway_windows, fit(base))
    out.update(score=None if score is None else round(score, 2), at_s=at, limit=round(limit, 2),
               changed=score is not None and score > limit)
    return out


def sway_limit(value: float | None, earlier: list[float]) -> dict:
    """The rule itself: `value` against `earlier` peak sways, most recent first (also used by the home test's
    scoring, training/evaluation/sway_home_score.py)."""
    values = earlier[:SWAY_BASELINE_WALKS[1]]
    out = {"value": value, "walks": len(values), "needed_walks": SWAY_BASELINE_WALKS[0], "floor": SWAY_FLOOR,
           "mean": None, "sd": None, "limit": None, "changed": False}
    if value is None or len(values) < SWAY_BASELINE_WALKS[0]:
        return out
    mean, sd = statistics.fmean(values), statistics.stdev(values)
    out["mean"], out["sd"] = round(mean, 4), round(sd, 4)
    out["limit"] = round(max(mean + 3 * sd, SWAY_FLOOR), 4)
    out["changed"] = value > out["limit"]
    return out


# ---------------------------------------------------------------- alert rules

def check_session(session: MonitoringSession) -> list[Notification]:
    """Alert rules for one analysed walk. Idempotent (dedup keys). Commits. A walk uploaded later than
    LATE_UPLOAD after it was filmed (an older video with captured_at) still counts in every baseline and in its
    day's assessment, but sends no per-walk alert: those tell the family to check in now."""
    created = []
    a = session.analysis
    late = session.created_at is not None and session.created_at - session.captured_at > LATE_UPLOAD
    if session.status == "done" and a is not None and a.quality_passed and not late:
        simulated = session.origin == SIMULATED
        day = local_date(session.captured_at)
        name = session.elderly.full_name
        # walk-level flags no longer alert: gait_pattern_flag comes from the final day (check_day)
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
        if _cfg("SWAY_ALERT") and a.view == "front" and a.sway_windows:
            b = sway_anomaly(session)                 # docs/sway-anomaly-protocol.md (the peak rule failed its test)
            if b["changed"]:
                created += _notify(session.elderly, "sway_change", (
                    f"On a walk at {_local_time(session.captured_at)}, {name} moved from side to side much more than "
                    f"in their own usual walks (experimental measure: score {b['score']:.1f}, their usual walks "
                    f"reach up to {b['limit']:.1f}, over {b['walks']} earlier walks). Many things can cause this, such "
                    f"as tiredness, dizziness, pain or carrying something. Consider checking in with {name} now. "
                    f"{NOT_DIAGNOSIS} {FAST_ADVICE}"),
                    {"sway_anomaly": b}, f"sway_change:{session.elderly_id}:{a.view}:{day.isoformat()}", session,
                    simulated)
    session.alerts_checked_at = utcnow()
    db.session.commit()
    return created


def check_day(row) -> list[Notification]:
    """Alerts from a FINAL day assessment (docs/m4-daily-protocol.md): gait_pattern_flag once per person,
    view and day, and the repeated-flag rule over final days; the asymmetry alert on any final day.
    Idempotent (dedup keys). Commits."""
    from .models import DayAssessment, ElderlyUser
    created = []
    elderly = db.session.get(ElderlyUser, row.elderly_id)
    name, day = elderly.full_name, row.day
    change_key = f"gait_change:{row.elderly_id}:{row.view}:{day.isoformat()}"          # the cadence alert's key
    asym_key = f"gait_change_asymmetry:{row.elderly_id}:{row.view}:{day.isoformat()}"
    mode = _cfg("MODEL_FLAG_ALERTS")
    asym = None
    if row.view in CADENCE_ERROR and (_cfg("BASELINE_ASYMMETRY_ALERT") or mode == "with_baseline_change"):
        asym = asymmetry_change(row.elderly_id, row.view, row.simulated, day)
    if _cfg("BASELINE_ASYMMETRY_ALERT") and asym and asym["rule"]:
        t = asym["today"]
        created += _notify(elderly, "gait_change", (
            f"{name}'s steps on {day.strftime('%d %b')} were more uneven between the left and right foot than usual "
            f"({row.view} view, experimental): step-time asymmetry {t['value']:.2f} against their usual "
            f"{asym['mean']:.2f} ± {asym['sd']:.2f} over {asym['baseline_days']} days. A change can have many causes, "
            f"such as pain, a minor injury or tiredness. Consider checking in with {name}. {NOT_DIAGNOSIS} {FAST_ADVICE}"),
            {"baseline": asym}, asym_key, None, row.simulated)
    if row.outcome != "flagged" or mode == "off":
        db.session.commit()
        return created
    if mode == "with_baseline_change":
        cadence_change = Notification.query.filter_by(elderly_id=row.elderly_id, dedup_key=change_key).first()
        if not ((asym and asym["rule"]) or cadence_change is not None):
            db.session.commit()
            return created
    created += _notify(elderly, "gait_pattern_flag", (
        f"{name}'s walks on {day.strftime('%d %b')} ({row.walks} walks, {row.strides} strides, {row.view} view) were "
        "flagged by the gait model: the day's walking-timing pattern looks more like people after a stroke than "
        f"like healthy adults of this age. {NOT_DIAGNOSIS} Other conditions, such as joint pain, give similar "
        f"patterns. Watch whether it happens again on other days. {FAST_ADVICE}"),
        {"model_version": row.model_version, "model_score": row.model_score, "reasons": row.reasons[1:],
         "date": day.isoformat(), "view": row.view, "walks": row.walks, "strides": row.strides},
        f"gait_pattern_flag:{row.elderly_id}:{row.view}:{day.isoformat()}", None, row.simulated)
    window = _cfg("ALERT_REPEAT_WINDOW_DAYS")
    first = day - timedelta(days=window - 1)
    flag_days = sorted({d for (d,) in db.session.query(DayAssessment.day).filter(
        DayAssessment.elderly_id == row.elderly_id, DayAssessment.simulated.is_(row.simulated),
        DayAssessment.outcome == "flagged", DayAssessment.day >= first, DayAssessment.day <= day).all()})
    if mode == "on" and len(flag_days) >= _cfg("ALERT_REPEAT_DAYS"):        # with_baseline_change: no repeat rule
        recent = Notification.query.filter(
            Notification.elderly_id == row.elderly_id, Notification.alert_type == "gait_pattern_flag_repeated",
            Notification.is_simulated.is_(row.simulated),
            Notification.created_at >= utcnow() - timedelta(days=window)).first()
        if recent is None:                                 # once per window
            created += _notify(elderly, "gait_pattern_flag_repeated", (
                f"{name}'s walks were flagged by the gait model on {len(flag_days)} different days in the last "
                f"{window} days. Consider checking in with {name} and, if it continues, with a health professional. "
                f"{NOT_DIAGNOSIS} {FAST_ADVICE}"), {"flag_days": [d.isoformat() for d in flag_days], "window_days": window},
                f"gait_pattern_flag_repeated:{row.elderly_id}:{day.isoformat()}", None, row.simulated)
    db.session.commit()
    return created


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
    from .push_fcm import NoDevice
    try:
        sender = current_app.extensions.get("push_sender") or _log_sender
        sender(member, n)
        n.push_status, n.sent_at = "sent", utcnow()
    except NoDevice:                               # no phone registered: the inbox entry is all there is
        n.push_status = "no_device"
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
    from .day_assessment import finalize
    days = finalize(now)
    devices = []
    if started_at is None or (now - started_at).total_seconds() >= _cfg("DEVICE_OFFLINE_AFTER_S"):
        devices = check_devices()
    return {"sessions_checked": len(unchecked), "days_finalized": len(days), "device_alerts": len(devices),
            "pushes_retried": retry_pushes()}
