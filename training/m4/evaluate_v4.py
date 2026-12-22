"""Tests of docs/m4-v4-protocol.md: Fukuchi WB-test (new, held out; a person counts as flagged if any of their speeds
is flagged) and Voisard (third use, optimistic), v2 vs v4 and v2-noage vs v4-noage, then the lab decision rules (home
days are a separate check). The limits are v3's, unchanged.

    python training/m4/evaluate_v4.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evaluate_external import MODELS, REPORTS  # noqa: E402
from evaluate_v3 import voisard  # noqa: E402
from train_v2 import DATA  # noqa: E402


def wb_test(bundle) -> dict:
    import pandas as pd
    d = pd.read_csv(DATA / "fukuchi_wbds" / "features.csv")
    names, thr, rf = bundle["features"], bundle["threshold"], bundle["model"]
    t = d[d["split"] == "WB-test"].dropna(subset=names).copy()
    t["flag"] = rf.predict_proba(t[names].to_numpy(float))[:, 1] >= thr
    out = {}
    for group in ("Older", "Young"):
        g = t[t["group"] == group]
        per = g.groupby("participant")["flag"].any()
        out[group] = {"people": int(len(per)), "flagged_people": int(per.sum()),
                      "flagged_rows_by_speed": {c: f"{int(x.sum())}/{len(x)}" for c, x in g.groupby("condition")["flag"]},
                      "flagged_ids": sorted(per[per].index.tolist())}
    return out


def main():
    import joblib
    out = {"protocol": "docs/m4-v4-protocol.md", "voisard_use": "third use, optimistic"}
    for v in ("gait_rf_v2", "gait_rf_v4", "gait_rf_v2_noage", "gait_rf_v4_noage"):
        b = joblib.load(MODELS / f"{v}.joblib")
        out[v] = {"wb_test": wb_test(b), "voisard": voisard(b)}
        w, vo = out[v]["wb_test"], out[v]["voisard"]
        print(f"{v:17s} WB-test older flagged {w['Older']['flagged_people']}/{w['Older']['people']} "
              f"{w['Older']['flagged_rows_by_speed']} young {w['Young']['flagged_people']}/{w['Young']['people']} | "
              f"Voisard bal {vo['balanced_accuracy']:.3f} sens {vo['sensitivity']:.3f} | age-matched spec "
              f"{vo['age_matched']['specificity']:.3f} | front noise {vo['camera_noise_front']['balanced_accuracy']:.3f}",
              flush=True)
    for new, old in (("gait_rf_v4", "gait_rf_v2"), ("gait_rf_v4_noage", "gait_rf_v2_noage")):
        n, o = out[new], out[old]
        if new == "gait_rf_v4":
            spec_min, bal_min, sens_min = 0.80, 0.84, 0.75
        else:
            spec_min = o["voisard"]["age_matched"]["specificity"] + 0.10
            bal_min = o["voisard"]["balanced_accuracy"] - 0.02
            sens_min = o["voisard"]["sensitivity"] - 0.05
        rules = {
            "wb_test_older_fewer_flagged": n["wb_test"]["Older"]["flagged_people"] < o["wb_test"]["Older"]["flagged_people"],
            "age_matched_spec": n["voisard"]["age_matched"]["specificity"] >= spec_min - 1e-9,
            "voisard_bal": n["voisard"]["balanced_accuracy"] >= bal_min - 1e-9,
            "front_noise": n["voisard"]["camera_noise_front"]["balanced_accuracy"] >= 0.70,
            "sensitivity": n["voisard"]["sensitivity"] >= sens_min - 1e-9,
        }
        out[f"decision_{new}"] = {"rules": rules, "limits": {"age_matched_spec_min": round(spec_min, 3),
                                  "bal_min": round(bal_min, 3), "sens_min": round(sens_min, 3)},
                                  "all_lab_rules_pass": all(rules.values())}
        print(new, "rules:", rules, "-> lab rules pass:", all(rules.values()))
    (REPORTS / "gait_rf_v4_tests.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
