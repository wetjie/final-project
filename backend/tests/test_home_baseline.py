"""docs/home-baseline-protocol.md: step-time asymmetry against the person's own range (experimental, off by
default) and the switch for the gait model's day-flag alerts.

All walks here are test fixtures built with the real contract (not measurements)."""
import dataclasses
from datetime import timedelta

from app.alerts import asymmetry_change, check_day
from app.analysis import store_result
from app.daily import daily_values, local_date
from app.extensions import db
from app.models import DayAssessment, MonitoringSession, Notification, utcnow
from conftest import fake_result

BASE = [1.02, 1.04, 1.03, 1.05, 1.02, 1.04, 1.03]   # step-time ratios of 7 baseline days: mean 1.033, SD 0.011


def strides_for(ratio, n_per_side=6, t=1.0):
    """Alternating strikes: steps ending on the right take `ratio` times the steps ending on the left."""
    left_step = 2 * t / (1 + ratio)
    right_step = 2 * t - left_step
    from app.analysis import load_engine
    load_engine()
    from gait_engine.schemas import StrideRecord
    out = []
    for k in range(n_per_side):
        out.append(StrideRecord("left", k * 2 * t, 2 * t, 60.0))
        out.append(StrideRecord("right", k * 2 * t + right_step, 2 * t, 60.0))
    return tuple(out)


