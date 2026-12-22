"""Yellow walks and the "take a look" level (docs/yellow-walk-plan.md, agreed by the owner 7 Dec 2026).

Awareness only: yellow means "differs from his usual walking" (or, before his own range exists, "differs from the
healthy adults the model learned from"); it never diagnoses, and a walk that is not yellow is never "normal".
Every number here is a design choice or the engine's measured error, not a validated medical threshold.

- `walk_attention`: one analysed walk -> yellow / none / not_judged, with the metrics that are off.
- `day_attention`: one day and view -> the same levels, from the pooled day (no push; Home's colour).
- `yellow_run`: the last RUN_LENGTH judged walks of the person; all yellow -> one push (alerts._check_walk).
"""
from __future__ import annotations

import statistics
from datetime import date, timedelta

from flask import current_app

from .daily import SIMULATED, local_date, metric_rows
from .extensions import db
from .models import GaitAnalysis, MonitoringSession

WALK_MIN_STRIDES = 10        # owner's plan: fewer strides are not judged ("Too few steps")
MIN_PAST_WALKS = 10          # past walks a metric's own range needs (design choice)
RUN_LENGTH = 3               # yellow walks in a row before a push ("3" is a design choice, not evidence)
SPREAD_SD = 3                # beyond 3 SD of his own past walks (as the day rules)

# Metrics with accuracy evidence (docs/accuracy-protocol.md, held-out test set, mean absolute error): a walk must be
# further off than this as well, so the engine's own error never turns a walk yellow. Front uses the larger of the
# towards / away errors. Symmetry ratios are "not evaluable" there and so are not judged per walk; distances
# (speed, stride length, step width) are estimates and are never judged.
WALK_ERROR = {
    "side": {"cadence": 2.6, "stride_time": 0.024, "step_time": 0.015, "stance_pct_left": 4.1,
             "stance_pct_right": 4.2},
    "front": {"cadence": 5.5, "stride_time": 0.048, "step_time": 0.031, "stance_pct_left": 8.2,
              "stance_pct_right": 9.5},
}
# which way is "off": slower walking lowers cadence and lengthens stride and step time; stance % either way
DIRECTION = {"cadence": "low", "stride_time": "high", "step_time": "high", "stance_pct_left": "both",
             "stance_pct_right": "both"}


def enabled() -> bool:
    return bool(current_app.config.get("YELLOW_WALKS"))


def _not_judged(reason: str, **extra) -> dict:
    return {"level": "not_judged", "reason": reason, "basis": None, "metrics": [], **extra}


def _off(metric: str, value: float, past: list[float], view: str) -> dict | None:
    mean, sd = statistics.fmean(past), statistics.stdev(past)
    spread = max(SPREAD_SD * sd, WALK_ERROR[view][metric])
    low, high = mean - spread, mean + spread
    side = DIRECTION[metric]
    if side in ("low", "both") and value < low:
        direction, limit = "low", low
    elif side in ("high", "both") and value > high:
        direction, limit = "high", high
    else:
        return None
    return {"metric": metric, "value": round(value, 3), "mean": round(mean, 3), "sd": round(sd, 3),
            "limit": round(limit, 3), "direction": direction, "walks": len(past)}


