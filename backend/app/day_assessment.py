"""Daily pooled gait assessment (docs/m4-daily-protocol.md).

The model needs >= 10 strides, and one corridor walk has about 2-6. It was trained and tested on
features pooled over a person's short walks, so the strides of one LOCAL day, one view and real or
simulated are pooled (gait_engine.pooled, the training definitions) and assessed:
- "today so far": computed on request, never stored, never alerts;
- final: once, after the day has ended and its walks are all analysed; only this alerts.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy.exc import IntegrityError

from .daily import SIMULATED, local_date, steady_variability
from .extensions import db
from .models import DayAssessment, Device, ElderlyUser, GaitAnalysis, GaitStride, MonitoringSession, utcnow

log = logging.getLogger(__name__)

VIEWS = ("side", "front")
FINALIZE_AFTER = timedelta(minutes=30)     # after local midnight, so late walks of the day are analysed first
FINALIZE_LOOKBACK_DAYS = 3                 # days the sweep looks back for days not yet finalized
BUSY = ("receiving", "queued", "processing")


def _utc_range(day: date) -> tuple[datetime, datetime]:
    """Naive-UTC [start, end) of a local day."""
    tz = ZoneInfo(current_app.config["LOCAL_TIMEZONE"])
    start = datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    return start, end


def _sessions(elderly_id: str, day: date, view: str | None = None, simulated: bool | None = None, *, passed=True):
    start, end = _utc_range(day)
    q = MonitoringSession.query.filter(MonitoringSession.elderly_id == elderly_id,
                                       MonitoringSession.captured_at >= start, MonitoringSession.captured_at < end)
    if passed:
        q = (q.join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
             .filter(MonitoringSession.status == "done", GaitAnalysis.quality_passed.is_(True),
                     MonitoringSession.excluded_reason.is_(None)))
        if view is not None:
            q = q.filter(GaitAnalysis.view == view)
    if simulated is True:
        q = q.filter(MonitoringSession.origin == SIMULATED)
    elif simulated is False:
        q = q.filter(MonitoringSession.origin != SIMULATED)
    return q


def groups(elderly_id: str, day: date) -> list[tuple[str, bool]]:
    """(view, simulated) pairs that have at least one usable walk on that day."""
    out = set()
    for s in _sessions(elderly_id, day).all():
        if s.analysis.view in VIEWS:
            out.add((s.analysis.view, s.origin == SIMULATED))
    return sorted(out)


STANCE_MIN_PER_SIDE = 20     # docs/home-baseline-protocol.md, seventeenth change
STANCE_FEATURES = ("stance_pct_high", "stance_pct_low", "stance_time_symmetry_ratio", "swing_time_symmetry_ratio")


def stance_counts(walks) -> dict:
    """Plausible stances per side in a day's walks (the same 35-85 % range as gait_engine.pooled)."""
    from gait_engine.pooled import MAX_STANCE, MIN_STANCE
    out = {"left": 0, "right": 0}
    for walk in walks:
        for s in walk:
            if s.side in out and s.stance_pct is not None and MIN_STANCE <= s.stance_pct <= MAX_STANCE:
                out[s.side] += 1
    return out


def window_stance(strides) -> dict:
    """Stance-based features from many days' strides: median per side, only with STANCE_MIN_PER_SIDE stances on each
    side ({} otherwise, and the day's own values stay). Per-day stances at home are few and their left/right
    difference changed side from day to day (docs/home-baseline-protocol.md)."""
    import statistics
    side = {"left": [], "right": []}
    for s in strides:
        if s.stance_pct is not None and s.side in side:
            side[s.side].append((s.stance_pct, s.duration_s))
    if min(len(v) for v in side.values()) < STANCE_MIN_PER_SIDE:
        return {}
    pct = {k: statistics.median(p for p, _ in v) for k, v in side.items()}
    st = {k: statistics.median(p / 100 * d for p, d in v) for k, v in side.items()}
    sw = {k: statistics.median((1 - p / 100) * d for p, d in v) for k, v in side.items()}
    return {"stance_pct_high": max(pct.values()), "stance_pct_low": min(pct.values()),
            "stance_time_symmetry_ratio": max(st.values()) / min(st.values()),
            "swing_time_symmetry_ratio": max(sw.values()) / min(sw.values())}


