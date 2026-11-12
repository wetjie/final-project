"""docs/sway-anomaly-protocol.md, iterations 8 and 9 (pose plausibility): reference check on the cached walks.

Windows from the engine port (gait_engine.sway_anomaly) without the guards (= the frozen detector) and with them
(it8: trunk lean <= 0.5 torso lengths from the walk's median, torso within 25 % of its 5-frame median; it9: also
the raw torso / leg proportion at least 0.7 x the walk's own median). Reports:
(a) the live baseline of 12 Nov (60 most recent normal walks before that day) and the two 8 Nov pose-error walks,
(b) leave one day out over the normal walks up to 5 Nov (the real test's days),
(c) the 20 acted sway walks against all normal walks up to 5 Nov (the port check's threshold).
Every walk here has been seen: reference only. Needs the pose cache (cache_home_poses.py).

    python training/evaluation/sway_plausibility_check.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
DB = ROOT / "backend" / "instance" / "papa_go.db"
CACHE = ROOT / "training" / "data" / "home" / "pose_cache"
LOG = json.loads((ROOT / "backend" / "instance" / "sway_home_log.json").read_text(encoding="utf-8"))
GUARDS = {"off": {}, "it8": {"max_lean": 0.5, "max_torso_change": 0.25},
          "it9": {"max_lean": 0.5, "max_torso_change": 0.25, "min_own_proportion": 0.7}}
MYT = timezone(timedelta(hours=8))


def local_day(captured: str) -> str:
    return datetime.fromisoformat(captured).replace(tzinfo=timezone.utc).astimezone(MYT).date().isoformat()


def main() -> None:
    from gait_engine.config import EngineConfig
    from gait_engine.sway_anomaly import fit, threshold, walk_score, windows_from_arrays
    cfg = EngineConfig.from_env()
    acted = {**LOG["sway_walks"], **LOG.get("sway_round2", {})}
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = db.execute(
        "select s.id, s.captured_at, s.excluded_reason from monitoring_sessions s join gait_analyses a on "
        "a.session_id = s.id where s.elderly_id = ? and s.status = 'done' and a.view = 'front' and "
        "a.quality_passed = 1 order by s.captured_at", (LOG["profile"],)).fetchall()
    walks = []
    for sid, cap, excluded in rows:
        f = CACHE / f"{sid}.npz"
        if not f.exists():
            print(f"{sid[:8]} not cached, left out")
            continue
        if excluded is not None and sid not in acted:
            continue                                     # duplicates, side tests, other exclusions
        d = np.load(f)
        args = (d["t"], d["landmarks"], float(d["width"]), float(d["height"]), float(d["fps"]), cfg)
        walks.append({"id": sid, "captured": cap, "day": local_day(cap), "kind": acted.get(sid),
                      "w": {k: windows_from_arrays(*args, **g) for k, g in GUARDS.items()}})
    normal = [x for x in walks if x["kind"] is None and x["w"]["off"]]
    sway = [x for x in walks if x["kind"] is not None]
    out = {}
    for k in GUARDS:
        res = out[k] = {}
        # (a) live baseline of 12 Nov: earlier days, most recent 60 normal walks with windows
        base = [x for x in normal if x["day"] < "2026-11-12" and x["w"][k]][-60:]
        model = fit([x["w"][k] for x in base])
        res["a_limit"] = threshold([x["w"][k] for x in base])
        res["a_days"] = len({x["day"] for x in base})
        res["a_top"] = sorted(((walk_score(x["w"][k], fit([y["w"][k] for y in base if y is not x]))[0] or 0,
                                x["id"][:8], x["day"]) for x in base), reverse=True)[:4]
        # (b) leave one day out over the normal walks up to 5 Nov
        test = [x for x in normal if x["day"] <= "2026-11-05" and x["w"][k]]
        fa, scored = [], 0
        for day in sorted({x["day"] for x in test}):
            b = [x["w"][k] for x in test if x["day"] != day]
            thr, m = threshold(b), fit(b)
            for x in test:
                if x["day"] == day:
                    s = walk_score(x["w"][k], m)[0]
                    scored += s is not None
                    if s is not None and s > thr:
                        fa.append((x["id"][:8], day, round(s, 2), round(thr, 2)))
        res["b"] = {"walks": len(test), "scored": scored, "false_alarms": fa}
        # (c) acted walks against all normal walks up to 5 Nov
        b = [x["w"][k] for x in test]
        thr, m = threshold(b), fit(b)
        res["c_threshold"] = thr
        res["c"] = [(x["id"][:8], x["kind"], None if (s := walk_score(x["w"][k], m)[0]) is None else round(s, 2),
                     s is not None and s > thr) for x in sway]
    for k, r in out.items():
        print(f"== guards {k}")
        print(f"(a) 12 Nov live baseline: limit {r['a_limit']:.2f} over {r['a_days']} days; top leave-one-out "
              f"scores {[(round(s, 2), i, d) for s, i, d in r['a_top']]}")
        print(f"(b) leave one day out: {r['b']['walks']} walks, {r['b']['scored']} scored, false alarms "
              f"{len(r['b']['false_alarms'])} {r['b']['false_alarms']}")
        flagged = [x for x in r["c"] if x[3]]
        print(f"(c) acted walks: threshold {r['c_threshold']:.2f}, flagged {len(flagged)} of {len(r['c'])} "
              f"(weaving {sum(x[1] == 'weaving' for x in flagged)}, lurch {sum(x[1] == 'lurch' for x in flagged)})")
        print("    ", r["c"])
    (HERE / "results" / "sway_plausibility_check.json").write_text(json.dumps(out, indent=1, default=str),
                                                                   encoding="utf-8")


if __name__ == "__main__":
    main()
