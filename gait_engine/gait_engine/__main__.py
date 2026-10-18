"""Analyse a recording from the command line and print the GaitResult as JSON.

    python -m gait_engine path\\to\\clip.mp4
    python -m gait_engine path\\to\\frames_folder --fps 20
    python -m gait_engine path\\to\\clip.mp4 --origin simulated
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import EngineConfig
from .pipeline import analyse
from .schemas import DataOrigin
from .video_input import open_image_folder, open_video


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gait_engine", description="Analyse a walking recording.")
    parser.add_argument("path", type=Path, help="video file, or folder of numbered frames")
    parser.add_argument("--fps", type=float, help="frame rate of a frame folder")
    parser.add_argument("--origin", choices=[o.value for o in DataOrigin], default=DataOrigin.LOCAL_VIDEO.value,
                        help="where the recording came from (default: local_video)")
    args = parser.parse_args(argv)

    config = EngineConfig.from_env()
    if args.path.is_dir():
        if not args.fps:
            parser.error("--fps is required for a frame folder")
        opener = lambda: open_image_folder(args.path, args.fps, config.limits)  # noqa: E731
    else:
        opener = lambda: open_video(args.path, config.limits)  # noqa: E731

    result = analyse(opener, DataOrigin(args.origin), config)
    print(json.dumps(result.to_dict(), indent=2))
    return 0 if result.quality.passed else 1


if __name__ == "__main__":
    sys.exit(main())
