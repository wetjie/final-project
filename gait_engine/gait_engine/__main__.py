"""Check a recording from the command line and print the quality report as JSON.

    python -m gait_engine path\\to\\clip.mp4
    python -m gait_engine path\\to\\frames_folder --fps 20
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .config import EngineConfig
from .pipeline import check_recording
from .video_input import open_image_folder, open_video


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m gait_engine", description="Check a walking recording (Milestone 2).")
    parser.add_argument("path", type=Path, help="video file, or folder of numbered frames")
    parser.add_argument("--fps", type=float, help="frame rate of a frame folder")
    parser.add_argument("--pivot", type=Path, help="also write the pose frames as myogait pivot JSON")
    args = parser.parse_args(argv)

    config = EngineConfig.from_env()
    if args.path.is_dir():
        if not args.fps:
            parser.error("--fps is required for a frame folder")
        opener = lambda: open_image_folder(args.path, args.fps, config.limits)  # noqa: E731
    else:
        opener = lambda: open_video(args.path, config.limits)  # noqa: E731

    result = check_recording(opener, config)
    report = asdict(result.quality)
    report["pose_coverage"] = round(result.quality.pose_coverage, 4)
    print(json.dumps(report, indent=2))
    if args.pivot and result.pose is not None:
        args.pivot.write_text(json.dumps(result.pose.to_myogait_pivot()), encoding="utf-8")
        print(f"Pose frames written to {args.pivot}", file=sys.stderr)
    return 0 if result.quality.passed else 1


if __name__ == "__main__":
    sys.exit(main())
