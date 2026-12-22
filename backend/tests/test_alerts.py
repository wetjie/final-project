"""Milestone 8: alert rules, personal baseline, deduplication, push status and recovery (docs/m8-protocol.md).
Flag alerts come from FINAL day assessments (docs/m4-daily-protocol.md).

All walks and day assessments here are test fixtures built with the real contract (not measurements)."""
from datetime import timedelta

import pytest

from app.alerts import check_day, check_devices, check_session, retry_pushes, sweep
from app.analysis import store_result
from app.extensions import db
from app.daily import local_date
from app.models import DayAssessment, Device, MonitoringSession, Notification, utcnow
from conftest import auth, fake_result, register, video_upload

BASE = [100, 101, 99, 100, 102, 98, 100]        # 7 days: mean 100, SD 1.29 -> limit 100 - max(3.87, 2.6)


@pytest.fixture(autouse=True)
def model_flag_alerts_on(app):
    app.config["MODEL_FLAG_ALERTS"] = "on"       # these tests are about the alert itself; the default is off


def walk(elderly_id, days_ago=0, cadence=100.0, cycles=12, view="side", flagged=False, origin="local_video",
         check=True, minutes_ago=0):
    t = utcnow() - timedelta(days=days_ago, minutes=minutes_ago)
    s = MonitoringSession(elderly_id=elderly_id, origin=origin, status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(cadence=cadence, cycles=cycles, origin=origin, view=view), {})
    if flagged:
        s.analysis.assessment.outcome = "flagged"
        s.analysis.assessment.reasons = ["model reason", "cadence 80 is lower than 95 % of healthy people"]
    db.session.commit()
    if check:
        check_session(s)
    return s


def final_day(elderly_id, days_ago=1, flagged=True, view="side", simulated=False):
    """A FINAL day assessment (what the sweep stores after the day), then its alert check."""
    row = DayAssessment(elderly_id=elderly_id, day=local_date(utcnow()) - timedelta(days=days_ago), view=view,
                        simulated=simulated, walks=4, strides=14, method="random_forest",
                        outcome="flagged" if flagged else "no_flag_raised",
                        reasons=["model reason", "cadence 80 is lower than 95 % of healthy people"],
                        model_version="gait_rf_test", model_score=0.6 if flagged else 0.1, disclaimer="test")
    db.session.add(row)
    db.session.commit()
    check_day(row)
    return row


def notes(alert_type=None):
    q = Notification.query
    if alert_type:
        q = q.filter_by(alert_type=alert_type)
    return q.all()


def test_flag_notifies_every_linked_member_once_per_day(client, user, elderly):
    other = register(client, email="b@example.com", name="Bob")
    client.post(f"/api/v1/elderly/{elderly['id']}/members", json={"email": "b@example.com"}, headers=user["h"])
    row = final_day(elderly["id"])
    check_day(row)                                                   # repeated check: deduplicated
    flags = notes("gait_pattern_flag")
    assert len(flags) == 2 and len({n.family_member_id for n in flags}) == 2
    n = flags[0]
    assert n.push_status == "not_configured" and n.is_simulated is False and n.session_id is None
    assert "not a diagnosis" in n.message and "999" in n.message and "normal" not in n.message.lower()
    assert "walking pattern" in n.message and "flagged" in n.message   # short text (owner, 6 Dec 2026)
    assert n.details["reasons"] == ["cadence 80 is lower than 95 % of healthy people"]
    assert n.details["view"] == "side" and n.details["strides"] == 14
    body = client.get("/api/v1/notifications", headers=auth(other)).get_json()
    kinds = [n["alert_type"] for n in body["data"]]
    assert body["meta"]["unread"] == 2 and sorted(kinds) == ["day_result", "gait_pattern_flag"]   # alert + plain result


def test_a_flagged_walk_no_longer_alerts(client, user, elderly):
    walk(elderly["id"], flagged=True)                                # docs/m4-daily-protocol.md rule 8
    assert notes("gait_pattern_flag") == []


def test_no_flag_no_notification(client, user, elderly):
    walk(elderly["id"])
    final_day(elderly["id"], flagged=False)
    assert [n for n in notes() if n.alert_type != "day_result"] == []   # no alert; the plain day result is apart


def test_repeated_flags_on_two_days_alert_once_per_window(client, user, elderly):
    final_day(elderly["id"], days_ago=3)
    assert notes("gait_pattern_flag_repeated") == []
    final_day(elderly["id"], days_ago=1)
    rep = notes("gait_pattern_flag_repeated")
    assert len(rep) == 1 and len(rep[0].details["flag_days"]) == 2
    final_day(elderly["id"], days_ago=0)                             # third day, same window: no second alert
    assert len(notes("gait_pattern_flag_repeated")) == 1
    assert len(notes("gait_pattern_flag")) == 3


