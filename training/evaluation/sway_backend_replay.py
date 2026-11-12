"""docs/sway-anomaly-protocol.md, wiring: replay the backend's rule (app.alerts.sway_anomaly: earlier-day baseline,
excluded walks left out, 20-60 walks) on every front-view walk of the owner's test profile, as the system would
have scored it live. Reads the database only; sends nothing.

    cd backend && python ../training/evaluation/sway_backend_replay.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
LOG = BACKEND / "instance" / "sway_home_log.json"


def main() -> None:
    from app import create_app
    from app.alerts import sway_anomaly
    from app.daily import local_date
    from app.models import GaitAnalysis, MonitoringSession

    log = json.loads(LOG.read_text(encoding="utf-8"))
    acted = {**log["sway_walks"], **log.get("sway_round2", {})}
    app = create_app()
    with app.app_context():
        rows = (MonitoringSession.query.join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
                .filter(MonitoringSession.elderly_id == log["profile"], GaitAnalysis.view == "front",
                        GaitAnalysis.quality_passed.is_(True)).order_by(MonitoringSession.captured_at).all())
        out = {"normal": [0, 0, 0], "acted": [0, 0, 0]}          # scored, flagged, not scored
        for s in rows:
            if s.id in log["excluded"]:
                continue                                          # duplicate recordings
            kind = acted.get(s.id)
            b = sway_anomaly(s)
            group = "acted" if kind else "normal"
            if b["score"] is None:
                out[group][2] += 1
            else:
                out[group][0] += 1
                out[group][1] += b["changed"]
            if kind or b["changed"]:
                print(f"{local_date(s.captured_at)} {s.id[:8]} {kind or 'normal':7s} baseline {b['walks']:2d} walks "
                      f"score {b['score']} limit {b['limit']} -> {'FLAG' if b['changed'] else 'no'}")
        print(f"normal walks: {out['normal'][0]} scored, {out['normal'][1]} flagged, {out['normal'][2]} not scored "
              f"(fewer than 20 earlier-day walks or too few windows)")
        print(f"acted sway walks: {out['acted'][0]} scored, {out['acted'][1]} flagged, {out['acted'][2]} not scored")


if __name__ == "__main__":
    main()
