"""Train gait_rf_v2 (and v2-noage) as fixed in docs/m4-v2-protocol.md. Choices use internal CV
on Van Criekinge (VC) + Schreiber (SM) only; the external Voisard test is a separate script.

    python training/m4/train_v2.py          # internal CV report + final models
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES, FEATURES_V2, FEATURES_V2_NOAGE  # noqa: E402

DATA = HERE.parent / "data"
GPJATK = HERE.parent / "evaluation" / "results"
MODELS = HERE.parent / "models"
REPORTS = HERE.parent / "reports"
SEED = 20261023
PARAMS = {"max_depth": None, "min_samples_leaf": 3}      # v1's choice; not re-tuned (fewer choices, less overfitting)
TARGET_SPECIFICITY = 0.95
AUGMENT_COPIES = 3


def load():
    import pandas as pd
    vc = pd.read_csv(DATA / "vancriekinge" / "features.csv")
    vc["source"], vc["condition"] = "VC", "self-selected"
    sm = pd.read_csv(DATA / "schreiber" / "features.csv")
    sm["source"] = "SM"
    d = pd.concat([vc, sm], ignore_index=True)
    return d.dropna(subset=list(FEATURES_V2_NOAGE)).reset_index(drop=True)


def camera_errors(split: str, view: str, names) -> dict[str, np.ndarray]:
    """Engine minus mocap per feature on GPJATK walks of one split and view."""
    rows = [r for r in json.loads((GPJATK / f"{split}.json").read_text())["rows"]
            if (r["true_view"].startswith("front") if view == "front" else r["true_view"] == "side") and not r["ref_problems"]]
    err = {k: [] for k in names}
    for r in rows:
        e, f = r["est"], r["ref"]
        if e.get("cadence") is None:
            continue
        for k in ("cadence", "stride_time", "step_time"):
            if k in err and f.get(k) is not None:
                err[k].append(e[k] - f[k])
        if all(x in e and x in f for x in ("stance_pct_left", "stance_pct_right")):
            fh, fl = max(f["stance_pct_left"], f["stance_pct_right"]), min(f["stance_pct_left"], f["stance_pct_right"])
            err["stance_pct_high"].append(max(e["stance_pct_left"], e["stance_pct_right"]) - fh)
            err["stance_pct_low"].append(min(e["stance_pct_left"], e["stance_pct_right"]) - fl)
            if e.get("stance_time_symmetry_ratio") is not None:
                err["stance_time_symmetry_ratio"].append(e["stance_time_symmetry_ratio"] - fh / fl)
            if e.get("swing_time_symmetry_ratio") is not None:
                err["swing_time_symmetry_ratio"].append(e["swing_time_symmetry_ratio"] - (100 - fl) / (100 - fh))
        hs = {s: sorted(r["ref_events"].get(f"{s}_hs", [])) for s in ("left", "right")}
        d = [b - a for s in hs for a, b in zip(hs[s], hs[s][1:])]
        if len(d) >= 3 and e.get("stride_time_variability") is not None:
            err["stride_time_variability"].append(e["stride_time_variability"] - np.std(d) / np.mean(d) * 100)
        merged = sorted([(t, "left") for t in hs["left"]] + [(t, "right") for t in hs["right"]])
        steps = {"left": [], "right": []}
        for (t0, a), (t1, b) in zip(merged, merged[1:]):
            if a != b:
                steps[b].append(t1 - t0)
        if "step_time_symmetry_ratio" in err and min(len(v) for v in steps.values()) >= 2 \
                and e.get("step_time_symmetry_ratio") is not None:
            x, y = np.mean(steps["left"]), np.mean(steps["right"])
            err["step_time_symmetry_ratio"].append(e["step_time_symmetry_ratio"] - max(x, y) / min(x, y))
    if "age" in err:
        err["age"] = [0.0]                       # age comes from the profile, not the camera
    return {k: np.array(v) for k, v in err.items()}


def add_noise(X, names, errors, rng):
    Xn = X.copy()
    for j, k in enumerate(names):
        if len(errors.get(k, [])):
            Xn[:, j] += rng.choice(errors[k], size=len(X))
        if k.endswith("symmetry_ratio"):
            Xn[:, j] = np.maximum(Xn[:, j], 1.0)
        if k == "stride_time_variability":
            Xn[:, j] = np.maximum(Xn[:, j], 0.0)
    return Xn


def augment(X, y, names, rng, copies=AUGMENT_COPIES):
    """Original rows + copies with GPJATK *dev* camera errors (front and side alternately)."""
    errs = [camera_errors("dev", v, names) for v in ("front", "side")]
    Xs, ys = [X], [y]
    for c in range(copies):
        Xs.append(add_noise(X, names, errs[c % 2], rng))
        ys.append(y)
    return np.vstack(Xs), np.concatenate(ys)


def model():
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n_estimators=500, class_weight="balanced", random_state=SEED, n_jobs=-1, **PARAMS)


def threshold_for_specificity(score, y, target=TARGET_SPECIFICITY):
    neg = np.sort(score[y == 0])
    return float(neg[min(len(neg) - 1, int(np.ceil(target * len(neg))))]) + 1e-9


def rates(y, score, thr):
    from sklearn.metrics import roc_auc_score
    pred = score >= thr
    sens = float(np.mean(pred[y == 1])) if (y == 1).any() else float("nan")
    spec = float(np.mean(~pred[y == 0])) if (y == 0).any() else float("nan")
    return {"auc": float(roc_auc_score(y, score)) if len(set(y)) == 2 else float("nan"),
            "sensitivity": sens, "specificity": spec, "balanced_accuracy": (sens + spec) / 2}


def internal_cv(d, names, augment_noise: bool, sources=("VC", "SM"), repeats=10):
    """Repeated stratified group 5-fold (grouped by participant); returns OOF-averaged metrics."""
    from sklearn.model_selection import StratifiedGroupKFold
    sub = d[d["source"].isin(sources)].reset_index(drop=True)
    if "age" in names:
        sub = sub.dropna(subset=["age"]).reset_index(drop=True)
    X, y, g = sub[list(names)].to_numpy(float), sub["stroke"].to_numpy(int), sub["participant"].to_numpy()
    runs, slow = [], {c: [] for c in ("C1", "C2", "C3", "C4", "C5")}
    for rep in range(repeats):
        rng = np.random.default_rng(SEED + rep)
        oof = np.zeros(len(y))
        for tr, va in StratifiedGroupKFold(5, shuffle=True, random_state=SEED + rep).split(X, y, g):
            Xt, yt = (augment(X[tr], y[tr], names, rng) if augment_noise else (X[tr], y[tr]))
            oof[va] = model().fit(Xt, yt).predict_proba(X[va])[:, 1]
        thr = threshold_for_specificity(oof, y)
        runs.append(rates(y, oof, thr))
        for c in slow:
            m = (sub["condition"] == c).to_numpy()
            if m.any():
                slow[c].append(float(np.mean(oof[m] >= thr)))
    out = {k: round(float(np.mean([r[k] for r in runs])), 3) for k in runs[0]}
    out["sd_balanced_accuracy"] = round(float(np.std([r["balanced_accuracy"] for r in runs])), 3)
    out["n_rows"], out["n_stroke"] = int(len(y)), int(y.sum())
    out["SM_flag_rate_by_speed"] = {c: round(float(np.mean(v)), 3) for c, v in slow.items() if v}
    return out


def norms(d):
    """Age-banded able-bodied percentiles for explanations (VC + SM, +-10 years)."""
    ab = d[(d["stroke"] == 0) & d["age"].notna()]
    out = {}
    for centre in range(25, 90, 5):
        band = ab[(ab["age"] >= centre - 10) & (ab["age"] <= centre + 10)]
        if len(band) < 15:
            continue
        out[str(centre)] = {k: [round(float(np.percentile(band[k], q)), 4) for q in (5, 50, 95)]
                            for k in FEATURES_V2_NOAGE}
        out[str(centre)]["n"] = int(len(band))
    return out


def fit_final(d, names, version):
    import joblib
    import sklearn
    sub = d.dropna(subset=["age"]).reset_index(drop=True) if "age" in names else d
    X, y = sub[list(names)].to_numpy(float), sub["stroke"].to_numpy(int)
    rng = np.random.default_rng(SEED)
    # threshold from OOF scores of a 5-fold run on the same data (augmented training folds)
    from sklearn.model_selection import StratifiedGroupKFold
    oof = np.zeros(len(y))
    for tr, va in StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(X, y, sub["participant"]):
        Xt, yt = augment(X[tr], y[tr], names, rng)
        oof[va] = model().fit(Xt, yt).predict_proba(X[va])[:, 1]
    thr = threshold_for_specificity(oof, y)
    Xa, ya = augment(X, y, names, rng)
    rf = model().fit(Xa, ya)
    MODELS.mkdir(exist_ok=True)
    joblib.dump({"model": rf, "features": list(names), "threshold": thr, "version": version},
                MODELS / f"{version}.joblib")
    return thr, sklearn.__version__


def main():
    d = load()
    print(f"rows: {len(d)} (VC {sum(d.source == 'VC')}, SM {sum(d.source == 'SM')}), stroke {int(d.stroke.sum())}")
    report = {"protocol": "docs/m4-v2-protocol.md", "internal_cv": {}}
    variants = {
        "v1_features_VC_only": (FEATURES, False, ("VC",)),
        "v1_features_VC+SM": (FEATURES, False, ("VC", "SM")),
        "v2_noage": (FEATURES_V2_NOAGE, True, ("VC", "SM")),
        "v2": (FEATURES_V2, True, ("VC", "SM")),
    }
    for name, (names, aug, src) in variants.items():
        r = internal_cv(d, names, aug, src)
        report["internal_cv"][name] = r
        print(f"{name:22s} AUC {r['auc']:.3f} sens {r['sensitivity']:.3f} spec {r['specificity']:.3f} "
              f"bal {r['balanced_accuracy']:.3f} (sd {r['sd_balanced_accuracy']:.3f})  SM flagged by speed {r['SM_flag_rate_by_speed']}")
    thr, skl = fit_final(d, FEATURES_V2, "gait_rf_v2")
    thr_n, _ = fit_final(d, FEATURES_V2_NOAGE, "gait_rf_v2_noage")
    report.update({"thresholds": {"gait_rf_v2": thr, "gait_rf_v2_noage": thr_n}, "sklearn": skl, "norms": norms(d)})
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "gait_rf_v2_internal.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("thresholds", report["thresholds"])


if __name__ == "__main__":
    main()
