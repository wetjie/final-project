"""Cache the home front recordings' pose sequences with `retry_segmenter` (thirteenth change) into
pose_cache_full/seg/; the ones without it are pose_cache_full/off/ (cache_tile_poses.py). Skips files that exist.

    python training/evaluation/cache_home_seg.py [--workers 4]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cache_tile_poses import OUT, items, save  # noqa: E402


def one(item) -> str:
    rid, kind, path = item
    target = OUT / "seg" / f"{rid}.npz"
    if target.exists():
        return f"{rid[:8]} already"
    from app.burst_format import parse
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_frame_burst
    base = EngineConfig.from_env()
    cfg = replace(base, pose=replace(base.pose, retry_segmenter=True))
    frames = []
    for chunk in sorted(Path(path).glob("chunk_*")):
        frames += parse(chunk.read_bytes(), 100000, 10 ** 7)
    save(check_recording(lambda: open_frame_burst(frames), cfg).pose, target)
    return f"{rid[:8]} cached"


def main() -> None:
    (OUT / "seg").mkdir(parents=True, exist_ok=True)
    todo = [x for x in items() if x[1] == "home"]
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    with ProcessPoolExecutor(n) as ex:
        for msg in ex.map(one, todo):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
