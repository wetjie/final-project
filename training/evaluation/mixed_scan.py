"""Which kept recordings hold both front-view and side-view walking? For each: the view decided for the whole
recording, seconds of front walking stretches (views.front_segments) and of stretches walked across the picture
(views.side_stretches, docs/livingroom-freewalk-protocol.md change 1). Reads only.

    python training/evaluation/mixed_scan.py [--workers 6]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "gait_engine"))
KEPT = ROOT / "backend" / "instance" / "kept_videos"
CACHES = [ROOT / "training" / "data" / "home" / "pose_cache_full" / "off",
          ROOT / "training" / "data" / "home" / "pose_cache_seg" / "off"]


def measure(seq, label: str) -> str:
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import measure_for_view
    from gait_engine.quality import assess
    from gait_engine.views import front_segments, side_stretches
    cfg = EngineConfig.from_env()
    fps = seq.source.fps or 1
    q = assess(seq, cfg.quality)
    front = sum(g.end - g.start for g in front_segments(seq, cfg.quality)) / fps
    side = side_stretches(seq, cfg.quality)
    side_s = sum(e - s for s, e in side) / fps
    strides = len(measure_for_view(seq, q.view, cfg).strides) if q.passed else 0
    return (f"{label[:36]:36s} {seq.source.duration_s or 0:5.1f} s  view {q.view or '-':5s} passed {q.passed!s:5s} "
            f"strides {strides:2d}  front {front:4.1f} s  side {side_s:4.1f} s in {len(side)} "
            f"{[(round(s / fps, 1), round(e / fps, 1)) for s, e in side]}")


def from_cache(path: str) -> str:
    from cache_tile_poses import load
    return measure(load(Path(path)), Path(path).parent.parent.name[11:] + "/" + Path(path).stem)


def from_video(path: str) -> str:
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    cfg = EngineConfig.from_env()
    seq = check_recording(lambda: open_video(path, cfg.limits), cfg).pose
    return measure(seq, Path(path).parent.name + "/" + Path(path).name) if seq is not None else f"{path}: unreadable"


def main() -> None:
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
    cached = [str(p) for c in CACHES for p in sorted(c.glob("*.npz")) if ".part" not in p.name]
    videos = [str(p) for p in sorted(KEPT.glob("viewer_2026-10-2[126]_*/*")) + sorted((KEPT / "freewalk").glob("*"))]
    with ProcessPoolExecutor(n) as ex:
        lines = list(ex.map(from_cache, cached)) + list(ex.map(from_video, videos))
    for line in lines:
        print(line)


if __name__ == "__main__":
    main()
