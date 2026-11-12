"""Assessment: a Random Forest is used only with a matching model card that passed its protocol;
the age model when the age is known, otherwise the no-age model.

The models here are scikit-learn DummyClassifiers fitted to constant labels (TEST FIXTURES, not
trained on gait data); they only give a fixed score so the decision logic can be checked.
"""
import json

import joblib
import pytest
from sklearn.dummy import DummyClassifier

from app.analysis import load_engine
from app.assessment import NO_MODEL_REASON, PACE_NORMS, assess, load_model

load_engine()
from gait_engine.schemas import (METRIC_UNITS, DataOrigin, GaitResult, Measurement, MeasurementStatus,  # noqa: E402
                                 QualityIssue, QualityReport)

M = MeasurementStatus.MEASURED
NOAGE = ["cadence", "stride_time", "step_time", "stance_pct_high", "stance_pct_low", "swing_time_symmetry_ratio",
         "stance_time_symmetry_ratio", "stride_time_variability", "step_time_symmetry_ratio"]
WITH_AGE = NOAGE + ["age"]
FULL = {"cadence": 80.0, "stride_time": 1.5, "step_time": 0.75, "stance_pct_left": 70.0, "stance_pct_right": 64.0,
        "swing_time_symmetry_ratio": 1.2, "stance_time_symmetry_ratio": 1.1, "stride_time_variability": 3.0,
        "step_time_symmetry_ratio": 1.3}
NORMS = {"70": {"cadence": [95, 110, 125], "step_time_symmetry_ratio": [1.0, 1.03, 1.1], "n": 40}}


def result(cycles=12, passed=True, values=FULL):
    issues = () if passed else (QualityIssue("too_dark", "Too dark."),)
    q = QualityReport(passed, 200, 190, 30.0, 10.0, 0.8, issues, view="front" if passed else None)
    metrics = {n: Measurement.unavailable(u, "test") for n, u in METRIC_UNITS.items()}
    if passed:
        for k, v in values.items():
            metrics[k] = Measurement(v, METRIC_UNITS[k], M)
    return GaitResult(DataOrigin.SIMULATED, q, metrics, cycles if passed else 0)


def save(tmp_path, score, version, features, passes=True, card_features=None):
    n = len(features)
    clf = DummyClassifier(strategy="prior").fit([[0] * n] * 4, [1, 1, 1, 0] if score > 0.5 else [0, 0, 0, 1])
    path = tmp_path / f"{version}.joblib"
    joblib.dump({"model": clf, "features": list(features), "threshold": 0.5, "version": version}, path)
    (tmp_path / f"{version}.card.json").write_text(json.dumps(
        {"version": version, "passes_protocol": passes, "min_cycles": 10, "features": card_features or list(features),
         "norms": NORMS}))
    load_model.cache_clear()
    return str(path)


def test_no_model_means_not_assessed():
    a = assess(result(), [])
    assert a.method.value == "experimental_rules" and a.outcome.value == "not_assessed"
    assert a.reasons == (NO_MODEL_REASON,) and a.model_score is None


def test_model_needs_a_passing_matching_card(tmp_path):
    path = save(tmp_path, 0.75, "m_fail", NOAGE, passes=False)
    assert assess(result(), [path]).method.value == "experimental_rules"
    path = save(tmp_path, 0.75, "m_mismatch", NOAGE, card_features=["cadence"])
    assert load_model(path) is None
    (tmp_path / "m_mismatch.card.json").unlink()
    load_model.cache_clear()
    assert load_model(path) is None


def test_age_model_used_when_age_known(tmp_path):
    with_age = save(tmp_path, 0.75, "m_age", WITH_AGE)
    no_age = save(tmp_path, 0.25, "m_noage", NOAGE)
    a = assess(result(), [with_age, no_age], age=72)
    assert a.model_version == "m_age" and a.outcome.value == "flagged"
    b = assess(result(), [with_age, no_age], age=None)
    assert b.model_version == "m_noage" and b.outcome.value == "no_flag_raised"
    assert "does not mean gait is normal" in b.reasons[0]


def test_flag_explains_and_says_not_specific(tmp_path):
    a = assess(result(), [save(tmp_path, 0.75, "m_age", WITH_AGE)], age=70)
    assert "not a diagnosis" in a.reasons[0] and "not stroke-specific" in a.reasons[0]
    assert any("cadence 80 is lower than 95 % of healthy people aged about 70" in r for r in a.reasons)
    assert any("step-time asymmetry" in r for r in a.reasons)


def test_short_walks_and_missing_features_are_not_assessed(tmp_path):
    path = save(tmp_path, 0.75, "m_noage", NOAGE)
    a = assess(result(cycles=4), [path])
    assert a.outcome.value == "not_assessed" and "at least 10" in a.reasons[0] and a.model_version == "m_noage"
    partial = {k: v for k, v in FULL.items() if k != "step_time_symmetry_ratio"}
    b = assess(result(values=partial), [path])
    assert b.outcome.value == "not_assessed" and "step_time_symmetry_ratio" in b.reasons[0]
    c = assess(result(passed=False), [path])
    assert c.outcome.value == "not_assessed" and "too_dark" in c.reasons[0]


def test_single_path_still_accepted(tmp_path):
    assert assess(result(), save(tmp_path, 0.75, "m_noage", NOAGE)).outcome.value == "flagged"


@pytest.mark.skipif(not PACE_NORMS.is_file(), reason="stance-at-pace table not installed (training/models is git-ignored)")
def test_stance_is_explained_against_the_same_pace():
    # docs/m4-v2-protocol.md: stance % rises as walking slows, so it is compared at a similar cadence
    from app.assessment import _pace_norms, explain
    bands = _pace_norms()
    assert bands and all(b["n"] >= 15 for b in bands)
    card = {"norms": {"55": {"stance_pct_high": [58.0, 62.4, 66.0], "cadence": [70.0, 110.0, 135.0]}}}
    slow = explain({"cadence": 100.0, "stance_pct_high": 67.0}, card, None)          # 80-105 band: p95 about 68
    assert not any("stance" in line for line in slow)                                   # age band alone would flag it
    high = explain({"cadence": 100.0, "stance_pct_high": 74.5}, card, None)
    assert any("similar pace" in line and "80-105" in line for line in high)
