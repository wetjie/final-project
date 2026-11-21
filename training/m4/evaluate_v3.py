"""Tests of docs/m4-v3-protocol.md: FR-test (new, held out) and Voisard (second use, optimistic), v2 vs v3 and
v2-noage vs v3-noage, then the decision rules written before training (home days are a separate check).

    python training/m4/evaluate_v3.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evaluate_external import DATA as VOISARD, MODELS, REPORTS, SEED, bootstrap  # noqa: E402
from train_v2 import DATA, add_noise, camera_errors, rates  # noqa: E402


def voisard(bundle) -> dict:
    import pandas as pd
    d = pd.read_csv(VOISARD)
    names, thr, rf = bundle["features"], bundle["threshold"], bundle["model"]
    m = d[d.cohort.isin(["CVA", "HS"])].dropna(subset=names)
    X, y = m[names].to_numpy(float), m["stroke"].to_numpy(int)
    s = rf.predict_proba(X)[:, 1]
    r = {"n": int(len(y)), **{k: round(v, 3) for k, v in rates(y, s, thr).items()}, "ci95": bootstrap(y, s, thr)}
    keep = (y == 1) | (m["age"].to_numpy() >= 50)
    r["age_matched"] = {k: round(v, 3) for k, v in rates(y[keep], s[keep], thr).items()}
    r["age_matched"]["n_healthy"] = int(((y == 0) & keep).sum())
    rng = np.random.default_rng(SEED)
    errs = camera_errors("test", "front", names)
    runs = [rates(y, rf.predict_proba(add_noise(X, names, errs, rng))[:, 1], thr) for _ in range(200)]
    r["camera_noise_front"] = {k: round(float(np.mean([x[k] for x in runs])), 3) for k in runs[0]}
    return r


def fr_test(bundle) -> dict:
    import pandas as pd
    d = pd.read_csv(DATA / "fallrisk_older" / "features.csv")
    names, thr, rf = bundle["features"], bundle["threshold"], bundle["model"]
    t = d[d["split"] == "FR-test"].dropna(subset=names)
    flagged = rf.predict_proba(t[names].to_numpy(float))[:, 1] >= thr
    return {"n": int(len(t)), "flagged": int(flagged.sum()), "flag_rate": round(float(flagged.mean()), 3),
            "flagged_ids": sorted(t["participant"][flagged].tolist())}


def main():
    import joblib
    out = {"protocol": "docs/m4-v3-protocol.md", "voisard_use": "second use (first: v2 decision, 23 Oct 2026), optimistic"}
    for v in ("gait_rf_v2", "gait_rf_v3", "gait_rf_v2_noage", "gait_rf_v3_noage"):
        b = joblib.load(MODELS / f"{v}.joblib")
        out[v] = {"fr_test": fr_test(b), "voisard": voisard(b)}
        f, vo = out[v]["fr_test"], out[v]["voisard"]
        print(f"{v:17s} FR-test flagged {f['flagged']}/{f['n']} | Voisard bal {vo['balanced_accuracy']:.3f} "
              f"sens {vo['sensitivity']:.3f} spec {vo['specificity']:.3f} | age-matched spec "
              f"{vo['age_matched']['specificity']:.3f} (n healthy {vo['age_matched']['n_healthy']}) bal "
              f"{vo['age_matched']['balanced_accuracy']:.3f} | front noise bal {vo['camera_noise_front']['balanced_accuracy']:.3f}",
              flush=True)
    for new, old in (("gait_rf_v3", "gait_rf_v2"), ("gait_rf_v3_noage", "gait_rf_v2_noage")):
        n, o = out[new], out[old]
        # the protocol's numbers for v3 (v2: age-matched spec 0.70, bal 0.857, sens 0.796); for v3-noage the same
        # margins against v2-noage
        if new == "gait_rf_v3":
            spec_min, bal_min, sens_min = 0.80, 0.84, 0.75
        else:
            spec_min = o["voisard"]["age_matched"]["specificity"] + 0.10
            bal_min = o["voisard"]["balanced_accuracy"] - 0.02
            sens_min = o["voisard"]["sensitivity"] - 0.05
        rules = {
            "fr_test_fewer_flagged": n["fr_test"]["flagged"] < o["fr_test"]["flagged"],
            "age_matched_spec": n["voisard"]["age_matched"]["specificity"] >= spec_min - 1e-9,
            "voisard_bal": n["voisard"]["balanced_accuracy"] >= bal_min - 1e-9,
            "front_noise": n["voisard"]["camera_noise_front"]["balanced_accuracy"] >= 0.70,
            "sensitivity": n["voisard"]["sensitivity"] >= sens_min - 1e-9,
        }
        out[f"limits_{new}"] = {"age_matched_spec_min": round(spec_min, 3), "bal_min": round(bal_min, 3),
                                "sens_min": round(sens_min, 3)}
        out[f"decision_{new}"] = {"rules": rules, "all_lab_rules_pass": all(rules.values()),
                                  "note": "home-day rule checked separately"}
        print(new, "rules:", rules, "-> lab rules pass:", all(rules.values()))
    (REPORTS / "gait_rf_v3_tests.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
