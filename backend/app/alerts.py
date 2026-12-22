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
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy.exc import IntegrityError

from .daily import SIMULATED, daily_values, local_date
from .extensions import db
from .models import Device, MonitoringSession, Notification, utcnow

log = logging.getLogger(__name__)

# Message wording, in English and Chinese, lives in app.alert_texts (docs/language-protocol.md).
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


def _local_time(dt) -> datetime:
    """Local wall-clock time; app.alert_texts formats it in each member's language."""
    tz = ZoneInfo(_cfg("LOCAL_TIMEZONE"))
    return dt.replace(tzinfo=timezone.utc).astimezone(tz)


# ---------------------------------------------------------------- personal baseline

def baseline_since(day: date):
    """The earliest walk time a baseline for `day` needs."""
    return utcnow() - timedelta(days=(utcnow().date() - day).days + _cfg("BASELINE_DAYS") + 2)


def baseline(elderly_id: str, metric: str, view: str, simulated: bool, day: date, *, since=None,
             strides=None) -> dict:
    """The person's own range for one metric and view, from reliable days before `day`. Several metrics can share
    one `since` and the `strides` read once for it (app.daily.stride_rows; docs/mobile-performance.md)."""
    days = _cfg("BASELINE_DAYS")
    since = since if since is not None else baseline_since(day)
    daily = daily_values(elderly_id, metric, since, view=view, simulated=simulated, statuses=("measured",),
                         strides=strides)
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
    """Alert rules for one analysed walk, then the possible-fall alert (any recording, see _check_fall)."""
    created = _check_walk(session)
    created += _check_fall(session)
    return created


def _check_fall(session: MonitoringSession) -> list[Notification]:
    """possible_fall, once per recording, when FALL_ALERT is on and the engine saw a fallen posture: also for a walk
    that failed the gait checks; never for a late upload. Experimental (owner's decision, 30 Nov 2026): the message
    states the detector's measured accuracy (docs/stability-protocol.md). Commits."""
    a = session.analysis
    late = session.created_at is not None and session.created_at - session.captured_at > LATE_UPLOAD
    if not _cfg("FALL_ALERT") or session.status != "done" or a is None or late:
        return []
    # LF-04: the live alert of this camera gets this recording, whatever the recording's own result (board test,
    # 6 Dec 2026: the recording ended early while the owner sat still and showed no fall, so the alert had no video)
    live = _live_alert_for(session)
    if live:
        for n in live:
            n.session_id = session.id
        db.session.commit()
        # LF-09: tell the family the video can now be watched in the app
        created = _notify(session.elderly, "fall_video_ready", (
            "fall_video_ready", dict(name=session.elderly.full_name, time=_local_time(session.captured_at))),
            {"live_alert": live[0].id}, f"fall_video_ready:{session.id}", session, session.origin == SIMULATED)
        db.session.commit()
        return created
    if a.fall_at_s is None:
        return []
    # one fall, one alert (owner, 6 Dec 2026): the next recording of the person still on the floor (the fall is seen
    # within FALL_AT_START_S of its start) joins the alert already sent; a person who is upright first and then
    # falls is a new fall, a new alert ("每次跌倒各一条", 6 Dec 2026 23:30)
    earlier = (_same_fall(session.elderly_id, session.device_id, session.captured_at)
               if a.fall_at_s <= FALL_AT_START_S else [])
    if earlier:
        for n in earlier:
            if n.session_id == session.id:
                return []                        # this recording's own alert: a re-check
        for n in earlier:
            if n.session_id is None:
                n.session_id = session.id
            else:
                later = list((n.details or {}).get("later_recordings", []))
                if session.id not in later:
                    n.details = {**(n.details or {}), "later_recordings": later + [session.id]}
        db.session.commit()
        return []
    created = _notify(session.elderly, "possible_fall", (
        "possible_fall", dict(name=session.elderly.full_name, time=_local_time(session.captured_at),
                              at=round(a.fall_at_s))),
        {"fall": {"time_s": a.fall_at_s, "reason": a.fall_reason}, "snapshot": _recorded_snapshot(session)},
        f"possible_fall:{session.id}", session, session.origin == SIMULATED)
    db.session.commit()
    return created


