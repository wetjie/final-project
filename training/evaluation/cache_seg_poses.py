"""Cache the pilots' pose sequences without and with `retry_segmenter` (seg_diag.OUT), in parallel.

    python training/evaluation/cache_seg_poses.py [--workers 6] [--only webcam_ec40,webcam_c05a]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from seg_diag import ROOT, poses  # noqa: E402


def one(stem: str) -> str:
    poses(stem)
    return stem


def main() -> None:
    videos = sorted((ROOT / "backend" / "instance" / "kept_videos").glob("viewer_2026-10-28_*/*.webm"))
    only = tuple(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
    stems = [p.stem for p in videos if only is None or p.stem.startswith(only)]
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
    with ProcessPoolExecutor(n) as ex:
        for s in ex.map(one, stems):
            print(s, "cached", flush=True)


if __name__ == "__main__":
    main()
