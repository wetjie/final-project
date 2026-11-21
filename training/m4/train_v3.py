"""Train gait_rf_v3 and v3-noage (docs/m4-v3-protocol.md): v2's recipe unchanged, on Van Criekinge + Schreiber + the
fall-risk older adults' training half (FR-train). Nothing is tuned; FR-test and Voisard are not touched here.

    python training/m4/train_v3.py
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


def load_v3() -> pd.DataFrame:
    d = load()
    fr = pd.read_csv(DATA / "fallrisk_older" / "features.csv")
    fr = fr[fr["split"] == "FR-train"].drop(columns=["split"])
    fr["source"], fr["condition"] = "FR", "self-selected"
    return pd.concat([d, fr], ignore_index=True).dropna(subset=list(FEATURES_V2_NOAGE)).reset_index(drop=True)


def main():
    d = load_v3()
    print(f"rows {len(d)}: " + ", ".join(f"{s} {int((d.source == s).sum())}" for s in ("VC", "SM", "FR"))
          + f"; stroke {int(d.stroke.sum())}")
    report = {"protocol": "docs/m4-v3-protocol.md", "internal_cv": {}}
    for name, names in (("v3", FEATURES_V2), ("v3_noage", FEATURES_V2_NOAGE)):
        r = internal_cv(d, names, True, ("VC", "SM", "FR"))
        report["internal_cv"][name] = r
        print(f"{name:9s} internal AUC {r['auc']:.3f} sens {r['sensitivity']:.3f} spec {r['specificity']:.3f} "
              f"bal {r['balanced_accuracy']:.3f} (sd {r['sd_balanced_accuracy']:.3f})", flush=True)
    thr, skl = fit_final(d, FEATURES_V2, "gait_rf_v3")
    thr_n, _ = fit_final(d, FEATURES_V2_NOAGE, "gait_rf_v3_noage")
    report.update({"thresholds": {"gait_rf_v3": thr, "gait_rf_v3_noage": thr_n}, "sklearn": skl,
                   "rows": {s: int((d.source == s).sum()) for s in ("VC", "SM", "FR")}})
    (REPORTS / "gait_rf_v3_internal.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("thresholds", report["thresholds"])


if __name__ == "__main__":
    main()
