"""docs/sway-alert-protocol.md: per-walk sudden-sway alert against the person's own walks (experimental, off by
default). All walks here are test fixtures built with the real contract (not measurements)."""
import dataclasses
from datetime import timedelta

from app.alerts import SWAY_FLOOR, check_session, sway_baseline
from app.analysis import store_result
from app.extensions import db
from app.models import MonitoringSession, Notification, utcnow
from conftest import fake_result


def front_walk(elderly_id, peak, minutes_ago, origin="local_video", check=True):
    from app.analysis import load_engine
    load_engine()
    from gait_engine.schemas import Sway
    t = utcnow() - timedelta(minutes=minutes_ago)
    s = MonitoringSession(elderly_id=elderly_id, origin=origin, status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    result = dataclasses.replace(fake_result(origin=origin, view="front"), sway=Sway(peak, peak * 0.8, 8))
    store_result(s, result, {})
    db.session.commit()
    if check:
        check_session(s)
    return s


def baseline_walks(elderly_id, n=20, around=0.10, start=200):
    for i in range(n):
        front_walk(elderly_id, around + (0.01 if i % 2 else -0.01), start - i, check=False)


def sway_notes():
    return Notification.query.filter_by(alert_type="sway_change").all()


def test_sway_is_stored_and_returned(client, user, elderly):
    s = front_walk(elderly["id"], 0.12, 1)
    d = client.get(f"/api/v1/recordings/{s.id}", headers=user["h"]).get_json()["data"]["analysis"]
    assert d["sway"]["peak"] == 0.12 and d["sway"]["strides"] == 8 and "experimental" in d["sway"]["note"]
    assert d["sway"]["note"].startswith("front view: experimental event detector")             # FRONT_NOTE kept


def test_off_by_default(app, user, elderly):
    baseline_walks(elderly["id"])
    front_walk(elderly["id"], 0.40, 1)
    assert sway_notes() == []


def test_large_sudden_sway_alerts_at_once(app, user, elderly):
    app.config["SWAY_ALERT"] = True
    baseline_walks(elderly["id"])
    s = front_walk(elderly["id"], 0.40, 1)
    n = sway_notes()
    assert len(n) == 1 and n[0].session_id == s.id and n[0].details["sway"]["walks"] == 20
    assert "not a diagnosis" in n[0].message and "999" in n[0].message and "experimental" in n[0].message
    assert "normal" not in n[0].message.lower()
    check_session(s)                                                  # repeated check: deduplicated
    front_walk(elderly["id"], 0.45, 0)                                # same day: one alert per day
    assert len(sway_notes()) == 1


def test_usual_sway_does_not_alert(app, user, elderly):
    app.config["SWAY_ALERT"] = True
    baseline_walks(elderly["id"])
    front_walk(elderly["id"], 0.11, 1)
    assert sway_notes() == []


def test_steady_walker_needs_the_healthy_floor(app, user, elderly):
    app.config["SWAY_ALERT"] = True
    baseline_walks(elderly["id"], around=0.05)                        # very steady: mean + 3 SD is about 0.08
    s = front_walk(elderly["id"], SWAY_FLOOR - 0.02, 1)               # far above own range, below the floor
    assert sway_notes() == [] and sway_baseline(s)["limit"] == SWAY_FLOOR


def test_needs_twenty_earlier_walks(app, user, elderly):
    app.config["SWAY_ALERT"] = True
    baseline_walks(elderly["id"], n=19)
    front_walk(elderly["id"], 0.50, 1)
    assert sway_notes() == []


def test_simulated_walks_are_kept_apart(app, user, elderly):
    app.config["SWAY_ALERT"] = True
    for i in range(20):
        front_walk(elderly["id"], 0.10, 200 - i, origin="simulated", check=False)
    front_walk(elderly["id"], 0.50, 1)                                # real walk: no real baseline yet
    assert sway_notes() == []


def test_an_older_video_uploaded_later_does_not_alert(app, user, elderly):
    app.config["SWAY_ALERT"] = True
    baseline_walks(elderly["id"], start=3000)
    s = front_walk(elderly["id"], 0.40, 120)                          # filmed 2 h before it was uploaded
    assert sway_notes() == [] and s.alerts_checked_at is not None
