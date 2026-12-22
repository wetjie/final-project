"""Stage the Azure Function app in a folder for `func azure functionapp publish --build remote`
(docs/azure-functions.md).

Contents: function_app.py, host.json, requirements.txt (backend + gait engine + azure-functions), backend/app,
gait_engine/gait_engine, the MediaPipe pose model (Apache-2.0) and the trained day models from training/models
(git-ignored; model cards included), and lib/ (shared libraries MediaPipe needs, if GAITSAFE_FUNC_LIBS points to them).
Never included: .env, backend/instance/, uploads, recordings, secrets.

    python functions/build_package.py <out_dir>
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "functions"
MODELS_DIR = Path(os.environ.get("GAITSAFE_MODELS", ROOT / "training" / "models"))
MODELS = ["gait_rf_v2.joblib", "gait_rf_v2.card.json", "gait_rf_v2_noage.joblib", "gait_rf_v2_noage.card.json",
          "stance_cadence_norms.json"]
POSE_MODEL = ROOT / "gait_engine" / "models" / "pose_landmarker_heavy.task"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "instance", "tests", ".env")


def main() -> None:
    out = Path(sys.argv[1])
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in ("function_app.py", "host.json"):
        shutil.copy2(HERE / name, out / name)
    reqs = [l for f in ("backend/requirements.txt", "gait_engine/requirements.txt")
            for l in (ROOT / f).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    reqs = [l for l in reqs if not l.startswith(("gunicorn", "waitress"))] + ["azure-functions==1.26.0"]
    (out / "requirements.txt").write_text("\n".join(reqs) + "\n", encoding="utf-8")
    shutil.copytree(ROOT / "backend" / "app", out / "backend" / "app", ignore=IGNORE)
    shutil.copytree(ROOT / "gait_engine" / "gait_engine", out / "gait_engine" / "gait_engine", ignore=IGNORE)
    (out / "gait_engine" / "models").mkdir()
    shutil.copy2(POSE_MODEL, out / "gait_engine" / "models" / POSE_MODEL.name)
    (out / "training" / "models").mkdir(parents=True)
    for m in MODELS:
        shutil.copy2(MODELS_DIR / m, out / "training" / "models" / m)
    libs = os.environ.get("GAITSAFE_FUNC_LIBS")
    if libs:
        shutil.copytree(libs, out / "lib")
    files = [p for p in out.rglob("*") if p.is_file()]
    assert not any(p.name == ".env" or "instance" in p.parts for p in files), "secret or instance file in package"
    size = sum(p.stat().st_size for p in files) / 1e6
    print(f"{out}: {len(files)} files, {size:.1f} MB; lib {'yes' if libs else 'no'}")


if __name__ == "__main__":
    main()