def test_flags_older_than_the_window_do_not_count(client, user, elderly):
    final_day(elderly["id"], days_ago=9)
    final_day(elderly["id"], days_ago=1)
    assert notes("gait_pattern_flag_repeated") == []


def test_real_and_simulated_flag_days_do_not_add_up(client, user, elderly):
    final_day(elderly["id"], days_ago=2)
    final_day(elderly["id"], days_ago=1, simulated=True)
    assert notes("gait_pattern_flag_repeated") == []


def baseline_days(eid, values=BASE, view="side", origin="local_video"):
    for i, v in enumerate(values):
        walk(eid, days_ago=len(values) - i, cadence=v, view=view, origin=origin)


def test_cadence_drop_below_personal_range_alerts(client, user, elderly):
    baseline_days(elderly["id"])
    walk(elderly["id"], cadence=90.0)
    ch = notes("gait_change")
    assert len(ch) == 1
    b = ch[0].details["baseline"]
    assert b["baseline_days"] == 7 and b["mean"] == 100.0 and b["status"] == "changed"
    assert abs(b["limit"] - (100 - 3 * b["sd"])) < 0.01
    assert "normal" not in ch[0].message.lower() and "more slowly than usual" in ch[0].message
    walk(elderly["id"], cadence=89.0, minutes_ago=1)                 # same day: deduplicated
    assert len(notes("gait_change")) == 1


def test_small_drop_or_short_day_does_not_alert(client, user, elderly):
    baseline_days(elderly["id"])
    walk(elderly["id"], cadence=97.0)                                # inside the range
    assert notes("gait_change") == []


def test_too_few_cycles_today_does_not_alert(client, user, elderly):
    baseline_days(elderly["id"])
    walk(elderly["id"], cadence=80.0, cycles=6)
    assert notes("gait_change") == []


def test_engine_error_floor_when_baseline_is_very_steady(client, user, elderly):
    baseline_days(elderly["id"], [100] * 7)                         # SD 0: floor 2.6 steps/min (side)
    walk(elderly["id"], cadence=98.0)
    assert notes("gait_change") == []
    walk(elderly["id"], cadence=90.0, minutes_ago=1)                 # pooled day (98*12 + 90*12)/24 = 94
    assert len(notes("gait_change")) == 1


def test_baseline_needs_seven_reliable_days(client, user, elderly):
    baseline_days(elderly["id"], BASE[:6])
    walk(elderly["id"], cadence=70.0)
    assert notes("gait_change") == []


def test_excluded_walks_leave_the_baseline_and_never_alert(client, user, elderly):
    baseline_days(elderly["id"], BASE[:6])
    acted = walk(elderly["id"], days_ago=7, cadence=140.0, check=False)       # an acted test walk, 7th day
    acted.excluded_reason = "sway test: acted weaving walk"
    db.session.commit()
    s = walk(elderly["id"], cadence=60.0, check=False)
    s.excluded_reason = "sway test: acted lurch walk"
    db.session.commit()
    check_session(s)
    assert notes("gait_change") == []                                         # 6 counted days: still building
    from app.alerts import ALERT_METRIC, baseline
    b = baseline(elderly["id"], ALERT_METRIC, "side", False, local_date(utcnow()))
    assert b["baseline_days"] == 6 and b["status"] == "building_baseline"


def test_views_and_simulated_data_are_kept_apart(client, user, elderly):
    baseline_days(elderly["id"])                                     # real, side
    walk(elderly["id"], cadence=70.0, view="front")                  # no front baseline
    walk(elderly["id"], cadence=70.0, origin="simulated", minutes_ago=1)   # no simulated baseline
    assert notes("gait_change") == []


def test_simulated_alerts_are_marked(client, user, elderly):
    final_day(elderly["id"], simulated=True)
    n = notes("gait_pattern_flag")[0]
    assert n.is_simulated is True and n.message.startswith("[Simulated] ")


def test_baseline_endpoint(client, user, elderly):
    baseline_days(elderly["id"])
    walk(elderly["id"], cadence=99.0)
    body = client.get(f"/api/v1/elderly/{elderly['id']}/baseline", headers=user["h"]).get_json()["data"]
    cad = next(m for m in body["metrics"] if m["metric"] == "cadence")
    assert cad["status"] == "within_personal_range" and cad["baseline_days"] == 7 and cad["today"]["value"] == 99.0
    info = {m["metric"]: m["status"] for m in body["metrics"] if m["metric"] != "cadence"}
    assert info.pop("stride_time") == "within_personal_range"        # information only, never alerts
    assert set(info.values()) == {"building_baseline"}               # the fixtures have no strides
    url = f"/api/v1/elderly/{elderly['id']}/baseline"
    assert client.get(url + "?view=top", headers=user["h"]).status_code == 422
    assert client.get(url + "?simulated=maybe", headers=user["h"]).status_code == 422
    stranger = register(client, email="c@example.com", name="Carol")
    assert client.get(url, headers=auth(stranger)).status_code == 404