def window_steps(walks) -> dict:
    """Step-time symmetry from many days' walks: steps within each walk (as the day's own value), median per side,
    only with STANCE_MIN_PER_SIDE steps on each side ({} otherwise). Pooling halved its error on GPJATK
    (docs/home-baseline-protocol.md, seventeenth change extended)."""
    import statistics

    from gait_engine.pooled import walk_steps
    side = {"left": [], "right": []}
    for walk in walks:
        for d, s in zip(*walk_steps(walk)):
            if s in side:
                side[s].append(d)
    if min(len(v) for v in side.values()) < STANCE_MIN_PER_SIDE:
        return {}
    a, b = statistics.median(side["left"]), statistics.median(side["right"])
    return {"step_time_symmetry_ratio": max(a, b) / min(a, b)}


def assess_day(elderly: ElderlyUser, day: date, view: str, simulated: bool) -> dict:
    """The pooled assessment of one day, view and real/simulated (not stored)."""
    from .analysis import load_engine
    from .assessment import assess_values
    load_engine()
    from gait_engine.pooled import pooled_features
    from gait_engine.schemas import StrideRecord

    sessions = _sessions(elderly.id, day, view, simulated).order_by(MonitoringSession.captured_at).all()
    walks = []
    for s in sessions:
        rows = GaitStride.query.filter_by(analysis_id=s.analysis.id).all()
        walks.append([StrideRecord(r.side, r.start_s, r.duration_s, r.stance_pct) for r in rows])
    feats = pooled_features(walks) or {}
    strides = int(feats.get("n_strides", sum(len(w) for w in walks)))
    steady = steady_variability([s.analysis for s in sessions]) if view == "front" else None
    if steady is not None and feats:                       # docs/front-older-protocol.md
        feats["stride_time_variability"] = steady["value"]
    min_stances = current_app.config.get("DAY_MIN_STANCES_PER_SIDE", 0)
    if min_stances and feats and min(stance_counts(walks).values()) < min_stances:
        for k in STANCE_FEATURES:                          # docs/home-baseline-protocol.md, nineteenth change
            feats.pop(k, None)
    window = current_app.config.get("DAY_STANCE_WINDOW_DAYS", 0)
    if window and feats:                                   # docs/home-baseline-protocol.md, seventeenth change
        window_walks = []
        for back in range(window):
            for s in _sessions(elderly.id, day - timedelta(days=back), view, simulated).all():
                rows = GaitStride.query.filter_by(analysis_id=s.analysis.id).all()
                window_walks.append([StrideRecord(r.side, r.start_s, r.duration_s, r.stance_pct) for r in rows])
        feats.update(window_stance([s for w in window_walks for s in w]))
        feats.update(window_steps(window_walks))
    values = {**feats, "age": None if elderly.age is None else float(elderly.age)}
    a = assess_values(values, strides, current_app.config.get("GAIT_MODEL_PATHS"), elderly.age, unit="day")
    return {"date": day.isoformat(), "view": view, "simulated": simulated, "walks": len(sessions),
            "strides": strides, "method": a.method.value, "outcome": a.outcome.value, "reasons": list(a.reasons),
            "model_version": a.model_version, "model_score": a.model_score, "disclaimer": a.disclaimer}


def today_so_far(elderly: ElderlyUser) -> list[dict]:
    """Provisional assessments of the current local day: shown, never stored, never alerting."""
    from . import attention
    day = local_date(utcnow())
    out = []
    for v, sim in groups(elderly.id, day):
        r = {**assess_day(elderly, day, v, sim), "final": False}
        if attention.enabled():                            # docs/yellow-walk-plan.md: Home's colour, no push
            r["attention"] = attention.day_attention(elderly.id, v, sim, day, r["outcome"])
        out.append(r)
    return out