LIVE_MATCH_S = 120     # a live alert belongs to a recording from the same camera that starts up to this long before it
LIVE_FRAME_SLACK_S = 3.0   # a live frame reaches the server about 1.4 s after it is filmed (5 Dec 2026, board log)
LIVE_BEFORE_S = 60     # ... or up to this long after it: the fall clip (LF-11) of a fall seen during an upload
FALL_MERGE_S = 300     # a possible fall on the same camera within this long of an earlier one may be the same fall
FALL_AT_START_S = 2.0  # ... when the recording starts with the person already down (the detector holds 1 s)


def _same_fall(elderly_id, device_id, at) -> list[Notification]:
    """possible_fall alerts of this person and camera whose fall happened from FALL_MERGE_S before `at` up to
    LIVE_MATCH_S after it (owner, 6 Dec 2026: one fall, one alert). A recorded alert's time is its recording's start,
    a live alert's time is when it was raised."""
    if device_id is None or at is None:
        return []
    found = []
    for n in Notification.query.filter(Notification.alert_type == "possible_fall", Notification.elderly_id == elderly_id,
                                       Notification.created_at >= at - timedelta(seconds=FALL_MERGE_S)).all():
        d = n.details or {}
        if d.get("live"):
            camera, t = d.get("device_id"), n.created_at
        elif n.session_id is not None and (rec := db.session.get(MonitoringSession, n.session_id)) is not None:
            camera, t = rec.device_id, rec.captured_at
        else:
            continue
        if camera == device_id and at - timedelta(seconds=FALL_MERGE_S) <= t <= at + timedelta(seconds=LIVE_MATCH_S):
            found.append(n)
    return found


def _live_alert_for(session: MonitoringSession) -> list[Notification]:
    """The live possible_fall alert of this recording's camera (docs/live-fall-protocol.md LF-04): raised from
    LIVE_BEFORE_S before the recording's start to LIVE_MATCH_S after it. One alert per recording, the earliest not yet
    joined (all its rows, one per family member): board test 7 Dec 2026, the owner fell, got up during the upload and
    fell again; the first recording took both alerts and the second fall's clip raised a third one."""
    if session.device_id is None:
        return []
    start = session.captured_at
    rows = [n for n in Notification.query.filter(Notification.alert_type == "possible_fall",
                                                 # not yet joined, or joined to this very recording (a re-check)
                                                 (Notification.session_id.is_(None)) |
                                                 (Notification.session_id == session.id),
                                                 Notification.created_at >= start - timedelta(seconds=LIVE_BEFORE_S),
                                                 Notification.created_at <= start + timedelta(seconds=LIVE_MATCH_S)).all()
            if (n.details or {}).get("live") and (n.details or {}).get("device_id") == session.device_id]
    mine = [n for n in rows if n.session_id == session.id]
    if mine:
        return mine
    rows = [n for n in rows if _filmed_by(session, n)]
    if not rows:
        return []
    first = min(rows, key=lambda n: (n.created_at, n.dedup_key)).dedup_key
    return [n for n in rows if n.dedup_key == first]


def _filmed_by(session: MonitoringSession, n: Notification) -> bool:
    """Whether this recording was filming when the live alert's fall was seen (board test, 13 Dec 2026: back-to-back
    recordings took each other's alerts). A device recording's captured_at is when its upload began, right after the
    board finished filming, so it was filmed from captured_at - duration to captured_at. Alerts raised before
    frame_at was kept, and recordings without a duration, keep the time window alone."""
    seen = (n.details or {}).get("frame_at")
    duration = session.video.duration_s if session.video is not None else None
    if not seen or not duration:
        return True
    t = datetime.fromisoformat(seen)
    end = session.captured_at
    return end - timedelta(seconds=duration + LIVE_FRAME_SLACK_S) <= t <= end + timedelta(seconds=LIVE_FRAME_SLACK_S)


SNAPSHOT_DIR = "alert_snapshots"   # under UPLOAD_DIR: the frame that raised a fall alert (LF-08)
SNAPSHOT_AFTER_S = 0.5             # into the second the detector holds: at its start the person may still be falling


def snapshot_path(event_id: str) -> str:
    import os
    return os.path.join(current_app.config["UPLOAD_DIR"], SNAPSHOT_DIR, f"{event_id}.jpg")


def _save_snapshot(event_id: str, jpeg: bytes) -> None:
    import os
    os.makedirs(os.path.dirname(snapshot_path(event_id)), exist_ok=True)
    with open(snapshot_path(event_id), "wb") as f:
        f.write(jpeg)


