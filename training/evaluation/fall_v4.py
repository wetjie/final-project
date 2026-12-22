"""docs/stability-protocol.md §6: a fall that ends sitting or kneeling on the floor ("low on the floor").

    python training/evaluation/fall_v4.py cache-essex   # MediaPipe poses of the Essex videos (slow, once)
    python training/evaluation/fall_v4.py dev           # grid + leave-one-subject-out on CAUCAFall + Essex
    python training/evaluation/fall_v4.py test L H U    # ONCE, after the choice is frozen in the protocol

The §2 postures (lying across the picture, head below the hips) are recomputed here from the same pose arrays so that
every firing time in a long video is known; `check_s2` confirms they agree with gait_engine.stability.detect_fall.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from fall_check import CACHE as CAUCA_CACHE, RESULTS, clips  # noqa: E402
from gait_engine.pose import VIS, X, Y  # noqa: E402
from gait_engine.stability import (BODY, FALL_ASPECT, FALL_HEAD_BELOW_HIP, FALL_HOLD_S, MEDIAN_FRAMES,  # noqa: E402
                                   _median)

ESSEX = HERE.parent / "data" / "essex_posture"
ESSEX_CACHE = ESSEX / "pose_cache"
GRID_L = np.round(np.arange(0.2, 1.01, 0.1), 2)
GRID_H = (1.0, 2.0, 3.0)
GRID_U = (None, 1.2, 1.5)
UPRIGHT_BEFORE_S = 5.0
CREDIT_AFTER_S = 3.0            # Essex: a detection counts for a labelled row up to 3 s after its end
LEGS = (25, 26, 27, 28)          # MediaPipe knees and ankles


# ---------------------------------------------------------------- series per frame

def load(npz: Path) -> dict:
    d = np.load(npz, allow_pickle=False)
    return {"lm": d["landmarks"], "t": d["timestamps_ms"] / 1000.0, "w": int(d["width"]), "h": int(d["height"]),
            "fps": float(d["fps"])}


def series(a: dict) -> dict:
    """Per-frame §2 values (aspect, head_hip) and the new `low`, each after the 5-frame running median."""
    lm, w, h = a["lm"], a["w"] or 1, a["h"] or 1
    n = len(lm)
    nose, hip, ext, wid, low = (np.full(n, np.nan) for _ in range(5))
    for i in range(n):
        f = lm[i]
        if np.isnan(f).all():
            continue
        y, x = f[:, Y] * h, f[:, X] * w
        nose[i], hip[i] = y[0], y[[23, 24]].mean()
        ext[i], wid[i] = np.ptp(y[list(BODY)]), np.ptp(x[list(BODY)])
        sh = np.array([x[[11, 12]].mean(), y[[11, 12]].mean()])
        hp = np.array([x[[23, 24]].mean(), y[[23, 24]].mean()])
        torso = float(np.hypot(*(sh - hp)))
        legs = [y[j] for j in LEGS if f[j, VIS] >= 0.5]
        if torso > 0 and legs:
            low[i] = (max(legs) - hp[1]) / torso
    nose, hip, ext, wid, low = (_median(v, MEDIAN_FRAMES) for v in (nose, hip, ext, wid, low))
    posed = ~np.isnan(hip) & (ext > 0)
    standing = float(np.nanpercentile(ext, 90)) if posed.any() else np.nan
    aspect = np.where(posed, wid / np.where(ext > 0, ext, np.nan), np.nan)
    return {"t": a["t"], "fps": a["fps"], "posed": posed, "aspect": aspect, "head_hip": (hip - nose) / standing,
            "low": low}


def _windows(x: np.ndarray, k: int):
    return sliding_window_view(x, k) if len(x) >= k else np.empty((0, k))


def s2_fires(s: dict) -> np.ndarray:
    """Start times of every §2 window (as detect_fall: every posed frame of 1 s, >= half the window posed)."""
    k = max(1, int(round(FALL_HOLD_S * s["fps"])))
    posed = _windows(s["posed"].astype(float), k).sum(axis=1) >= k / 2
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            amin = np.nanmin(_windows(s["aspect"], k), axis=1) if posed.size else posed
            hmax = np.nanmax(_windows(s["head_hip"], k), axis=1) if posed.size else posed
    hit = posed & ((amin >= FALL_ASPECT) | (hmax <= FALL_HEAD_BELOW_HIP))
    return s["t"][: len(hit)][hit]


def low_fires(s: dict, L: float, H: float, U: float | None) -> np.ndarray:
    """Start times of every "low on the floor" window: low <= L for every posed frame of H s, upright before if U."""
    k = max(1, int(round(H * s["fps"])))
    posed = _windows(s["posed"].astype(float), k).sum(axis=1) >= k / 2
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        lmax = np.nanmax(_windows(s["low"], k), axis=1) if posed.size else posed
    hit = posed & (lmax <= L)
    times = s["t"][: len(hit)][hit]
    if U is None or not len(times):
        return times
    t, low = s["t"], s["low"]
    keep = [ti for ti in times if np.nanmax(np.where((t >= ti - UPRIGHT_BEFORE_S) & (t < ti), low, np.nan),
                                            initial=-np.inf) >= U]
    return np.array(keep)


def fires(s: dict, L, H, U) -> np.ndarray:
    return np.sort(np.concatenate([s2_fires(s), low_fires(s, L, H, U)]))


# ---------------------------------------------------------------- data

def cauca_rows() -> list[dict]:
    rows = []
    for c in clips():
        p = CAUCA_CACHE / f"{c['key']}.npz"
        if p.exists():
            rows.append({"fold": c["subject"], "fall": c["fall"], "key": c["key"], "series": series(load(p)),
                         "window": None})
    return rows


def essex_labels(csv_path: Path) -> list[dict]:
    """Fall events (consecutive is_fall rows merged) and the non-fall sit / lie rows."""
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    out, cur = [], None
    for r in rows:
        s, e, fall = float(r["start_time"]), float(r["end_time"]), r["is_fall"].strip().lower() == "true"
        if fall:
            if cur and s <= cur[1] + 1:
                cur[1] = e
            else:
                cur = [s, e]
                out.append({"fall": True, "window": cur})
            continue
        cur = None
        if any(w in (r["action"] or "") for w in ("Sit", "Lie")):
            out.append({"fall": False, "window": [s, e], "action": r["action"]})
    return out


def essex_rows() -> list[dict]:
    rows = []
    for csv_path in sorted(ESSEX.glob("*/labels/*.csv")):
        name = csv_path.stem
        p = ESSEX_CACHE / f"{name}.npz"
        if not p.exists():
            print(f"no poses for {name}; run cache-essex", file=sys.stderr)
            continue
        s = series(load(p))
        for lab in essex_labels(csv_path):
            rows.append({"fold": 11, "fall": lab["fall"], "key": f"{name}@{lab['window'][0]:g}", "series": s,
                         "window": lab["window"]})
    return rows


def detected(row: dict, times: np.ndarray) -> bool:
    if row["window"] is None:
        return len(times) > 0
    a, b = row["window"]
    return bool(np.any((times >= a) & (times <= b + CREDIT_AFTER_S)))


# ---------------------------------------------------------------- choice

def combos():
    return [(float(L), H, U) for L in GRID_L for H in GRID_H for U in GRID_U]


def rates(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    sens = float(p[y].mean()) if y.any() else float("nan")
    spec = float((~p[~y]).mean()) if (~y).any() else float("nan")
    return sens, spec


def choose(P: np.ndarray, y: np.ndarray, cs: list) -> int:
    best, key = 0, None
    for j, (L, H, U) in enumerate(cs):
        se, sp = rates(y, P[:, j])
        k = (min(se, sp), (se + sp) / 2, H)
        if key is None or k > key:
            best, key = j, k
    return best


def dev():
    rows = cauca_rows() + essex_rows()
    cs = combos()
    cache = {}
    P = np.zeros((len(rows), len(cs)), bool)
    for j, c in enumerate(cs):
        for i, r in enumerate(rows):
            sid = id(r["series"])
            if (sid, c) not in cache:
                cache[(sid, c)] = fires(r["series"], *c)
            P[i, j] = detected(r, cache[(sid, c)])
    y = np.array([r["fall"] for r in rows])
    folds = np.array([r["fold"] for r in rows])
    oof = np.zeros(len(rows), bool)
    per_fold = {}
    for f in sorted(set(folds)):
        tr = folds != f
        j = choose(P[tr], y[tr], cs)
        oof[~tr] = P[~tr, j]
        per_fold[int(f)] = cs[j]
    se, sp = rates(y, oof)
    j = choose(P, y, cs)
    # the shipped detector alone (§2) on the same rows, for comparison
    s2 = np.array([detected(r, s2_fires(r["series"])) for r in rows])
    s2se, s2sp = rates(y, s2)
    rep = {
        "rows": len(rows), "falls": int(y.sum()), "activities": int((~y).sum()),
        "out_of_fold": {"sensitivity": round(se, 3), "specificity": round(sp, 3)},
        "fold_choices": {k: list(v) for k, v in per_fold.items()},
        "chosen_on_all_dev": {"L": cs[j][0], "H": cs[j][1], "U": cs[j][2],
                              "sensitivity": round(rates(y, P[:, j])[0], 3),
                              "specificity": round(rates(y, P[:, j])[1], 3)},
        "shipped_s2_on_same_rows": {"sensitivity": round(s2se, 3), "specificity": round(s2sp, 3)},
        "missed_falls_oof": [r["key"] for r, o, t in zip(rows, oof, y) if t and not o],
        "false_alerts_oof": [r["key"] for r, o, t in zip(rows, oof, y) if o and not t],
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "fall_v4_dev.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("missed_falls_oof", "false_alerts_oof")}, indent=1))
    print("missed:", len(rep["missed_falls_oof"]), "false alerts:", len(rep["false_alerts_oof"]))


def check_s2():
    """§2 recomputed here must give the same first firing as gait_engine.stability.detect_fall."""
    from evaluate import load_pose
    from gait_engine.stability import detect_fall
    bad = 0
    for c in clips():
        p = CAUCA_CACHE / f"{c['key']}.npz"
        if not p.exists():
            continue
        ev = detect_fall(load_pose(p))
        mine = s2_fires(series(load(p)))
        first = float(mine[0]) if len(mine) else None
        if (ev is None) != (first is None) or (ev is not None and abs(ev.time_s - first) > 1e-6):
            bad += 1
            print("differs:", c["key"], None if ev is None else ev.time_s, first)
    print("s2 check:", "OK" if not bad else f"{bad} differ")


def resample(mp4: Path, out: Path, fps: float = 10.0, longer: int = 640) -> None:
    """The protocol's 10 fps / 640 px copy of an Essex video, so it looks like the board's camera."""
    import cv2
    c = cv2.VideoCapture(str(mp4))
    src = c.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, int(round(src / fps)))
    w, h = int(c.get(cv2.CAP_PROP_FRAME_WIDTH)), int(c.get(cv2.CAP_PROP_FRAME_HEIGHT))
    s = longer / max(w, h)
    size = (int(round(w * s)) // 2 * 2, int(round(h * s)) // 2 * 2)
    wr = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), src / step, size)
    i = 0
    while True:
        ok, f = c.read()
        if not ok:
            break
        if i % step == 0:
            wr.write(cv2.resize(f, size, interpolation=cv2.INTER_AREA))
        i += 1
    wr.release()


def cache_essex():
    from dataclasses import replace
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    ESSEX_CACHE.mkdir(exist_ok=True)
    cfg = EngineConfig.from_env()
    cfg = replace(cfg, limits=replace(cfg.limits, max_duration_s=900.0, max_frames=12000))   # long dev videos
    only = set(sys.argv[2:])                     # names to cache now (e.g. only the fully downloaded videos)
    for mp4 in sorted([*ESSEX.glob("train/*.mp4"), *ESSEX.glob("valid/*.mp4")]):   # not the 10 fps copies
        if only and mp4.stem not in only:
            continue
        out = ESSEX_CACHE / f"{mp4.stem}.npz"
        if out.exists():
            continue
        small = ESSEX_CACHE / f"{mp4.stem}_10fps.mp4"
        if not small.exists():
            resample(mp4, small)
        seq = check_recording(lambda: open_video(str(small), cfg.limits), cfg).pose
        if seq is None:
            print(mp4.name, "unreadable")
            continue
        lm = np.full((len(seq.frames), 33, 4), np.nan)
        for i, f in enumerate(seq.frames):
            if f.landmarks is not None:
                lm[i] = f.landmarks
        np.savez_compressed(out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
                            fps=seq.source.fps, width=seq.source.width, height=seq.source.height)
        print(mp4.name, len(seq.frames), "frames", int((~np.isnan(lm).all(axis=(1, 2))).sum()), "posed")


GMD = HERE.parent / "data" / "gmdcsa24"
GMD_CACHE = GMD / "pose_cache"
FALLVISION = HERE.parent / "data" / "fallvision"
OWNER_CLIP = HERE.parents[1] / "backend" / "instance" / "kept_videos" / "azure_30nov_0930" / "4d220f03.mp4"
COCO_TO_MP = {"Nose": 0, "Left Shoulder": 11, "Right Shoulder": 12, "Left Hip": 23, "Right Hip": 24, "Left Knee": 25,
              "Right Knee": 26, "Left Ankle": 27, "Right Ankle": 28}
FALLVISION_FPS = 30.0            # protocol: the article says "a minimum frame rate of 30 fps"


def _pose_npz(video: Path, out: Path) -> None:
    from dataclasses import replace
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    cfg = EngineConfig.from_env()
    cfg = replace(cfg, limits=replace(cfg.limits, max_duration_s=900.0, max_frames=12000))
    seq = check_recording(lambda: open_video(str(video), cfg.limits), cfg).pose
    if seq is None:
        print(video.name, "unreadable")
        return
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
                        fps=seq.source.fps, width=seq.source.width, height=seq.source.height)


def cache_gmd():
    GMD_CACHE.mkdir(exist_ok=True)
    for mp4 in sorted(GMD.glob("*/Subject */*/*.mp4")):
        out = GMD_CACHE / f"{mp4.parent.parent.name.replace(' ', '')}_{mp4.parent.name}_{mp4.stem}.npz"
        if not out.exists():
            _pose_npz(mp4, out)
    print("cached", len(list(GMD_CACHE.glob("*.npz"))))


def fallvision_series(csv_path: Path) -> dict | None:
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    if not rows:
        return None
    n = max(int(float(r["Frame"])) for r in rows) + 1
    lm = np.full((n, 33, 4), np.nan)
    for r in rows:
        j = COCO_TO_MP.get(r["Keypoint"].strip())
        if j is None:
            continue
        i = int(float(r["Frame"]))
        if np.isnan(lm[i]).all():
            lm[i, :, :] = np.nan
        lm[i, j, X], lm[i, j, Y], lm[i, j, VIS] = float(r["X"]), float(r["Y"]), float(r["Confidence"])
    # pixel coordinates: w = h = 1 keeps them as they are; unseen joints of a posed frame get visibility 0
    posed = ~np.isnan(lm[:, :, X]).all(axis=1)
    for i in np.flatnonzero(posed):
        miss = np.isnan(lm[i, :, X])
        lm[i, miss, VIS] = 0.0
    a = {"lm": lm, "t": np.arange(n) / FALLVISION_FPS, "w": 1, "h": 1, "fps": FALLVISION_FPS}
    return series(a)


def check_s6():
    """The shipped engine (6 Dec 2026: §2 + §6 frozen L 0.2, H 1 s, U off) must give the same first firing as
    `fires` here, on every cached recording (CAUCAFall, Essex, GMDCSA24, the owner's clip). Nothing is tuned."""
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.stability import detect_fall
    from gait_engine.video_input import SourceInfo

    def load_pose(path):                       # the caches here have no name/luma fields; poses are all the engine needs
        d = np.load(path, allow_pickle=False)
        lm, ts = d["landmarks"], d["timestamps_ms"]
        info = SourceInfo("video", path.stem, float(d["fps"]), len(lm), int(d["width"]), int(d["height"]))
        return PoseSequence(info, [PoseFrame(i, int(ts[i]), True, None, 1, None if np.isnan(lm[i]).all() else lm[i])
                                   for i in range(len(lm))])
    paths = [*sorted(CAUCA_CACHE.glob("*.npz")), *sorted(ESSEX_CACHE.glob("*.npz")), *sorted(GMD_CACHE.glob("*.npz")),
             OWNER_CLIP.with_suffix(".npz")]
    bad = n = 0
    for p in paths:
        if not p.exists():
            continue
        n += 1
        ev = detect_fall(load_pose(p))
        mine = fires(series(load(p)), 0.2, 1.0, None)
        first = float(mine[0]) if len(mine) else None
        if (ev is None) != (first is None) or (ev is not None and abs(ev.time_s - first) > 1e-6):
            bad += 1
            print("differs:", p.name, None if ev is None else ev.time_s, first)
    print("s6 check:", n, "recordings,", "OK" if not bad else f"{bad} differ")


def test(L: float, H: float, U: float | None):
    rep = {"frozen": {"L": L, "H": H, "U": U}}
    # GMDCSA24: the pass rule
    y, p, p2, keys = [], [], [], []
    for npz in sorted(GMD_CACHE.glob("*.npz")):
        s = series(load(npz))
        y.append("_Fall_" in npz.name)
        p.append(len(fires(s, L, H, U)) > 0)
        p2.append(len(s2_fires(s)) > 0)
        keys.append(npz.stem)
    y, p, p2 = map(np.array, (y, p, p2))
    se, sp = rates(y, p)
    se2, sp2 = rates(y, p2)
    rep["gmdcsa24"] = {"videos": len(y), "falls": int(y.sum()), "sensitivity": round(se, 3),
                       "specificity": round(sp, 3), "passes": bool(se >= 0.9 and sp >= 0.9),
                       "shipped_s2": {"sensitivity": round(se2, 3), "specificity": round(sp2, 3)},
                       "missed": [k for k, a, b in zip(keys, y, p) if a and not b],
                       "false_alerts": [k for k, a, b in zip(keys, y, p) if b and not a]}
    # the owner's corridor fall, on its own
    owner = OWNER_CLIP.with_suffix(".npz")
    if not owner.exists():
        _pose_npz(OWNER_CLIP, owner)
    s = series(load(owner))
    t = fires(s, L, H, U)
    rep["owner_corridor_fall"] = {"detected": bool(len(t)), "first_s": None if not len(t) else round(float(t[0]), 1),
                                  "shipped_s2": bool(len(s2_fires(s)))}
    # FallVision keypoints: a separate robustness check
    fy, fp = [], []
    by_cat = {}
    for c in sorted(FALLVISION.glob("*_keypoints_csv/*.csv")):
        s = fallvision_series(c)
        if s is None:
            continue
        fall = c.parent.name.startswith("f_")
        hit = len(fires(s, L, H, U)) > 0
        fy.append(fall)
        fp.append(hit)
        cat = c.parent.name.split("_keypoints")[0].rsplit("_", 1)[0]
        by_cat.setdefault(cat, [0, 0])
        by_cat[cat][0] += int(hit)
        by_cat[cat][1] += 1
    fy, fp = np.array(fy), np.array(fp)
    fse, fsp = rates(fy, fp)
    rep["fallvision"] = {"videos": len(fy), "falls": int(fy.sum()), "sensitivity": round(fse, 3),
                         "specificity": round(fsp, 3), "alerted_by_category": by_cat}
    (RESULTS / "fall_v4_test.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({k: (v if k != "gmdcsa24" else {kk: vv for kk, vv in v.items()
                                                    if kk not in ("missed", "false_alerts")})
                      for k, v in rep.items()}, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "test":
        L, H, U = float(sys.argv[2]), float(sys.argv[3]), None if sys.argv[4] == "off" else float(sys.argv[4])
        test(L, H, U)
    else:
        {"dev": dev, "check-s2": check_s2, "check-s6": check_s6, "cache-essex": cache_essex, "cache-gmd": cache_gmd}[cmd]()
