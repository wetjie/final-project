"""Gait-pattern assessment (Milestone 4): the Random Forest from training/m4, if it is installed
WITH its model card and the card says it passed its protocol; otherwise experimental rules
(none configured yet), i.e. `not_assessed`.

Awareness only: a flag means the walk's timing resembles the subacute post-stroke group the
model was trained on. It never diagnoses, predicts or rules out a stroke, and no flag is
`no_flag_raised`, not "normal". See training/reports/gait_rf_v1_model_card.md.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

NO_MODEL_REASON = "no validated gait model is installed; measurements only"
FEATURES = ("cadence", "stride_time", "step_time", "stance_pct_high", "stance_pct_low",
            "swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "stride_time_variability")


@lru_cache(maxsize=4)
def load_model(path: str | None):
    """(model dict, card) or None. Refuses a model without a card, or whose card did not pass."""
    if not path:
        return None
    p = Path(path)
    card_path = p.with_name(p.name.replace(".joblib", ".card.json"))
    if not p.is_file() or not card_path.is_file():
        log.warning("gait model %s or its model card %s is missing; not used", p, card_path)
        return None
    card = json.loads(card_path.read_text(encoding="utf-8"))
    if not card.get("passes_protocol"):
        log.warning("gait model %s did not pass its protocol; not used", card.get("version"))
        return None
    import joblib
    bundle = joblib.load(p)
    if bundle.get("version") != card.get("version") or list(bundle.get("features", [])) != list(FEATURES):
        log.warning("gait model and model card do not match; not used")
        return None
    return bundle, card


def features_from_metrics(metrics: dict) -> tuple[list[float] | None, list[str]]:
    """The model's features from a GaitResult's metrics; (None, missing names) if any is unavailable."""
    def val(name):
        m = metrics.get(name)
        return None if m is None or m.status.value != "measured" else m.value
    left, right = val("stance_pct_left"), val("stance_pct_right")
    values = {
        "cadence": val("cadence"), "stride_time": val("stride_time"), "step_time": val("step_time"),
        "stance_pct_high": None if left is None or right is None else max(left, right),
        "stance_pct_low": None if left is None or right is None else min(left, right),
        "swing_time_symmetry_ratio": val("swing_time_symmetry_ratio"),
        "stance_time_symmetry_ratio": val("stance_time_symmetry_ratio"),
        "stride_time_variability": val("stride_time_variability"),
    }
    missing = [k for k, v in values.items() if v is None]
    return (None, missing) if missing else ([float(values[k]) for k in FEATURES], [])


def assess(result, model_path: str | None):
    """AssessmentResult for one analysed walk."""
    from gait_engine.schemas import AssessmentMethod, AssessmentOutcome, AssessmentResult
    q = result.quality
    loaded = load_model(model_path)
    method = AssessmentMethod.RANDOM_FOREST if loaded else AssessmentMethod.EXPERIMENTAL_RULES
    version = loaded[1]["version"] if loaded else None

    def not_assessed(reason):
        return AssessmentResult(method, AssessmentOutcome.NOT_ASSESSED, (reason,), model_version=version)

    if not q.passed:
        return not_assessed("recording failed quality checks: " + ", ".join(i.code for i in q.issues))
    if loaded is None:
        return not_assessed(NO_MODEL_REASON)
    bundle, card = loaded
    need = int(card.get("min_cycles", 10))
    if result.cycles_detected < need:
        return not_assessed(f"{result.cycles_detected} gait cycles; the model needs at least {need} "
                            "(it was trained on about 12-15 strides per person)")
    x, missing = features_from_metrics(result.metrics)
    if x is None:
        return not_assessed("not assessed: missing " + ", ".join(missing))
    score = float(bundle["model"].predict_proba([x])[0][1])
    if score >= bundle["threshold"]:
        return AssessmentResult(method, AssessmentOutcome.FLAGGED, (
            f"the walking-timing pattern resembles the subacute post-stroke group the model was trained on "
            f"(model score {score:.2f}, threshold {bundle['threshold']:.2f}); mostly driven by slower cadence "
            "and longer stride and step times. This is not a diagnosis: if it persists over several days, "
            "check in with the person or a health professional.",), model_version=version, model_score=round(score, 3))
    return AssessmentResult(method, AssessmentOutcome.NO_FLAG_RAISED, (
        f"no flag raised (model score {score:.2f} below {bundle['threshold']:.2f}); this does not mean gait is normal",),
        model_version=version, model_score=round(score, 3))
