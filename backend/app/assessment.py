"""Gait-pattern assessment (Milestone 4): a Random Forest from training/m4, used only if it is
installed WITH its model card and the card says it passed its protocol; otherwise `not_assessed`.

Models are tried in order (GAIT_MODEL_PATHS): gait_rf_v2 needs the person's age (from the
elderly profile), gait_rf_v2_noage does not. Awareness only: a flag means the walk's timing,
for this age, looks more like people after a stroke than like healthy adults. It is NOT
stroke-specific (it also flags other abnormal gait) and never diagnoses, predicts or rules out
a stroke; no flag is `no_flag_raised`, not "normal". See training/reports/.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

NO_MODEL_REASON = "no validated gait model is installed; measurements only"
READABLE = {
    "cadence": ("cadence", "low"), "stride_time": ("stride time", "high"), "step_time": ("step time", "high"),
    "stance_pct_high": ("stance phase", "high"), "stance_pct_low": ("stance phase", "high"),
    "swing_time_symmetry_ratio": ("swing-time asymmetry", "high"),
    "stance_time_symmetry_ratio": ("stance-time asymmetry", "high"),
    "step_time_symmetry_ratio": ("step-time asymmetry (one step longer than the other)", "high"),
    "stride_time_variability": ("stride-to-stride variability", "high"),
}


@lru_cache(maxsize=8)
def load_model(path: str | None):
    """(model bundle, card) or None. Refuses a model without a card, or whose card did not pass."""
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
    if bundle.get("version") != card.get("version") or list(bundle.get("features", [])) != list(card.get("features", [])):
        log.warning("gait model and model card do not match; not used")
        return None
    return bundle, card


def feature_values(metrics: dict, age: float | None) -> dict[str, float | None]:
    def val(name):
        m = metrics.get(name)
        return None if m is None or m.status.value != "measured" else m.value
    left, right = val("stance_pct_left"), val("stance_pct_right")
    return {
        "cadence": val("cadence"), "stride_time": val("stride_time"), "step_time": val("step_time"),
        "stance_pct_high": None if left is None or right is None else max(left, right),
        "stance_pct_low": None if left is None or right is None else min(left, right),
        "swing_time_symmetry_ratio": val("swing_time_symmetry_ratio"),
        "stance_time_symmetry_ratio": val("stance_time_symmetry_ratio"),
        "step_time_symmetry_ratio": val("step_time_symmetry_ratio"),
        "stride_time_variability": val("stride_time_variability"),
        "age": None if age is None else float(age),
    }


PACE_NORMS = Path(__file__).resolve().parents[2] / "training" / "models" / "stance_cadence_norms.json"
PACE_FEATURES = ("stance_pct_high", "stance_pct_low")


@lru_cache(maxsize=1)
def _pace_norms() -> list[dict]:
    """Healthy stance % by cadence band (docs/m4-v2-protocol.md); [] if the table is not installed."""
    try:
        return json.loads(PACE_NORMS.read_text(encoding="utf-8"))["bands"]
    except (OSError, ValueError, KeyError):
        return []


def explain(values: dict, card: dict, age: float | None) -> list[str]:
    """Features outside the 5-95 % range of healthy people of about this age (training norms); stance % against
    healthy people walking at about the same cadence when that table is installed (stance rises as walking slows)."""
    norms = card.get("norms") or {}
    if not norms:
        return []
    centres = sorted(int(k) for k in norms)
    centre = str(min(centres, key=lambda c: abs(c - age))) if age is not None else str(centres[len(centres) // 2])
    band = norms[centre]
    cadence = values.get("cadence")
    pace = next((b for b in _pace_norms() if cadence is not None and b["cadence_from"] <= cadence < b["cadence_to"]),
                None)
    out = []
    for name, (label, bad) in READABLE.items():
        v, ref = values.get(name), band.get(name)
        if name in PACE_FEATURES and pace is not None:
            if v is None:
                continue
            p5, p50, p95 = pace[name]
            if v > p95:
                out.append(f"{label} {v:.3g} is higher than 95 % of healthy people walking at a similar pace "
                           f"(cadence {pace['cadence_from']}-{pace['cadence_to']} steps/min; typical {p50:.3g})")
            continue
        if v is None or ref is None:
            continue
        p5, p50, p95 = ref
        if bad == "low" and v < p5:
            out.append(f"{label} {v:.3g} is lower than 95 % of healthy people aged about {centre} (typical {p50:.3g})")
        elif bad == "high" and v > p95:
            out.append(f"{label} {v:.3g} is higher than 95 % of healthy people aged about {centre} (typical {p50:.3g})")
    return out[:3]


def _pick_model(values: dict, model_paths):
    """The first installed model whose features are all present, else the first installed one, else None."""
    paths = [model_paths] if isinstance(model_paths, str) else list(model_paths or [])
    loaded = None
    for p in paths:
        m = load_model(p) if p else None
        if m is None:
            continue
        if loaded is None:
            loaded = m                                   # first installed model (for messages)
        if all(values.get(f) is not None for f in m[0]["features"]):
            return m
    return loaded


def assess(result, model_paths, age: float | None = None):
    """AssessmentResult for one analysed walk. `model_paths`: one path or a list, tried in order."""
    values = feature_values(result.metrics, age)
    if not result.quality.passed:
        from gait_engine.schemas import AssessmentMethod, AssessmentOutcome, AssessmentResult
        loaded = _pick_model(values, model_paths)
        return AssessmentResult(AssessmentMethod.RANDOM_FOREST if loaded else AssessmentMethod.EXPERIMENTAL_RULES,
                                AssessmentOutcome.NOT_ASSESSED,
                                ("recording failed quality checks: " + ", ".join(i.code for i in result.quality.issues),),
                                model_version=loaded[1]["version"] if loaded else None)
    return assess_values(values, result.cycles_detected, model_paths, age, unit="walk")


def assess_values(values: dict, cycles: int, model_paths, age: float | None = None, unit: str = "walk"):
    """AssessmentResult from model features. `unit` is "walk" (one analysed walk) or "day" (the strides of
    one day's walks pooled, docs/m4-daily-protocol.md); it only changes the wording."""
    from gait_engine.schemas import AssessmentMethod, AssessmentOutcome, AssessmentResult
    loaded = _pick_model(values, model_paths)
    method = AssessmentMethod.RANDOM_FOREST if loaded else AssessmentMethod.EXPERIMENTAL_RULES
    version = loaded[1]["version"] if loaded else None

    def not_assessed(reason):
        return AssessmentResult(method, AssessmentOutcome.NOT_ASSESSED, (reason,), model_version=version)

    if loaded is None:
        return not_assessed(NO_MODEL_REASON)
    bundle, card = loaded
    need = int(card.get("min_cycles", 10))
    if cycles < need:
        what = "pooled gait cycles today" if unit == "day" else "gait cycles"
        return not_assessed(f"{cycles} {what}; the model needs at least {need}")
    missing = [f for f in bundle["features"] if values.get(f) is None]
    if missing:
        return not_assessed("not assessed: missing " + ", ".join(missing))
    x = [float(values[f]) for f in bundle["features"]]
    score = float(bundle["model"].predict_proba([x])[0][1])
    why = explain(values, card, age)
    subject = "the day's walking-timing pattern" if unit == "day" else "the walking-timing pattern"
    if score >= bundle["threshold"]:
        reasons = (f"{subject}{' for this age' if 'age' in bundle['features'] else ''} looks more "
                   f"like people after a stroke than like healthy adults (model score {score:.2f}, threshold "
                   f"{bundle['threshold']:.2f}). This is not a diagnosis and not stroke-specific: other conditions "
                   "(e.g. joint pain) give similar patterns. If it persists over several days, check in with the "
                   "person or a health professional.", *why)
        return AssessmentResult(method, AssessmentOutcome.FLAGGED, reasons, model_version=version,
                                model_score=round(score, 3))
    return AssessmentResult(method, AssessmentOutcome.NO_FLAG_RAISED, (
        f"no flag raised (model score {score:.2f} below {bundle['threshold']:.2f}); this does not mean gait is normal",
        *why), model_version=version, model_score=round(score, 3))