def day_walk(elderly_id, days_ago, ratio, view="front"):
    t = utcnow() - timedelta(days=days_ago)
    s = MonitoringSession(elderly_id=elderly_id, origin="local_video", status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    store_result(s, dataclasses.replace(fake_result(origin="local_video", view=view), strides=strides_for(ratio)), {})
    db.session.commit()


def final_day(elderly_id, days_ago=0, flagged=False, view="front"):
    row = DayAssessment(elderly_id=elderly_id, day=local_date(utcnow()) - timedelta(days=days_ago), view=view,
                        simulated=False, walks=1, strides=12, method="random_forest",
                        outcome="flagged" if flagged else "no_flag_raised", reasons=["model reason"],
                        model_version="gait_rf_test", model_score=0.6 if flagged else 0.1, disclaimer="test")
    db.session.add(row)
    db.session.commit()
    check_day(row)
    return row


def with_baseline(elderly_id, today, before=()):
    """BASE on days 9..3 ago, then `before` on the two days before today, then today."""
    for i, r in enumerate(BASE):
        day_walk(elderly_id, 9 - i, r)
    for i, r in enumerate(before):
        day_walk(elderly_id, len(before) - i, r)
    day_walk(elderly_id, 0, today)


def notes(alert_type):
    return Notification.query.filter_by(alert_type=alert_type).all()


def test_daily_step_time_symmetry_comes_from_the_steps(app, elderly):
    day_walk(elderly["id"], 0, 1.25)
    d = daily_values(elderly["id"], "step_time_symmetry_ratio", utcnow() - timedelta(days=1), view="front")
    assert len(d) == 1 and abs(d[0]["value"] - 1.25) < 1e-3 and d[0]["reliable"] and d[0]["pooled_from"] == "strides"


def test_daily_step_symmetry_reliability_counts_only_the_strides_used(app, elderly):
    t = utcnow()
    s = MonitoringSession(elderly_id=elderly["id"], origin="local_video", status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    long_ones = tuple(dataclasses.replace(x, duration_s=9.0) for x in strides_for(1.25, n_per_side=4))
    store_result(s, dataclasses.replace(fake_result(origin="local_video", view="front"),
                                        strides=strides_for(1.25, n_per_side=3) + long_ones), {})
    db.session.commit()
    (d,) = daily_values(elderly["id"], "step_time_symmetry_ratio", utcnow() - timedelta(days=1), view="front")
    assert d["cycles"] == 14 and d["value"] is not None and d["reliable"] is False      # 6 strides used, 8 too long


def test_off_by_default(app, user, elderly):
    with_baseline(elderly["id"], today=1.30)
    final_day(elderly["id"])
    assert notes("gait_change") == []


def test_clear_rise_alerts_once_with_safe_wording(app, user, elderly):
    app.config["BASELINE_ASYMMETRY_ALERT"] = True
    with_baseline(elderly["id"], today=1.30)
    row = final_day(elderly["id"])
    check_day(row)                                                   # repeated check: deduplicated
    n = notes("gait_change")
    assert len(n) == 1 and n[0].details["baseline"]["rule"] == "3sd"
    assert n[0].dedup_key.startswith("gait_change_asymmetry:")          # never suppressed by a cadence alert
    m = n[0].message
    assert "left and right steps were more uneven than usual" in m
    assert "normal" not in m.lower() and "experimental" not in m.lower()   # short text (owner, 6 Dec 2026)


def test_the_sweep_checks_days_the_model_did_not_flag(app, user, elderly):
    from app.day_assessment import finalize
    app.config["BASELINE_ASYMMETRY_ALERT"] = True
    for i, r in enumerate(BASE):
        day_walk(elderly["id"], 10 - i, r)
    day_walk(elderly["id"], 1, 1.30)
    db.session.add(DayAssessment(elderly_id=elderly["id"], day=local_date(utcnow()) - timedelta(days=1), view="front",
                                 simulated=False, walks=1, strides=12, method="random_forest",
                                 outcome="no_flag_raised", reasons=[], model_version="gait_rf_test", model_score=0.1,
                                 disclaimer="test"))
    db.session.commit()
    finalize(utcnow())
    assert [x.details["baseline"]["rule"] for x in notes("gait_change")] == ["3sd"]


def test_usual_day_does_not_alert(app, user, elderly):
    app.config["BASELINE_ASYMMETRY_ALERT"] = True
    with_baseline(elderly["id"], today=1.04)
    final_day(elderly["id"])
    assert notes("gait_change") == []


def test_two_of_three_days_beyond_two_sd(app, user, elderly):
    app.config["BASELINE_ASYMMETRY_ALERT"] = True
    with_baseline(elderly["id"], today=1.08, before=(1.08,))
    b = asymmetry_change(elderly["id"], "front", False, local_date(utcnow()))
    assert b["mean"] + 2 * b["sd"] < 1.08 < b["mean"] + 3 * b["sd"]      # not beyond 3 SD on its own
    final_day(elderly["id"])
    assert [x.details["baseline"]["rule"] for x in notes("gait_change")] == ["2_of_3_beyond_2sd"]


def test_needs_seven_baseline_days(app, user, elderly):
    app.config["BASELINE_ASYMMETRY_ALERT"] = True
    for i, r in enumerate(BASE[:6]):
        day_walk(elderly["id"], 7 - i, r)
    day_walk(elderly["id"], 0, 1.40)
    final_day(elderly["id"])
    assert notes("gait_change") == []


def test_model_flag_alerts_off_keeps_the_flag_as_information(app, user, elderly):
    app.config["MODEL_FLAG_ALERTS"] = "off"
    final_day(elderly["id"], flagged=True)
    final_day(elderly["id"], days_ago=1, flagged=True)
    assert notes("gait_pattern_flag") == [] and notes("gait_pattern_flag_repeated") == []


def test_model_flag_only_with_a_baseline_change(app, user, elderly):
    app.config["MODEL_FLAG_ALERTS"] = "with_baseline_change"
    with_baseline(elderly["id"], today=1.04)
    row = final_day(elderly["id"], flagged=True)                     # flagged, but usual asymmetry
    assert notes("gait_pattern_flag") == []
    db.session.delete(row)
    db.session.commit()
    day_walk(elderly["id"], 0, 1.40)                                 # a second walk today: day ratio rises
    final_day(elderly["id"], flagged=True)
    assert len(notes("gait_pattern_flag")) == 1 and notes("gait_pattern_flag_repeated") == []
    assert notes("gait_change") == []                                # BASELINE_ASYMMETRY_ALERT itself still off


def test_baseline_reads_the_strides_once_and_no_analysis_json(app, client, user, elderly):
    # 28 Nov 2026 (docs/mobile-performance.md): the baseline request read every stride four times (once per
    # stride-pooled metric) and every analysis' JSON columns for each metric row; on Azure it was the slowest request.
    import json

    from sqlalchemy import event

    with app.app_context():
        with_baseline(elderly["id"], 1.04)
        engine = db.engine
    statements = []
    decodes = []
    real = json._default_decoder.decode
    listener = lambda conn, cursor, statement, *a: statements.append(statement)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    json._default_decoder.decode = lambda *a, **k: decodes.append(1) or real(*a, **k)
    try:
        r = client.get(f"/api/v1/elderly/{elderly['id']}/baseline?view=front&simulated=false", headers=user["h"])
    finally:
        json._default_decoder.decode = real
        event.remove(engine, "before_cursor_execute", listener)
    assert r.status_code == 200
    step = next(m for m in r.get_json()["data"]["metrics"] if m["metric"] == "step_time_symmetry_ratio")
    assert step["baseline_days"] == 7
    stride_reads = [s for s in statements if "FROM gait_strides" in s or "JOIN gait_strides" in s]
    assert len(stride_reads) == 1, len(stride_reads)
    assert len(decodes) <= 8 * 5, len(decodes)        # 8 walks x 5 JSON columns at most, not per metric row
