"""Daily pooled gait values, shared by the trends endpoint and the personal baseline (M8).

Walks of one LOCAL day (LOCAL_TIMEZONE) are pooled:
- Mean metrics: each walk's value weighted by its gait cycles; `reliable` from
  10 cycles (Commandeur et al. 2024).
- Variability and symmetry ratios: recomputed from the individual strides the
  engine kept (engine schema 5+), since they cannot be averaged from per-walk
  values. CV is `reliable` from 20 strides (Kroneberg et al. 2019); a symmetry
  ratio needs 2 strides per side and is `reliable` from 10 strides. A pooled CV
  also contains the differences between walks (e.g. walking speed), so it can
  be higher than the CV within one long walk. Front view from engine schema 8:
  CV from the day's steady strides only, at least 15 (docs/front-older-protocol.md).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy.orm import load_only

from .extensions import db
from .models import GaitAnalysis, GaitMetric, GaitStride, MonitoringSession

POOLABLE = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
            "stride_length", "walking_speed", "step_width")
POINT_ONLY = ("swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "step_time_symmetry_ratio",
              "stride_time_variability")
MIN_RELIABLE_CYCLES = 10
MIN_RELIABLE_CV_STRIDES = 20      # Kroneberg et al. 2019; Commandeur et al. 2024
MIN_CV_STRIDES = 4                # gait_engine GaitSettings.min_cycles_variability_any (owner's decision)
MIN_STEADY_CV_STRIDES = 15        # Kroneberg et al. 2019; below it a front-view day has no variability value
MIN_SYMMETRY_PER_SIDE = 2         # gait_engine GaitSettings.min_cycles_per_side_for_symmetry
SIMULATED = "simulated"


def local_date(dt: datetime) -> date:
    """Local calendar day of a naive-UTC database time."""
    tz = ZoneInfo(current_app.config["LOCAL_TIMEZONE"])
    return dt.replace(tzinfo=timezone.utc).astimezone(tz).date()


def _filters(q, elderly_id, since, until, view, simulated):
    q = q.filter(MonitoringSession.elderly_id == elderly_id, MonitoringSession.status == "done",
                 MonitoringSession.captured_at >= since, GaitAnalysis.quality_passed.is_(True),
                 MonitoringSession.excluded_reason.is_(None))
    if until is not None:
        q = q.filter(MonitoringSession.captured_at < until)
    if view is not None:
        q = q.filter(GaitAnalysis.view == view)
    if simulated is True:
        q = q.filter(MonitoringSession.origin == SIMULATED)
    elif simulated is False:
        q = q.filter(MonitoringSession.origin != SIMULATED)
    return q


def metric_rows(elderly_id, metric, since, *, until=None, view=None, simulated=None,
                statuses=("measured", "estimated")):
    """(session, analysis, metric) rows of one metric, oldest first."""
    # the analysis without its JSON columns: callers read only its cycles and view (docs/mobile-performance.md)
    q = (db.session.query(MonitoringSession, GaitAnalysis, GaitMetric)
         .join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
         .join(GaitMetric, GaitMetric.analysis_id == GaitAnalysis.id)
         .filter(GaitMetric.name == metric, GaitMetric.status.in_(statuses))
         .options(load_only(GaitAnalysis.id, GaitAnalysis.session_id, GaitAnalysis.view,
                            GaitAnalysis.cycles_detected, GaitAnalysis.quality_passed)))
    return _filters(q, elderly_id, since, until, view, simulated).order_by(MonitoringSession.captured_at).all()


def daily_values(elderly_id, metric, since, *, until=None, view=None, simulated=None,
                 statuses=("measured", "estimated"), rows=None, strides=None) -> list[dict]:
    """One dict per local day: date, walks, cycles, value, reliable (+ pooled_from for stride-based metrics).
    `strides`: rows of [stride_rows] for the same person, period, view and origin, shared by several metrics."""
    if metric in POOLABLE:
        rows = rows if rows is not None else metric_rows(elderly_id, metric, since, until=until, view=view,
                                                         simulated=simulated, statuses=statuses)
        by_day = defaultdict(list)
        for s, a, m in rows:
            by_day[local_date(s.captured_at)].append((m.value, a.cycles_detected))
        out = []
        for day in sorted(by_day):
            walks = by_day[day]
            cycles = sum(c for _, c in walks)
            mean = sum(v * c for v, c in walks) / cycles if cycles else None
            out.append({"date": day.isoformat(), "walks": len(walks), "cycles": cycles,
                        "value": None if mean is None else round(mean, 3),
                        "reliable": cycles >= MIN_RELIABLE_CYCLES})
        return out
    return _pooled_from_strides(elderly_id, metric, since, until, view, simulated, strides)


def stride_rows(elderly_id, since, *, until=None, view=None, simulated=None) -> list:
    """(session id, captured_at, stride, analysis id) per stored stride, oldest walk first. A row carries the walk's
    id, time and analysis id, not the whole analysis: decoding the analysis' JSON columns for every stride made the
    baseline request take 0.6-1.7 s (docs/mobile-performance.md)."""
    q = (db.session.query(MonitoringSession.id, MonitoringSession.captured_at, GaitStride, GaitAnalysis.id)
         .join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
         .join(GaitStride, GaitStride.analysis_id == GaitAnalysis.id))
    return _filters(q, elderly_id, since, until, view, simulated).order_by(MonitoringSession.captured_at).all()


def steady_variability(analyses) -> dict | None:
    """Stride-time CV of a day's front-view walks from their steady strides; None when they predate engine
    schema 8. {"value": None} when fewer than MIN_STEADY_CV_STRIDES remain."""
    stored = [a.steady_strides for a in analyses if a.steady_strides is not None]
    if not stored:
        return None
    from .analysis import load_engine
    load_engine()
    from gait_engine.pooled import steady_cv
    cv = steady_cv([d for walk in stored for d in walk])
    if cv is None or cv[1] < MIN_STEADY_CV_STRIDES:
        return {"value": None, "strides": 0 if cv is None else cv[1]}
    return {"value": round(cv[0], 3), "strides": cv[1]}


def _pooled_from_strides(elderly_id, metric, since, until, view, simulated, rows=None) -> list[dict]:
    if rows is None:
        rows = stride_rows(elderly_id, since, until=until, view=view, simulated=simulated)
    by_day = defaultdict(list)
    analysis_days = defaultdict(set)
    for sid, captured_at, st, aid in rows:
        by_day[local_date(captured_at)].append((sid, st))
        analysis_days[local_date(captured_at)].add(aid)
    analyses = defaultdict(dict)
    if metric == "stride_time_variability" and rows:
        # each walk's view and steady strides, read once per walk
        wanted = {aid for ids in analysis_days.values() for aid in ids}
        aq = (db.session.query(GaitAnalysis)
              .join(MonitoringSession, GaitAnalysis.session_id == MonitoringSession.id)
              .options(load_only(GaitAnalysis.id, GaitAnalysis.view, GaitAnalysis.steady_strides)))
        found = {a.id: a for a in _filters(aq, elderly_id, since, until, view, simulated) if a.id in wanted}
        for day, ids in analysis_days.items():
            analyses[day] = {aid: found[aid] for aid in ids}
    out = []
    for day in sorted(by_day):
        strides = [st for _, st in by_day[day]]
        walks = len({sid for sid, _ in by_day[day]})
        value, reliable = None, False
        if metric == "stride_time_variability":
            d = [st.duration_s for st in strides]
            front = [a for a in analyses[day].values() if a.view == "front"]
            steady = steady_variability(front) if len(front) == len(analyses[day]) else None
            if steady is not None:
                value = steady["value"]
                reliable = value is not None and steady["strides"] >= MIN_RELIABLE_CV_STRIDES
            elif len(d) >= MIN_CV_STRIDES:
                mean = sum(d) / len(d)
                sd = (sum((x - mean) ** 2 for x in d) / len(d)) ** 0.5       # population SD, as the engine
                value, reliable = round(sd / mean * 100, 3), len(d) >= MIN_RELIABLE_CV_STRIDES
        elif metric == "step_time_symmetry_ratio":
            # steps as the model's features define them (gait_engine.pooled), walk by walk, pooled per side
            from .analysis import load_engine
            load_engine()
            from gait_engine.pooled import steady_strides, walk_steps
            per_walk = defaultdict(list)
            for sid, st in by_day[day]:
                per_walk[sid].append(st)
            steps, used = {"left": [], "right": []}, 0
            for walk in per_walk.values():
                kept = steady_strides(walk)
                used += len(kept)
                durations, sides = walk_steps(kept)
                for d, side in zip(durations, sides):
                    steps[side].append(d)
            if min(len(steps["left"]), len(steps["right"])) >= MIN_SYMMETRY_PER_SIDE:
                lo, hi = sorted((sum(steps["left"]) / len(steps["left"]), sum(steps["right"]) / len(steps["right"])))
                value = round(hi / lo, 3)
                reliable = used >= MIN_RELIABLE_CYCLES          # the strides the steps came from, not all stored
        else:
            phase = "stance" if metric.startswith("stance") else "swing"
            times = {"left": [], "right": []}
            for st in strides:
                if st.stance_pct is not None:
                    stance = st.stance_pct / 100 * st.duration_s
                    times[st.side].append(stance if phase == "stance" else st.duration_s - stance)
            if min(len(times["left"]), len(times["right"])) >= MIN_SYMMETRY_PER_SIDE:
                lo, hi = sorted((sum(times["left"]) / len(times["left"]), sum(times["right"]) / len(times["right"])))
                value = round(hi / lo, 3)
                reliable = len(times["left"]) + len(times["right"]) >= MIN_RELIABLE_CYCLES
        out.append({"date": day.isoformat(), "walks": walks, "cycles": len(strides), "value": value,
                    "reliable": reliable, "pooled_from": "strides"})
    return out
