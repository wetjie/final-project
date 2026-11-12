"""docs/home-baseline-protocol.md, seventeenth change: stance-based day features from the last 7 local days (median per
side, at least 20 stances per side) instead of the day alone. Reads the database only.

    cd backend && python ../training/evaluation/stance_window_check.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
WINDOW_DAYS, MIN_PER_SIDE = 7, 20


def stance_features(strides) -> dict | None:
    side = {"left": [], "right": []}
    for s in strides:
        if s.stance_pct is not None:
            side[s.side].append((s.stance_pct, s.duration_s))
    if min(len(v) for v in side.values()) < MIN_PER_SIDE:
        return None
    pct = {k: float(np.median([p for p, _ in v])) for k, v in side.items()}
    st = {k: float(np.median([p / 100 * d for p, d in v])) for k, v in side.items()}
    sw = {k: float(np.median([(1 - p / 100) * d for p, d in v])) for k, v in side.items()}
    return {"stance_pct_high": max(pct.values()), "stance_pct_low": min(pct.values()),
            "stance_time_symmetry_ratio": max(st.values()) / min(st.values()),
            "swing_time_symmetry_ratio": max(sw.values()) / min(sw.values()),
            "_left": pct["left"], "_right": pct["right"], "_n": (len(side["left"]), len(side["right"]))}


def main() -> None:
    from app import create_app
    from app.analysis import load_engine
    from app.assessment import assess_values
    from app.daily import local_date
    from app.day_assessment import steady_variability
    from app.models import ElderlyUser, GaitAnalysis, GaitStride, MonitoringSession
    load_engine()
    from gait_engine.pooled import pooled_features
    from gait_engine.schemas import StrideRecord
    app = create_app()
    with app.app_context():
        paths = app.config.get("GAIT_MODEL_PATHS")
        rows = (MonitoringSession.query.join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
                .filter(MonitoringSession.status == "done", MonitoringSession.origin != "simulated",
                        MonitoringSession.excluded_reason.is_(None), GaitAnalysis.quality_passed.is_(True),
                        GaitAnalysis.view.in_(("front", "side"))).all())
        walks, analyses = defaultdict(list), defaultdict(list)
        for s in rows:
            w = [StrideRecord(r.side, r.start_s, r.duration_s, r.stance_pct)
                 for r in GaitStride.query.filter_by(analysis_id=s.analysis.id).all()]
            key = (s.elderly_id, s.analysis.view, local_date(s.captured_at))
            if w:
                walks[key].append(w)
            analyses[key].append(s.analysis)
        for (eid, view, day) in sorted(walks, key=lambda k: (k[0], k[1], k[2])):
            e = ElderlyUser.query.get(eid)
            feats = pooled_features(walks[(eid, view, day)]) or {}
            sv = steady_variability(analyses[(eid, view, day)]) if view == "front" else None
            if sv is not None and feats:
                feats["stride_time_variability"] = sv["value"]
            n = int(feats.get("n_strides", 0))
            age = None if e.age is None else float(e.age)
            a0 = assess_values({**feats, "age": age}, n, paths, e.age, unit="day")
            window = [s for (i, v, d), ws in walks.items() if i == eid and v == view and day - timedelta(days=WINDOW_DAYS - 1) <= d <= day
                      for w in ws for s in w]
            day_only = [s for w in walks[(eid, view, day)] for s in w]
            dl = stance_features(day_only) if False else None
            sd = {side: [s.stance_pct for s in day_only if s.side == side and s.stance_pct is not None] for side in ("left", "right")}
            sw = stance_features(window)
            line = (f"{e.full_name[:26]:26s} {day} {view:5s} | day: L {np.mean(sd['left']) if sd['left'] else float('nan'):5.1f} "
                    f"(n {len(sd['left']):2d}) R {np.mean(sd['right']) if sd['right'] else float('nan'):5.1f} (n {len(sd['right']):2d}) "
                    f"-> {a0.outcome.value} {a0.model_score}")
            if sw is None or not feats:
                print(line + " | 7 days: too few stances, unchanged")
                continue
            f1 = {**feats, **{k: v for k, v in sw.items() if not k.startswith("_")}}
            a1 = assess_values({**f1, "age": age}, n, paths, e.age, unit="day")
            print(line + f" | 7 days: L {sw['_left']:5.1f} R {sw['_right']:5.1f} (n {sw['_n'][0]}/{sw['_n'][1]}) "
                         f"stance ratio {sw['stance_time_symmetry_ratio']:.3f} -> {a1.outcome.value} {a1.model_score}")


if __name__ == "__main__":
    main()