def make_device(eid, seen_s_ago, simulated=False):
    d = Device(elderly_id=eid, name="Corridor", key_hash=f"{eid}{seen_s_ago}".ljust(64, "0")[:64],
               is_simulated=simulated, last_seen_at=None if seen_s_ago is None else utcnow() - timedelta(seconds=seen_s_ago))
    db.session.add(d)
    db.session.commit()
    return d


def test_device_offline_once_per_episode(client, user, elderly):
    make_device(elderly["id"], None)                                 # never seen: no alert
    make_device(elderly["id"], 30)                                   # online
    d = make_device(elderly["id"], 3600)
    check_devices()
    check_devices()
    off = notes("device_offline")
    assert len(off) == 1 and off[0].details["device_id"] == d.id
    d.last_seen_at = utcnow() - timedelta(seconds=600)               # came back, then stopped again
    db.session.commit()
    check_devices()
    assert len(notes("device_offline")) == 2


def test_sweep_recovers_unchecked_walks_and_waits_after_restart(client, user, elderly):
    baseline_days(elderly["id"])
    s = walk(elderly["id"], cadence=90.0, check=False)
    s.finished_at = utcnow() - timedelta(minutes=5)
    db.session.commit()
    make_device(elderly["id"], 3600)
    r = sweep(started_at=utcnow())                                   # just restarted: devices not judged yet
    assert r["sessions_checked"] == 1 and r["device_alerts"] == 0
    assert len(notes("gait_change")) == 1 and s.alerts_checked_at is not None
    assert sweep(started_at=utcnow() - timedelta(hours=1))["device_alerts"] == 1
    assert sweep()["sessions_checked"] == 0


def test_muted_member_still_gets_the_inbox_entry(client, user, elderly):
    client.put("/api/v1/me/settings", json={"notification_enabled": False}, headers=user["h"])
    final_day(elderly["id"])
    assert notes("gait_pattern_flag")[0].push_status == "muted"


def test_push_failure_is_retried(app, client, user, elderly):
    app.config["PUSH_PROVIDER"] = "log"
    calls = []

    def sender(member, n):
        calls.append(n.id)
        if len(calls) == 1:
            raise OSError("push service down")
    app.extensions["push_sender"] = sender
    final_day(elderly["id"])
    n = notes("gait_pattern_flag")[0]
    assert n.push_status == "failed" and n.push_attempts == 1
    retry_pushes()
    assert n.push_status == "sent" and n.push_attempts == 2 and n.sent_at is not None


def test_alert_failure_never_fails_the_analysis(client, user, elderly, analyzer, monkeypatch):
    import app.alerts as alerts

    def boom(session):
        raise RuntimeError("alert bug")
    monkeypatch.setattr(alerts, "check_session", boom)
    rec = client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(),
                      headers=user["h"]).get_json()["data"]
    assert rec["status"] == "done"
    assert db.session.get(MonitoringSession, rec["id"]).alerts_checked_at is None   # left for the sweep


def test_upload_runs_the_alert_rules(client, user, elderly, analyzer):
    rec = client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(),
                      headers=user["h"]).get_json()["data"]
    assert db.session.get(MonitoringSession, rec["id"]).alerts_checked_at is not None


def test_read_all(client, user, elderly):
    final_day(elderly["id"], days_ago=2)
    final_day(elderly["id"], days_ago=1)
    r = client.post("/api/v1/notifications/read-all", headers=user["h"]).get_json()["data"]
    assert r["marked_read"] == 5                                     # 2 flags + 1 repeated + 2 day results
    assert client.get("/api/v1/notifications", headers=user["h"]).get_json()["meta"]["unread"] == 0


def test_timezone_config(monkeypatch, tmp_path):
    from app.config import ConfigError, load_config
    monkeypatch.setenv("LOCAL_TIMEZONE", "")
    assert load_config(tmp_path, {"APP_ENV": "test"})["LOCAL_TIMEZONE"] == "Asia/Kuala_Lumpur"
    monkeypatch.setenv("LOCAL_TIMEZONE", "Mars/Base")
    with pytest.raises(ConfigError):
        load_config(tmp_path, {"APP_ENV": "test"})