def finalize(now: datetime | None = None) -> list[DayAssessment]:
    """Store the final assessment of every ended day (within the lookback) that has usable walks and
    none yet, or assess it again when walks were added since; then run the day alerts. Idempotent. Commits."""
    from .alerts import check_day
    now = now or utcnow()
    today = local_date(now)
    created = []
    for back in range(1, FINALIZE_LOOKBACK_DAYS + 1):
        day = today - timedelta(days=back)
        if now < _utc_range(day)[1] + FINALIZE_AFTER:
            continue
        start, end = _utc_range(day)
        ids = {sid for (sid,) in db.session.query(MonitoringSession.elderly_id)
               .filter(MonitoringSession.captured_at >= start, MonitoringSession.captured_at < end).distinct()}
        for eid in ids:
            if _sessions(eid, day, passed=False).filter(MonitoringSession.status.in_(BUSY)).count():
                continue                                    # wait until that day's walks are analysed
            elderly = db.session.get(ElderlyUser, eid)
            for view, sim in groups(eid, day):
                done = DayAssessment.query.filter_by(elderly_id=eid, day=day, view=view, simulated=sim).first()
                if done is not None:
                    # an older video uploaded later (captured_at) added a walk: assess the day again
                    if _sessions(eid, day, view, sim).count() != done.walks:
                        r = assess_day(elderly, day, view, sim)
                        for k in ("walks", "strides", "method", "outcome", "reasons", "model_version",
                                  "model_score", "disclaimer"):
                            setattr(done, k, r[k])
                        done.attention = None                # worked out again by check_day
                        db.session.commit()
                        created.append(done)
                    continue
                r = assess_day(elderly, day, view, sim)
                row = DayAssessment(elderly_id=eid, day=day, view=view, simulated=sim, walks=r["walks"],
                                    strides=r["strides"], method=r["method"], outcome=r["outcome"],
                                    reasons=r["reasons"], model_version=r["model_version"],
                                    model_score=r["model_score"], disclaimer=r["disclaimer"])
                try:
                    db.session.add(row)
                    db.session.commit()
                except IntegrityError:                      # finalized concurrently by another sweep
                    db.session.rollback()
                    continue
                created.append(row)
    # alerts for every final day in the window, flagged or not (the asymmetry rule does not need a flag;
    # dedup keys make this safe to repeat, so a failed alert is retried by the next sweep)
    first = today - timedelta(days=FINALIZE_LOOKBACK_DAYS)
    for row in DayAssessment.query.filter(DayAssessment.day >= first).all():
        try:
            check_day(row)
        except Exception:
            log.exception("day alert failed for %s %s %s", row.elderly_id, row.day, row.view)
            db.session.rollback()
    try:
        days_without_result(now)
    except Exception:
        log.exception("day-without-result notice failed")
        db.session.rollback()
    return created


def _why(s: MonitoringSession) -> str:
    """The upload's error code, else the analysis's first quality issue."""
    if s.error_code:
        return s.error_code
    issues = s.analysis.quality_issues if s.analysis is not None else None
    return (issues[0] or {}).get("code") or "other" if issues else "other"


def days_without_result(now: datetime) -> list:
    """The local day just ended, for each person with a real camera registered before it ended: when no real day
    result (the model's, or against his own usual walking) exists and none of that day's real recordings is still busy, tell the family
    why (docs/m8-protocol.md `day_result` (not assessed)). Only that day, so an outage never sends a late batch."""
    from collections import Counter

    from .alerts import day_without_result
    from .attention import own_range_level
    day = local_date(now) - timedelta(days=1)
    start, end = _utc_range(day)
    if now < end + FINALIZE_AFTER:
        return []
    created = []
    people = {eid for (eid,) in db.session.query(Device.elderly_id)
              .filter(Device.is_simulated.is_(False), Device.created_at < end).distinct()}
    for eid in sorted(people):
        real = _sessions(eid, day, simulated=False, passed=False)
        if real.filter(MonitoringSession.status.in_(BUSY)).count():
            continue
        days = DayAssessment.query.filter(DayAssessment.elderly_id == eid, DayAssessment.day == day,
                                          DayAssessment.simulated.is_(False)).all()
        if any(d.outcome in ("flagged", "no_flag_raised") or own_range_level(d.attention) for d in days):
            continue                                    # the model or his own usual walking gave a result
        rows = real.all()
        usable = _sessions(eid, day, simulated=False).filter(GaitAnalysis.view.in_(VIEWS)).count()
        if not rows:
            case, reason = "no_recordings", None
        elif usable == 0:
            case, reason = "none_usable", Counter(_why(s) for s in rows).most_common(1)[0][0]
        else:
            case, reason = "too_few", None
        created += day_without_result(db.session.get(ElderlyUser, eid), day, case, len(rows), usable, reason)
    return created
