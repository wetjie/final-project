"""The gait model's walk-level assessment of kept video files with the current engine (reads only), and the two
views pooled like a day. Owner's question, 6 Nov 2026: does the side view make the model usable at home?

    cd backend && python ../training/evaluation/recheck_rf.py "viewer_2026-10-26_*/*"
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> None:
    from app import create_app
    from app.analysis import default_analyzer, load_engine
    from app.assessment import assess, assess_values
    load_engine()
    from gait_engine.pooled import pooled_features
    app = create_app()
    files = sorted((ROOT / "backend" / "instance" / "kept_videos").glob(sys.argv[1]))
    by_view = {}
    with app.app_context():
        paths = app.config.get("GAIT_MODEL_PATHS")
        for f in files:
            r, _ = default_analyzer(str(f), "local_video")
            a = assess(r, paths)
            by_view.setdefault(r.quality.view, []).append(list(r.strides))
            print(f"{f.name[:20]:20s} {r.quality.view or '-':5s} strides {len(r.strides):2d} -> {a.outcome.value} "
                  f"score {a.model_score} ({a.model_version}); {'; '.join(a.reasons[:3])}", flush=True)
        for view, walks in by_view.items():
            if view is None:
                continue
            feats = pooled_features(walks) or {}
            n = int(feats.get("n_strides", sum(map(len, walks))))
            a = assess_values({**feats, "age": None}, n, paths, None, unit="day")
            print(f"POOLED {view}: {len(walks)} walks, {n} strides -> {a.outcome.value} score {a.model_score}; "
                  f"{'; '.join(a.reasons[:3])}")


if __name__ == "__main__":
    main()
