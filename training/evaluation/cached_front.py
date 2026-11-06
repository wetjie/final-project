"""Quality + measurement from the cached pose sequences (cache_tile_poses.py), for measurement-only changes.

    python training/evaluation/cached_front.py <id prefix> [--poses off|on] [--gait name=value,...]   # one recording, details
    python training/evaluation/cached_front.py --all [--gait name=value,...]                         # summary table
"""
from __future__ import annotations

import ast
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cache_tile_poses import OUT, load  # noqa: E402


def config(gait_arg: str | None):
    from gait_engine.config import EngineConfig
    base = EngineConfig.from_env()
    if not gait_arg:
        return base
    kv = {}
    for part in gait_arg.split(","):
        k, v = part.split("=", 1)
        kv[k] = ast.literal_eval(v)
    return replace(base, gait=replace(base.gait, **kv))


def run(path: Path, cfg, detail: bool = False):
    from gait_engine.pipeline import measure_for_view
    from gait_engine.quality import assess
    seq = load(path)
    q = assess(seq, cfg.quality)
    m = measure_for_view(seq, q.view, cfg) if q.passed else None
    if detail:
        fps = seq.source.fps
        print(path.parent.name, path.stem[:12], "passed", q.passed, "view", q.view, "fps", round(fps, 1))
        if m is not None:
            ev = m.events or {}
            print("  stretches", [(round(g["start"] / fps, 2), round(g["end"] / fps, 2), g["direction"]) for g in ev.get("segments", [])])
            print("  left hs", [round(e["time"], 2) for e in ev.get("left_hs", [])])
            print("  right hs", [round(e["time"], 2) for e in ev.get("right_hs", [])])
            print("  cross", ev.get("cross_check"))
            print("  strides", [(s.side[0], round(s.start_s, 2), round(s.duration_s, 2)) for s in m.strides])
            for w in m.warnings:
                print("  W", w)
    cad = None if m is None or "cadence" not in m.metrics else m.metrics["cadence"].value
    return q.passed, (len(m.strides) if m is not None else 0), cad


def main() -> None:
    gait = sys.argv[sys.argv.index("--gait") + 1] if "--gait" in sys.argv else None
    cfg = config(gait)
    if "--all" not in sys.argv:
        poses = sys.argv[sys.argv.index("--poses") + 1] if "--poses" in sys.argv else None
        for label in ([poses] if poses else ["off", "on"]):
            for p in sorted(x for x in (OUT / label).glob(sys.argv[1] + "*.npz") if ".part" not in x.name):
                run(p, cfg, detail=True)
        return
    base = config(None)
    for label in ("off", "on"):
        rows = []
        for p in sorted(x for x in (OUT / label).glob("*.npz") if ".part" not in x.name):
            rows.append((p.stem, run(p, base), run(p, cfg)))
        lost = [r for r in rows if r[2][1] < r[1][1]]
        print(f"poses {label}: {len(rows)} recordings; passed {sum(r[1][0] for r in rows)} -> {sum(r[2][0] for r in rows)}; "
              f"strides {sum(r[1][1] for r in rows)} -> {sum(r[2][1] for r in rows)}; fewer strides {len(lost)}")
        for stem, a, b in rows:
            if a[1] != b[1] or a[2] != b[2]:
                print(f"  {stem[:12]} strides {a[1]} -> {b[1]} cadence {a[2] and round(a[2], 1)} -> {b[2] and round(b[2], 1)}"
                      + ("  <-- fewer" if b[1] < a[1] else ""))


if __name__ == "__main__":
    main()
