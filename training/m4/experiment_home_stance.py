"""docs/m4-v2-protocol.md, experiment: training with home stance coverage. Each training stride keeps its stance %
with probability HOME_STANCE (measured at home: 278 of 1040 front strides), several masked copies per row; compared
with v2-style training on lab-like and home-like (masked) test folds, internal grouped CV only (Voisard untouched);
then the owner's stored home days are scored with both final models. Features: v2-noage (the home profiles have no age).

    python training/m4/experiment_home_stance.py
"""
from __future__ import annotations

import json
import pickle
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from features import FEATURES_V2_NOAGE, participant_features, read_events, trial_cycles  # noqa: E402
import train_v2  # noqa: E402

HOME_STANCE = 278 / 1040
COPIES = 5
REPEATS = 3
CACHE = ROOT / "training" / "data" / "m4_trials_cache.pkl"
NAMES = FEATURES_V2_NOAGE
_errors = train_v2.camera_errors
train_v2.camera_errors = lambda split, view, names: {k: v for k, v in _errors(split, view, train_v2.FEATURES_V2).items()
                                                     if k in names}


def trials() -> list[tuple[str, int, list]]:
    """(participant group id, stroke, trials) per VC participant and SM participant-condition, cached."""
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    import build_dataset
    rows = [(pid, label, [trial_cycles(read_events(f)) for f in sorted(files)])
            for pid, label, files in build_dataset.participants()]
    sm = defaultdict(list)
    for f in sorted((ROOT / "training" / "data" / "schreiber").rglob("*.c3d")):
        m = re.match(r"(20\d{5})_(C\d)_\d+", f.stem)
        if m:
            sm[m.group(1), m.group(2)].append(trial_cycles(read_events(f)))
    rows += [(f"SM{pid}", 0, t) for (pid, _), t in sorted(sm.items())]
    CACHE.write_bytes(pickle.dumps(rows))
    return rows


def masked(ts, rng):
    out = []
    for t in ts:
        strides = [(s, d, p if p is not None and rng.random() < HOME_STANCE else None) for s, d, p in t.strides]
        out.append(type(t)(strides, t.steps, t.step_sides))
    return out


def row(ts):
    f = participant_features(ts)
    if f is None or any(f.get(k) is None for k in NAMES):
        return None
    return [f[k] for k in NAMES]


def main() -> None:
    from sklearn.model_selection import StratifiedGroupKFold
    data = [(g, y, ts) for g, y, ts in trials() if row(ts) is not None]
    groups = np.array([g for g, _, _ in data])
    y = np.array([lab for _, lab, _ in data])
    lab_X = np.array([row(ts) for _, _, ts in data], float)
    res = {k: [] for k in ("v2 lab", "v2 home-like", "masked lab", "masked home-like")}
    unassessable = []
    for rep in range(REPEATS):
        rng = np.random.default_rng(train_v2.SEED + rep)
        home_rows = [row(masked(ts, rng)) for _, _, ts in data]                  # one home-like copy per row
        ok_home = np.array([r is not None for r in home_rows])
        unassessable.append(float(1 - ok_home.mean()))
        home_X = np.array([r if r is not None else [np.nan] * len(NAMES) for r in home_rows], float)
        oof = {k: np.full(len(y), np.nan) for k in res}
        for tr, va in StratifiedGroupKFold(5, shuffle=True, random_state=train_v2.SEED + rep).split(lab_X, y, groups):
            Xa, ya = train_v2.augment(lab_X[tr], y[tr], NAMES, rng)
            v2 = train_v2.model().fit(Xa, ya)
            mx, my = [], []
            for i in tr:
                for _ in range(COPIES):
                    r = row(masked(data[i][2], rng))
                    if r is not None:
                        mx.append(r)
                        my.append(y[i])
            Xm, ym = train_v2.augment(np.array(mx, float), np.array(my), NAMES, rng)
            mm = train_v2.model().fit(Xm, ym)
            vh = va[ok_home[va]]
            oof["v2 lab"][va] = v2.predict_proba(lab_X[va])[:, 1]
            oof["masked lab"][va] = mm.predict_proba(lab_X[va])[:, 1]
            oof["v2 home-like"][vh] = v2.predict_proba(home_X[vh])[:, 1]
            oof["masked home-like"][vh] = mm.predict_proba(home_X[vh])[:, 1]
        for model_name in ("v2", "masked"):
            thr = train_v2.threshold_for_specificity(oof[f"{model_name} lab"], y)          # as v2: from lab OOF scores
            for cond in ("lab", "home-like"):
                s = oof[f"{model_name} {cond}"]
                m = ~np.isnan(s)
                res[f"{model_name} {cond}"].append(train_v2.rates(y[m], s[m], thr))
    print(f"rows {len(y)} ({int(y.sum())} stroke); home-like rows without stance on both sides (not assessable): "
          f"{100 * np.mean(unassessable):.0f} %; repeats {REPEATS}")
    summary = {}
    for k, runs in res.items():
        summary[k] = {m: round(float(np.mean([r[m] for r in runs])), 3) for m in runs[0]}
        print(f"{k:17s} AUC {summary[k]['auc']:.3f} sens {summary[k]['sensitivity']:.3f} "
              f"spec {summary[k]['specificity']:.3f} BA {summary[k]['balanced_accuracy']:.3f}")
    # final models on all rows, threshold from one OOF run each, for the home days
    rng = np.random.default_rng(train_v2.SEED)
    finals = {}
    for model_name in ("v2", "masked"):
        oof = np.zeros(len(y))
        for tr, va in StratifiedGroupKFold(5, shuffle=True, random_state=train_v2.SEED).split(lab_X, y, groups):
            if model_name == "v2":
                Xt, yt = train_v2.augment(lab_X[tr], y[tr], NAMES, rng)
            else:
                pairs = [(row(masked(data[i][2], rng)), y[i]) for i in tr for _ in range(COPIES)]
                pairs = [(r, l) for r, l in pairs if r is not None]
                Xt, yt = train_v2.augment(np.array([r for r, _ in pairs], float), np.array([l for _, l in pairs]), NAMES, rng)
            oof[va] = train_v2.model().fit(Xt, yt).predict_proba(lab_X[va])[:, 1]
        thr = train_v2.threshold_for_specificity(oof, y)
        if model_name == "v2":
            Xt, yt = train_v2.augment(lab_X, y, NAMES, rng)
        else:
            pairs = [(row(masked(ts, rng)), lab) for _, lab, ts in data for _ in range(COPIES)]
            pairs = [(r, l) for r, l in pairs if r is not None]
            Xt, yt = train_v2.augment(np.array([r for r, _ in pairs], float), np.array([l for _, l in pairs]), NAMES, rng)
        finals[model_name] = (train_v2.model().fit(Xt, yt), thr)
    summary["home_days"] = home_days(finals)
    (train_v2.REPORTS / "home_stance_internal.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")


