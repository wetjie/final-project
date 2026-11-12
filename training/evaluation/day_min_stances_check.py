"""docs/home-baseline-protocol.md, nineteenth change: every stored real day of every profile and view, assessed with
the day's own stance features always (off) and only with at least 6 plausible stances per side (on). Reads the
database only; stores nothing.

    cd backend && python ../training/evaluation/day_min_stances_check.py
"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))
MIN = 6


def main() -> None:
    from app import create_app
    from app.daily import local_date
    from app.day_assessment import _sessions, assess_day, stance_counts
    from app.models import ElderlyUser, GaitStride, MonitoringSession
    from app.analysis import load_engine
    app = create_app()
    with app.app_context():
        load_engine()
        from gait_engine.schemas import StrideRecord
        app.config["DAY_STANCE_WINDOW_DAYS"] = 0
        changed, kept_ok, rows = [], 0, 0
        for el in ElderlyUser.query.order_by(ElderlyUser.full_name).all():
            days = sorted({local_date(s.captured_at) for s in MonitoringSession.query.filter_by(elderly_id=el.id)})
            for day in days:
                for view in ("front", "side"):
                    ss = _sessions(el.id, day, view, False).all()
                    if not ss:
                        continue
                    walks = [[StrideRecord(r.side, r.start_s, r.duration_s, r.stance_pct)
                              for r in GaitStride.query.filter_by(analysis_id=s.analysis.id).all()] for s in ss]
                    n = stance_counts(walks)
                    out = {}
                    for k, v in (("off", 0), ("on", MIN)):
                        app.config["DAY_MIN_STANCES_PER_SIDE"] = v
                        r = assess_day(el, day, view, False)
                        out[k] = (r["outcome"], None if r["model_score"] is None else round(r["model_score"], 3))
                    rows += 1
                    few = min(n.values()) < MIN
                    line = (f"{el.full_name[:34]:34s} {day} {view:5s} walks {len(ss):2d} stances L{n['left']:3d} "
                            f"R{n['right']:3d} off {out['off']} on {out['on']}")
                    if out["off"] != out["on"]:
                        changed.append((few, line))
                    elif not few:
                        kept_ok += 1
                    if few:
                        print("few  ", line)
        app.config["DAY_MIN_STANCES_PER_SIDE"] = 0
        print(f"\n{rows} real day/view rows; changed {len(changed)}; of them with fewer than {MIN} on a side "
              f"{sum(f for f, _ in changed)}; rows with enough stances unchanged {kept_ok}")
        for f, line in changed:
            print("CHANGED", "few" if f else "ENOUGH", line)


if __name__ == "__main__":
    main()
