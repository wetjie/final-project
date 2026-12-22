"""Build the zip that is deployed to Azure App Service (docs: deploy/azure/README.md).

Contents: backend/, gait_engine/ (without models and tests), migrations/, deploy/azure/startup.sh, a root
requirements.txt for Oryx, and the trained day models from training/models (git-ignored; CC0 / CC BY 4.0 training
data, model cards included). Never included: .env, backend/instance/, uploads, recordings, secrets.

    python deploy/azure/build_package.py <out.zip>
"""
from __future__ import annotations

import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {"__pycache__", ".pytest_cache", "instance", "tests", "models", "clips", "fixtures"}
SKIP_FILES = {".env"}
# the trained models are git-ignored: taken from the development checkout unless GAITSAFE_MODELS says otherwise
MODELS_DIR = Path(os.environ.get("GAITSAFE_MODELS", ROOT / "training" / "models"))
MODELS = ["gait_rf_v2.joblib", "gait_rf_v2.card.json", "gait_rf_v2_noage.joblib", "gait_rf_v2_noage.card.json",
          "stance_cadence_norms.json"]


def add_tree(z: zipfile.ZipFile, folder: str) -> int:
    n = 0
    for p in sorted((ROOT / folder).rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_dir() or any(part in SKIP_DIRS for part in rel.parts) or p.name in SKIP_FILES or p.suffix == ".pyc":
            continue
        z.write(p, rel.as_posix())
        n += 1
    return n


def main() -> None:
    out = Path(sys.argv[1])
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        counts = {f: add_tree(z, f) for f in ("backend", "gait_engine", "migrations")}
        z.write(ROOT / "deploy/azure/startup.sh", "deploy/azure/startup.sh")
        z.writestr("requirements.txt", "-r backend/requirements.txt\n-r gait_engine/requirements.txt\n")
        for m in MODELS:
            z.write(MODELS_DIR / m, f"training/models/{m}")
    names = zipfile.ZipFile(out).namelist()
    assert not any(n.endswith(".env") or "/instance/" in n for n in names), "secret or instance file in package"
    print(f"{out}: {len(names)} files, {out.stat().st_size / 1e6:.1f} MB; {counts}; models {len(MODELS)}")


if __name__ == "__main__":
    main()
