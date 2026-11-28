"""Personal baseline (Milestone 8, docs/m8-protocol.md): today's pooled values against the
person's own range. Only cadence can raise a `gait_change` alert; the other metrics are
information. A value inside the range is `within_personal_range`, never "normal"."""
from __future__ import annotations

from flask import request

from ..alerts import ALERT_METRIC, INFO_METRICS, baseline, baseline_since
from ..daily import local_date, stride_rows
from ..models import utcnow
from ..responses import ok
from ..security import elderly_for_current_user, require_auth
from ..validation import ValidationError
from . import api_v1


@api_v1.get("/elderly/<elderly_id>/baseline")
@require_auth
def personal_baseline(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    view = request.args.get("view", "side")
    if view not in ("side", "front"):
        raise ValidationError({"view": "Must be side or front."})
    simulated = request.args.get("simulated", "false").lower()
    if simulated not in ("true", "false"):
        raise ValidationError({"simulated": "Must be true or false."})
    day = local_date(utcnow())
    metrics = [ALERT_METRIC, *INFO_METRICS]
    sim = simulated == "true"
    # the four stride-pooled metrics share one read of the strides (docs/mobile-performance.md)
    since = baseline_since(day)
    strides = stride_rows(elderly.id, since, view=view, simulated=sim)
    return ok({"date": day.isoformat(), "view": view, "simulated": sim, "alert_metric": ALERT_METRIC,
               "metrics": [baseline(elderly.id, m, view, sim, day, since=since, strides=strides) for m in metrics],
               "note": "Design rules, not clinically validated thresholds; awareness only, not a diagnosis."})