def _recorded_snapshot(session: MonitoringSession) -> str | None:
    """The camera recording's frame of the person on the floor, kept as its alert's snapshot (owner, 20 Dec 2026:
    "录像分析也应该有"). One file per recording, so a re-check writes the same one. None for an uploaded video file, or
    when the frames cannot be read: the alert is sent all the same."""
    import os
    from .api.device import read_burst
    v = session.video
    if v is None or not v.stored_path or not os.path.isdir(v.stored_path):
        return None
    try:
        frames = read_burst(v.stored_path)
        at_ms = frames[0][0] + (session.analysis.fall_at_s + SNAPSHOT_AFTER_S) * 1000
        _save_snapshot(session.id, min(frames, key=lambda f: abs(f[0] - at_ms))[1])
    except Exception:
        log.exception("No snapshot for the fall alert of %s", session.id)
        return None
    return session.id


def live_fall_alert(device, event, jpeg: bytes | None = None, new_fall: bool = False,
                    frame_at: datetime | None = None) -> list[Notification]:
    """possible_fall from the live check (docs/live-fall-protocol.md LF-02): at once, before the walk is uploaded.
    The frame that raised it is kept as the alert's snapshot, seen only in the app (LF-08, owner's option A)."""
    import uuid
    now = utcnow()
    if not new_fall and _same_fall(device.elderly_id, device.id, now):
        return []                                # already alerted for this fall (owner, 6 Dec 2026: one fall, one alert)
    event_id = None
    if jpeg:
        event_id = str(uuid.uuid4())
        _save_snapshot(event_id, jpeg)
    created = _notify(device.elderly, "possible_fall", (
        "possible_fall_live", dict(name=device.elderly.full_name, time=_local_time(now), camera=device.name)),
        {"live": True, "device_id": device.id, "fall": {"reason": event.reason}, "snapshot": event_id,
         # when the fall was seen (server time, UTC), so that the recording filming it takes this alert
         "frame_at": frame_at.isoformat(timespec="milliseconds") if frame_at else None},
        f"possible_fall_live:{device.id}:{now.strftime('%Y%m%dT%H%M%S%f')}", None, device.is_simulated)
    db.session.commit()
    return created


def _check_walk(session: MonitoringSession) -> list[Notification]:
    """Alert rules for one analysed walk. Idempotent (dedup keys). Commits. A walk uploaded later than
    LATE_UPLOAD after it was filmed (an older video with captured_at) still counts in every baseline and in its
    day's assessment, but sends no per-walk alert: those tell the family to check in now."""
    from . import attention
    created = []
    a = session.analysis
    late = session.created_at is not None and session.created_at - session.captured_at > LATE_UPLOAD
    yellow = attention.enabled()
    if yellow and a is not None:
        a.attention = attention.walk_attention(session)      # stored for every walk, late ones too
        db.session.flush()
    if session.status == "done" and a is not None and a.quality_passed and not late:
        simulated = session.origin == SIMULATED
        day = local_date(session.captured_at)
        name = session.elderly.full_name
        # docs/yellow-walk-plan.md: a push only after RUN_LENGTH yellow walks in a row (own range only)
        run = attention.yellow_run(session) if yellow and a.attention.get("level") == "yellow" else None
        if run:
            metrics = sorted({m["metric"] for m in a.attention["metrics"]})
            created += _notify(session.elderly, "gait_change", (
                "gait_change_walks", dict(name=name, walks=len(run), metrics=metrics)),
                {"walks": run, "attention": a.attention},
                f"gait_change_walks:{session.elderly_id}:{session.id}", session, simulated)
        # walk-level flags no longer alert: gait_pattern_flag comes from the final day (check_day)
        if a.view in CADENCE_ERROR and not yellow:            # YELLOW_WALKS: a day off its range is yellow only
            b = baseline(session.elderly_id, ALERT_METRIC, a.view, simulated, day)
            if b["status"] == "changed":
                t = b["today"]
                created += _notify(session.elderly, "gait_change", (
                    "gait_change", dict(name=name, today=t["value"], cycles=t["cycles"], mean=b["mean"], sd=b["sd"],
                                        days=b["baseline_days"])),
                    {"baseline": b}, f"gait_change:{session.elderly_id}:{a.view}:{day.isoformat()}", session, simulated)
        if _cfg("SWAY_ALERT") and a.view == "front" and a.sway_windows:
            b = sway_anomaly(session)                 # docs/sway-anomaly-protocol.md (the peak rule failed its test)
            if b["changed"]:
                created += _notify(session.elderly, "sway_change", (
                    "sway_change", dict(name=name, time=_local_time(session.captured_at), score=b["score"],
                                        limit=b["limit"], walks=b["walks"])),
                    {"sway_anomaly": b}, f"sway_change:{session.elderly_id}:{a.view}:{day.isoformat()}", session,
                    simulated)
    session.alerts_checked_at = utcnow()
    db.session.commit()
    return created


