"""docs/placement-protocol.md: living-room pilot recordings (a chair stood in the picture, the person walked close
to the camera). Runs the quality check and the front measurement with today's view decision and with
`retry_tiles` on (the three earlier still-object rules were removed after they failed; the head fallback is
on by default since engine 0.3.7).

    python training/evaluation/chair_check.py [--workers 2] [--mode retry_tiles|retry_detector|retry_segmenter]
                                              [--only webcam_ec40,webcam_9578]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
VIDEOS = sorted((ROOT / "backend" / "instance" / "kept_videos").glob("viewer_2026-10-28_*/*.webm"))


def one(path_mode: tuple[str, str]) -> dict:
    path = path_mode[0]
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording, measure_for_view
    from gait_engine.video_input import open_video
    row = {"file": Path(path).name}
    base = EngineConfig.from_env()
    import time
    mode = path_mode[1]
    for name, on in (("off", False), ("on", True)):
        cfg = replace(base, pose=replace(base.pose, **{m: on for m in mode.split(",")}))
        t0 = time.time()
        chk = check_recording(lambda: open_video(path, cfg.limits), cfg)
        q = chk.quality
        strides = len(measure_for_view(chk.pose, q.view, cfg).strides) if q.passed else 0
        row[name] = {"passed": q.passed, "view": q.view, "issues": [i.code for i in q.issues], "strides": strides,
                     "posed": q.frames_with_pose, "frames": q.frames_total, "seconds": round(time.time() - t0, 1)}
    return row


def main() -> None:
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 2
    with ProcessPoolExecutor(n) as ex:
        rows = []
        mode = sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv else "retry_tiles"
        only = tuple(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
        videos = [p for p in VIDEOS if only is None or p.stem.startswith(only)]
        for r in ex.map(one, [(str(p), mode) for p in videos]):
            rows.append(r)
            print(r["file"], r["off"]["passed"], r["off"]["strides"], r["off"]["posed"], "->", r["on"]["passed"],
                  r["on"]["strides"], r["on"]["posed"], r["on"]["issues"], f'{r["off"]["seconds"]}s -> {r["on"]["seconds"]}s',
                  flush=True)
    (HERE / "results" / f"chair_check_{mode.replace(',', '+')}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("passed", sum(r["off"]["passed"] for r in rows), "->", sum(r["on"]["passed"] for r in rows), "of", len(rows),
          "strides", sum(r["off"]["strides"] for r in rows), "->", sum(r["on"]["strides"] for r in rows))


if __name__ == "__main__":
    main()
