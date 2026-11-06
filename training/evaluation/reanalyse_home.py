"""Analyse the sway-test recordings again with the current engine and replace their stored results.

Run from backend/ with the dev settings; it never sends an alert, and it keeps the uploaded frames:

    set ANALYSIS_MODE=sync& set FRAME_RETENTION_HOURS=8760& python ../training/evaluation/reanalyse_home.py [--workers 8]

Writes results/home_reanalysis.json: each recording and each day, before and after. Back up the database first.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
LOG = BACKEND / "instance" / "sway_home_log.json"


def snapshot(s) -> dict:
    a = s.analysis
    value = {m.name: m.value for m in a.metrics}
    return {"strides": len(a.strides), "sway_median": a.sway_median, "sway_peak": a.sway_peak,
            "sway_strides": a.sway_strides, "outcome": a.assessment.outcome if a.assessment else None,
            "score": a.assessment.model_score if a.assessment else None, "engine": a.engine_versions,
            "cadence": value.get("cadence"), "stride_time": value.get("stride_time"),
            "variability": value.get("stride_time_variability")}


def _analyse(job):
    from app.analysis import default_analyzer
    return default_analyzer(*job)


def main() -> None:
    from app import create_app
    from app.analysis import default_analyzer, store_result, subject_for
    from app.daily import local_date
    from app.day_assessment import assess_day, groups
    from app.extensions import db
    from app.models import DayAssessment, ElderlyUser, MonitoringSession

    log = json.loads(LOG.read_text(encoding="utf-8"))
    app = create_app()
    with app.app_context():
        elderly = db.session.get(ElderlyUser, log["profile"])
        sessions = (MonitoringSession.query.filter_by(elderly_id=elderly.id, status="done")
                    .order_by(MonitoringSession.captured_at, MonitoringSession.created_at).all())
        rows = []
        jobs = [(s.video.stored_path, s.origin, subject_for(s)) for s in sessions]
        n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 1
        if n > 1:       # analyse in parallel; results are stored one by one, in order, below
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(n) as ex:
                analysed = ex.map(_analyse, jobs)
                analysed = list(analysed)
        else:
            analysed = (_analyse(j) for j in jobs)
        for s, (result, info) in zip(sessions, analysed):
            before = snapshot(s)
            db.session.delete(s.analysis)
            db.session.flush()
            db.session.expire(s, ["analysis"])
            store_result(s, result, info)
            db.session.commit()
            db.session.expire(s)
            rows.append({"session": s.id, "day": local_date(s.captured_at).isoformat(),
                         "excluded": s.id in log["excluded"], "before": before, "after": snapshot(s)})
            print(s.id[:8], before["strides"], "->", rows[-1]["after"]["strides"], flush=True)
        days = []
        for day in sorted({local_date(s.captured_at) for s in sessions}):
            for view, sim in groups(elderly.id, day):
                new = assess_day(elderly, day, view, sim)
                stored = DayAssessment.query.filter_by(elderly_id=elderly.id, day=day, view=view, simulated=sim).first()
                was = None if stored is None else {"outcome": stored.outcome, "score": stored.model_score,
                                                   "strides": stored.strides, "reasons": stored.reasons}
                if stored is not None:      # the stored final result follows the new strides; no alert is sent
                    stored.walks, stored.strides, stored.method = new["walks"], new["strides"], new["method"]
                    stored.outcome, stored.reasons = new["outcome"], new["reasons"]
                    stored.model_version, stored.model_score = new["model_version"], new["model_score"]
                days.append({"before": was, "after": new})
            kept = {view for view, _ in groups(elderly.id, day)}
            for stored in DayAssessment.query.filter_by(elderly_id=elderly.id, day=day).all():
                if stored.view not in kept:     # every walk of that day/view is now excluded or failed
                    days.append({"before": {"outcome": stored.outcome, "score": stored.model_score,
                                            "strides": stored.strides, "reasons": stored.reasons},
                                 "after": {"date": day.isoformat(), "outcome": "removed: no counted walks",
                                           "model_score": None}})
                    db.session.delete(stored)
        db.session.commit()
    out = HERE / "results" / "home_reanalysis.json"
    out.write_text(json.dumps({"recordings": rows, "days": days}, indent=1, default=str), encoding="utf-8")
    print(json.dumps([{"day": d["after"]["date"], "before": d["before"] and d["before"]["outcome"],
                       "after": d["after"]["outcome"], "score": d["after"]["model_score"]} for d in days]))


if __name__ == "__main__":
    main()
