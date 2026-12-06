"""Personal sway anomaly alert (docs/sway-anomaly-protocol.md, baseline version 2). Windows here are SIMULATED test
values built for the rule, not measurements."""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

import test_alerts
from app.alerts import SWAY_ANOMALY_WALKS, SWAY_BASELINE_DAYS, check_session, sway_anomaly
from app.extensions import db
from app.models import Device
from test_alerts import notes, walk

_clock = {}


def utcnow():
    """The walks' clock (see `noon_clock`)."""
    return _clock["now"]


def walk_clock(now_local: datetime) -> datetime:
    """The real local time kept between 01:00 and 23:00 of its own day, so the walks' "N minutes ago" (at most 12 here)
    and "1 minute from now" never cross a local midnight. It stays within an hour of the real time, so the walks are
    not late uploads (`LATE_UPLOAD`, which compares with the real time of the upload)."""
    day = now_local.date()
    lo, hi = (datetime.combine(day, time(h), now_local.tzinfo) for h in (1, 23))
    return min(max(now_local, lo), hi)


@pytest.fixture(autouse=True)
def midnight_safe_clock(app, monkeypatch):
    """With the plain real clock, two tests failed in the first minutes after a local midnight: walks meant for
    today fell on the day before and joined the baseline."""
    tz = ZoneInfo(app.config["LOCAL_TIMEZONE"])
    _clock["now"] = walk_clock(datetime.now(tz)).astimezone(timezone.utc).replace(tzinfo=None)
    monkeypatch.setattr(test_alerts, "utcnow", utcnow)          # `walk` dates its sessions with this


@pytest.mark.parametrize("hm, expect", [((0, 0), (1, 0)), ((0, 5), (1, 0)), ((12, 0), (12, 0)),
                                        ((23, 30), (23, 0)), ((23, 59), (23, 0))])
def test_walk_clock_keeps_away_from_midnight(hm, expect):
    tz = ZoneInfo("Asia/Kuala_Lumpur")
    now = datetime(2026, 11, 29, *hm, tzinfo=tz)
    t = walk_clock(now)
    assert (t.hour, t.minute) == expect and t.date() == now.date()
    assert (t - timedelta(minutes=12)).date() == (t + timedelta(minutes=1)).date() == now.date()
    assert abs(t - now) <= timedelta(hours=1)


def calm(i):
    """Feature windows of an ordinary walk (8 consecutive windows, small differences between walks)."""
    return [{"t": 0.25 * j, "hip_range": 0.10 + 0.01 * ((i * 7 + j * 3) % 5),
             "trunk_lean": 0.05 + 0.005 * ((i + j) % 4), "foot_spread": 0.30 + 0.01 * ((i * 3 + j) % 6),
             "hip_speed": 0.40 + 0.02 * ((i + 2 * j) % 5)} for j in range(8)]


def unsteady():
    w = calm(0)
    for j in range(2, 6):                                  # 4 consecutive windows with large sideways movement
        w[j] = {**w[j], "hip_range": 1.5, "hip_speed": 2.0}
    return w


def front_walk(eid, windows, days_ago=0, minutes_ago=0, excluded=None, device=None, check=False):
    s = walk(eid, days_ago=days_ago, minutes_ago=minutes_ago, view="front", check=False)
    s.analysis.sway_windows = windows
    s.excluded_reason = excluded
    s.device_id = None if device is None else device.id
    db.session.commit()
    if check:
        check_session(s)
    return s


def baseline(eid, days=8, per_day=5, device=None, start=1):
    for d in range(days):
        for k in range(per_day):
            front_walk(eid, calm(d * per_day + k), days_ago=start + d, minutes_ago=k, device=device)


def camera(eid, name="corridor"):
    d = Device(elderly_id=eid, name=name, key_hash=f"test-{name}-{eid}")
    db.session.add(d)
    db.session.commit()
    return d


@pytest.fixture()
def sway_on(app):
    app.config["SWAY_ALERT"] = True
    yield
    app.config["SWAY_ALERT"] = False


def test_unsteady_walk_alerts_against_own_earlier_walks(client, user, elderly, sway_on):
    baseline(elderly["id"])                                               # 40 walks over 8 days
    front_walk(elderly["id"], calm(90), check=True)                       # an ordinary walk today
    assert notes("sway_change") == []
    s = front_walk(elderly["id"], unsteady(), minutes_ago=-1, check=True)
    ch = notes("sway_change")
    assert len(ch) == 1
    b = ch[0].details["sway_anomaly"]
    assert b["walks"] == 40 and b["days"] == 8 and b["changed"] and b["score"] > b["limit"]
    msg = ch[0].message.lower()
    assert "swayed" in msg and "stroke" not in msg and "normal" not in msg and "experimental" not in msg
    check_session(s)                                                      # repeated check: deduplicated
    assert len(notes("sway_change")) == 1