def home_days(finals) -> list[dict]:
    sys.path.insert(0, str(ROOT / "backend"))
    from app import create_app
    from app.analysis import load_engine
    from app.daily import local_date
    from app.day_assessment import steady_variability
    from app.models import ElderlyUser, GaitAnalysis, GaitStride, MonitoringSession
    load_engine()
    from gait_engine.pooled import pooled_features
    from gait_engine.schemas import StrideRecord
    out = []
    with create_app().app_context():
        rows = (MonitoringSession.query.join(GaitAnalysis, GaitAnalysis.session_id == MonitoringSession.id)
                .filter(MonitoringSession.status == "done", MonitoringSession.origin != "simulated",
                        MonitoringSession.excluded_reason.is_(None), GaitAnalysis.quality_passed.is_(True),
                        GaitAnalysis.view.in_(("front", "side"))).all())
        groups, analyses = defaultdict(list), defaultdict(list)
        for s in rows:
            walk = [StrideRecord(r.side, r.start_s, r.duration_s, r.stance_pct)
                    for r in GaitStride.query.filter_by(analysis_id=s.analysis.id).all()]
            key = (s.elderly_id, local_date(s.captured_at), s.analysis.view)
            if walk:
                groups[key].append(walk)
            analyses[key].append(s.analysis)
        for key, walks in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1])):
            feats = pooled_features(walks) or {}
            sv = steady_variability(analyses[key]) if key[2] == "front" else None
            if sv is not None and feats:
                feats["stride_time_variability"] = sv["value"]
            n = int(feats.get("n_strides", 0))
            e = ElderlyUser.query.get(key[0])
            line = {"profile": e.full_name, "day": key[1].isoformat(), "view": key[2], "strides": n}
            x = None if n < 10 or any(feats.get(k) is None for k in NAMES) else np.array([[feats[k] for k in NAMES]])
            for name, (model, thr) in finals.items():
                p = None if x is None else float(model.predict_proba(x)[0, 1])
                line[name] = None if p is None else {"score": round(p, 3), "flag": p >= thr, "threshold": round(thr, 3)}
            out.append(line)
            fmt = lambda d: "not assessed" if d is None else f"{'FLAG' if d['flag'] else 'no flag'} {d['score']} (thr {d['threshold']})"   # noqa: E731
            print(f"{line['profile'][:30]:30s} {line['day']} {line['view']:5s} strides {n:3d} | v2-style {fmt(line['v2'])} | "
                  f"masked {fmt(line['masked'])}")
    return out


if __name__ == "__main__":
    main()
