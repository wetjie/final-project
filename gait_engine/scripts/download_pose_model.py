"""Download the MediaPipe PoseLandmarker model into gait_engine/models/.

The model file is Apache-2.0 (see THIRD_PARTY_NOTICES.md) and git-ignored.

    python scripts/download_pose_model.py            # heavy (default)
    python scripts/download_pose_model.py --variant full
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_{v}/float16/latest/pose_landmarker_{v}.task"
)
MODELS_DIR = Path(__file__).resolve().parents[1] / "models"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variant", choices=["lite", "full", "heavy"], default="heavy")
    parser.add_argument("--force", action="store_true", help="re-download even if the file exists")
    args = parser.parse_args()

    target = MODELS_DIR / f"pose_landmarker_{args.variant}.task"
    if target.exists() and not args.force:
        print(f"Already present: {target}")
    else:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        url = URL.format(v=args.variant)
        print(f"Downloading {url}")
        with tempfile.NamedTemporaryFile(dir=MODELS_DIR, delete=False) as tmp:
            with urllib.request.urlopen(url, timeout=300) as resp:
                shutil.copyfileobj(resp, tmp)
        Path(tmp.name).replace(target)

    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"{target.name}: {target.stat().st_size} bytes, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
