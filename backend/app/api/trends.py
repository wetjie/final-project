"""History and trends (replaces the ERD's stored GaitRecord / HistoricalTrend).

Per-walk points: every MEASURED or ESTIMATED value of the metric from
recordings that passed the quality checks (each point carries its status;
distances in metres are only ever estimated).

Daily values: walks on the same local day are pooled, so short corridor walks
can add up to the strides a reliable value needs (Commandeur et al. 2024, who
also pooled strides over several walkway passes). See app/daily.py.
"""
from __future__ import annotations

from datetime import timedelta

from flask import request

from ..daily import POINT_ONLY, POOLABLE, daily_values, metric_rows
from ..models import iso, utcnow
from ..responses import ok
from ..security import elderly_for_current_user, require_auth
from ..validation import ValidationError, int_arg
from . import api_v1


@api_v1.get("/elderly/<elderly_id>/trends")
@require_auth
def trends(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    metric = request.args.get("metric", "cadence")
    if metric not in POOLABLE + POINT_ONLY:
        raise ValidationError({"metric": f"Must be one of: {', '.join(POOLABLE + POINT_ONLY)}."})
    days = int_arg("days", 30, 1, 365)
    since = utcnow() - timedelta(days=days)
    # simulated=false: real walks only; true: simulated only; absent: both, as before (docs/app-issues.md F5)
    raw = request.args.get("simulated")
    if raw is not None and raw.lower() not in ("true", "false"):
        raise ValidationError({"simulated": "Must be true or false."})
    simulated = None if raw is None else raw.lower() == "true"

    rows = metric_rows(elderly.id, metric, since, simulated=simulated)
    unit = rows[0][2].unit if rows else None
    points = [{"session_id": s.id, "captured_at": iso(s.captured_at), "value": m.value, "cycles": a.cycles_detected,
               "view": a.view, "origin": s.origin, "status": m.status, "note": m.note} for s, a, m in rows]
    daily = daily_values(elderly.id, metric, since, simulated=simulated, rows=rows if metric in POOLABLE else None)
    return ok({"metric": metric, "unit": unit, "days": days, "points": points, "daily": daily,
               "simulated_points": sum(1 for p in points if p["origin"] == "simulated")})
