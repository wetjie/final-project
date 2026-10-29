"""docs/stability-protocol.md §4: posture features per clip, candidates A (rules) and B (logistic regression).

    python training/evaluation/fall_v3.py dev    # leave-one-subject-out on the 10 CAUCAFall subjects, picks A or B
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from fall_check import CACHE, RESULTS, clips  # noqa: E402
from gait_engine.stability import BODY, MEDIAN_FRAMES, _median  # noqa: E402

FEATURES = ["aspect", "head_hip", "height", "hip_drop", "drop_speed", "lost_after_drop"]
HOLD_S, SPEED_S, LOST_S, LOST_END_S = 1.0, 0.5, 1.0, 0.5
GRID = {"a": np.round(np.arange(1.0, 1.61, 0.1), 2), "b": np.round(np.arange(-0.3, -0.81, -0.1), 2),
        "c": np.round(np.arange(0.4, 0.81, 0.1), 2), "d": np.round(np.arange(0.2, 0.61, 0.1), 2),
        "e": np.append(np.round(np.arange(0.2, 0.61, 0.1), 2), np.inf)}


def held(x: np.ndarray, posed: np.ndarray, k: int, worst) -> float:
    """Best value that holds for every posed frame of some k-frame window (>= half posed).
    worst=np.nanmin gives the highest value held throughout (max over windows of the window minimum)."""
    best = np.nan
    for i in range(len(x) - k + 1):
        win = slice(i, i + k)
        if posed[win].sum() < k / 2:
            continue
        v = worst(x[win])
        if np.isnan(best) or (worst is np.nanmin and v > best) or (worst is np.nanmax and v < best):
            best = v
    return float(best)


def clip_features(lm: np.ndarray, ts_ms: np.ndarray, width: int, height: int, fps: float) -> dict | None:
    n = len(lm)
    t = ts_ms / 1000
    nose, hip, ext, wid = (np.full(n, np.nan) for _ in range(4))
    for i in range(n):
        if not np.isnan(lm[i]).all():
            y, x = lm[i, :, 1] * height, lm[i, :, 0] * width
            nose[i], hip[i] = y[0], y[[23, 24]].mean()
            ext[i], wid[i] = np.ptp(y[BODY]), np.ptp(x[BODY])
    raw_posed = ~np.isnan(hip)
    nose, hip, ext, wid = (_median(v, MEDIAN_FRAMES) for v in (nose, hip, ext, wid))
    posed = ~np.isnan(hip) & (ext > 0)
    if posed.sum() < 3:
        return None
    standing = float(np.nanpercentile(ext, 90))
    up = posed & (ext >= 0.9 * standing)
    hip_stand = float(np.nanmedian(hip[up])) if up.any() else float(np.nanmin(hip))
    aspect = np.where(posed, wid / np.where(ext > 0, ext, np.nan), np.nan)
    head_hip = (hip - nose) / standing
    rel_height = ext / standing
    drop = (hip - hip_stand) / standing          # image y grows downwards: positive = hips lower
    k = max(1, int(round(HOLD_S * fps)))
    f = {"aspect": held(aspect, posed, k, np.nanmin),
         "head_hip": held(head_hip, posed, k, np.nanmax),
         "height": held(rel_height, posed, k, np.nanmax),
         "hip_drop": held(drop, posed, k, np.nanmin)}
    ks = max(1, int(round(SPEED_S * fps)))
    speeds = [(drop[i + ks] - drop[i]) / (t[i + ks] - t[i]) for i in range(n - ks)
              if posed[i] and posed[i + ks] and t[i + ks] > t[i]]
    f["drop_speed"] = float(max(speeds)) if speeds else np.nan
    # (2) pose lost after a drop: the raw pose (before the median filter) is gone for >= 1 s, or to the end (>= 0.5 s)
    lost = 0.0
    i = 0
    while i < n:
        if raw_posed[i]:
            i += 1
            continue
        j = i
        while j < n and not raw_posed[j]:
            j += 1
        gap = (t[j] if j < n else t[-1] + 1 / fps) - t[i]
        prev = np.flatnonzero(posed[:i])
        if prev.size and (gap >= LOST_S or (j == n and gap >= LOST_END_S)) and not np.isnan(drop[prev[-1]]):
            lost = max(lost, float(drop[prev[-1]]))
        i = j
    f["lost_after_drop"] = lost
    return f


def load_dev() -> list[dict]:
    rows = []
    for c in clips():
        p = CACHE / f"{c['key']}.npz"
        if not p.exists():
            continue
        d = np.load(p, allow_pickle=False)
        f = clip_features(d["landmarks"], d["timestamps_ms"], int(d["width"]), int(d["height"]), float(d["fps"]))
        rows.append({"key": c["key"], "subject": c["subject"], "fall": c["fall"], "features": f})
    return rows


def rates(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    return float(p[y].mean()), float((~p[~y]).mean())


# --- candidate A -----------------------------------------------------------------------------------------
def rule_predict(X: np.ndarray, th: dict) -> np.ndarray:
    a, hh, h, dr, _, lost = (X[:, i] for i in range(6))
    with np.errstate(invalid="ignore"):
        return ((a >= th["a"]) | (hh <= th["b"]) | ((h <= th["c"]) & (dr >= th["d"])) | (lost >= th["e"])) & ~np.isnan(a)


def fit_rules(X: np.ndarray, y: np.ndarray) -> dict:
    with np.errstate(invalid="ignore"):
        A = {v: X[:, 0] >= v for v in GRID["a"]}
        B = {v: X[:, 1] <= v for v in GRID["b"]}
        C = {v: X[:, 2] <= v for v in GRID["c"]}
        D = {v: X[:, 3] >= v for v in GRID["d"]}
        E = {v: X[:, 5] >= v for v in GRID["e"]}
    ok = ~np.isnan(X[:, 0])
    best, best_key = None, None
    for a, b, c, d, e in itertools.product(GRID["a"], GRID["b"], GRID["c"], GRID["d"], GRID["e"]):
        p = (A[a] | B[b] | (C[c] & D[d]) | E[e]) & ok
        s, sp = rates(y, p)
        key = (min(s, sp), (s + sp) / 2)
        if best_key is None or key > best_key:
            best_key, best = key, {"a": a, "b": b, "c": c, "d": d, "e": e}
    return {k: float(v) for k, v in best.items()}


# --- candidate B -----------------------------------------------------------------------------------------
def fit_logreg(X: np.ndarray, y: np.ndarray):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    fill = np.nanmedian(X[~y], axis=0)
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000))
    model.fit(np.where(np.isnan(X), fill, X), y)
    return model, fill


def logreg_predict(fitted, X: np.ndarray) -> np.ndarray:
    model, fill = fitted
    return (model.predict_proba(np.where(np.isnan(X), fill, X))[:, 1] >= 0.5) & ~np.isnan(X[:, 0])


def matrix(rows) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    X = np.array([[np.nan] * 6 if r["features"] is None else [r["features"][k] for k in FEATURES] for r in rows])
    return X, np.array([r["fall"] for r in rows]), np.array([r["subject"] for r in rows])


def dev():
    rows = load_dev()
    X, y, subj = matrix(rows)
    pred = {"A": np.zeros(len(y), bool), "B": np.zeros(len(y), bool)}
    folds = []
    for s in sorted(set(subj)):
        tr, te = subj != s, subj == s
        th = fit_rules(X[tr], y[tr])
        pred["A"][te] = rule_predict(X[te], th)
        pred["B"][te] = logreg_predict(fit_logreg(X[tr], y[tr]), X[te])
        folds.append({"subject": int(s), "rules": th})
    rep = {"clips": len(y), "falls": int(y.sum()), "candidates": {}}
    for name, p in pred.items():
        s, sp = rates(y, p)
        rep["candidates"][name] = {"sensitivity": round(s, 3), "specificity": round(sp, 3),
                                   "min": round(min(s, sp), 3), "balanced": round((s + sp) / 2, 3),
                                   "missed": [r["key"] for r, yy, pp in zip(rows, y, p) if yy and not pp],
                                   "false_alarms": [r["key"] for r, yy, pp in zip(rows, y, p) if not yy and pp]}
    c = rep["candidates"]
    rep["chosen"] = max(c, key=lambda k: (c[k]["min"], c[k]["balanced"]))
    rep["folds"] = folds
    rep["rows"] = [{**r, "features": None if r["features"] is None else {k: round(v, 3) for k, v in r["features"].items()}}
                   for r in rows]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "fall_v3_dev.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for name, v in c.items():
        print(name, {k: v[k] for k in ("sensitivity", "specificity", "min", "balanced")})
        print("   missed:", v["missed"])
        print("   false alarms:", v["false_alarms"])
    print("chosen:", rep["chosen"])
    print("fold thresholds (A):", [f["rules"] for f in folds])


if __name__ == "__main__":
    {"dev": dev}[sys.argv[1]]()
