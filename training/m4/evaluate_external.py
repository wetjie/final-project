"""External test on Voisard et al. 2025 (docs/m4-v2-protocol.md): run ONCE, for v1 and v2.

    python training/m4/evaluate_external.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from train_v2 import add_noise, camera_errors, rates  # noqa: E402

MODELS = HERE.parent / "models"
REPORTS = HERE.parent / "reports"
DATA = HERE.parent / "data" / "voisard" / "features.csv"
SEED = 20261023


def bootstrap(y, s, thr, n=2000):
    rng = np.random.default_rng(SEED)
    vals = {k: [] for k in ("auc", "sensitivity", "specificity", "balanced_accuracy")}
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(set(y[i])) < 2:
            continue
        r = rates(y[i], s[i], thr)
        for k in vals:
            vals[k].append(r[k])
    return {k: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] for k, v in vals.items()}


def main():
    import joblib
    import pandas as pd
    d = pd.read_csv(DATA)
    out = {"dataset": "Voisard et al. 2025 (external, first session, trials pooled)",
           "n": {c: int((d.cohort == c).sum()) for c in sorted(d.cohort.unique())}}
    for version in ("gait_rf_v1", "gait_rf_v2", "gait_rf_v2_noage"):
        b = joblib.load(MODELS / f"{version}.joblib")
        names, thr, rf = b["features"], b["threshold"], b["model"]
        main_set = d[d.cohort.isin(["CVA", "HS"])].dropna(subset=names)
        X, y = main_set[names].to_numpy(float), main_set["stroke"].to_numpy(int)
        s = rf.predict_proba(X)[:, 1]
        r = {"threshold": thr, "n": int(len(y)), "n_stroke": int(y.sum()),
             **{k: round(v, 3) for k, v in rates(y, s, thr).items()}, "ci95": bootstrap(y, s, thr)}
        # healthy aged >= 50 only (age-matched to the stroke cohort, median 59)
        keep = (y == 1) | (main_set["age"].to_numpy() >= 50)
        r["age_matched"] = {k: round(v, 3) for k, v in rates(y[keep], s[keep], thr).items()}
        r["age_matched"]["n_healthy"] = int(((y == 0) & keep).sum())
        rng = np.random.default_rng(SEED)
        for view in ("front", "side"):
            errs = camera_errors("test", view, names)
            runs = [rates(y, rf.predict_proba(add_noise(X, names, errs, rng))[:, 1], thr) for _ in range(200)]
            r[f"camera_noise_{view}"] = {k: round(float(np.mean([x[k] for x in runs])), 3) for k in runs[0]}
        # other cohorts: share flagged (information only)
        r["flag_rate_other_cohorts"] = {}
        for c in ("PD", "HOA", "KOA", "ACL", "CIPN", "RIL"):
            sub = d[d.cohort == c].dropna(subset=names)
            if len(sub):
                r["flag_rate_other_cohorts"][c] = round(float(np.mean(rf.predict_proba(sub[names].to_numpy(float))[:, 1] >= thr)), 3)
        out[version] = r
        print(f"{version:18s} AUC {r['auc']:.3f} sens {r['sensitivity']:.3f} spec {r['specificity']:.3f} "
              f"bal {r['balanced_accuracy']:.3f} {r['ci95']['balanced_accuracy']}  age-matched bal {r['age_matched']['balanced_accuracy']:.3f}  "
              f"noise front {r['camera_noise_front']['balanced_accuracy']:.3f} side {r['camera_noise_side']['balanced_accuracy']:.3f}")
        print(f"{'':18s} other cohorts flagged: {r['flag_rate_other_cohorts']}")
    v1, v2 = out["gait_rf_v1"], out["gait_rf_v2"]
    out["decision"] = {
        "v2_replaces_v1": bool(v2["balanced_accuracy"] >= v1["balanced_accuracy"] and v2["balanced_accuracy"] >= 0.70
                               and v2["camera_noise_front"]["balanced_accuracy"] >= 0.70),
        "v1_generalises": bool(v1["balanced_accuracy"] >= 0.70)}
    print("decision:", out["decision"])
    (REPORTS / "gait_rf_external_voisard.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
