"""docs/stability-protocol.md §9: a fall along the camera's axis ("collapse"), on top of the shipped §6 rule.

    python training/evaluation/fall_v7.py cache-board <bursts_dir>   # poses of the corridor recordings (once)
    python training/evaluation/fall_v7.py sheets <bursts_dir> <out>   # contact sheets, for labelling by eye
    python training/evaluation/fall_v7.py dev                         # grid on the development data, then freeze
    python training/evaluation/fall_v7.py check                       # engine == this file on every cached clip

Board recordings are cached twice: the recorded path (VIDEO-mode pose, every frame) and the live path (IMAGE-mode
pose, one frame a second, as the Function sees them). Their labels are in results/fall_v7_labels.json, written by eye
before any candidate score was computed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(ROOT / "backend"))

import fall_v4 as v4  # noqa: E402
from gait_engine.pose import X, Y  # noqa: E402
from gait_engine.stability import BODY  # noqa: E402

BOARD_CACHE = HERE.parent / "data" / "board_13dec" / "pose_cache"
LABELS = v4.RESULTS / "fall_v7_labels.json"
GRID_C = (0.35, 0.45, 0.55)
GRID_D = (0.1, 0.2, 0.3)
GRID_H = (2.0, 3.0, 4.0)
REF_S = 3.0            # R: the standing reference is the tallest posed frame of the 3 s before
RECOVER = 0.7          # a posed frame at least this tall (of the reference) means the person is up again
S6 = (0.2, 1.0, None)  # the shipped §6 rule, frozen (L, H, U)


# ---------------------------------------------------------------- the rule

def raw(a: dict) -> dict:
    """Per-frame raw ext and hip (pixels), no median (§9)."""
    lm, w, h = a["lm"], a["w"] or 1, a["h"] or 1
    n = len(lm)
    ext, hip = np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n):
        f = lm[i]
        if np.isnan(f).all():
            continue
        y = f[:, Y] * h
        ext[i], hip[i] = np.ptp(y[list(BODY)]), y[[23, 24]].mean()
    posed = ~np.isnan(hip) & (ext > 0)
    return {"t": a["t"], "ext": ext, "hip": hip, "posed": posed}


def collapse_fires(r: dict, C: float, D: float, H: float) -> np.ndarray:
    t, ext, hip, posed = r["t"], r["ext"], r["hip"], r["posed"]
    idx = np.flatnonzero(posed)
    if not len(t):
        return np.array([])
    end = t[-1]
    out = []
    for i in idx:
        ti = t[i]
        ref = idx[(t[idx] >= ti - REF_S) & (t[idx] < ti)]
        if not len(ref):
            continue
        j = ref[np.argmax(ext[ref])]
        S, hip0 = ext[j], hip[j]
        if not (ext[i] <= C * S and hip[i] - hip0 >= D * S):
            continue
        if end < ti + H:
            continue
        after = idx[(t[idx] > ti) & (t[idx] <= ti + H)]
        if len(after) and np.any(ext[after] >= RECOVER * S):
            continue
        out.append(ti)
    return np.array(out)


def fires(a: dict, C, D, H) -> np.ndarray:
    s = v4.series(a)
    return np.sort(np.concatenate([v4.fires(s, *S6), collapse_fires(raw(a), C, D, H)]))


# ---------------------------------------------------------------- data

def board_rows() -> list[dict]:
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    rows = []
    for key, lab in sorted(labels.items()):
        if key.startswith("_") or "exclude" in lab:
            continue
        for path in ("recorded", "live"):
            p = BOARD_CACHE / f"{key}_{path}.npz"
            if p.exists():
                rows.append({"fold": 12 if path == "recorded" else 13, "fall": bool(lab["fall"]),
                             "key": f"{key}:{path}", "a": v4.load(p), "window": None, "path": path})
    return rows


def dev_rows() -> list[dict]:
    rows = []
    for c in v4.clips():
        p = v4.CAUCA_CACHE / f"{c['key']}.npz"
        if p.exists():
            rows.append({"fold": c["subject"], "fall": c["fall"], "key": c["key"], "a": v4.load(p), "window": None})
    essex = {}
    for csv_path in sorted(v4.ESSEX.glob("*/labels/*.csv")):
        p = v4.ESSEX_CACHE / f"{csv_path.stem}.npz"
        if not p.exists():
            continue
        essex[csv_path.stem] = v4.load(p)
        for lab in v4.essex_labels(csv_path):
            rows.append({"fold": 11, "fall": lab["fall"], "key": f"{csv_path.stem}@{lab['window'][0]:g}",
                         "a": essex[csv_path.stem], "window": lab["window"]})
    for p in sorted(v4.GMD_CACHE.glob("*.npz")):
        rows.append({"fold": 14, "fall": "_Fall_" in p.stem, "key": p.stem, "a": v4.load(p), "window": None})
    return rows


def combos():
    return [(C, D, H) for C in GRID_C for D in GRID_D for H in GRID_H]


def choose(P, y, cs):
    best, key = 0, None
    for j, (C, D, H) in enumerate(cs):
        se, sp = v4.rates(y, P[:, j])
        k = (min(se, sp), (se + sp) / 2, H, -C)
        if key is None or k > key:
            best, key = j, k
    return best


def dev():
    rows = dev_rows() + board_rows()
    cs = combos()
    s6 = {}
    P = np.zeros((len(rows), len(cs)), bool)
    for i, r in enumerate(rows):
        aid = id(r["a"])
        if aid not in s6:
            s6[aid] = (v4.fires(v4.series(r["a"]), *S6), raw(r["a"]))
        base, rr = s6[aid]
        for j, c in enumerate(cs):
            times = np.sort(np.concatenate([base, collapse_fires(rr, *c)]))
            P[i, j] = v4.detected(r, times)
    y = np.array([r["fall"] for r in rows])
    s6_only = np.array([v4.detected(r, s6[id(r["a"])][0]) for r in rows])
    j = choose(P, y, cs)
    groups = {"CAUCAFall": lambda r: r["fold"] <= 10, "Essex": lambda r: r["fold"] == 11,
              "GMDCSA24": lambda r: r["fold"] == 14, "board recorded": lambda r: r["fold"] == 12,
              "board live": lambda r: r["fold"] == 13}
    by = {}
    for g, f in groups.items():
        m = np.array([f(r) for r in rows])
        if m.any():
            se, sp = v4.rates(y[m], P[m, j])
            se6, sp6 = v4.rates(y[m], s6_only[m])
            by[g] = {"n": int(m.sum()), "falls": int(y[m].sum()), "candidate": [round(se, 3), round(sp, 3)],
                     "s6_shipped": [round(se6, 3), round(sp6, 3)]}
    se, sp = v4.rates(y, P[:, j])
    se6, sp6 = v4.rates(y, s6_only)
    rep = {"rows": len(rows), "falls": int(y.sum()),
           "chosen": {"C": cs[j][0], "D": cs[j][1], "H": cs[j][2], "sensitivity": round(se, 3),
                      "specificity": round(sp, 3)},
           "s6_shipped_same_rows": {"sensitivity": round(se6, 3), "specificity": round(sp6, 3)},
           "by_data": by,
           "grid": [{"C": c[0], "D": c[1], "H": c[2], "sens": round(v4.rates(y, P[:, k])[0], 3),
                     "spec": round(v4.rates(y, P[:, k])[1], 3)} for k, c in enumerate(cs)],
           "board": {r["key"]: {"fall": r["fall"], "candidate": bool(P[i, j]), "s6": bool(s6_only[i])}
                     for i, r in enumerate(rows) if r["fold"] in (12, 13)}}
    (v4.RESULTS / "fall_v7_dev.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "grid"}, indent=1))


# ---------------------------------------------------------------- board recordings

def _bursts(folder: Path):
    from app.burst_format import parse
    for d in sorted(Path(folder).iterdir()):
        if not d.name.endswith("_burst"):
            continue
        frames = []
        for c in sorted(d.glob("*.pgb")):
            frames += parse(c.read_bytes(), 10_000, 10_000_000)
        if frames:
            yield d.name[:8], frames


def _save(out: Path, lm, ts, fps, w, h):
    np.savez_compressed(out, landmarks=lm, timestamps_ms=np.asarray(ts), fps=fps, width=w, height=h)


def cache_board(folder: str):
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_frame_burst
    from flask import Flask
    import app.live_fall as lf
    BOARD_CACHE.mkdir(parents=True, exist_ok=True)
    cfg = EngineConfig.from_env()
    est = lf.LivePose()
    with Flask("cache").app_context():
        for key, frames in _bursts(Path(folder)):
            rec = BOARD_CACHE / f"{key}_recorded.npz"
            if not rec.exists():
                seq = check_recording(lambda: open_frame_burst(frames, name=key), cfg).pose
                if seq is not None:
                    lm = np.full((len(seq.frames), 33, 4), np.nan)
                    for i, f in enumerate(seq.frames):
                        if f.landmarks is not None:
                            lm[i] = f.landmarks
                    _save(rec, lm, [f.timestamp_ms for f in seq.frames], seq.source.fps, seq.source.width,
                          seq.source.height)
            live = BOARD_CACHE / f"{key}_live.npz"
            if not live.exists():
                picks, last = [], None
                for ms, jpg in frames:            # one frame a second, as the board sends them
                    if last is None or ms - last >= 1000:
                        picks.append((ms, jpg))
                        last = ms
                lm = np.full((len(picks), 33, 4), np.nan)
                w = h = 0
                for i, (ms, jpg) in enumerate(picks):
                    out = est(jpg)
                    if out:
                        w, h = out[1], out[2]
                        if out[0]:
                            lm[i] = out[0][0]
                _save(live, lm, [ms for ms, _ in picks], 1.0, w, h)
            print(key, "cached")


def sheets(folder: str, out: str):
    import cv2
    Path(out).mkdir(exist_ok=True)
    for key, frames in _bursts(Path(folder)):
        tiles, last = [], None
        for ms, jpg in frames:
            if last is not None and ms - last < 1000:
                continue
            last = ms
            im = cv2.resize(cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR), (320, 240))
            cv2.putText(im, f"{ms / 1000:.1f}s", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            tiles.append(im)
        while len(tiles) % 6:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(str(Path(out) / f"{key}.jpg"),
                    np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]),
                    [cv2.IMWRITE_JPEG_QUALITY, 70])


# ---------------------------------------------------------------- engine check

def check(C: float, D: float, H: float):
    """gait_engine.stability.detect_fall (with §9) must give the same first firing as this file on every clip."""
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.stability import detect_fall
    from gait_engine.video_input import SourceInfo

    def load_pose(path):                       # poses are all the engine needs; some caches have no name/luma
        d = np.load(path, allow_pickle=False)
        lm, ts = d["landmarks"], d["timestamps_ms"]
        info = SourceInfo("video", path.stem, float(d["fps"]), len(lm), int(d["width"]), int(d["height"]))
        return PoseSequence(info, [PoseFrame(i, int(ts[i]), True, None, 1, None if np.isnan(lm[i]).all() else lm[i])
                                   for i in range(len(lm))], model="cache")
    paths = [*sorted(v4.CAUCA_CACHE.glob("*.npz")), *sorted(v4.ESSEX_CACHE.glob("*.npz")),
             *sorted(v4.GMD_CACHE.glob("*.npz")), *sorted(BOARD_CACHE.glob("*.npz"))]
    bad = 0
    for p in paths:
        ev = detect_fall(load_pose(p))
        mine = fires(v4.load(p), C, D, H)
        first = float(mine[0]) if len(mine) else None
        if (ev is None) != (first is None) or (ev is not None and abs(ev.time_s - first) > 1e-6):
            bad += 1
            print("differs:", p.name, None if ev is None else ev.time_s, first)
    print(len(paths), "clips;", "OK" if not bad else f"{bad} differ")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "cache-board":
        cache_board(sys.argv[2])
    elif cmd == "sheets":
        sheets(sys.argv[2], sys.argv[3])
    elif cmd == "dev":
        dev()
    elif cmd == "check":
        check(*map(float, sys.argv[2:5]))
    else:
        raise SystemExit(__doc__)
