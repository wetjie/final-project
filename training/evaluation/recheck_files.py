"""Run kept video files through the current engine and print view, quality and timing (reads only).

    python training/evaluation/recheck_files.py <glob under backend/instance/kept_videos> [--workers 4]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from recheck_profile import ROOT, one  # noqa: E402


def main() -> None:
    files = sorted((ROOT / "backend" / "instance" / "kept_videos").glob(sys.argv[1]))
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    with ProcessPoolExecutor(n) as ex:
        for (sid, x), f in zip(ex.map(one, [(str(f), str(f), "local_video") for f in files]), files):
            print(f"{f.parent.name[7:17]} {f.name[:22]:22s} {x['view'] or '-':5s} passed {x['passed']} strides "
                  f"{x['strides']:2d} cadence {x['cadence']} stride {x['stride_time']} stance {x['stance']} "
                  f"step-sym {x['step_sym']} fps {x['fps']} {x['issues'] or ''}", flush=True)


if __name__ == "__main__":
    main()
