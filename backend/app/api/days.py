"""Daily pooled gait assessment (docs/m4-daily-protocol.md): today so far (provisional, never alerts)
and the final assessments of past days (only these alert)."""
from __future__ import annotations

from datetime import timedelta

from .. import attention
from ..daily import local_date
from ..extensions import db
from ..day_assessment import today_so_far
from ..models import DayAssessment, utcnow
from ..responses import ok
from ..security import elderly_for_current_user, require_auth
from ..validation import int_arg
from . import api_v1


@api_v1.get("/elderly/<elderly_id>/day-assessments")
@require_auth
def day_assessments(elderly_id):
    elderly = elderly_for_current_user(elderly_id)
    days = int_arg("days", 14, 1, 90)
    first = local_date(utcnow()) - timedelta(days=days)
    rows = (DayAssessment.query.filter(DayAssessment.elderly_id == elderly.id, DayAssessment.day >= first)
            .order_by(DayAssessment.day.desc(), DayAssessment.view).all())
    if attention.enabled() and any(r.attention is None for r in rows):
        # final days from before yellow days existed (or not yet checked): worked out once and kept
        for r in rows:
            if r.attention is None:
                r.attention = attention.day_attention(r.elderly_id, r.view, r.simulated, r.day, r.outcome)
        db.session.commit()
    return ok({"today": today_so_far(elderly), "days": [r.to_dict() for r in rows],
               "note": "One assessment per day from that day's walks pooled; only a final day can raise an alert. "
                       "Awareness only, not a diagnosis."})
