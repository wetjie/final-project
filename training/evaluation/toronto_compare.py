"""Toronto, for information (not in the "run once" plan): engine timing metrics against Xsens, per person.

Video and Xsens are not synchronised, so only each person's whole-walk values are compared. The Xsens walk
includes its turns; variability is shown with all strides and with median +- 3 MAD (as the engine's outlier rule).

    python training/evaluation/toronto_compare.py
"""
from __future__ import annotations

import json
import os

import numpy as np

import toronto_check as tc
from evaluate import load_pose
from reference import reference_events, reference_metrics


def xsens(pid: int) -> dict | None:
    import pandas as pd
    path = tc.ROOT / "xsens" / "Xsens" / f"OAW{pid:02d}.csv"
    if not path.exists():
        return None
    d = pd.read_csv(path)
    xyz = lambda n: d[[f"{n}X", f"{n}Y", f"{n}Z"]].to_numpy(float)       # noqa: E731
    ref = reference_events({"sacrum": xyz("Pelvis"), "l_heel": xyz("LFoot"), "r_heel": xyz("RFoot"),
                            "l_toe": xyz("LToe"), "r_toe": xyz("RToe")}, 100.0)
    out = reference_metrics(ref)
    durs = np.concatenate([np.diff(ref.hs[s]) for s in ("left", "right") if len(ref.hs.get(s, [])) > 1])
    med = np.median(durs)
    mad = 1.4826 * np.median(np.abs(durs - med))
    kept = durs[np.abs(durs - med) <= 3 * mad]
    out["stride_steady"] = float(med)                # turns barely move the median
    out["cadence_steady"] = 120.0 / float(med)
    out["cv_all"] = float(np.std(durs) / np.mean(durs) * 100)
    out["cv_steady"] = float(np.std(kept) / np.mean(kept) * 100)
    out["n_all"], out["n_steady"] = len(durs), len(kept)
    return out


def main() -> None:
    os.environ.setdefault("GAIT_LIMIT_MAX_FRAMES", "3000")
    from gait_engine import quality
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import measure_for_view
    from gait_engine.pooled import steady_cv
    cfg = EngineConfig.from_env()
    rows = []
    for pid, info in sorted(tc.participants().items()):
        ref = xsens(pid)
        if ref is None:
            continue
        seq = load_pose(tc.ROOT / "pose_cache" / f"OAW{pid:02d}-bottom.npz")
        q = quality.assess(seq, cfg.quality)
        m = measure_for_view(seq, "front", cfg)
        mine = {k: m.metrics[k].value for k in ("cadence", "stride_time", "step_time", "stance_pct_left",
                                                "stance_pct_right") if k in m.metrics}
        cv = steady_cv(m.steady)
        mine["stride_time_variability"] = cv[0] if cv and cv[1] >= 15 else None
        rows.append({"pid": pid, "age": info["age"], "quality": q.passed, "strides": len(m.strides), "engine": mine, "xsens": ref})
    out = {"rows": rows, "summary": {}}
    for name, a, b in (("cadence", "cadence", "cadence"), ("stride_time", "stride_time", "stride_time"), ("step_time", "step_time", "step_time"),
                       ("stance_left", "stance_pct_left", "stance_pct_left"), ("stance_right", "stance_pct_right", "stance_pct_right"),
                       ("cv_vs_all", "stride_time_variability", "cv_all"), ("cv_vs_steady", "stride_time_variability", "cv_steady")):
        pairs = [(r["engine"].get(a), r["xsens"].get(b)) for r in rows]
        pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
        d = np.array([x - y for x, y in pairs])
        y = np.array([p[1] for p in pairs])
        out["summary"][name] = {"people": len(pairs), "engine_mean": round(float(np.mean([p[0] for p in pairs])), 3),
                                "xsens_mean": round(float(y.mean()), 3), "bias": round(float(d.mean()), 3), "mae": round(float(np.abs(d).mean()), 3),
                                "accuracy": round(float(np.mean(np.maximum(0, 1 - np.abs(d) / y))), 3)}
    (tc.RESULTS / "toronto_compare.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], indent=1))
    for r in rows:
        e, x = r["engine"], r["xsens"]
        print(r["pid"], r["age"], "strides", r["strides"], "stride", e.get("stride_time"), round(x["stride_time"], 3),
              "cv", e.get("stride_time_variability"), round(x["cv_all"], 1), round(x["cv_steady"], 1),
              "stance", e.get("stance_pct_left"), e.get("stance_pct_right"), round(x.get("stance_pct_left", 0), 1), round(x.get("stance_pct_right", 0), 1))


if __name__ == "__main__":
    main()
