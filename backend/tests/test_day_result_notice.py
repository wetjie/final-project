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
    assert "experimental" not in n[0].message.lower()            # short text (owner, 6 Dec 2026)
    assert "normal" not in n[0].message.lower()
    assert notes("gait_pattern_flag") == []


def test_a_flagged_day_without_a_baseline_change_is_told_but_raises_no_alert(client, user, elderly):
    day(elderly["id"], "flagged")
    n = notes("day_result")
    assert len(n) == 1 and "worth watching" in n[0].message
    assert notes("gait_pattern_flag") == []          # the owner's rule: an alert needs a baseline change too


def test_too_few_walks_sends_nothing(client, user, elderly):
    day(elderly["id"], "not_assessed")
    assert notes("day_result") == []


# ---- days without a result (owner, 6 Dec 2026: "要发"; docs/m8-protocol.md `day_result` (not assessed)) ----
from app.day_assessment import _utc_range, finalize          # noqa: E402
from app.models import Device, GaitAnalysis, MonitoringSession  # noqa: E402


def clock():
    """(now, yesterday's local date, a time inside yesterday): 01:00 local today, after the day's 00:30 sweep."""
    today = local_date(utcnow())
    start = _utc_range(today)[0]
    return start + timedelta(hours=1), today - timedelta(days=1), start - timedelta(hours=6)


def camera(elderly_id, simulated=False, days_old=3):
    d = Device(elderly_id=elderly_id, name="Hall", key_hash=f"h{days_old}{simulated}", is_simulated=simulated,
               created_at=utcnow() - timedelta(days=days_old))
    db.session.add(d)
    db.session.commit()
    return d


def recording(elderly_id, at, passed=False, issue="too_dark", status="done", origin="device", view=None):
    s = MonitoringSession(elderly_id=elderly_id, origin=origin, status=status, captured_at=at, created_at=at,
                          finished_at=at)
    db.session.add(s)
    db.session.flush()
    if status == "done":
        db.session.add(GaitAnalysis(session_id=s.id, schema_version="10", quality_passed=passed, view=view,
                                    frames_total=100, frames_with_pose=80 if passed else 0,
                                    quality_issues=[] if passed else [{"code": issue, "message": issue}]))
    db.session.commit()
    return s


def missing():
    return [n for n in notes("day_result") if n.details.get("outcome") == "not_assessed"]


def test_a_day_with_no_recording_tells_the_family(client, user, elderly):
    camera(elderly["id"])
    now, yesterday, _ = clock()
    finalize(now)
    finalize(now)                                    # every 5 minutes: still one
    n = missing()
    assert len(n) == 1
    assert "No walks were recorded" in n[0].message and "camera is on" in n[0].message
    assert "normal" not in n[0].message.lower()
    assert n[0].details["date"] == yesterday.isoformat() and n[0].details["case"] == "no_recordings"


def test_recordings_none_usable_say_how_many_and_why(client, user, elderly):
    camera(elderly["id"])
    now, _, at = clock()
    for issue in ("too_dark", "too_dark", "no_person"):
        recording(elderly["id"], at, issue=issue)
    finalize(now)
    n = missing()
    assert len(n) == 1 and n[0].details["case"] == "none_usable"
    assert "3 recordings" in n[0].message and "too dark" in n[0].message


def test_usable_walks_not_enough_for_the_check(client, user, elderly):
    camera(elderly["id"])
    now, yesterday, at = clock()
    recording(elderly["id"], at, passed=True, view="front")
    finalize(now)
    n = missing()
    assert len(n) == 1 and n[0].details["case"] == "too_few"
    assert "1 usable walk" in n[0].message and "Not enough" in n[0].message


def test_an_assessed_day_sends_no_extra_notice(client, user, elderly):
    camera(elderly["id"])
    now, yesterday, _ = clock()
    row = DayAssessment(elderly_id=elderly["id"], day=yesterday, view="front", simulated=False, walks=7, strides=20,
                        method="random_forest", outcome="no_flag_raised", reasons=[], model_version="t",
                        model_score=0.1, disclaimer="t")
    db.session.add(row)
    db.session.commit()
    finalize(now)
    assert missing() == [] and len(notes("day_result")) == 1


def test_waits_while_a_recording_of_that_day_is_analysed(client, user, elderly):
    camera(elderly["id"])
    now, _, at = clock()
    recording(elderly["id"], at, status="processing")
    finalize(now)
    assert missing() == []


def test_only_the_day_just_ended_and_only_with_a_real_camera(client, user, elderly):
    camera(elderly["id"], simulated=True)            # a mock camera only: nothing
    now, _, _ = clock()
    finalize(now)
    assert missing() == []
    camera(elderly["id"], days_old=0)                # a real camera added today: yesterday was not watched
    finalize(now)
    assert missing() == []


def test_not_before_the_day_is_swept(client, user, elderly):
    camera(elderly["id"])
    now, _, _ = clock()
    finalize(now - timedelta(minutes=45))            # 00:15 local: yesterday may still have walks to analyse
    assert missing() == []


def test_the_texts_in_chinese_and_one_recording(app):
    from datetime import date

    from app.alert_texts import render
    zh = render("day_none_usable", "zh", name="爷爷", date=date(2026, 12, 4), recordings=3, usable=0,
                reason="too_dark")
    assert "3 段录像" in zh and "太暗" in zh
    en = render("day_none_usable", "en", name="Grandpa", date=date(2026, 12, 4), recordings=1, usable=0,
                reason="something_new")
    assert en.startswith("1 recording for") and "other reasons" in en
