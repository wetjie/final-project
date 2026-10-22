"""Dev-set experiments (never the test set): compare variants of the gait algorithms
on the cached poses. Usage: python experiment.py side|front"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from evaluate import CACHE, evaluate_walk, load_pose  # noqa: E402
from gpjatk import sequences  # noqa: E402
from scoring import accuracy  # noqa: E402

TEMPORAL = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right")
REF_FILE = HERE / "results" / "dev_reference_cache.json"


@lru_cache(None)
def dev_walks():
    """Reference + baseline engine result for every cached dev walk (cached on disk)."""
    from gait_engine.config import EngineConfig
    cfg = EngineConfig.from_env()
    cache = json.loads(REF_FILE.read_text()) if REF_FILE.exists() else {}
    rows = []
    for s in sequences():
        if not s["mocap"] or s["person"] % 2 == 0:
            continue
        for cam in ("c1", "c2", "c3", "c4"):
            key = f"{s['id']}_{cam}"
            if not (CACHE / f"{key}.npz").exists():
                continue
            if key not in cache:
                cache[key] = evaluate_walk(s, cam, cfg)
            r = cache[key]
            if r and not r["ref_problems"]:
                rows.append(r)
    REF_FILE.parent.mkdir(exist_ok=True)
    REF_FILE.write_text(json.dumps(cache))
    return rows


def score(rows, est_key="est", views=None):
    out = {}
    sel = [r for r in rows if views is None or r["true_view"] in views]
    for name in TEMPORAL:
        pairs = [(r[est_key].get(name), r["ref"][name]) for r in sel if r["ref"].get(name) is not None]
        got = [(e, f) for e, f in pairs if e is not None]
        acc = [accuracy(e, f) for e, f in got]
        out[name] = (np.mean(acc) if acc else float("nan"), len(got) / len(pairs) if pairs else float("nan"),
                     np.mean([a >= 0.9 for a in acc]) if acc else float("nan"))
    return len(sel), out


def show(title, n, sc):
    print(f"{title}: {n} walks")
    for name, (acc, cov, w10) in sc.items():
        print(f"   {name:18s} acc {acc:.3f}  coverage {cov:.2f}  within10% {w10:.2f}")


def side_variant(r, **kw):
    """Side view: myogait's Zeni events, statistics from events.cycles_from_events."""
    from gait_engine.config import GaitSettings
    from gait_engine.events import cycles_from_events
    from gait_engine.gait import measure
    seq = load_pose(CACHE / f"{r['seq']}_{r['cam']}.npz")
    m = measure(seq, GaitSettings())
    ev = m.events or {}
    hs = {s: [e["time"] for e in ev.get(f"{s}_hs", [])] for s in ("left", "right")}
    to = {s: [e["time"] for e in ev.get(f"{s}_to", [])] for s in ("left", "right")}
    c = cycles_from_events(hs, to, min_step_s=kw.get("min_step", 0.3), max_step_s=kw.get("max_step", 1.0),
                           trim_steady_state=kw.get("trim", True), mad_k=kw.get("mad", 3.0))
    est = {}
    if len(c.strides) >= kw.get("min_strides", 2) and c.steps:
        est["step_time"] = float(np.mean(c.steps))
        est["cadence"] = 60 / est["step_time"]
        est["stride_time"] = float(np.mean([x[1] for x in c.strides]))
        for side in ("left", "right"):
            p = [x[2] for x in c.strides if x[0] == side and x[2] is not None and 35 <= x[2] <= 80]
            if p:
                est[f"stance_pct_{side}"] = float(np.mean(p))
    return est


def front_variant(r, mode="segments", **kw):
    """Front view: still-foot stances -> events -> events.cycles_from_events."""
    from dataclasses import replace
    from gait_engine.config import EngineConfig
    from gait_engine.events import cycles_from_events
    from gait_engine.frontal import detect_stances
    from gait_engine.views import WalkSegment, front_segments, in_frame_mask, runs, torso_lengths
    cfg = EngineConfig.from_env()
    s = cfg.gait
    if "speed_frac" in kw:
        s = replace(s, front_stance_speed_fraction=kw["speed_frac"])
    if "min_swing" in kw:
        s = replace(s, front_min_swing_s=kw["min_swing"])
    seq = load_pose(CACHE / f"{r['seq']}_{r['cam']}.npz")
    if mode == "segments":
        segs = front_segments(seq, cfg.quality)
    else:                                   # every in-frame run with a big enough body
        torso = torso_lengths(seq)
        h = seq.source.height or 1
        ok = in_frame_mask(seq) & (np.nan_to_num(torso) >= kw.get("min_torso_frac", 0.0) * h)
        segs = [WalkSegment(a, b, "towards") for a, b in runs(ok) if b - a >= 15]
    if not segs:
        return {}
    stances = detect_stances(seq, segs, s)
    hs = {sd: [st.start_s for st in stances if st.side == sd and not st.cut_start] for sd in ("left", "right")}
    to = {sd: [st.end_s for st in stances if st.side == sd and not st.cut_end] for sd in ("left", "right")}
    own = {(st.start_s, st.side): st.end_s for st in stances if not st.cut_start and not st.cut_end}
    c = cycles_from_events(hs, to, min_step_s=0.3, max_step_s=1.0, trim_steady_state=False,
                           own_to=own if kw.get("pair", True) else None)
    est = {}
    if len(c.strides) >= 1 and c.steps:
        est["step_time"] = float(np.mean(c.steps))
        est["cadence"] = 60 / est["step_time"]
        est["stride_time"] = float(np.mean([x[1] for x in c.strides]))
        for side in ("left", "right"):
            p = [x[2] for x in c.strides if x[0] == side and x[2] is not None and 35 <= x[2] <= 80]
            if p:
                est[f"stance_pct_{side}"] = float(np.mean(p))
    return est


