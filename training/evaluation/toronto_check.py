"""Toronto Older Adults Gait Archive checks, run once (docs/stability-protocol.md):
1. front-view cadence vs Xsens per person; 2. sideways sway vs BBS / POMA, with the threshold fixed
on GPJATK dev before this data was opened.

    python training/evaluation/toronto_check.py      (needs cache_toronto.py first)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))
from evaluate import load_pose  # noqa: E402
from reference import reference_events, reference_metrics  # noqa: E402

ROOT = HERE.parent / "data" / "toronto_older"
RESULTS = HERE / "results"


def participants() -> dict[int, dict]:
    import pandas as pd
    t = pd.read_excel(ROOT / "raw" / "Table1.xlsx")
    t.columns = [str(c).strip() for c in t.columns]
    out = {}
    for _, r in t.iterrows():
        try:
            pid = int(r["Participant No."])
        except (TypeError, ValueError):
            continue
        out[pid] = {"age": int(r["Age (years)"]), "bbs": float(r["BBS"]), "poma": float(r["POMA-Balance"]) + float(r["POMA-Gait"]),
                    "height_cm": float(r["Height (cm)"])}
    return out


def xsens_cadence(pid: int) -> float | None:
    import pandas as pd
    path = ROOT / "xsens" / "Xsens" / f"OAW{pid:02d}.csv"
    if not path.exists():
        return None
    d = pd.read_csv(path)
    xyz = lambda n: d[[f"{n}X", f"{n}Y", f"{n}Z"]].to_numpy(float)       # noqa: E731
    ref = reference_events({"sacrum": xyz("Pelvis"), "l_heel": xyz("LFoot"), "r_heel": xyz("RFoot"),
                            "l_toe": xyz("LToe"), "r_toe": xyz("RToe")}, 100.0)
    return reference_metrics(ref).get("cadence")


def main():
    os.environ.setdefault("GAIT_LIMIT_MAX_FRAMES", "3000")
    from gait_engine import quality
    from gait_engine.config import EngineConfig
    from gait_engine.frontal import front_stretches
    from gait_engine.pipeline import measure_for_view
    from gait_engine.stability import trunk_sway
    cfg = EngineConfig.from_env()
    thr = json.loads((RESULTS / "sway_reference_dev.json").read_text())["p99"]
    rows = []
    for pid, info in sorted(participants().items()):
        seq = load_pose(ROOT / "pose_cache" / f"OAW{pid:02d}-bottom.npz")
        q = quality.assess(seq, cfg.quality)
        row = {"pid": pid, **info, "view": q.view, "quality": q.passed, "issues": [i.code for i in q.issues],
               "xsens_cadence": xsens_cadence(pid)}
        if q.passed and q.view == "front":
            m = measure_for_view(seq, "front", cfg)
            row["cadence"] = m.metrics["cadence"].value
            row["cycles"] = m.cycles_detected
            sway, n = trunk_sway(seq, front_stretches(seq, cfg.quality, cfg.gait), m.strides)
            row["sway"], row["sway_strides"] = sway, n
        rows.append(row)
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)

    out = {"sway_threshold": thr, "rows": rows}
    ref = [r for r in rows if r["xsens_cadence"]]
    pub = [r for r in ref if r.get("cadence")]
    acc = [max(0.0, 1 - abs(r["cadence"] - r["xsens_cadence"]) / r["xsens_cadence"]) for r in pub]
    out["cadence"] = {"persons_with_xsens": len(ref), "published": len(pub),
                      "coverage": len(pub) / len(ref) if ref else None,
                      "mean_accuracy": float(np.mean(acc)) if acc else None,
                      "mae": float(np.mean([abs(r["cadence"] - r["xsens_cadence"]) for r in pub])) if pub else None}
    from scipy.stats import spearmanr
    sw = [r for r in rows if r.get("sway") is not None]
    out["sway"] = {"persons": len(sw)}
    if len(sw) >= 4:
        for score in ("bbs", "poma"):
            rho, p = spearmanr([r["sway"] for r in sw], [r[score] for r in sw])
            out["sway"][f"spearman_{score}"] = {"rho": float(rho), "p": float(p)}
        hi = [r for r in sw if r["bbs"] >= 45]
        lo = [r for r in sw if r["bbs"] < 45]
        out["sway"]["flagged_bbs_ge45"] = f"{sum(r['sway'] > thr for r in hi)}/{len(hi)}"
        out["sway"]["flagged_bbs_lt45"] = f"{sum(r['sway'] > thr for r in lo)}/{len(lo)}"
        rho = out["sway"]["spearman_bbs"]["rho"]
        out["sway"]["passes"] = bool(rho <= -0.5 and sum(r["sway"] > thr for r in hi) <= len(hi) / 5)
    c = out["cadence"]
    c["passes"] = bool(c["mean_accuracy"] is not None and c["mean_accuracy"] >= 0.8 and c["coverage"] >= 0.8)
    (RESULTS / "toronto_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
