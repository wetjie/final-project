"""Re-run every stored recording of one profile through the current engine and print what it finds now, next to the
stored result. Reads only; the database is not changed.

    python training/evaluation/recheck_profile.py "Webcam test (owner, living room)" [--workers 4]
"""
from __future__ import annotations

import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))
DB = ROOT / "backend" / "instance" / "papa_go.db"


def one(item):
    sid, path, origin = item
    from app.analysis import default_analyzer
    if not path or not Path(path).exists():
        return sid, None
    r, _ = default_analyzer(path, origin)
    m = r.metrics
    val = lambda k: None if k not in m or m[k].value is None else round(m[k].value, 2)   # noqa: E731
    return sid, {"passed": r.quality.passed, "view": r.quality.view, "issues": [i.code for i in r.quality.issues],
                 "strides": len(r.strides), "cadence": val("cadence"), "stride_time": val("stride_time"),
                 "stance": (val("stance_pct_left"), val("stance_pct_right")),
                 "step_sym": val("step_time_symmetry_ratio"), "fps": round(r.quality.fps or 0, 1)}


def main() -> None:
    name = sys.argv[1]
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = c.execute(
        "select s.id, v.stored_path, s.origin, s.captured_at, a.view, a.quality_passed, a.cycles_detected, "
        "(select m.value from gait_metrics m where m.analysis_id = a.id and m.name = 'cadence') "
        "from monitoring_sessions s join elderly_users e on e.id = s.elderly_id "
        "left join gait_videos v on v.session_id = s.id left join gait_analyses a on a.session_id = s.id "
        "where e.full_name = ? order by s.captured_at", (name,)).fetchall()
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    with ProcessPoolExecutor(n) as ex:
        now = dict(ex.map(one, [(r[0], r[1], r[2]) for r in rows]))
    for sid, path, origin, at, view, passed, cycles, cad in rows:
        x = now[sid]
        was = f"stored: {view or '-'} passed {bool(passed)} cycles {cycles} cadence {cad and round(cad, 1)}"
        if x is None:
            print(f"{at[:16]} {sid[:8]} {was} | now: recording file missing")
            continue
        print(f"{at[:16]} {sid[:8]} {was} | now: {x['view'] or '-'} passed {x['passed']} strides {x['strides']} "
              f"cadence {x['cadence']} stride {x['stride_time']} stance {x['stance']} step-sym {x['step_sym']} "
              f"fps {x['fps']} {x['issues'] or ''}")


if __name__ == "__main__":
    main()
