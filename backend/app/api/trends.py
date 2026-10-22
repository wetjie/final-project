"""History and trends (replaces the ERD's stored GaitRecord / HistoricalTrend).

Per-walk points: every MEASURED or ESTIMATED value of the metric from
recordings that passed the quality checks (each point carries its status;
distances in metres are only ever estimated).

Daily values: walks on the same day are pooled, so short corridor walks can
add up to the strides a reliable value needs (Commandeur et al. 2024, who also
pooled strides over several walkway passes).
- Mean metrics: each walk's value weighted by its gait cycles; `reliable` from
  10 cycles (Commandeur et al. 2024).
- Variability and symmetry ratios: recomputed from the individual strides the
  engine kept (engine schema 5+), since they cannot be averaged from per-walk
  values. CV is `reliable` from 20 strides (Kroneberg et al. 2019); a symmetry
  ratio needs 2 strides per side and is `reliable` from 10 strides. A pooled CV
  also contains the differences between walks (e.g. walking speed), so it can
  be higher than the CV within one long walk.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from flask import request

from ..extensions import db
from ..models import GaitAnalysis, GaitMetric, GaitStride, MonitoringSession, iso, utcnow
from ..responses import ok
from ..security import elderly_for_current_user, require_auth
from ..validation import ValidationError, int_arg
from . import api_v1

POOLABLE = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right",
            "stride_length", "walking_speed", "step_width")
POINT_ONLY = ("swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "step_time_symmetry_ratio",
              "stride_time_variability")
MIN_RELIABLE_CYCLES = 10
MIN_RELIABLE_CV_STRIDES = 20      # Kroneberg et al. 2019; Commandeur et al. 2024
MIN_CV_STRIDES = 4                # gait_engine GaitSettings.min_cycles_variability_any (owner's decision)
MIN_SYMMETRY_PER_SIDE = 2         # gait_engine GaitSettings.min_cycles_per_side_for_symmetry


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
    elif metric != "step_time_symmetry_ratio":      # steps are not stored per stride: points only
        daily = _pooled_from_strides(elderly.id, since, metric)
    return ok({"metric": metric, "unit": unit, "days": days, "points": points, "daily": daily,
               "simulated_points": sum(1 for p in points if p["origin"] == "simulated")})


def _pooled_from_strides(elderly_id: str, since, metric: str) -> list[dict]:
    rows = (db.session.query(MonitoringSession, GaitStride)
            .join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
            .join(GaitStride, GaitStride.analysis_id == GaitAnalysis.id)
            .filter(MonitoringSession.elderly_id == elderly_id, MonitoringSession.status == "done",
                    MonitoringSession.captured_at >= since, GaitAnalysis.quality_passed.is_(True))
            .order_by(MonitoringSession.captured_at).all())
    by_day = defaultdict(list)
    for s, st in rows:
        by_day[s.captured_at.date()].append((s.id, st))
    out = []
    for day in sorted(by_day):
        strides = [st for _, st in by_day[day]]
        walks = len({sid for sid, _ in by_day[day]})
        value, reliable = None, False
        if metric == "stride_time_variability":
            d = [st.duration_s for st in strides]
            if len(d) >= MIN_CV_STRIDES:
                mean = sum(d) / len(d)
                sd = (sum((x - mean) ** 2 for x in d) / len(d)) ** 0.5       # population SD, as the engine
                value, reliable = round(sd / mean * 100, 3), len(d) >= MIN_RELIABLE_CV_STRIDES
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
