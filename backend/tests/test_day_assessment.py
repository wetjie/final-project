"""Daily pooled gait assessment (docs/m4-daily-protocol.md, check 2).

Walks here are test fixtures built with the real contract and realistic stride timing
(SIMULATED test data, not measurements)."""
from datetime import timedelta
from pathlib import Path

import pytest

import app.assessment as assessment
from app.analysis import store_result
from app.day_assessment import _utc_range, finalize, today_so_far
from app.daily import local_date
from app.extensions import db
from app.models import DayAssessment, ElderlyUser, GaitStride, MonitoringSession, Notification, utcnow
from conftest import auth, fake_result, register

MODELS = Path(__file__).resolve().parents[2] / "training" / "models"


@pytest.fixture(autouse=True)
def model_flag_alerts_on(app):
    app.config["MODEL_FLAG_ALERTS"] = "on"       # these tests are about the alert itself; the default is off


def short_walk(eid, day, n_strides=4, view="side", origin="local_video", step=0.55, minute=0, status="done"):
    """One short walk on a local day: alternating heel strikes, stride 2 x step, stance 60 %."""
    start, _ = _utc_range(day)
    t = start + timedelta(hours=10, minutes=minute)
    s = MonitoringSession(elderly_id=eid, origin=origin, status=status, captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    if status != "done":
        db.session.commit()
        return s
    store_result(s, fake_result(cycles=n_strides, origin=origin, view=view), {})
    s.analysis.strides.clear()
    for i in range(n_strides):
        side = "left" if i % 2 == 0 else "right"
        s.analysis.strides.append(GaitStride(side=side, start_s=1.0 + i * step, duration_s=2 * step, stance_pct=60.0))
    db.session.commit()
    return s


@pytest.fixture()
def fake_model(monkeypatch):
    """Stand-in for the installed model: records what it was given; flags when the cadence is below 100."""
    seen = []
    real = assessment.assess_values

    def fake(values, cycles, model_paths, age=None, unit="walk"):
        from gait_engine.schemas import AssessmentMethod, AssessmentOutcome, AssessmentResult
        seen.append((values, cycles, unit))
        if cycles < 10:
            return AssessmentResult(AssessmentMethod.RANDOM_FOREST, AssessmentOutcome.NOT_ASSESSED,
                                    (f"{cycles} pooled gait cycles today; the model needs at least 10",),
                                    model_version="gait_rf_test")
        flagged = values["cadence"] < 100
        return AssessmentResult(AssessmentMethod.RANDOM_FOREST,
                                AssessmentOutcome.FLAGGED if flagged else AssessmentOutcome.NO_FLAG_RAISED,
                                ("the day's walking-timing pattern looks more like people after a stroke",)
                                if flagged else ("no flag raised; this does not mean gait is normal",),
                                model_version="gait_rf_test", model_score=0.6 if flagged else 0.1)
    monkeypatch.setattr(assessment, "assess_values", fake)
    yield seen
    monkeypatch.setattr(assessment, "assess_values", real)


def elderly_row(e):
    return db.session.get(ElderlyUser, e["id"])


def test_short_walks_are_pooled_into_one_day(client, user, elderly, fake_model):
    today = local_date(utcnow())
    for m in range(3):
        short_walk(elderly["id"], today, n_strides=4, minute=m)
    (r,) = today_so_far(elderly_row(elderly))
    assert r["final"] is False and r["walks"] == 3 and r["strides"] == 12 and r["view"] == "side"
    values, cycles, unit = fake_model[-1]
    assert unit == "day" and cycles == 12 and abs(values["cadence"] - 60 / 0.55) < 1e-6
    assert DayAssessment.query.count() == 0 and Notification.query.count() == 0      # provisional: not stored


def test_fewer_than_ten_pooled_strides_is_not_assessed(client, user, elderly, fake_model):
    today = local_date(utcnow())
    short_walk(elderly["id"], today, n_strides=4)
    short_walk(elderly["id"], today, n_strides=4, minute=1)
    (r,) = today_so_far(elderly_row(elderly))
    assert r["outcome"] == "not_assessed" and "8 pooled gait cycles" in r["reasons"][0]


def test_views_and_simulated_are_kept_apart(client, user, elderly, fake_model):
    today = local_date(utcnow())
    short_walk(elderly["id"], today, n_strides=6)
    short_walk(elderly["id"], today, n_strides=6, view="front", minute=1)
    short_walk(elderly["id"], today, n_strides=6, origin="simulated", minute=2)
    got = {(r["view"], r["simulated"]): r["strides"] for r in today_so_far(elderly_row(elderly))}
    assert got == {("side", False): 6, ("front", False): 6, ("side", True): 6}


def test_final_day_is_stored_once_and_alerts_once(client, user, elderly, fake_model):
    yesterday = local_date(utcnow()) - timedelta(days=1)
    for m in range(3):
        short_walk(elderly["id"], yesterday, n_strides=4, step=0.65, minute=m)     # cadence 92: flagged by the fake
    end = _utc_range(yesterday)[1]
    assert finalize(now=end + timedelta(minutes=10)) == []                         # too soon after midnight
    rows = finalize(now=end + timedelta(minutes=40))
    assert len(rows) == 1 and rows[0].outcome == "flagged" and rows[0].strides == 12 and rows[0].walks == 3
    assert finalize(now=end + timedelta(hours=2)) == []                            # once
    flags = Notification.query.filter_by(alert_type="gait_pattern_flag").all()
    assert len(flags) == 1 and flags[0].details["date"] == yesterday.isoformat()


def test_a_walk_added_to_a_final_day_reassesses_it(client, user, elderly, fake_model):
    yesterday = local_date(utcnow()) - timedelta(days=1)
    short_walk(elderly["id"], yesterday, n_strides=12)
    end = _utc_range(yesterday)[1] + timedelta(hours=1)
    (row,) = finalize(now=end)
    short_walk(elderly["id"], yesterday, n_strides=4, minute=5)                     # an older video uploaded later
    (again,) = finalize(now=end + timedelta(hours=1))
    assert again.id == row.id and again.walks == 2 and again.strides == 16
    assert DayAssessment.query.count() == 1 and finalize(now=end + timedelta(hours=2)) == []


def test_final_waits_while_a_walk_of_that_day_is_still_analysed(client, user, elderly, fake_model):
    yesterday = local_date(utcnow()) - timedelta(days=1)
    short_walk(elderly["id"], yesterday, n_strides=12)
    busy = short_walk(elderly["id"], yesterday, minute=5, status="processing")
    end = _utc_range(yesterday)[1] + timedelta(hours=1)
    assert finalize(now=end) == []
    busy.status = "failed"
    db.session.commit()
    assert len(finalize(now=end)) == 1


def test_endpoint_shows_today_and_final_days(client, user, elderly, fake_model):
    today = local_date(utcnow())
    short_walk(elderly["id"], today - timedelta(days=1), n_strides=12)
    finalize(now=_utc_range(today - timedelta(days=1))[1] + timedelta(hours=1))
    short_walk(elderly["id"], today, n_strides=12)
    url = f"/api/v1/elderly/{elderly['id']}/day-assessments"
    body = client.get(url, headers=user["h"]).get_json()["data"]
    assert [r["final"] for r in body["today"]] == [False] and body["today"][0]["strides"] == 12
    assert len(body["days"]) == 1 and body["days"][0]["final"] is True
    assert body["days"][0]["outcome"] == "no_flag_raised" and "normal" in body["days"][0]["reasons"][0]
    stranger = register(client, email="c@example.com", name="Carol")
    assert client.get(url, headers=auth(stranger)).status_code == 404
    assert client.get(url + "?days=0", headers=user["h"]).status_code == 422


def test_deleting_a_person_removes_their_days_and_notifications(client, user, elderly, fake_model):
    yesterday = local_date(utcnow()) - timedelta(days=1)
    short_walk(elderly["id"], yesterday, n_strides=12, step=0.65)
    finalize(now=_utc_range(yesterday)[1] + timedelta(hours=1))
    assert DayAssessment.query.count() == 1 and Notification.query.count() == 2   # the alert + the plain day result
    assert client.delete(f"/api/v1/elderly/{elderly['id']}", headers=user["h"]).status_code == 200
    assert DayAssessment.query.count() == 0 and Notification.query.count() == 0


@pytest.mark.skipif(not (MODELS / "gait_rf_v2.joblib").is_file(), reason="trained model not installed locally")
def test_real_model_on_a_pooled_day(app, client, user, elderly):
    app.config["GAIT_MODEL_PATHS"] = [str(MODELS / "gait_rf_v2.joblib"), str(MODELS / "gait_rf_v2_noage.joblib")]
    assessment.load_model.cache_clear()
    today = local_date(utcnow())
    for m in range(3):
        short_walk(elderly["id"], today, n_strides=4, minute=m)
    (r,) = today_so_far(elderly_row(elderly))
    assert r["method"] == "random_forest" and r["outcome"] in ("flagged", "no_flag_raised")
    assert r["model_version"].startswith("gait_rf_v2") and 0 <= r["model_score"] <= 1


# docs/home-baseline-protocol.md, seventeenth change: stance inputs from the last N days (off by default)

def _stance_walk(eid, day, left, right, minute=0):
    """A walk whose strides carry the given stance % per side (one stride per value)."""
    s = short_walk(eid, day, n_strides=0, minute=minute)
    for i, p in enumerate(left):
        s.analysis.strides.append(GaitStride(side="left", start_s=1.0 + i, duration_s=1.2, stance_pct=p))
    for i, p in enumerate(right):
        s.analysis.strides.append(GaitStride(side="right", start_s=1.5 + i, duration_s=1.2, stance_pct=p))
    db.session.commit()
    return s


def test_window_stance_needs_twenty_per_side_and_uses_medians():
    from app.day_assessment import window_stance
    from types import SimpleNamespace as S
    few = [S(side="left", stance_pct=60.0, duration_s=1.2)] * 19 + [S(side="right", stance_pct=60.0, duration_s=1.2)] * 30
    assert window_stance(few) == {}
    many = ([S(side="left", stance_pct=p, duration_s=1.2) for p in [60.0] * 19 + [99.0]]
            + [S(side="right", stance_pct=64.0, duration_s=1.2)] * 20)
    f = window_stance(many)
    assert f["stance_pct_high"] == 64.0 and f["stance_pct_low"] == 60.0          # median: the 99 % outlier ignored
    assert abs(f["stance_time_symmetry_ratio"] - 64.0 / 60.0) < 1e-9


def test_day_stance_left_out_with_too_few_stances(app, client, user, elderly, fake_model):
    assert app.config["DAY_MIN_STANCES_PER_SIDE"] == 6                             # on by default (13 Nov 2026)
    today = local_date(utcnow())
    _stance_walk(elderly["id"], today, [60.0] * 3, [64.0] * 8)                    # left 3, right 8 stances
    w = short_walk(elderly["id"], today, n_strides=12, minute=1)
    for st in w.analysis.strides:                                                  # timing only, toe-offs not seen
        st.stance_pct = None
    db.session.commit()
    today_so_far(elderly_row(elderly))
    v = fake_model[-1][0]
    assert "stance_pct_low" not in v and "swing_time_symmetry_ratio" not in v and "cadence" in v
    _stance_walk(elderly["id"], today, [60.0] * 3, [], minute=2)                   # now 6 left, 8 right
    today_so_far(elderly_row(elderly))
    assert "stance_pct_low" in fake_model[-1][0]
    app.config["DAY_MIN_STANCES_PER_SIDE"] = 0                                     # off: stance used without the count
    try:
        today_so_far(elderly_row(elderly))
        assert "stance_pct_low" in fake_model[-1][0]
    finally:
        app.config["DAY_MIN_STANCES_PER_SIDE"] = 6


def test_day_stance_from_the_last_days_only_when_switched_on(app, client, user, elderly, fake_model):
    today = local_date(utcnow())
    for back in range(1, 4):                       # three earlier days: left 60 %, right 64 %, 8 stances per side each
        _stance_walk(elderly["id"], today - timedelta(days=back), [60.0] * 8, [64.0] * 8)
    _stance_walk(elderly["id"], today, [75.0] * 6, [62.0] * 6)                     # today alone: left 75 %
    short_walk(elderly["id"], today, n_strides=12, minute=1)
    today_so_far(elderly_row(elderly))
    assert fake_model[-1][0]["stance_pct_high"] == 67.5                           # off: today's own (6 x 75 + 6 x 60) / 12
    app.config["DAY_STANCE_WINDOW_DAYS"] = 7
    try:
        today_so_far(elderly_row(elderly))
        v = fake_model[-1][0]
        assert v["stance_pct_high"] == 64.0 and v["stance_pct_low"] == 60.0       # 4 days, 36 stances per side, medians
    finally:
        app.config["DAY_STANCE_WINDOW_DAYS"] = 0


def test_window_steps_needs_twenty_per_side_and_uses_medians():
    from app.day_assessment import window_steps
    from gait_engine.schemas import StrideRecord

    def walk(n, left_step=0.5, right_step=0.6):
        """Alternating strikes: right then left; each stride = the two steps around it."""
        t, out, side = 1.0, [], "right"
        strikes = []
        for i in range(n * 2 + 2):
            strikes.append((t, side))
            t += left_step if side == "right" else right_step   # the step that ENDS on the other side
            side = "left" if side == "right" else "right"
        for (t0, s0), (_, _), (t2, s2) in zip(strikes, strikes[1:], strikes[2:]):
            out.append(StrideRecord(s0, t0, t2 - t0, 60.0))
        return out

    assert window_steps([walk(5)]) == {}                                  # about 10 steps per side: too few
    r = window_steps([walk(12), walk(12)])
    assert abs(r["step_time_symmetry_ratio"] - 0.6 / 0.5) < 1e-6
