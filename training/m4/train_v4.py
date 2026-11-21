"""Train gait_rf_v4 and v4-noage (docs/m4-v4-protocol.md): v2's recipe unchanged, on Van Criekinge + Schreiber + all
fall-risk older adults + Fukuchi WB-train (overground, one row per person and speed). Nothing is tuned.

    python training/m4/train_v4.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES_V2, FEATURES_V2_NOAGE  # noqa: E402
from train_v2 import DATA, REPORTS, fit_final, internal_cv, load  # noqa: E402


def load_v4() -> pd.DataFrame:
    d = load()
    fr = pd.read_csv(DATA / "fallrisk_older" / "features.csv").drop(columns=["split"])
    fr["source"], fr["condition"] = "FR", "self-selected"
    wb = pd.read_csv(DATA / "fukuchi_wbds" / "features.csv")
    wb = wb[wb["split"] == "WB-train"].drop(columns=["split", "group"])
    wb["source"] = "WB"
    return pd.concat([d, fr, wb], ignore_index=True).dropna(subset=list(FEATURES_V2_NOAGE)).reset_index(drop=True)


def main():
    d = load_v4()
    print(f"rows {len(d)}: " + ", ".join(f"{s} {int((d.source == s).sum())}" for s in ("VC", "SM", "FR", "WB"))
          + f"; stroke {int(d.stroke.sum())}")
    report = {"protocol": "docs/m4-v4-protocol.md", "internal_cv": {}}
    for name, names in (("v4", FEATURES_V2), ("v4_noage", FEATURES_V2_NOAGE)):
        r = internal_cv(d, names, True, ("VC", "SM", "FR", "WB"))
        report["internal_cv"][name] = r
        print(f"{name:9s} internal AUC {r['auc']:.3f} sens {r['sensitivity']:.3f} spec {r['specificity']:.3f} "
              f"bal {r['balanced_accuracy']:.3f} (sd {r['sd_balanced_accuracy']:.3f})", flush=True)
    thr, skl = fit_final(d, FEATURES_V2, "gait_rf_v4")
    thr_n, _ = fit_final(d, FEATURES_V2_NOAGE, "gait_rf_v4_noage")
    report.update({"thresholds": {"gait_rf_v4": thr, "gait_rf_v4_noage": thr_n}, "sklearn": skl,
                   "rows": {s: int((d.source == s).sum()) for s in ("VC", "SM", "FR", "WB")}})
    (REPORTS / "gait_rf_v4_internal.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("thresholds", report["thresholds"])


if __name__ == "__main__":
    main()
