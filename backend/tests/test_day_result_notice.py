"""Owner, 30 Nov 2026: "虽然没提醒，但还是要普通通知结果" - even when the daily walking check raises no alert, the
family gets a plain notification of the day's result. It is information only: not an alert, not a diagnosis, and it
never says "normal" (a day without a flag is "no flag raised"). Days not assessed (too few walks) send nothing."""
from datetime import timedelta

import pytest

from app.alerts import check_day
from app.daily import local_date
from app.extensions import db
from app.models import DayAssessment, Notification, utcnow


@pytest.fixture(autouse=True)
def baseline_rule(app):
    app.config["MODEL_FLAG_ALERTS"] = "with_baseline_change"   # as on Azure (owner's decision)


def day(elderly_id, outcome, days_ago=1):
    row = DayAssessment(elderly_id=elderly_id, day=local_date(utcnow()) - timedelta(days=days_ago), view="front",
                        simulated=False, walks=7, strides=20, method="random_forest", outcome=outcome,
                        reasons=["model reason"], model_version="gait_rf_test", model_score=0.1, disclaimer="test")
    db.session.add(row)
    db.session.commit()
    check_day(row)
    return row


def notes(kind):
    return Notification.query.filter_by(alert_type=kind).all()


def test_a_day_without_a_flag_gets_one_plain_notice(client, user, elderly):
    row = day(elderly["id"], "no_flag_raised")
    check_day(row)                                   # the sweep may look again: still one
    n = notes("day_result")
    assert len(n) == 1
    assert "no flag raised" in n[0].message and "7 walks" in n[0].message
    assert "information only" in n[0].message and "not a diagnosis" in n[0].message
    assert "normal" not in n[0].message.lower()
    assert notes("gait_pattern_flag") == []


def test_a_flagged_day_without_a_baseline_change_is_told_but_raises_no_alert(client, user, elderly):
    day(elderly["id"], "flagged")
    n = notes("day_result")
    assert len(n) == 1 and "flagged" in n[0].message
    assert notes("gait_pattern_flag") == []          # the owner's rule: an alert needs a baseline change too


def test_too_few_walks_sends_nothing(client, user, elderly):
    day(elderly["id"], "not_assessed")
    assert notes("day_result") == []