def check_day(row) -> list[Notification]:
    """The day's alerts, then the day's result as plain information (owner, 30 Nov 2026: "虽然没提醒，但还是要普通通知
    结果"), once per person, view and day. Two checks (owner, 21 Dec 2026, docs/yellow-walk-plan.md): the Random
    Forest, and the day against his own usual walking, which needs fewer steps. Either one asking for a look wins; a
    day neither could check sends nothing here (`days_without_result` says why). After the alerts, so an alert is
    pushed first. Commits."""
    created = _check_day_alerts(row)
    kind, outcome = _day_result(row)
    if kind is not None:
        from .models import ElderlyUser
        elderly = db.session.get(ElderlyUser, row.elderly_id)
        created += _notify(elderly, "day_result", (
            kind, dict(name=elderly.full_name, date=row.day, walks=row.walks)),
            {"date": row.day.isoformat(), "view": row.view, "outcome": outcome, "walks": row.walks,
             "model_outcome": row.outcome, "metrics": (row.attention or {}).get("metrics") or []},
            f"day_result:{row.elderly_id}:{row.view}:{row.day.isoformat()}", None, row.simulated)
        db.session.commit()
    return created


def _day_result(row) -> tuple[str | None, str | None]:
    """(text kind, outcome) of a final day's notice; (None, None) when there is nothing to tell."""
    from .attention import own_range_level
    own = own_range_level(row.attention)
    if own == "yellow":
        slower = ALERT_METRIC in row.attention["metrics"]
        return ("day_own_slower" if slower else "day_own_uneven"), "different"
    if row.outcome == "flagged":
        return "day_result_flagged", "flagged"
    if row.outcome == "no_flag_raised":
        return "day_result_clear", "no_flag_raised"
    if own == "none" and not (not row.simulated and _told_no_result(row)):
        return "day_own_usual", "usual"
    return None, None


def _told_no_result(row) -> bool:
    """The family was already told that this day has no result: a usual day is not worth a second notice."""
    return Notification.query.filter_by(
        dedup_key=f"day_result:{row.elderly_id}:none:{row.day.isoformat()}").first() is not None


DAY_CASES = {"no_recordings": "day_none_recorded", "none_usable": "day_none_usable", "too_few": "day_too_few"}


def day_without_result(elderly, day: date, case: str, recordings: int, usable: int, reason: str | None
                       ) -> list[Notification]:
    """A real day that ended with no result says why (owner, 6 Dec 2026; docs/m8-protocol.md `day_result` (not
    assessed)). Information only, once per person and day. Commits."""
    created = _notify(elderly, "day_result", (
        DAY_CASES[case], dict(name=elderly.full_name, date=day, recordings=recordings, usable=usable,
                              reason=reason or "other")),
        {"date": day.isoformat(), "outcome": "not_assessed", "case": case, "recordings": recordings,
         "usable": usable, "reason": reason},
        f"day_result:{elderly.id}:none:{day.isoformat()}", None, False)
    db.session.commit()
    return created


