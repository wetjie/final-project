"""Yellow walks and the "take a look" level (docs/yellow-walk-plan.md, owner 7 Dec 2026).

All walks and day assessments here are test fixtures built with the real contract (not measurements)."""
from datetime import timedelta

import pytest

from app.alerts import check_day, check_session
from app.analysis import store_result
from app.attention import RUN_LENGTH, WALK_MIN_STRIDES
from app.daily import local_date
from app.extensions import db
from app.models import DayAssessment, MonitoringSession, Notification, utcnow
from conftest import auth, fake_result

DAYS = [100, 101, 99, 100, 102, 98, 100]       # 7 reliable days, two walks a day: 14 past walks


@pytest.fixture(autouse=True)
def yellow_on(app):
    app.config["YELLOW_WALKS"] = True
    app.config["MODEL_FLAG_ALERTS"] = "with_baseline_change"


def walk(eid, days_ago=0, cadence=100.0, cycles=12, flagged=False, minutes_ago=0, origin="local_video",
         no_flag=False):
    t = utcnow() - timedelta(days=days_ago, minutes=minutes_ago)
    s = MonitoringSession(elderly_id=eid, origin=origin, status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(cadence=cadence, cycles=cycles, origin=origin), {})
    if flagged or no_flag:
        s.analysis.assessment.method = "random_forest"
        s.analysis.assessment.outcome = "flagged" if flagged else "no_flag_raised"
    db.session.commit()
    check_session(s)
    return s


def own_range(eid):
    for i, v in enumerate(DAYS):
        walk(eid, days_ago=len(DAYS) - i, cadence=v, minutes_ago=30)
        walk(eid, days_ago=len(DAYS) - i, cadence=v)


def pushes():
    return Notification.query.filter_by(alert_type="gait_change").all()


def test_walk_far_below_own_range_is_yellow(client, user, elderly):
    own_range(elderly["id"])
    s = walk(elderly["id"], cadence=90.0)
    a = s.analysis.attention
    assert a["level"] == "yellow" and a["basis"] == "own_range"
    off = {m["metric"]: m for m in a["metrics"]}
    assert "cadence" in off and off["cadence"]["value"] == 90.0 and off["cadence"]["walks"] == 14
    assert off["cadence"]["limit"] < off["cadence"]["mean"]
    r = client.get(f"/api/v1/elderly/{elderly['id']}/recordings", headers=user["h"])
    first = r.get_json()["data"][0]
    assert first["attention"]["level"] == "yellow" and first["attention"]["metrics"][0] in ("cadence", "stride_time")


def test_walk_inside_own_range_is_not_yellow(client, user, elderly):
    own_range(elderly["id"])
    assert walk(elderly["id"], cadence=98.5).analysis.attention["level"] == "none"


def test_camera_error_floor_keeps_a_steady_person_from_turning_yellow(client, user, elderly):
    for d in range(7, 0, -1):
        walk(elderly["id"], days_ago=d, cadence=100.0, minutes_ago=30)
        walk(elderly["id"], days_ago=d, cadence=100.0)
    # SD 0: the cadence limit is the side camera error (2.6 steps/min); stride time has no error figure, so only
    # cadence is judged against a zero spread
    assert walk(elderly["id"], cadence=98.0).analysis.attention["level"] == "none"


def test_short_walk_is_not_judged(client, user, elderly):
    own_range(elderly["id"])
    a = walk(elderly["id"], cadence=70.0, cycles=WALK_MIN_STRIDES - 1).analysis.attention
    assert a["level"] == "not_judged"


def test_the_first_days_only_learn_even_when_the_model_flags(client, user, elderly):
    for d in (3, 2, 1):
        walk(elderly["id"], days_ago=d, cadence=100.0)
    flagged = [walk(elderly["id"], cadence=95.0, flagged=True, minutes_ago=m) for m in (3, 2, 1)]
    a = flagged[0].analysis.attention
    assert all(s.analysis.attention["level"] == "learning" for s in flagged)
    assert a["model_outcome"] == "flagged" and a["baseline_days"] < a["needed_days"]
    assert pushes() == []


def test_too_few_usual_walks_is_not_judged_rather_than_none(client, user, elderly):
    for d in range(7, 0, -1):                        # 7 reliable days, but only 7 past walks (< MIN_PAST_WALKS)
        walk(elderly["id"], days_ago=d, cadence=100.0)
    a = walk(elderly["id"], cadence=80.0).analysis.attention
    assert a["level"] == "not_judged" and a["reason"] == "too_few_usual_walks"


