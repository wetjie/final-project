"""docs/home-baseline-protocol.md, steady strides for the day's model input: every stored real day and view, the gait
model's day result from all strides and from steady strides only (the first and last 2 strides of each run left
out). Reads the database only.

    cd backend && python ../training/evaluation/steady_day_check.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
MAX_STEP_S = 1.0
TRIM = 2


def runs(strides):
    """Strides sorted by start; a new run starts when two stride starts are more than MAX_STEP_S apart."""
    out, cur = [], []
    for s in sorted(strides, key=lambda s: s.start_s):
        if cur and s.start_s - cur[-1].start_s > MAX_STEP_S:
            out.append(cur)
            cur = []
        cur.append(s)
    return out + ([cur] if cur else [])


def steady(walk):
    return [s for r in runs(walk) for s in r[TRIM:len(r) - TRIM]]


def main() -> None:
    from app import create_app
    from app.analysis import load_engine
    from app.assessment import assess_values
    from app.daily import local_date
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
        from app.day_assessment import steady_variability
        groups, analyses = defaultdict(list), defaultdict(list)
        for s in rows:
            walk = [StrideRecord(r.side, r.start_s, r.duration_s, r.stance_pct)
                    for r in GaitStride.query.filter_by(analysis_id=s.analysis.id).all()]
            key = (s.elderly_id, local_date(s.captured_at), s.analysis.view)
            if walk:
                groups[key].append(walk)
            analyses[key].append(s.analysis)
        for (eid, day, view), walks in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1], x[0][2])):
            e = ElderlyUser.query.get(eid)
            out = []
            # as app.day_assessment.assess_day: front days take the engine's steady-stride variability
            sv = steady_variability(analyses[(eid, day, view)]) if view == "front" else None
            for label, ws in (("all", walks), ("steady", [steady(w) for w in walks])):
                ws = [w for w in ws if w]
                feats = pooled_features(ws) or {}
                if sv is not None and feats:
                    feats["stride_time_variability"] = sv["value"]
                n = int(feats.get("n_strides", sum(map(len, ws))))
                a = assess_values({**feats, "age": None if e.age is None else float(e.age)}, n, paths, e.age, unit="day")
                out.append(f"{label} {n:3d} strides {a.outcome.value:15s} {'' if a.model_score is None else round(a.model_score, 3)}")
            print(f"{e.full_name[:34]:34s} {day} {view:5s} walks {len(walks):2d} | {out[0]:42s} | {out[1]}")


if __name__ == "__main__":
    main()