def walk_attention(session: MonitoringSession) -> dict:
    """The walk's level. Before his own range exists (fewer than BASELINE_MIN_DAYS reliable days): the walk's Random
    Forest result; after: his own walk-level range, metric by metric."""
    from .alerts import baseline
    a = session.analysis
    if session.status != "done" or a is None or not a.quality_passed or session.excluded_reason:
        return _not_judged("no_result")
    if a.view not in WALK_ERROR:
        return _not_judged("no_view")
    if (a.cycles_detected or 0) < WALK_MIN_STRIDES:
        return _not_judged("too_few_strides")
    simulated = session.origin == SIMULATED
    b = baseline(session.elderly_id, "cadence", a.view, simulated, local_date(session.captured_at))
    progress = {"baseline_days": b["baseline_days"], "needed_days": b["needed_days"], "view": a.view}
    if b["mean"] is None:
        # owner, 7 Dec 2026: the first days only learn his usual walking; the model (trained against healthy adults)
        # flagged about 6 in 10 of his walks, so it is kept as a note and never makes a walk yellow
        ass = a.assessment
        outcome = ass.outcome if ass is not None and ass.method == "random_forest" else None
        return {"level": "learning", "basis": None, "metrics": [], "model_outcome": outcome, **progress}
    since = session.captured_at - timedelta(days=current_app.config["BASELINE_DAYS"])
    mine = {m.name: m.value for m in a.metrics if m.status == "measured" and m.value is not None}
    # his usual walking leaves out walks that were already yellow: otherwise a lasting change widens its own range
    # and stops showing after a walk or two (found by the run test, 7 Dec 2026)
    yellow_before = {sid for sid, att in db.session.query(GaitAnalysis.session_id, GaitAnalysis.attention)
                     .join(MonitoringSession, GaitAnalysis.session_id == MonitoringSession.id)
                     .filter(MonitoringSession.elderly_id == session.elderly_id,
                             MonitoringSession.captured_at >= since, MonitoringSession.captured_at < session.captured_at,
                             GaitAnalysis.attention.isnot(None))
                     if att and att.get("level") == "yellow" and att.get("basis") == "own_range"}
    off, judged = [], 0
    for metric in DIRECTION:
        if metric not in mine:
            continue
        rows = metric_rows(session.elderly_id, metric, since, until=session.captured_at, view=a.view,
                           simulated=simulated, statuses=("measured",))
        past = [m.value for s, an, m in rows
                if s.id != session.id and s.id not in yellow_before and (an.cycles_detected or 0) >= WALK_MIN_STRIDES
                and m.value is not None]
        if len(past) < MIN_PAST_WALKS:
            continue
        judged += 1
        o = _off(metric, mine[metric], past, a.view)
        if o is not None:
            off.append(o)
    if not judged:                     # no metric had enough usual walks: never "none" by default
        return _not_judged("too_few_usual_walks", **progress)
    return {"level": "yellow" if off else "none", "basis": "own_range", "metrics": off, **progress}


def day_attention(elderly_id: str, view: str, simulated: bool, day: date, outcome: str | None) -> dict:
    """The day's level: before his own range exists, the day's Random Forest result; after, his own day range
    (cadence below its limit, or the step-time asymmetry rule of docs/home-baseline-protocol.md). No push."""
    from .alerts import CADENCE_ERROR, asymmetry_change, baseline
    if view not in CADENCE_ERROR:
        return _not_judged("no_view")
    b = baseline(elderly_id, "cadence", view, simulated, day)
    progress = {"baseline_days": b["baseline_days"], "needed_days": b["needed_days"], "view": view}
    if b["mean"] is None:              # the first days only learn (owner, 7 Dec 2026)
        return {"level": "learning", "basis": None, "metrics": [], "model_outcome": outcome, **progress}
    off = ["cadence"] if b["status"] == "changed" else []
    asym = asymmetry_change(elderly_id, view, simulated, day)
    if asym.get("rule"):
        off.append(asym["metric"])
    if off:
        return {"level": "yellow", "basis": "own_range", "metrics": off, **progress}
    if b["status"] in ("no_data_today", "too_few_cycles_today"):
        return _not_judged(b["status"], **progress)
    return {"level": "none", "basis": "own_range", "metrics": [], **progress}


def own_range_level(attention: dict | None) -> str | None:
    """"yellow" or "none" when a day was compared with his own usual walking, else None (learning, not judged)."""
    if not enabled() or not attention or attention.get("basis") != "own_range":
        return None
    return attention["level"] if attention.get("level") in ("yellow", "none") else None


def yellow_run(session: MonitoringSession) -> list[str] | None:
    """The ids of the last RUN_LENGTH judged walks (own range only; walks not judged are skipped, the run may span
    days) when they are all yellow and the walk before them was not: the run has just reached RUN_LENGTH. A run
    that goes on does not push again."""
    simulated = session.origin == SIMULATED
    q = (db.session.query(MonitoringSession.id, GaitAnalysis.attention)
         .join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
         .filter(MonitoringSession.elderly_id == session.elderly_id,
                 MonitoringSession.captured_at <= session.captured_at, GaitAnalysis.attention.isnot(None)))
    q = q.filter(MonitoringSession.origin == SIMULATED) if simulated else q.filter(MonitoringSession.origin != SIMULATED)
    judged = []
    for sid, att in q.order_by(MonitoringSession.captured_at.desc()).limit(200):
        if att and att.get("basis") == "own_range" and att.get("level") in ("yellow", "none"):
            judged.append((sid, att["level"]))
            if len(judged) > RUN_LENGTH:
                break
    run = judged[:RUN_LENGTH]
    if len(run) < RUN_LENGTH or run[0][0] != session.id or any(level != "yellow" for _, level in run):
        return None
    if len(judged) > RUN_LENGTH and judged[RUN_LENGTH][1] == "yellow":
        return None
    return [sid for sid, _ in reversed(run)]