def test_three_yellow_walks_in_a_row_push_once(client, user, elderly):
    own_range(elderly["id"])
    walk(elderly["id"], cadence=90.0, minutes_ago=4)
    walk(elderly["id"], cadence=89.0, minutes_ago=3)
    assert pushes() == []
    third = walk(elderly["id"], cadence=88.0, minutes_ago=2)
    p = pushes()
    assert len(p) == 1 and p[0].session_id == third.id
    assert len(p[0].details["walks"]) == RUN_LENGTH and p[0].details["walks"][-1] == third.id
    assert "normal" not in p[0].message.lower() and "3" in p[0].message
    walk(elderly["id"], cadence=87.0, minutes_ago=1)           # the run goes on: no second push
    assert len(pushes()) == 1


def test_walks_not_judged_do_not_break_the_run(client, user, elderly):
    own_range(elderly["id"])
    walk(elderly["id"], cadence=90.0, minutes_ago=4)
    walk(elderly["id"], cadence=70.0, cycles=5, minutes_ago=3)  # too few strides: skipped
    walk(elderly["id"], cadence=89.0, minutes_ago=2)
    walk(elderly["id"], cadence=88.0, minutes_ago=1)
    assert len(pushes()) == 1


def test_a_usual_walk_breaks_the_run(client, user, elderly):
    own_range(elderly["id"])
    walk(elderly["id"], cadence=90.0, minutes_ago=4)
    walk(elderly["id"], cadence=89.0, minutes_ago=3)
    walk(elderly["id"], cadence=100.0, minutes_ago=2)
    walk(elderly["id"], cadence=88.0, minutes_ago=1)
    assert pushes() == []


def test_real_and_simulated_runs_are_kept_apart(client, user, elderly):
    own_range(elderly["id"])
    walk(elderly["id"], cadence=90.0, minutes_ago=4)
    walk(elderly["id"], cadence=89.0, minutes_ago=3, origin="simulated")
    walk(elderly["id"], cadence=88.0, minutes_ago=2)
    assert pushes() == []


def test_a_day_off_its_range_is_yellow_without_a_notification(client, user, elderly):
    own_range(elderly["id"])
    walk(elderly["id"], cadence=90.0)
    assert Notification.query.count() == 0                     # one yellow walk: no push, no inbox entry
    r = client.get(f"/api/v1/elderly/{elderly['id']}/day-assessments", headers=user["h"])
    today = r.get_json()["data"]["today"][0]
    assert today["attention"]["level"] == "yellow" and today["attention"]["basis"] == "own_range"
    assert today["attention"]["metrics"] == ["cadence"]


def test_a_final_day_flagged_before_the_baseline_only_learns_without_an_alert(client, user, elderly):
    walk(elderly["id"], days_ago=1, cadence=100.0)
    row = DayAssessment(elderly_id=elderly["id"], day=local_date(utcnow()) - timedelta(days=1), view="side",
                        simulated=False, walks=4, strides=14, method="random_forest", outcome="flagged",
                        reasons=["model reason"], model_version="gait_rf_test", model_score=0.6, disclaimer="test")
    db.session.add(row)
    db.session.commit()
    check_day(row)
    assert Notification.query.filter(Notification.alert_type != "day_result").count() == 0
    r = client.get(f"/api/v1/elderly/{elderly['id']}/day-assessments", headers=user["h"])
    day = r.get_json()["data"]["days"][0]
    assert day["attention"]["level"] == "learning" and day["attention"]["model_outcome"] == "flagged"


def test_the_old_day_alerts_return_when_yellow_walks_are_off(app, client, user, elderly):
    app.config["YELLOW_WALKS"] = False
    own_range(elderly["id"])
    s = walk(elderly["id"], cadence=90.0)
    assert len(pushes()) == 1 and s.analysis.attention is None


def test_yellow_walks_are_on_unless_turned_off(monkeypatch, tmp_path):
    from app.config import load_config
    monkeypatch.delenv("YELLOW_WALKS", raising=False)
    assert load_config(tmp_path, {"APP_ENV": "test"})["YELLOW_WALKS"] is True
    monkeypatch.setenv("YELLOW_WALKS", "false")
    assert load_config(tmp_path, {"APP_ENV": "test"})["YELLOW_WALKS"] is False


def test_the_push_names_the_metrics_in_the_members_language(client, user, elderly):
    from app.alert_texts import render
    en = render("gait_change_walks", "en", name="Grandpa", walks=3, metrics=["cadence", "stride_time"])
    zh = render("gait_change_walks", "zh", name="Grandpa", walks=3, metrics=["cadence", "stride_time"])
    assert "pace, stride time" in en and "步频、跨步时间" in zh