def run_front():
    rows = dev_walks()
    views = {"front_towards", "front_away"}
    for v in (["front_towards"], ["front_away"]):
        n, sc = score(rows, views=set(v))
        show(f"baseline {v}", n, sc)
    variants = [("all", {"min_torso_frac": 0.08, "pair": False}), ("all", {"min_torso_frac": 0.08}),
                ("all", {"min_torso_frac": 0.08, "speed_frac": 0.4}), ("all", {"min_torso_frac": 0.08, "speed_frac": 0.5})]
    for mode, kw in variants:
        for r in rows:
            if r["true_view"] in views:
                r["est_v"] = front_variant(r, mode, **kw)
        for v in (["front_towards"], ["front_away"]):
            n, sc = score(rows, "est_v", set(v))
            show(f"{mode} {kw} {v}", n, sc)


def front_hybrid(r, hs_source="ankle", snap_tol=0.15, speed_frac=None):
    """HS from ankle-distance extrema (or still-foot onsets snapped to them), TO from still-foot ends."""
    from gait_engine.config import EngineConfig
    from gait_engine.events import cycles_from_events
    from gait_engine.frontal import ankle_distance_strikes, detect_stances, front_stretches, independent_cadences
    cfg = EngineConfig.from_env()
    s = cfg.gait
    if speed_frac is not None:
        from dataclasses import replace as _r
        s = _r(s, front_stance_speed_fraction=speed_frac)
    seq = load_pose(CACHE / f"{r['seq']}_{r['cam']}.npz")
    from gait_engine.quality import assess
    q = assess(seq, cfg.quality)
    if not q.passed or q.view != "front":
        return {}
    segs = front_stretches(seq, cfg.quality, s)
    if not segs:
        return {}
    stances = detect_stances(seq, segs, s)
    ends = sorted(st.end_s for st in stances if not st.cut_end)
    starts = [(st.start_s, st.side, st.end_s if not st.cut_end else None) for st in stances if not st.cut_start]
    ank = sorted(t for g in segs for t in ankle_distance_strikes(seq, g, s))
    if hs_source == "ankle":
        hs = {"left": ank, "right": []}
        own = None
    else:   # still-foot onsets that lie near an ankle-distance strike
        keep = [x for x in starts if any(abs(x[0] - a) <= snap_tol for a in ank)]
        hs = {"left": [x[0] for x in keep if x[1] == "left"], "right": [x[0] for x in keep if x[1] == "right"]}
        own = {(x[0], x[1]): x[2] for x in keep if x[2] is not None}
    c = cycles_from_events(hs, {"left": ends, "right": []}, min_step_s=0.3, max_step_s=1.0, own_to=own)
    est = {}
    if len(c.strides) >= 2 and c.steps:
        cad = 60 / np.mean(c.steps)
        others = independent_cadences(seq, segs, s)
        if hs_source != "ankle" and not any(abs(cad - v) / ((cad + v) / 2) <= 0.1 for v in others.values()):
            return {}
        est["step_time"] = float(np.mean(c.steps))
        est["cadence"] = 60 / est["step_time"]
        est["stride_time"] = float(np.mean([x[1] for x in c.strides]))
        if STANCE_MODE == "duration":
            for side in ("left", "right"):
                durs = [st.end_s - st.start_s for st in stances if st.side == side and not st.cut_start and not st.cut_end]
                pct = [d / est["stride_time"] * 100 for d in durs]
                pct = [x for x in pct if 35 <= x <= 80]
                if pct:
                    est[f"stance_pct_{side}"] = float(np.median(pct))
        else:
            for side in ("left", "right"):
                p = [x[2] for x in c.strides if x[0] == side and x[2] is not None and 35 <= x[2] <= 80]
                if p:
                    est[f"stance_pct_{side}"] = float(np.mean(p))
    return est


STANCE_MODE = "events"


def run_hybrid():
    global STANCE_MODE
    STANCE_MODE = "duration"
    rows = dev_walks()
    for variant in (("ankle", 0.15, 0.3), ("ankle", 0.15, 0.4), ("ankle", 0.15, 0.5), ("ankle", 0.15, 0.6), ("ankle", 0.15, 0.7)):
        for r in rows:
            if r["true_view"].startswith("front"):
                r["est_v"] = front_hybrid(r, *variant)
        n, sc = score(rows, "est_v", {"front_towards", "front_away"})
        bias = {k: np.mean([r["est_v"][k] - r["ref"][k] for r in rows if r["true_view"].startswith("front")
                            and k in r["est_v"] and r["ref"].get(k)]) for k in ("stance_pct_left", "stance_pct_right")}
        show(f"hybrid {variant} stance bias {bias}", n, sc)


if __name__ == "__main__":
    which = sys.argv[1]
    rows = dev_walks()
    if which == "front":
        run_front()
    if which == "side":
        n, sc = score(rows, views={"side"})
        show("baseline (production)", n, sc)
        for kw in ({}, {"trim": False}, {"mad": 2.5}, {"max_step": 0.9}):
            for r in rows:
                if r["true_view"] == "side":
                    r["est_v"] = side_variant(r, **kw)
            n, sc = score(rows, "est_v", {"side"})
            show(f"event-sequence {kw}", n, sc)
    if which == "hybrid":
        run_hybrid()
