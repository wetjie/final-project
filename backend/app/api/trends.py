"""History and trends (replaces the ERD's stored GaitRecord / HistoricalTrend).

Per-walk points: every MEASURED or ESTIMATED value of the metric from
recordings that passed the quality checks (each point carries its status;
distances in metres are only ever estimated).

Daily values: walks on the same day are pooled, weighting each walk's value by
its gait cycles, so short corridor walks can add up to the ~10 strides needed
for a reliable mean (Commandeur et al. 2024, who also pooled strides over
several walkway passes). A day is `reliable` only when its walks together have
at least 10 cycles. Pooling is only done for mean timing metrics: a variability
(CV) or symmetry ratio cannot be pooled from per-walk values.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from flask import request

from ..extensions import db
from ..models import GaitAnalysis, GaitMetric, MonitoringSession, iso, utcnow
from ..responses import ok
from ..security import elderly_for_current_user, require_auth
from ..validation import ValidationError, int_arg
from . import api_v1

POOLABLE = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
            "stride_length", "walking_speed", "step_width")
POINT_ONLY = ("swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "stride_time_variability")
MIN_RELIABLE_CYCLES = 10


@api_v1.get("/elderly/<elderly_id>/trends")
@require_auth
def trends(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    metric = request.args.get("metric", "cadence")
    if metric not in POOLABLE + POINT_ONLY:
        raise ValidationError({"metric": f"Must be one of: {', '.join(POOLABLE + POINT_ONLY)}."})
    days = int_arg("days", 30, 1, 365)
    since = utcnow() - timedelta(days=days)

    rows = (db.session.query(MonitoringSession, GaitAnalysis, GaitMetric)
            .join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
            .join(GaitMetric, GaitMetric.analysis_id == GaitAnalysis.id)
            .filter(MonitoringSession.elderly_id == elderly.id, MonitoringSession.status == "done",
                    MonitoringSession.captured_at >= since, GaitAnalysis.quality_passed.is_(True),
                    GaitMetric.name == metric, GaitMetric.status.in_(("measured", "estimated")))
            .order_by(MonitoringSession.captured_at).all())

    unit = rows[0][2].unit if rows else None
    points = [{"session_id": s.id, "captured_at": iso(s.captured_at), "value": m.value, "cycles": a.cycles_detected,
               "view": a.view, "origin": s.origin, "status": m.status, "note": m.note} for s, a, m in rows]
    daily = []
    if metric in POOLABLE:
        by_day = defaultdict(list)
        for s, a, m in rows:
            by_day[s.captured_at.date()].append((m.value, a.cycles_detected))
        for day in sorted(by_day):
            walks = by_day[day]
            cycles = sum(c for _, c in walks)
            mean = sum(v * c for v, c in walks) / cycles if cycles else None
            daily.append({"date": day.isoformat(), "walks": len(walks), "cycles": cycles,
                          "value": None if mean is None else round(mean, 3),
                          "reliable": cycles >= MIN_RELIABLE_CYCLES})
    return ok({"metric": metric, "unit": unit, "days": days, "points": points, "daily": daily,
               "simulated_points": sum(1 for p in points if p["origin"] == "simulated")})
