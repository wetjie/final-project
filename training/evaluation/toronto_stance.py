"""docs/front-older-protocol.md, stance trial: ways of timing the still foot, on Toronto (development).

    python training/evaluation/toronto_stance.py

Stance % = median whole still-foot stance / the person's median stride. Writes results/toronto_stance.json.
"""
from __future__ import annotations

import itertools
import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.signal import butter, filtfilt

import toronto_check as tc

LANDMARKS = {"ankle": (27, 28), "heel": (29, 30), "toe": (31, 32)}
AXES = ("xy", "y")
FRACTIONS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
FILTERS = (6.0, 4.0)
DIRECTIONS = ("both", "towards", "away")
MIN_STANCE_S, MIN_SWING_S = 0.15, 0.2


def speed(xy: np.ndarray, t: np.ndarray, scale: np.ndarray, hz: float, fps: float, axes: str) -> np.ndarray:
    b, a = butter(2, min(hz / (fps / 2), 0.99))
    f = np.stack([filtfilt(b, a, xy[:, c]) for c in range(2)], axis=1)
    v = np.gradient(f, t, axis=0)
    return (np.abs(v[:, 1]) if axes == "y" else np.linalg.norm(v, axis=1)) / scale


def still_runs(mask: np.ndarray, t: np.ndarray) -> list[tuple[float, float]]:
    from gait_engine.views import runs
    out: list[list[float]] = []
    for a, b in runs(mask):
        if a == 0 or b == len(mask) or t[b - 1] - t[a] < MIN_STANCE_S:
            continue                                     # whole stances only
        if out and t[a] - out[-1][1] < MIN_SWING_S:
            out[-1][1] = t[b - 1]
        else:
            out.append([t[a], t[b - 1]])
    return [(a, b) for a, b in out]


def one(pid: int) -> dict:
    os.environ.setdefault("GAIT_LIMIT_MAX_FRAMES", "3000")
    from evaluate import load_pose
    from gait_engine.config import EngineConfig
    from gait_engine.frontal import front_stretches
    from gait_engine.pipeline import measure_for_view
    from gait_engine.views import torso_lengths
    cfg = EngineConfig.from_env()
    seq = load_pose(tc.ROOT / "pose_cache" / f"OAW{pid:02d}-bottom.npz")
    fps, w, h = seq.source.fps, seq.source.width or 1, seq.source.height or 1
    m = measure_for_view(seq, "front", cfg)
    stride = float(np.median([s.duration_s for s in m.strides]))
    torso = torso_lengths(seq)
    bs, a_s = butter(2, min(1.0 / (fps / 2), 0.99))
    found: dict[str, list[float]] = {}
    for g in front_stretches(seq, cfg.quality, cfg.gait):
        if g.end - g.start <= 15:
            continue
        lm = np.stack([seq.frames[i].landmarks for i in range(g.start, g.end)])
        t = np.array([seq.frames[i].timestamp_ms / 1000 for i in range(g.start, g.end)])
        scale = np.exp(filtfilt(bs, a_s, np.log(torso[g.start:g.end])))
        for side in (0, 1):
            sp = {}
            for hz, axes in itertools.product(FILTERS, AXES):
                for name, idx in LANDMARKS.items():
                    sp[name, hz, axes] = speed(lm[:, idx[side]][:, :2] * [w, h], t, scale, hz, fps, axes)
                sp["all", hz, axes] = np.mean([sp[n, hz, axes] for n in LANDMARKS], axis=0)
            for (name, hz, axes), s in sp.items():
                for frac in FRACTIONS:
                    d = [b - a for a, b in still_runs(s < frac * np.percentile(s, 90), t)]
                    for direction in ("both", g.direction):
                        found.setdefault(f"{name}|{axes}|{hz}|{frac}|{direction}", []).extend(d)
            for hz, axes, frac in itertools.product(FILTERS, AXES, FRACTIONS):       # heel start, toe end
                heel = sp["heel", hz, axes]
                toe = sp["toe", hz, axes]
                hs = still_runs(heel < frac * np.percentile(heel, 90), t)
                ts = still_runs(toe < frac * np.percentile(toe, 90), t)
                d = []
                for a, _ in hs:
                    ends = [b for x, b in ts if x <= a + 0.3 and b > a]
                    if ends:
                        d.append(min(ends) - a)
                for direction in ("both", g.direction):
                    found.setdefault(f"heel+toe|{axes}|{hz}|{frac}|{direction}", []).extend(d)
    return {"pid": pid, "stride": stride, "found": found}


def reference(pid: int) -> float | None:
    import pandas as pd

    from reference import reference_events
    p = tc.ROOT / "xsens" / "Xsens" / f"OAW{pid:02d}.csv"
    if not p.exists():
        return None
    d = pd.read_csv(p)
    xyz = lambda n: d[[f"{n}X", f"{n}Y", f"{n}Z"]].to_numpy(float)       # noqa: E731
    ref = reference_events({"sacrum": xyz("Pelvis"), "l_heel": xyz("LFoot"), "r_heel": xyz("RFoot"),
                            "l_toe": xyz("LToe"), "r_toe": xyz("RToe")}, 100.0)
    pct = []
    for side in ("left", "right"):
        h, off = ref.hs[side], ref.to[side]
        for a, b in zip(h, h[1:]):
            x = [o for o in off if a < o < b]
            if len(x) == 1:
                pct.append((x[0] - a) / (b - a) * 100)
    return float(np.median(pct))


def main() -> None:
    refs = {p: r for p in tc.participants() if (r := reference(p)) is not None}
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(one, sorted(refs)))
    table = []
    for key in sorted({k for r in rows for k in r["found"]}):
        err, n = [], 0
        for r in rows:
            d = r["found"].get(key, [])
            if len(d) >= 4:
                err.append(float(np.median(d)) / r["stride"] * 100 - refs[r["pid"]])
                n += len(d)
        if err:
            e = np.array(err)
            name, axes, hz, frac, direction = key.split("|")
            table.append({"signal": name, "axes": axes, "hz": float(hz), "fraction": float(frac), "direction": direction,
                          "people": len(e), "stances": n, "mae": round(float(np.abs(e).mean()), 2),
                          "bias": round(float(e.mean()), 2), "spread": round(float(e.std()), 2)})
    (tc.RESULTS / "toronto_stance.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
    print("reference", {k: round(v, 1) for k, v in refs.items()})
    for r in sorted([x for x in table if x["people"] == len(refs) and x["direction"] == "both"], key=lambda x: x["mae"])[:12]:
        print(r)
    print("towards/away best")
    for d in ("towards", "away"):
        print(sorted([x for x in table if x["direction"] == d and x["people"] >= 9], key=lambda x: x["mae"])[:3])


if __name__ == "__main__":
    main()
