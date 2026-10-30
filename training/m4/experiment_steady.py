"""docs/m4-daily-protocol.md "Steady strides at home": freeze the median band m, then E1 on Voisard.

    python training/m4/experiment_steady.py band   -> training/reports/steady_band.json (frozen once)
    python training/m4/experiment_steady.py e1     -> training/reports/steady_e1_voisard.json

E1 is a SENSITIVITY ANALYSIS (Voisard was the external test and has been used before). Days are built as in
experiment_walk_length.py mode short_pooled: each straight pass cut to its first 5 strides (one short corridor
walk), passes pooled in order until >= 10 strides. The filter is then applied per walk, through the same code
the backend uses (gait_engine.pooled); a day left with < 10 strides is not assessed (no flag).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))
from check_pooled_equivalence import strides_from  # noqa: E402
from experiment_walk_length import NOISE_RUNS, SEED, SHORT_WALK, load  # noqa: E402
from features import read_events, trial_cycles  # noqa: E402
from train_v2 import add_noise, camera_errors  # noqa: E402

from gait_engine.pooled import MAX_STRIDE_S, MIN_STRIDE_S, pooled_features  # noqa: E402

REPORTS = HERE.parent / "reports"
BAND = REPORTS / "steady_band.json"
VC = HERE.parent / "data" / "vancriekinge" / "138_HealthyPiG_10.05"
MODEL = HERE.parent / "models" / "gait_rf_v2.joblib"
MIN_DAY = 10


def freeze_band():
    if BAND.exists():
        print("already frozen:", json.loads(BAND.read_text()))
        return
    dev = []
    for folder in sorted(d for d in VC.glob("SUBJ*") if d.is_dir()):
        for f in sorted(p for p in folder.glob("*.c3d") if not p.stem.endswith("(0)")):
            d = [x[1] for x in trial_cycles(read_events(f)).strides]
            if len(d) >= 2:
                med = np.median(d)
                dev += [abs(x / med - 1) for x in d]
    m = float(np.percentile(dev, 99))
    out = {"band": round(m, 4), "strides": len(dev), "source": "Van Criekinge healthy walks, per-trial median",
           "frozen": "2026-10-28"}
    BAND.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(out)


def cut(ev: dict, k: int) -> dict | None:
    """The first part of a pass with exactly k strides (as experiment_walk_length.truncate), as events."""
    strikes = sorted(t for d in ev.values() for t in d["strike"])
    for end in strikes:
        c = {s: {kk: [t for t in v if t <= end + 1e-9] for kk, v in d.items()} for s, d in ev.items()}
        if len(trial_cycles(c).strides) >= k:
            return c
    return None


def days(people):
    """participant -> (stroke, age, [day = [walk = stride records]]), grouped as short_pooled k=10."""
    out = {}
    for pid, (stroke, age, evs) in people.items():
        walks = [w for w in (cut(e, SHORT_WALK) for e in evs) if w is not None]
        groups, cur, n = [], [], 0
        for w in walks:
            cur.append(strides_from(w)[0])
            n += len(trial_cycles(w).strides)
            if n >= MIN_DAY:
                groups.append(cur)
                cur, n = [], 0
        out[pid] = (stroke, age, groups)
    return out


def evaluate(dd, bundle, trim_ends, band, front, rng):
    names = bundle["features"]
    rows = []                                    # (pid, stroke, features or None)
    for pid, (stroke, age, groups) in dd.items():
        for g in groups:
            f = pooled_features(g, trim_ends, band)
            ok = f is not None and f["n_strides"] >= MIN_DAY and all(f.get(n) is not None for n in names if n != "age")
            rows.append((pid, stroke, {**f, "age": float(age)} if ok else None))
    people = {pid: s for pid, s, _ in rows}
    assessed = [r for r in rows if r[2] is not None]
    X = np.array([[r[2][n] for n in names] for r in assessed], float)

    def any_flag(flags):
        per = {}
        for (pid, s, _), fl in zip(assessed, flags):
            per[pid] = per.get(pid, False) or bool(fl)
        st = [per.get(p, False) for p, s in people.items() if s == 1]
        he = [per.get(p, False) for p, s in people.items() if s == 0]
        return float(np.mean(st)), float(np.mean(he))

    thr = bundle["threshold"]
    clean = any_flag(bundle["model"].predict_proba(X)[:, 1] >= thr) if len(X) else (0.0, 0.0)
    noisy = [any_flag(bundle["model"].predict_proba(add_noise(X, names, front, rng))[:, 1] >= thr)
             for _ in range(NOISE_RUNS)] if len(X) else [(0.0, 0.0)]
    covered = {r[0] for r in assessed}
    return {"days": len(rows), "days_assessed": len(assessed),
            "people_assessed": round(len(covered) / len(people), 3),
            "stroke_any_flag": round(float(np.mean([x[0] for x in noisy])), 3),
            "healthy_any_flag": round(float(np.mean([x[1] for x in noisy])), 3),
            "clean": {"stroke_any_flag": round(clean[0], 3), "healthy_any_flag": round(clean[1], 3)}}


def e1():
    import joblib
    band = json.loads(BAND.read_text())["band"]
    bundle = joblib.load(MODEL)
    dd = days(load())
    front = camera_errors("test", "front", bundle["features"])
    res = {}
    for name, trim, b in (("none", False, None), ("T", True, None), ("M", False, band), ("TM", True, band)):
        res[name] = evaluate(dd, bundle, trim, b, front, np.random.default_rng(SEED))
        print(name, res[name])
    base = res["none"]
    ok = {k: v for k, v in res.items() if k != "none"
          and v["stroke_any_flag"] >= base["stroke_any_flag"] - 0.05
          and v["healthy_any_flag"] <= base["healthy_any_flag"]
          and v["people_assessed"] >= 0.9 * base["people_assessed"]}
    order = {"T": 0, "M": 0, "TM": 1}
    chosen = min(ok, key=lambda k: (ok[k]["healthy_any_flag"], -ok[k]["stroke_any_flag"], order[k])) if ok else None
    out = {"note": "Sensitivity analysis on Voisard (used before): not an independent test.", "band": band,
           "results": res, "acceptable": sorted(ok), "chosen": chosen}
    (REPORTS / "steady_e1_voisard.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("acceptable:", sorted(ok), "chosen:", chosen)


if __name__ == "__main__":
    {"band": freeze_band, "e1": e1}[sys.argv[1]]()
