"""docs/starting-rules-protocol.md, rule 2: a population sway baseline from the GPJATK development front-view walks
(healthy adults, lab), scored against the owner's home walks (false alarms) and acted sway walks (detection).
Writes training/evaluation/results/sway_population.json (the population windows, for the backend).

    cd backend && python ../training/evaluation/sway_population.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))
LOG = ROOT / "backend" / "instance" / "sway_home_log.json"
OUT = HERE / "results" / "sway_population.json"


def population() -> list[list[dict]]:
    from evaluate import CACHE, load_pose
    from gpjatk import sequences
    from gait_engine.config import EngineConfig
    from gait_engine.quality import assess
    from gait_engine.sway_anomaly import windows
    cfg = EngineConfig.from_env()
    dev = {s["id"] for s in sequences() if s["mocap"] and s["person"] % 2 == 1}
    walks = []
    for p in sorted(CACHE.glob("*.npz")):
        seq_id = p.stem.rsplit("_", 1)[0]
        if seq_id not in dev:
            continue
        seq = load_pose(p)
        q = assess(seq, cfg.quality)
        if q.passed and q.view == "front":
            walks.append(windows(seq, cfg))
    return walks


def main() -> None:
    from gait_engine.sway_anomaly import fit, threshold, walk_score
    pop = population()
    usable = [w for w in pop if w]
    model, limit = fit(usable), threshold(usable)
    OUT.write_text(json.dumps({"source": "GPJATK development front-view walks (pose_cache), frozen detector windows",
                               "walks": usable, "threshold": limit}), encoding="utf-8")
    print(f"population: {len(pop)} front walks, {len(usable)} with windows, {sum(map(len, usable))} windows; "
          f"threshold {limit:.2f}")
    from app import create_app
    from app.daily import local_date
    from app.models import GaitAnalysis, MonitoringSession
    log = json.loads(LOG.read_text(encoding="utf-8"))
    acted = {**log["sway_walks"], **log.get("sway_round2", {})}
    with create_app().app_context():
        rows = (MonitoringSession.query.join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
                .filter(MonitoringSession.elderly_id == log["profile"], GaitAnalysis.view == "front",
                        GaitAnalysis.quality_passed.is_(True)).order_by(MonitoringSession.captured_at).all())
        res = {"normal": [], "acted": []}
        for s in rows:
            if s.id in log["excluded"] or not s.analysis.sway_windows:
                continue
            score, _ = walk_score(s.analysis.sway_windows, model)
            kind = acted.get(s.id)
            res["acted" if kind else "normal"].append((local_date(s.captured_at).isoformat(), s.id[:8], kind, score))
    for group in ("normal", "acted"):
        scored = [r for r in res[group] if r[3] is not None]
        flagged = [r for r in scored if r[3] > limit]
        print(f"{group}: {len(res[group])} walks, {len(scored)} scored, {len(flagged)} flagged")
        for d, sid, kind, sc in (flagged if group == "normal" else res[group]):
            print(f"   {d} {sid} {kind or 'normal':7s} score {sc if sc is None else round(sc, 2)} "
                  f"{'FLAG' if sc is not None and sc > limit else ''}")


if __name__ == "__main__":
    main()