def test_no_sway_alert_when_switched_off(client, user, elderly):
    baseline(elderly["id"])
    front_walk(elderly["id"], unsteady(), check=True)
    assert notes("sway_change") == []


def test_needs_forty_walks_from_five_days(client, user, elderly, sway_on):
    baseline(elderly["id"], days=4, per_day=12)                           # 48 walks but only 4 days
    s = front_walk(elderly["id"], unsteady(), check=True)
    b = sway_anomaly(s)
    assert notes("sway_change") == [] and b["days"] == 4 and b["needed_days"] == SWAY_BASELINE_DAYS
    assert b["score"] is None


def test_baseline_counts_earlier_days_only_and_skips_excluded(client, user, elderly, sway_on):
    baseline(elderly["id"], days=8, per_day=5)
    s0 = front_walk(elderly["id"], calm(77), days_ago=9, excluded="sway test: acted weaving walk")
    for i in range(3):
        front_walk(elderly["id"], calm(50 + i), minutes_ago=10 + i)        # today: not part of the baseline
    s = front_walk(elderly["id"], calm(60))
    b = sway_anomaly(s)
    assert b["walks"] == 40 and s0.excluded_reason is not None


def test_moving_the_camera_starts_a_new_baseline(client, user, elderly, sway_on):
    cam = camera(elderly["id"])
    baseline(elderly["id"], device=cam, start=20)                          # 40 walks, 8 days, before the move
    cam.placed_at = utcnow() - timedelta(days=10)
    db.session.commit()
    baseline(elderly["id"], days=3, per_day=5, device=cam, start=1)        # after the move: 15 walks, 3 days
    s = front_walk(elderly["id"], unsteady(), device=cam, check=True)
    b = sway_anomaly(s)
    assert notes("sway_change") == [] and b["walks"] == 15 and b["days"] == 3


def test_another_camera_is_another_baseline(client, user, elderly, sway_on):
    baseline(elderly["id"], device=camera(elderly["id"], "living room"))
    s = front_walk(elderly["id"], unsteady(), device=camera(elderly["id"], "corridor"), check=True)
    assert notes("sway_change") == [] and sway_anomaly(s)["walks"] == 0


def test_shared_devices_use_one_baseline(app, client, user, elderly, sway_on):
    webcam, board = camera(elderly["id"], "computer"), camera(elderly["id"], "board")
    baseline(elderly["id"], device=webcam)                                # 40 walks, 8 days, computer camera only
    app.config["SWAY_SHARED_BASELINE_DEVICES"] = [webcam.id, board.id]
    try:
        s = front_walk(elderly["id"], unsteady(), device=board, check=True)
        b = sway_anomaly(s)
        assert b["walks"] == 40 and b["days"] == 8 and b["changed"] and len(notes("sway_change")) == 1
        board.placed_at = utcnow()                                        # moving either camera restarts the baseline
        db.session.commit()
        assert sway_anomaly(s)["walks"] == 0
    finally:
        app.config["SWAY_SHARED_BASELINE_DEVICES"] = []


def test_moved_endpoint_sets_placement(client, user, elderly):
    created = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Corridor"},
                          headers=user["h"]).get_json()["data"]
    assert created["placed_at"] is None
    url = f"/api/v1/elderly/{elderly['id']}/devices/{created['id']}/moved"
    body = client.post(url, headers=user["h"]).get_json()["data"]
    assert body["placed_at"] is not None
    assert client.post(f"/api/v1/elderly/{elderly['id']}/devices/nope/moved", headers=user["h"]).status_code == 404


def test_an_older_video_uploaded_later_does_not_alert(client, user, elderly, sway_on):
    baseline(elderly["id"], start=2)
    s = front_walk(elderly["id"], unsteady(), minutes_ago=120, check=True)   # filmed 2 h before its upload
    assert notes("sway_change") == [] and s.alerts_checked_at is not None


def test_simulated_walks_are_kept_apart(client, user, elderly, sway_on):
    baseline(elderly["id"])
    from app.models import MonitoringSession
    for s in MonitoringSession.query.filter_by(elderly_id=elderly["id"]).all():
        s.origin = "simulated"
    db.session.commit()
    front_walk(elderly["id"], unsteady(), check=True)                    # real walk: no real baseline yet
    assert notes("sway_change") == []


def test_constants_match_the_protocol():
    assert SWAY_ANOMALY_WALKS == (40, 60) and SWAY_BASELINE_DAYS == 5