def _check_day_alerts(row) -> list[Notification]:
    """Alerts from a FINAL day assessment (docs/m4-daily-protocol.md): gait_pattern_flag once per person,
    view and day, and the repeated-flag rule over final days; the asymmetry alert on any final day.
    Idempotent (dedup keys). Commits."""
    from .models import DayAssessment, ElderlyUser
    from . import attention
    created = []
    elderly = db.session.get(ElderlyUser, row.elderly_id)
    name, day = elderly.full_name, row.day
    if attention.enabled():
        # docs/yellow-walk-plan.md: the day becomes yellow (Home), without a push or an inbox entry; worked out once
        # per final result (finalize clears it when a late walk changes the day)
        if row.attention is None:
            row.attention = attention.day_attention(row.elderly_id, row.view, row.simulated, day, row.outcome)
            db.session.commit()
        return created
    change_key = f"gait_change:{row.elderly_id}:{row.view}:{day.isoformat()}"          # the cadence alert's key
    asym_key = f"gait_change_asymmetry:{row.elderly_id}:{row.view}:{day.isoformat()}"
    mode = _cfg("MODEL_FLAG_ALERTS")
    asym = None
    if row.view in CADENCE_ERROR and (_cfg("BASELINE_ASYMMETRY_ALERT") or mode == "with_baseline_change"):
        asym = asymmetry_change(row.elderly_id, row.view, row.simulated, day)
    if _cfg("BASELINE_ASYMMETRY_ALERT") and asym and asym["rule"]:
        t = asym["today"]
        created += _notify(elderly, "gait_change", (
            "gait_change_asymmetry", dict(name=name, date=day, view=row.view, value=t["value"], mean=asym["mean"],
                                          sd=asym["sd"], days=asym["baseline_days"])),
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
        "gait_pattern_flag", dict(name=name, date=day, walks=row.walks, strides=row.strides, view=row.view)),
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
                "gait_pattern_flag_repeated", dict(name=name, flag_days=len(flag_days), window=window)), {"flag_days": [d.isoformat() for d in flag_days], "window_days": window},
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
            "device_offline", dict(name=d.elderly.full_name, camera=d.name, time=_local_time(d.last_seen_at))),
            {"device_id": d.id, "last_seen_at": d.last_seen_at.isoformat()},
            f"device_offline:{d.id}:{d.last_seen_at.isoformat()}", None, d.is_simulated)
    db.session.commit()
    return created


# ---------------------------------------------------------------- notifications

def camera_back(d: Device, last_contact) -> list[Notification]:
    """device_online, once, when a camera that was reported offline (device_offline for the gap after
    `last_contact`) is in contact again (docs/app-issues.md U44). A gap that raised no offline alert raises nothing.
    The caller commits."""
    if Notification.query.filter_by(dedup_key=f"device_offline:{d.id}:{last_contact.isoformat()}").first() is None:
        return []
    return _notify(d.elderly, "device_online", (
        "device_online", dict(name=d.elderly.full_name, camera=d.name, time=_local_time(d.last_seen_at))),
        {"device_id": d.id, "offline_since": last_contact.isoformat()},
        f"device_online:{d.id}:{last_contact.isoformat()}", None, d.is_simulated)


def text_spec(n: Notification) -> dict | None:
    """The notification's text key and values, so it can be shown in the member's current language (U73): the
    stored one, or for an alert made before U73 one rebuilt from its details, walk and camera."""
    from .alert_texts import TEXT_KEY, legacy_spec, unpack
    from .models import Device, ElderlyUser, MonitoringSession
    details = n.details or {}
    if TEXT_KEY in details:
        return unpack(details[TEXT_KEY])
    person = db.session.get(ElderlyUser, n.elderly_id) if n.elderly_id else None
    if person is None:
        return None
    walk = db.session.get(MonitoringSession, n.session_id) if n.session_id else None
    device = db.session.get(Device, details["device_id"]) if isinstance(details.get("device_id"), str) else None
    return legacy_spec(n.dedup_key, details, n.created_at, walk.captured_at if walk else None,
                       device.name if device else None, person.full_name, _local_time, DAY_CASES)


def _notify(elderly, alert_type, text, details, dedup_key, session, simulated) -> list[Notification]:
    """`text` is (kind, values) in app.alert_texts: each member gets the message in their own language."""
    from .alert_texts import SIMULATED, TEXT_KEY, language, pack, render
    kind, values = text
    spec = pack(kind, values)
    if spec is not None:                           # U73: the inbox renders it again in the member's language
        details = {**(details or {}), TEXT_KEY: spec}
    created = []
    for member in elderly.family_members:
        if Notification.query.filter_by(family_member_id=member.id, dedup_key=dedup_key).first() is not None:
            continue
        lang = language(member)
        n = Notification(family_member_id=member.id, elderly_id=elderly.id,
                         session_id=None if session is None else session.id, alert_type=alert_type,
                         message=(SIMULATED[lang] if simulated else "") + render(kind, lang, **values), details=details,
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
    if member.setting is not None and not member.setting.pushes(n.alert_type):   # all alerts, or this kind (U48)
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
