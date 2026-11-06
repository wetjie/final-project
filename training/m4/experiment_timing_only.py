"""docs/m4-v2-protocol.md, experiment: timing-only Random Forest (cadence, stride time, step time; +- age) against
v2 / v2-noage, internal CV only (the external Voisard test is not used).

    python training/m4/experiment_timing_only.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES_V2, FEATURES_V2_NOAGE  # noqa: E402
import train_v2  # noqa: E402
from train_v2 import REPORTS, internal_cv, load  # noqa: E402

_errors = train_v2.camera_errors


def _subset_errors(split, view, names):
    """train_v2.camera_errors assumes the stance features are present; compute all, keep the ones used."""
    full = _errors(split, view, FEATURES_V2)
    return {k: full[k] for k in names if k in full}


train_v2.camera_errors = _subset_errors

SETS = {"v2": FEATURES_V2, "v2-noage": FEATURES_V2_NOAGE,
        "timing+age": ("cadence", "stride_time", "step_time", "age"),
        "timing": ("cadence", "stride_time", "step_time")}


def main() -> None:
    d = load()
    out = {}
    for name, names in SETS.items():
        out[name] = internal_cv(d, names, augment_noise=True)
        r = out[name]
        print(f"{name:11s} AUC {r['auc']:.3f} sens {r['sensitivity']:.3f} spec {r['specificity']:.3f} "
              f"BA {r['balanced_accuracy']:.3f} (sd {r['sd_balanced_accuracy']:.3f}) rows {r['n_rows']} "
              f"healthy SM flagged by speed {r['SM_flag_rate_by_speed']}", flush=True)
    (REPORTS / "timing_only_internal.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
