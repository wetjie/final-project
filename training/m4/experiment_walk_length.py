"""How does gait_rf_v2 behave on SHORT walks? (sensitivity analysis, 25 Oct 2026)

The model was trained (VC + SM) and externally tested (Voisard) on features pooled over all of a
person's walkway trials. In the home corridor one walk is a single straight pass of a few strides,
and the backend only assesses walks with >= 10 cycles, so short walks are never assessed.

This script scores the FROZEN v2 model on Voisard walks grouped three ways:
  1. all passes pooled (reproduces the published external result: a sanity check)
  2. one straight pass (one side of the U-turn) on its own (median 12 strides: longer than a corridor walk)
  3. "short": each pass cut to its first k strides, like one short corridor walk
  4. "short_pooled": passes cut to 5 strides, pooled in order until >= k strides, like a day of
     short corridor walks
each with and without real front-view camera errors (GPJATK test, as in evaluate_external.py).

Voisard was the external test and was used once (23 Oct). This reuses it, so the numbers are a
SENSITIVITY ANALYSIS, not a new independent test. Nothing here changes or retrains the model.

    python training/m4/experiment_walk_length.py   -> training/reports/walk_length_voisard.json
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import TrialCycles, participant_features, trial_cycles  # noqa: E402
from train_v2 import add_noise, camera_errors, rates  # noqa: E402

DATA = HERE.parent / "data" / "voisard"
MODEL = HERE.parent / "models" / "gait_rf_v2.joblib"
OUT = HERE.parent / "reports" / "walk_length_voisard.json"
SEED = 20261025
NOISE_RUNS = 50


def passes(meta: dict) -> list[dict]:
    """The straight passes of one trial (before and after the U-turn), as event dicts."""
    fs = float(meta.get("freq") or 100.0)
    u0, u1 = (meta.get("uturnBoundaries") or [None, None])[:2]
    ev = {"left": {"strike": [], "off": []}, "right": {"strike": [], "off": []}}
    for side, key in (("left", "leftGaitEvents"), ("right", "rightGaitEvents")):
        for to, hs in meta.get(key) or []:
            ev[side]["off"].append(to / fs)
            ev[side]["strike"].append(hs / fs)
    if u0 is None:
        return [ev]
    return [{s: {k: [t for t in v if keep(t)] for k, v in d.items()} for s, d in ev.items()}
            for keep in (lambda t: t < u0 / fs, lambda t: t > u1 / fs)]


def truncate(ev: dict, k: int) -> TrialCycles | None:
    """The first part of a pass that contains exactly k strides (a short walk); None if the pass is shorter."""
    strikes = sorted(t for d in ev.values() for t in d["strike"])
    for end in strikes:
        cut = {s: {kk: [t for t in v if t <= end + 1e-9] for kk, v in d.items()} for s, d in ev.items()}
        tc = trial_cycles(cut)
        if len(tc.strides) >= k:
            return tc
    return None


def load():
    """participant -> (stroke 0/1, age, [passes in recording order]); first session, CVA and healthy only."""
    people = defaultdict(lambda: [None, None, []])
    for f in sorted(DATA.rglob("*_meta.json")):
        meta = json.loads(f.read_text(encoding="utf-8"))
        if int(meta.get("session", 1)) != 1:
            continue
        cohort = meta.get("pathologyKey") or ("HS" if meta.get("group") == "healthy" else meta.get("group"))
        if cohort not in ("CVA", "HS"):
            continue
        p = people[meta["subject"]]
        p[0], p[1] = int(cohort == "CVA"), meta.get("age")
        p[2].extend(passes(meta))
    return {k: v for k, v in people.items() if v[1] is not None}


SHORT_WALK = 5   # strides in one short corridor walk (the GPJATK replays through the camera path gave 5)


def units(people, mode: str, k: int):
    """Assessment units: (participant, stroke, features).
    mode = pass | pooled | all (whole passes), short (one pass cut to k strides),
    short_pooled (passes cut to SHORT_WALK strides, pooled in order until >= k strides)."""
    out = []
    for pid, (stroke, age, evs) in people.items():
        if mode == "short":
            ps = [t for t in (truncate(e, k) for e in evs) if t is not None]
        elif mode == "short_pooled":
            ps = [t for t in (truncate(e, SHORT_WALK) for e in evs) if t is not None]
        else:
            ps = [trial_cycles(e) for e in evs]
        groups = []
        if mode in ("pass", "short"):
            groups = [[p] for p in ps]
        elif mode in ("pooled", "short_pooled"):
            cur = []
            for p in ps:
                cur.append(p)
                if sum(len(x.strides) for x in cur) >= k:
                    groups.append(cur)
                    cur = []
        else:
            groups = [ps]
        for g in groups:
            if sum(len(x.strides) for x in g) < k:
                continue
            f = participant_features(g)
            if f is not None:
                out.append((pid, stroke, {**f, "age": float(age)}))
    return out


def score(rows, bundle, noise=None, rng=None):
    names = bundle["features"]
    keep = [r for r in rows if all(r[2].get(n) is not None for n in names)]
    X = np.array([[r[2][n] for n in names] for r in keep], float)
    y = np.array([r[1] for r in keep], int)
    pid = np.array([r[0] for r in keep])
    if noise is not None:
        X = add_noise(X, names, noise, rng)
    s = bundle["model"].predict_proba(X)[:, 1]
    r = rates(y, s, bundle["threshold"])
    # per person: share of their units flagged, averaged (so people with many walks don't dominate)
    flag = s >= bundle["threshold"]
    per = defaultdict(list)
    for p, yy, fl in zip(pid, y, flag):
        per[(p, yy)].append(fl)
    r["person_sensitivity"] = float(np.mean([np.mean(v) for (p, yy), v in per.items() if yy == 1]))
    r["person_specificity"] = float(1 - np.mean([np.mean(v) for (p, yy), v in per.items() if yy == 0]))
    # a person's walks in this data stand in for one day of walks: share of healthy people with at least one
    # flag (with once-per-day alerts, this is how often a healthy person would get a flag alert that day)
    r["healthy_any_flag"] = float(np.mean([np.any(v) for (p, yy), v in per.items() if yy == 0]))
    r["stroke_any_flag"] = float(np.mean([np.any(v) for (p, yy), v in per.items() if yy == 1]))
    r["units_per_person"] = float(np.mean([len(v) for v in per.values()]))
    r["units"], r["people"] = int(len(y)), int(len(per))
    return r


def main():
    import joblib
    bundle = joblib.load(MODEL)
    people = load()
    n_passes = [len(trial_cycles(e).strides) for _, _, evs in people.values() for e in evs]
    front = camera_errors("test", "front", bundle["features"])
    rng = np.random.default_rng(SEED)
    report = {
        "note": "Sensitivity analysis on Voisard (external test data, used before): NOT a new independent test.",
        "people": {"stroke": sum(v[0] for v in people.values()), "healthy": sum(1 - v[0] for v in people.values())},
        "strides_per_pass": {"median": float(np.median(n_passes)), "p10": float(np.percentile(n_passes, 10)),
                             "p90": float(np.percentile(n_passes, 90))},
        "results": [],
    }
    print(f"people {report['people']}, strides per straight pass {report['strides_per_pass']}")
    cases = ([("all", 0), ("pass", 0)] + [("short", k) for k in (3, 4, 5, 6, 8, 10)]
             + [("short_pooled", k) for k in (10, 15, 20)])
    for mode, k in cases:
        rows = units(people, mode, k)
        clean = score(rows, bundle)
        noisy = [score(rows, bundle, front, rng) for _ in range(NOISE_RUNS)]
        avg = {m: float(np.mean([x[m] for x in noisy]))
               for m in ("sensitivity", "specificity", "balanced_accuracy", "healthy_any_flag", "stroke_any_flag")}
        total_passes = sum(len(v[2]) for v in people.values()) if mode in ("pass", "short") else None
        res = {"mode": mode, "min_strides": k, **{m: round(clean[m], 3) for m in clean if isinstance(clean[m], float)},
               "units": clean["units"], "people_covered": clean["people"],
               "coverage_of_passes": None if total_passes is None else round(clean["units"] / total_passes, 3),
               "front_camera_errors": {m: round(v, 3) for m, v in avg.items()}}
        report["results"].append(res)
        print(f"{mode:6s} k={k:2d}  units {clean['units']:4d}  people {clean['people']:3d}  "
              f"sens {clean['sensitivity']:.3f} spec {clean['specificity']:.3f} bal {clean['balanced_accuracy']:.3f}  "
              f"| per-person spec {clean['person_specificity']:.3f}  "
              f"| front noise: sens {avg['sensitivity']:.3f} spec {avg['specificity']:.3f} bal {avg['balanced_accuracy']:.3f}"
              + ("" if total_passes is None else f"  | coverage {clean['units'] / total_passes:.2f}"))
        print(f"{'':14s} units/person {clean['units_per_person']:.1f}  healthy with >=1 flag {clean['healthy_any_flag']:.2f} "
              f"(front noise {avg['healthy_any_flag']:.2f})  stroke with >=1 flag {clean['stroke_any_flag']:.2f} "
              f"(front noise {avg['stroke_any_flag']:.2f})")
    OUT.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("->", OUT)


if __name__ == "__main__":
    main()
