"""Train and evaluate the Random Forest exactly as fixed in docs/m4-protocol.md.

    python training/m4/train.py            # cross-validation on the development set only
    python training/m4/train.py --test     # final model, test set ONCE, model card + report

Inputs: training/data/vancriekinge/features.csv (build_dataset.py) and, for the camera-noise
check, training/evaluation/results/test.json (the GPJATK accuracy check).
Outputs (with --test): training/models/gait_rf_v1.joblib + model card JSON (git-ignored model,
the card and report are copied to training/reports/).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES  # noqa: E402

ROOT = HERE.parents[1]
DATA = HERE.parent / "data" / "vancriekinge" / "features.csv"
GPJATK = HERE.parent / "evaluation" / "results" / "test.json"
MODELS = HERE.parent / "models"
REPORTS = HERE.parent / "reports"
SEED = 20261023
GRID = [{"max_depth": d, "min_samples_leaf": leaf} for d in (None, 3, 6) for leaf in (1, 3, 5)]


def load():
    import pandas as pd
    d = pd.read_csv(DATA)
    return d, d[list(FEATURES)].to_numpy(float), d["stroke"].to_numpy(int)


def split(d, y):
    from sklearn.model_selection import train_test_split
    idx = np.arange(len(d))
    return train_test_split(idx, test_size=0.2, stratify=y, random_state=SEED)


def model(params):
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n_estimators=500, class_weight="balanced", random_state=SEED, n_jobs=-1, **params)


def metrics(y, score, thr):
    from sklearn.metrics import roc_auc_score
    pred = score >= thr
    tp, tn = int(np.sum(pred & (y == 1))), int(np.sum(~pred & (y == 0)))
    fp, fn = int(np.sum(pred & (y == 0))), int(np.sum(~pred & (y == 1)))
    sens = tp / (tp + fn) if tp + fn else float("nan")
    spec = tn / (tn + fp) if tn + fp else float("nan")
    auc = roc_auc_score(y, score) if len(set(y)) == 2 else float("nan")
    return {"auc": auc, "sensitivity": sens, "specificity": spec, "balanced_accuracy": (sens + spec) / 2,
            "confusion": {"tp": tp, "fn": fn, "tn": tn, "fp": fp}}


def bootstrap(y, score, thr, n=2000):
    rng = np.random.default_rng(SEED)
    keys = ("auc", "sensitivity", "specificity", "balanced_accuracy")
    out = {k: [] for k in keys}
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(set(y[i])) < 2:
            continue
        m = metrics(y[i], score[i], thr)
        for k in keys:
            out[k].append(m[k])
    return {k: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] for k, v in out.items()}


def cross_validate(X, y):
    from sklearn.model_selection import StratifiedKFold
    best = None
    for params in GRID:
        oof = np.zeros(len(y))
        for tr, va in StratifiedKFold(5, shuffle=True, random_state=SEED).split(X, y):
            oof[va] = model(params).fit(X[tr], y[tr]).predict_proba(X[va])[:, 1]
        # threshold: Youden's J on the out-of-fold scores
        thr = max(np.unique(oof), key=lambda t: metrics(y, oof, t)["sensitivity"] + metrics(y, oof, t)["specificity"])
        m = metrics(y, oof, thr)
        print(f"  {params}: CV AUC {m['auc']:.3f}, balanced acc {m['balanced_accuracy']:.3f} at threshold {thr:.2f}")
        if best is None or m["balanced_accuracy"] > best[1]["balanced_accuracy"]:
            best = (params, m, float(thr))
    return best


def camera_errors(view: str) -> dict[str, np.ndarray]:
    """Per-feature errors (camera - motion capture) of the gait engine on GPJATK test walks of one view."""
    rows = [r for r in json.loads(GPJATK.read_text())["rows"]
            if (r["true_view"].startswith("front") if view == "front" else r["true_view"] == "side") and not r["ref_problems"]]
    err = {k: [] for k in FEATURES}
    for r in rows:
        e, f = r["est"], r["ref"]
        if e.get("cadence") is None:
            continue
        for k in ("cadence", "stride_time", "step_time"):
            if f.get(k) is not None:
                err[k].append(e[k] - f[k])
        if all(x in e and x in f for x in ("stance_pct_left", "stance_pct_right")):
            eh, el = max(e["stance_pct_left"], e["stance_pct_right"]), min(e["stance_pct_left"], e["stance_pct_right"])
            fh, fl = max(f["stance_pct_left"], f["stance_pct_right"]), min(f["stance_pct_left"], f["stance_pct_right"])
            err["stance_pct_high"].append(eh - fh)
            err["stance_pct_low"].append(el - fl)
            # reference ratios from the reference stance % (common stride time cancels)
            if e.get("stance_time_symmetry_ratio") is not None:
                err["stance_time_symmetry_ratio"].append(e["stance_time_symmetry_ratio"] - fh / fl)
            if e.get("swing_time_symmetry_ratio") is not None:
                err["swing_time_symmetry_ratio"].append(e["swing_time_symmetry_ratio"] - (100 - fl) / (100 - fh))
        hs = {s: sorted(r["ref_events"].get(f"{s}_hs", [])) for s in ("left", "right")}
        d = [b - a for s in hs for a, b in zip(hs[s], hs[s][1:])]
        if len(d) >= 3 and e.get("stride_time_variability") is not None:
            err["stride_time_variability"].append(e["stride_time_variability"] - np.std(d) / np.mean(d) * 100)
    return {k: np.array(v) for k, v in err.items()}


def with_camera_noise(X, view, rng):
    err = camera_errors(view)
    Xn = X.copy()
    for j, k in enumerate(FEATURES):
        if len(err[k]):
            Xn[:, j] += rng.choice(err[k], size=len(X))
    # keep physically meaningful values (ratios >= 1, CV >= 0)
    for j, k in enumerate(FEATURES):
        if k.endswith("symmetry_ratio"):
            Xn[:, j] = np.maximum(Xn[:, j], 1.0)
        if k == "stride_time_variability":
            Xn[:, j] = np.maximum(Xn[:, j], 0.0)
    return Xn, {k: {"n": int(len(v)), "mean_abs": round(float(np.mean(np.abs(v))), 4) if len(v) else None}
                for k, v in err.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="evaluate on the held-out test set (once)")
    args = ap.parse_args()
    d, X, y = load()
    dev, test = split(d, y)
    print(f"development {len(dev)} ({y[dev].sum()} stroke), test {len(test)} ({y[test].sum()} stroke)")
    params, cv, thr = cross_validate(X[dev], y[dev])
    print(f"chosen {params}, threshold {thr:.2f}, CV balanced accuracy {cv['balanced_accuracy']:.3f}")
    if not args.test:
        return
    print("TEST SET (once):")
    rf = model(params).fit(X[dev], y[dev])
    score = rf.predict_proba(X[test])[:, 1]
    yt = y[test]
    report = {"params": params, "threshold": thr, "cv": cv, "test": metrics(yt, score, thr),
              "test_ci95": bootstrap(yt, score, thr)}
    age = d["age"].to_numpy()[test]
    keep = (yt == 1) | (age >= 50)
    report["age_matched"] = {"rule": "able-bodied aged >= 50 + all stroke in the test set",
                             "n": int(keep.sum()), **metrics(yt[keep], score[keep], thr)}
    rng = np.random.default_rng(SEED)
    for view in ("front", "side"):
        runs = []
        for _ in range(200):
            Xn, err = with_camera_noise(X[test], view, rng)
            runs.append(metrics(yt, rf.predict_proba(Xn)[:, 1], thr))
        report[f"camera_noise_{view}"] = {
            "errors_used": err, "runs": len(runs),
            **{k: round(float(np.mean([r[k] for r in runs])), 3) for k in ("auc", "sensitivity", "specificity", "balanced_accuracy")},
            "balanced_accuracy_5th_percentile": round(float(np.percentile([r["balanced_accuracy"] for r in runs], 5)), 3)}
    from sklearn.inspection import permutation_importance
    imp = permutation_importance(rf, X[test], yt, scoring="balanced_accuracy", n_repeats=50, random_state=SEED)
    report["permutation_importance"] = {k: round(float(m), 3) for k, m in zip(FEATURES, imp.importances_mean)}
    t, a, n = report["test"], report["age_matched"], (report["camera_noise_front"], report["camera_noise_side"])
    report["passes"] = bool(t["balanced_accuracy"] >= 0.80 and a["balanced_accuracy"] >= 0.70
                            and min(x["balanced_accuracy"] for x in n) >= 0.70)
    print(json.dumps(report, indent=1, default=float))
    MODELS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "gait_rf_v1_evaluation.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
    import joblib
    import sklearn
    joblib.dump({"model": rf, "features": list(FEATURES), "threshold": thr, "version": "gait_rf_v1"},
                MODELS / "gait_rf_v1.joblib")
    print("saved", MODELS / "gait_rf_v1.joblib", "sklearn", sklearn.__version__)


if __name__ == "__main__":
    main()
