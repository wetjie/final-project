"""Assessment: the Random Forest is used only with a matching model card that passed its protocol.

The models here are scikit-learn DummyClassifiers fitted to constant labels (TEST FIXTURES, not
trained on gait data); they only give a fixed score so the decision logic can be checked.
"""
import json

import joblib
import pytest
from sklearn.dummy import DummyClassifier

from app.analysis import load_engine
from app.assessment import FEATURES, NO_MODEL_REASON, assess, load_model

load_engine()
from gait_engine.schemas import (METRIC_UNITS, DataOrigin, GaitResult, Measurement, MeasurementStatus,  # noqa: E402
                                 QualityIssue, QualityReport)

M = MeasurementStatus.MEASURED
FULL = {"cadence": 90.0, "stride_time": 1.33, "step_time": 0.66, "stance_pct_left": 66.0, "stance_pct_right": 62.0,
        "swing_time_symmetry_ratio": 1.1, "stance_time_symmetry_ratio": 1.06, "stride_time_variability": 3.0}


def result(cycles=12, passed=True, values=FULL):
    issues = () if passed else (QualityIssue("too_dark", "Too dark."),)
    q = QualityReport(passed, 200, 190, 30.0, 10.0, 0.8, issues, view="front" if passed else None)
    metrics = {n: Measurement.unavailable(u, "test") for n, u in METRIC_UNITS.items()}
    if passed:
        for k, v in values.items():
            metrics[k] = Measurement(v, METRIC_UNITS[k], M)
    return GaitResult(DataOrigin.SIMULATED, q, metrics, cycles if passed else 0)


def save(tmp_path, score, passes=True, version="gait_rf_test", features=FEATURES):
    clf = DummyClassifier(strategy="prior").fit([[0] * 8] * 4, [1, 1, 1, 0] if score > 0.5 else [0, 0, 0, 1])
    path = tmp_path / f"{version}.joblib"
    joblib.dump({"model": clf, "features": list(features), "threshold": 0.5, "version": version}, path)
    (tmp_path / f"{version}.card.json").write_text(json.dumps(
        {"version": version, "passes_protocol": passes, "min_cycles": 10}))
    load_model.cache_clear()
    return str(path)


def test_no_model_means_not_assessed():
    a = assess(result(), "")
    assert a.method.value == "experimental_rules" and a.outcome.value == "not_assessed"
    assert a.reasons == (NO_MODEL_REASON,) and a.model_score is None


def test_model_needs_a_passing_card(tmp_path):
    path = save(tmp_path, 0.75, passes=False)
    assert assess(result(), path).method.value == "experimental_rules"
    (tmp_path / "gait_rf_test.card.json").unlink()
    load_model.cache_clear()
    assert load_model(path) is None


def test_card_and_model_must_match(tmp_path):
    path = save(tmp_path, 0.75, features=("cadence",))
    assert load_model(path) is None


def test_flag_and_no_flag(tmp_path):
    a = assess(result(), save(tmp_path, 0.75))
    assert a.method.value == "random_forest" and a.outcome.value == "flagged"
    assert a.model_version == "gait_rf_test" and a.model_score == pytest.approx(0.75)
    assert "not a diagnosis" in a.reasons[0]
    b = assess(result(), save(tmp_path, 0.25, version="gait_rf_test2"))
    assert b.outcome.value == "no_flag_raised" and "does not mean gait is normal" in b.reasons[0]


def test_short_walks_and_missing_features_are_not_assessed(tmp_path):
    path = save(tmp_path, 0.75)
    a = assess(result(cycles=4), path)
    assert a.outcome.value == "not_assessed" and "at least 10" in a.reasons[0] and a.model_version == "gait_rf_test"
    partial = {k: v for k, v in FULL.items() if k != "stride_time_variability"}
    b = assess(result(values=partial), path)
    assert b.outcome.value == "not_assessed" and "stride_time_variability" in b.reasons[0]
    c = assess(result(passed=False), path)
    assert c.outcome.value == "not_assessed" and "too_dark" in c.reasons[0]
