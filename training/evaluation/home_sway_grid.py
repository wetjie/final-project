"""docs/sway-alert-protocol.md: which strides to leave out of sway, compared on the counted normal walks.

    python training/evaluation/home_sway_grid.py

Each option = margin around turns (s) + strides left out at the start and end of a recording. Poses come
from home_standing.py's cache; stored results are not changed. Writes results/home_sway_grid.json.
These walks choose the option, so they cannot test it.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import home_standing as hs  # noqa: E402
from evaluate import load_pose  # noqa: E402
from gait_engine import quality  # noqa: E402
from gait_engine.config import EngineConfig  # noqa: E402
from gait_engine.frontal import reversal_times  # noqa: E402
from gait_engine.pipeline import _front_segments, measure_for_view  # noqa: E402
from gait_engine.stability import peak_sway, sway_ranges  # noqa: E402
from gait_engine.views import torso_lengths  # noqa: E402

import sway_home_score as sws  # noqa: E402

MARGINS = (0.0, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
ENDS = (0, 1, 2, 3)


def strides() -> dict[str, dict]:
    cfg = EngineConfig.from_env()
    out = {}
    for s in hs.sessions():
        seq = load_pose(hs.npz_of(s))
        q = quality.assess(seq, cfg.quality)
        m = measure_for_view(seq, q.view, cfg)
        segs = _front_segments(seq, q.view, cfg)
        rows = []
        for st in sorted(m.strides, key=lambda x: x.start_s):
            r = sway_ranges(seq, segs, [st])
            if r:
                rows.append((st.start_s, st.duration_s, r[0]))
        out[s["session"]] = {"turns": reversal_times(seq, torso_lengths(seq), cfg.gait.front_reversal_min_pass_s),
                             "strides": rows}
    return out


def peak(walk: dict, margin: float, ends: int) -> tuple[float | None, int]:
    rows = walk["strides"][ends:len(walk["strides"]) - ends] if ends else walk["strides"]
    kept = [r for a, d, r in rows if not any(a - margin <= x <= a + d + margin for x in walk["turns"])]
    return peak_sway(kept), len(kept)


def main() -> None:
    data = strides()
    os.chdir(sws.BACKEND)
    sys.path.insert(0, str(sws.BACKEND))
    from wsgi import app
    log = json.loads(sws.LOG.read_text(encoding="utf-8"))
    out = []
    with app.app_context():
        rows = sws.walks(log["profile"])
        for margin in MARGINS:
            for ends in ENDS:
                done = {k: peak(v, margin, ends) for k, v in data.items()}
                rep = sws.score(log, [{**r, "peak_sway": done[r["session"]][0] if r["session"] in done else r["peak_sway"]}
                                      for r in rows])
                used = [r for r in rep["rows"] if r["role"].startswith("normal") and "not used" not in r["role"]]
                out.append({"margin": margin, "ends": ends, "false_alarms": rep["normal"]["false_alarms"],
                            "scored": rep["normal"]["scored"], "unmeasured": sum(r["peak_sway"] is None for r in used),
                            "strides_kept": sum(done[r["session"]][1] for r in used if r["session"] in done),
                            "highest": round(max(r["peak_sway"] or 0 for r in used), 3),
                            "last_limit": next((r["rule"]["limit"] for r in reversed(rep["rows"]) if r.get("rule")), None),
                            "alarms": [r["session"][:8] for r in rep["rows"] if r.get("outcome") == "false alarm"]})
    (HERE / "results" / "home_sway_grid.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for r in out:
        print(r)


if __name__ == "__main__":
    main()
