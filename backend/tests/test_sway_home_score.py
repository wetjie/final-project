"""training/evaluation/sway_home_score.py follows docs/sway-alert-protocol.md. Rows here are test fixtures
(not measurements)."""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "training" / "evaluation" / "sway_home_score.py"
spec = importlib.util.spec_from_file_location("sway_home_score", SCRIPT)
shs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shs)


def row(i, peak, day=None):
    return {"session": f"s{i:03d}", "day": day or f"2026-11-{1 + i // 8:02d}", "time": f"t{i:03d}",
            "local": f"t{i:03d}", "busy": False, "peak_sway": peak, "median_sway": None,
            "why_unmeasured": None if peak is not None else "fewer than 4 measured strides"}


def normal(n, start=0, around=0.13):
    return [row(start + i, around + (0.01 if i % 2 else -0.01)) for i in range(n)]


def by_role(rep, role):
    return [r for r in rep["rows"] if r["role"] == role]


def test_first_twenty_are_baseline_then_scored(app):
    rep = shs.score({"profile": "p"}, normal(40))
    assert len(by_role(rep, "normal, baseline")) == 20 and rep["normal"]["scored"] == 20
    assert rep["normal"]["false_alarms"] == 0 and rep["complete"] is False      # no sway walks yet


def test_unmeasured_walks_do_not_fill_the_baseline(app):
    rows = normal(9) + [row(9, None)] + normal(11, start=10)        # 21 counted walks, 20 with a value
    rep = shs.score({"profile": "p"}, rows)
    assert rep["normal"]["baseline"] == 21 and rep["normal"]["baseline_with_value"] == 20
    assert rep["normal"]["scored"] == 0
    rep = shs.score({"profile": "p"}, rows + [row(21, 0.50)])
    s = by_role(rep, "normal, scored")[0]
    assert s["rule"]["walks"] == 20 and s["outcome"] == "false alarm"


def test_daily_limit(app):
    rows = [row(i, 0.13, day="2026-11-01") for i in range(12)]
    rep = shs.score({"profile": "p"}, rows)
    assert rep["normal"]["counted"] == 10 and len(by_role(rep, "normal, over the daily limit, not used")) == 2


def test_test_days_split_one_date_for_the_day_count_only(app):
    rows = [row(i, 0.13, day="2026-11-01") for i in range(20)]
    log = {"profile": "p", "test_days": {f"s{i:03d}": "2026-11-01 evening" for i in range(10, 20)}}
    rep = shs.score(log, rows)
    assert rep["normal"]["counted"] == 20 and rep["normal"]["days"] == 2
    assert [r["local"] for r in rep["rows"]] == [r["local"] for r in rows]      # capture times untouched


def test_excluded_walks_are_not_used(app):
    rows = normal(21)
    rep = shs.score({"profile": "p", "excluded": {"s000": "duplicate"}}, rows)
    assert by_role(rep, "excluded")[0]["session"] == "s000" and rep["normal"]["scored"] == 0


def test_sway_walks_score_and_never_enter_the_baseline(app):
    rows = normal(20) + [row(20, 0.40), row(21, 0.40), row(22, 0.125)]
    rep = shs.score({"profile": "p", "sway_walks": {"s020": "weaving", "s021": "lurch"}}, rows)
    sway = by_role(rep, "sway")
    assert [r["outcome"] for r in sway] == ["detected", "detected"]
    assert sway[1]["rule"]["walks"] == 20                                       # the first sway walk is not in it
    assert by_role(rep, "normal, scored")[0]["outcome"] == "no alert"


def test_unmeasured_sway_walk_is_missed_and_early_one_not_scored(app):
    rows = [row(0, 0.40)] + normal(20, start=1) + [row(21, None)]
    rep = shs.score({"profile": "p", "sway_walks": {"s000": "lurch", "s021": "weaving"}}, rows)
    early, late = by_role(rep, "sway")
    assert early["outcome"].startswith("too early") and late["outcome"] == "missed (unmeasured)"
    assert rep["sway"]["too_early"] == 1 and rep["sway"]["detected"] == 0


def test_large_normal_walk_is_a_false_alarm(app):
    rep = shs.score({"profile": "p"}, normal(20) + [row(20, 0.50)])
    assert by_role(rep, "normal, scored")[0]["outcome"] == "false alarm"


def test_pass_needs_the_whole_test(app):
    rows = normal(40) + [row(40 + i, 0.40, day="2026-11-05") for i in range(10)]
    kinds = {f"s{40 + i:03d}": "weaving" if i < 5 else "lurch" for i in range(10)}
    rep = shs.score({"profile": "p", "sway_walks": kinds}, rows)
    assert rep["complete"] and rep["passes"] and rep["sway"]["detected"] == 10
    kinds.pop("s049")
    rep = shs.score({"profile": "p", "sway_walks": kinds}, rows)
    assert rep["complete"] is False and rep["passes"] is None                   # only 4 lurch walks


def test_log_errors(app):
    with pytest.raises(SystemExit):
        shs.score({"profile": "p", "sway_walks": {"nope": "lurch"}}, normal(2))
    with pytest.raises(SystemExit):
        shs.score({"profile": "p", "sway_walks": {"s000": "stumble"}}, normal(2))
