"""docs/sway-alert-protocol.md: the home test scored again with strides near turns left out of sway.

    python training/evaluation/home_sway_turns.py 1.0 1.5

Poses come from home_standing.py's cache. Stored results are not changed.
Writes results/home_sway_turns.json.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import home_standing as hs  # noqa: E402
from evaluate import load_pose  # noqa: E402
from gait_engine import quality  # noqa: E402
from gait_engine.config import EngineConfig  # noqa: E402
from gait_engine.pipeline import _front_segments, front_sway, measure_for_view  # noqa: E402

import sway_home_score as sws  # noqa: E402


def peaks(margin: float) -> dict[str, float | None]:
    base = EngineConfig.from_env()
    cfg = replace(base, gait=replace(base.gait, front_sway_turn_margin_s=margin))
    out = {}
    for s in hs.sessions():
        seq = load_pose(hs.npz_of(s))
        q = quality.assess(seq, cfg.quality)
        m = measure_for_view(seq, q.view, cfg)
        sway = front_sway(seq, q.view, cfg, m.strides, _front_segments(seq, q.view, cfg))
        out[s["session"]] = None if sway is None else sway.peak
    return out


def main() -> None:
    import os
    os.chdir(sws.BACKEND)
    sys.path.insert(0, str(sws.BACKEND))
    from wsgi import app
    log = json.loads(sws.LOG.read_text(encoding="utf-8"))
    result = {}
    with app.app_context():
        rows = sws.walks(log["profile"])
        for margin in [0.0, *[float(x) for x in sys.argv[1:]]]:
            p = peaks(margin)
            rep = sws.score(log, [{**r, "peak_sway": p.get(r["session"], r["peak_sway"])} for r in rows])
            used = [r for r in rep["rows"] if r["role"].startswith("normal") and "not used" not in r["role"]]
            values = sorted(r["peak_sway"] for r in used if r["peak_sway"] is not None)
            result[str(margin)] = {"false_alarms": rep["normal"]["false_alarms"], "scored": rep["normal"]["scored"],
                                   "unmeasured": rep["normal"]["unmeasured"], "highest": [round(v, 3) for v in values[-4:]],
                                   "alarms": [{"walk": r["session"][:8], "peak": round(r["peak_sway"], 3),
                                               "limit": r["rule"]["limit"]} for r in rep["rows"]
                                              if r.get("outcome") == "false alarm"]}
    (HERE / "results" / "home_sway_turns.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
