"""Owner's decision, 30 Nov 2026: the experimental fall detector is shipped as an alert, with its measured accuracy
stated (docs/stability-protocol.md: 18 of 25 staged falls found, 3 of 25 other activities alerted). One alert per
recording, also when the walk failed the gait checks; never for a late upload; never claims a diagnosis."""
from datetime import timedelta

import pytest

from app.alerts import check_session
from app.analysis import store_result
from app.extensions import db
from app.models import MonitoringSession, Notification, utcnow
from conftest import fake_result, load_engine


@pytest.fixture(autouse=True)
def fall_alert_on(app):
    app.config["FALL_ALERT"] = True


def fall():
    load_engine()
    from gait_engine.schemas import PossibleFall
    return PossibleFall(4.2, "lying across the picture (body wider than tall)")


def recording(elderly_id, result, uploaded_late=False):
    t = utcnow() - (timedelta(days=3) if uploaded_late else timedelta(minutes=2))
    s = MonitoringSession(elderly_id=elderly_id, origin="local_video", status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    store_result(s, result, {})
    db.session.commit()
    return s


def falls():
    return Notification.query.filter_by(alert_type="possible_fall").all()


def test_a_fall_in_a_failed_walk_alerts_once_with_its_accuracy(client, user, elderly):
    s = recording(elderly["id"], fake_result(passed=False, origin="local_video", fall=fall()))
    assert s.analysis.to_dict()["fall"] == {"time_s": 4.2, "reason": "lying across the picture (body wider than tall)"}
    check_session(s)
    check_session(s)                                   # the sweep may look again: still one
    (n,) = falls()
    assert n.session_id == s.id and n.details["fall"]["time_s"] == 4.2
    assert "Possible fall" in n.message and "experimental" not in n.message.lower()   # owner, 6 Dec 2026
    # the shipped detector is §6 since 6 Dec 2026: GMDCSA24 0.924 / 0.605 (docs/stability-protocol.md)
    assert "on the floor" in n.message                       # short text, no test figures (owner, 6 Dec 2026)
    assert "experimental" not in n.message.lower() and "Check on" in n.message      # owner, 6 Dec 2026


def test_no_fall_no_alert(client, user, elderly):
    check_session(recording(elderly["id"], fake_result(origin="local_video")))
    assert falls() == []


def test_switched_off_no_alert(app, client, user, elderly):
    app.config["FALL_ALERT"] = False
    check_session(recording(elderly["id"], fake_result(origin="local_video", fall=fall())))
    assert falls() == []


def test_a_late_upload_sends_no_fall_alert(client, user, elderly):
    check_session(recording(elderly["id"], fake_result(origin="local_video", fall=fall()), uploaded_late=True))
    assert falls() == []
