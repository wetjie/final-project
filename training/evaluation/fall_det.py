"""docs/stability-protocol.md §7: the MediaPipe fall detector, decision per recording, development and test.

A recording is a fall when a `fallen` box with score >= s is in every sampled frame of H seconds (5 frames per
second). The frame score is the highest `fallen` score in that frame (0 if none). Video lists, Essex rows and the
3 s credit window are the ones §6/§8 use (imported from fall_clip.py).

Development data: CAUCAFall subjects 8-10 only (1-7 trained the model) plus the Essex rows.
The test videos are scored only after s and H are frozen in the protocol.

    .venv/Scripts/python training/evaluation/fall_det.py score dev
    .venv/Scripts/python training/evaluation/fall_det.py dev
    .venv/Scripts/python training/evaluation/fall_det.py score test      # after the freeze
    .venv/Scripts/python training/evaluation/fall_det.py test S H         # ONCE
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

import fall_clip as fc

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
CACHE = RESULTS / "det_scores"
MODEL = HERE.parent / "data" / "fall_detector" / "fall_detector_18ep.tflite"
SAMPLE_FPS = 5.0
DEV_SUBJECTS = {8, 9, 10}
GRID_S = [0.3, 0.4, 0.5, 0.6, 0.7]
GRID_H = [0.6, 1.0, 2.0]


def dev_videos():
    return [c for c in fc.cauca_clips() if c["fold"] in DEV_SUBJECTS] + fc.essex_videos()


def test_videos():
    return [*fc.gmd_videos(), {"key": "owner_corridor_fall", "video": fc.OWNER_CLIP}]


# ---------------------------------------------------------------- pure parts (tested in test_fall_det.py)

def fires(t, p, s, H, fps=SAMPLE_FPS):
    """Start times of every H-second run of sampled frames with score >= s."""
    k = max(1, int(round(H * fps)))
    if len(p) < k:
        return np.zeros(0)
    ok = (np.asarray(p) >= s).astype(int)
    run = np.convolve(ok, np.ones(k, dtype=int), mode="valid") == k
    return np.asarray(t)[:len(run)][run]


def choose(y, P, combos):
    """Index of the combo with the highest min(sens, spec); ties: balanced accuracy, then larger H, then larger s."""
    best, key = 0, None
    for j, (s, H) in enumerate(combos):
        se, sp = fc.rates(y, P[:, j])
        k = (min(se, sp), (se + sp) / 2, H, s)
        if key is None or k > key:
            best, key = j, k
    return best


# ---------------------------------------------------------------- scores

def score(which):
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    det = vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL)), running_mode=vision.RunningMode.IMAGE,
        max_results=100, score_threshold=0.0))
    CACHE.mkdir(parents=True, exist_ok=True)
    for v in dev_videos() if which == "dev" else test_videos():
        out = CACHE / f"{v['key']}.npz"
        if out.exists():
            continue
        cap = cv2.VideoCapture(str(v["video"]))
        fps = cap.get(cv2.CAP_PROP_FPS) or 20.0
        times, scores, i, next_t = [], [], 0, 0.0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = i / fps
            i += 1
            if t + 1e-9 < next_t:
                continue
            next_t += 1.0 / SAMPLE_FPS
            rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
            fallen = [d.categories[0].score for d in res.detections if d.categories[0].category_name == "fallen"]
            times.append(t)
            scores.append(max(fallen, default=0.0))
        np.savez_compressed(out, t=np.array(times), p=np.array(scores))
        print(v["key"], len(times), "frames", flush=True)


def load(key):
    d = np.load(CACHE / f"{key}.npz")
    return d["t"], d["p"]


# ---------------------------------------------------------------- development

def dev():
    rows = [{**c, "window": None} for c in fc.cauca_clips() if c["fold"] in DEV_SUBJECTS] + fc.essex_rows()
    combos = [(s, H) for s in GRID_S for H in GRID_H]
    P = np.zeros((len(rows), len(combos)), bool)
    for j, (s, H) in enumerate(combos):
        for i, r in enumerate(rows):
            P[i, j] = fc.detected(r, fires(*load(r["key"]), s, H))
    y = np.array([r["fall"] for r in rows])
    folds = np.array([r["fold"] for r in rows])
    oof = np.zeros(len(rows), bool)
    for f in sorted(set(folds)):
        oof[folds == f] = P[folds == f, choose(y[folds != f], P[folds != f], combos)]
    j = choose(y, P, combos)
    se, sp = fc.rates(y, oof)
    se_all, sp_all = fc.rates(y, P[:, j])
    grid = {f"s{s}_H{H}": [round(v, 3) for v in fc.rates(y, P[:, k])] for k, (s, H) in enumerate(combos)}
    rep = {"rows": len(rows), "falls": int(y.sum()), "cauca_clips": int((folds != 11).sum()),
           "essex_rows": int((folds == 11).sum()),
           "out_of_fold": {"sensitivity": round(se, 3), "specificity": round(sp, 3)},
           "chosen": {"s": combos[j][0], "H": combos[j][1], "sensitivity": round(se_all, 3),
                      "specificity": round(sp_all, 3)},
           "grid_sensitivity_specificity": grid}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "fall_det_dev.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


def test(s, H):
    vids = fc.gmd_videos()
    y = np.array([v["fall"] for v in vids])
    p = np.array([len(fires(*load(v["key"]), s, H)) > 0 for v in vids])
    se, sp = fc.rates(y, p)
    f = fires(*load("owner_corridor_fall"), s, H)
    rep = {"frozen": {"s": s, "H": H}, "gmdcsa24": {"videos": len(vids), "falls": int(y.sum()),
           "sensitivity": round(se, 3), "specificity": round(sp, 3), "passes": bool(se >= 0.9 and sp >= 0.9)},
           "owner_corridor_fall": {"detected": bool(len(f)), "first_s": None if not len(f) else round(float(f[0]), 1)}}
    (RESULTS / "fall_det_test.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "score":
        score(sys.argv[2])
    elif cmd == "dev":
        dev()
    else:
        test(float(sys.argv[2]), float(sys.argv[3]))
