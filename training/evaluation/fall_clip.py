"""docs/stability-protocol.md §8: CLIP zero-shot fall check, no training.

Runs in its own environment (training/.venv-clip: torch CPU + open_clip_torch, both MIT/BSD), not the backend's.

    training/.venv-clip/Scripts/python training/evaluation/fall_clip.py score      # p_fall per sampled frame, cached
    training/.venv-clip/Scripts/python training/evaluation/fall_clip.py dev        # grid + leave-one-subject-out
    training/.venv-clip/Scripts/python training/evaluation/fall_clip.py test S H   # ONCE, after the freeze
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
RESULTS = HERE / "results"
CACHE = RESULTS / "clip_scores"
CAUCA = DATA / "caucafall" / "extracted"
ESSEX = DATA / "essex_posture"
GMD = DATA / "gmdcsa24"
OWNER_CLIP = HERE.parents[1] / "backend" / "instance" / "kept_videos" / "azure_30nov_0930" / "4d220f03.mp4"

SAMPLE_FPS = 2.0
FALL_TEXT = ["a photo of a person lying on the floor", "a photo of a person who has fallen down",
             "a photo of a person sitting on the floor"]
OTHER_TEXT = ["a photo of a person standing", "a photo of a person walking", "a photo of a person sitting on a chair",
              "a photo of a room with nobody in it"]
GRID_S = [0.5, 0.6, 0.7, 0.8, 0.9]
GRID_H = [0.5, 1.0, 2.0]
CREDIT_AFTER_S = 3.0


# ---------------------------------------------------------------- videos

def cauca_clips():
    out = []
    for avi in sorted(CAUCA.rglob("*.avi")):
        m = re.search(r"(\d+)", avi.parent.parent.name)
        if m:
            act = avi.parent.name
            out.append({"key": f"cauca_s{int(m.group(1)):02d}_{re.sub(r'[^a-z]+', '_', act.lower()).strip('_')}",
                        "video": avi, "fold": int(m.group(1)), "fall": act.lower().startswith("fall")})
    return out


def essex_videos():
    out = []
    for csv_path in sorted(ESSEX.glob("*/labels/*.csv")):
        small = ESSEX / "pose_cache" / f"{csv_path.stem}_10fps.mp4"      # the protocol's 10 fps / 640 px copy
        if small.exists():
            out.append({"key": f"essex_{csv_path.stem}", "video": small, "labels": csv_path})
    return out


def gmd_videos():
    return [{"key": f"gmd_{p.parent.parent.name.replace(' ', '')}_{p.parent.name}_{p.stem}", "video": p,
             "fall": p.parent.name == "Fall"} for p in sorted(GMD.glob("*/Subject */*/*.mp4"))]


# ---------------------------------------------------------------- scores

def score():
    import cv2
    import open_clip
    import torch
    from PIL import Image
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="openai")
    tok = open_clip.get_tokenizer("ViT-B-32")
    model.eval()
    with torch.no_grad():
        text = model.encode_text(tok(FALL_TEXT + OTHER_TEXT))
        text = text / text.norm(dim=-1, keepdim=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    videos = [*cauca_clips(), *essex_videos(), *gmd_videos(),
              {"key": "owner_corridor_fall", "video": OWNER_CLIP}]
    for v in videos:
        out = CACHE / f"{v['key']}.npz"
        if out.exists():
            continue
        cap = cv2.VideoCapture(str(v["video"]))
        fps = cap.get(cv2.CAP_PROP_FPS) or 20.0
        times, images, i, next_t = [], [], 0, 0.0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = i / fps
            i += 1
            if t + 1e-9 < next_t:
                continue
            next_t += 1.0 / SAMPLE_FPS
            times.append(t)
            images.append(preprocess(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))))
        probs = []
        with torch.no_grad():
            for b in range(0, len(images), 32):
                img = model.encode_image(torch.stack(images[b:b + 32]))
                img = img / img.norm(dim=-1, keepdim=True)
                p = (100.0 * img @ text.T).softmax(dim=-1)
                probs.append(p[:, :len(FALL_TEXT)].sum(dim=-1).numpy())
        p_fall = np.concatenate(probs) if probs else np.zeros(0)
        np.savez_compressed(out, t=np.array(times), p=p_fall)
        print(v["key"], len(times), "frames", flush=True)


def load(key):
    d = np.load(CACHE / f"{key}.npz")
    return d["t"], d["p"]


def fires(t, p, s, H):
    """Start times of every H-second run of sampled frames with p_fall >= s."""
    k = max(1, int(round(H * SAMPLE_FPS)))
    if len(p) < k:
        return np.zeros(0)
    ok = (p >= s).astype(int)
    run = np.convolve(ok, np.ones(k, dtype=int), mode="valid") == k
    return t[:len(run)][run]


# ---------------------------------------------------------------- development

def essex_rows():
    rows = []
    for v in essex_videos():
        lab = list(csv.DictReader(open(v["labels"], encoding="utf-8")))
        cur = None
        for r in lab:
            s, e, fall = float(r["start_time"]), float(r["end_time"]), r["is_fall"].strip().lower() == "true"
            if fall:
                if cur and s <= cur[1] + 1:
                    cur[1] = e
                else:
                    cur = [s, e]
                    rows.append({"key": v["key"], "fold": 11, "fall": True, "window": cur})
                continue
            cur = None
            if any(w in (r["action"] or "") for w in ("Sit", "Lie")):
                rows.append({"key": v["key"], "fold": 11, "fall": False, "window": [s, e]})
    return rows


def detected(row, times):
    if row.get("window") is None:
        return len(times) > 0
    a, b = row["window"]
    return bool(np.any((times >= a) & (times <= b + CREDIT_AFTER_S)))


def rates(y, p):
    return float(p[y].mean()), float((~p[~y]).mean())


def dev():
    rows = [{**c, "window": None} for c in cauca_clips()] + essex_rows()
    combos = [(s, H) for s in GRID_S for H in GRID_H]
    P = np.zeros((len(rows), len(combos)), bool)
    for j, (s, H) in enumerate(combos):
        for i, r in enumerate(rows):
            t, p = load(r["key"])
            P[i, j] = detected(r, fires(t, p, s, H))
    y = np.array([r["fall"] for r in rows])
    folds = np.array([r["fold"] for r in rows])

    def choose(mask):
        best, key = 0, None
        for j, (s, H) in enumerate(combos):
            se, sp = rates(y[mask], P[mask, j])
            k = (min(se, sp), (se + sp) / 2, H)
            if key is None or k > key:
                best, key = j, k
        return best

    oof = np.zeros(len(rows), bool)
    for f in sorted(set(folds)):
        j = choose(folds != f)
        oof[folds == f] = P[folds == f, j]
    j = choose(np.ones(len(rows), bool))
    se, sp = rates(y, oof)
    se_all, sp_all = rates(y, P[:, j])
    rep = {"rows": len(rows), "falls": int(y.sum()), "out_of_fold": {"sensitivity": round(se, 3),
           "specificity": round(sp, 3)}, "chosen": {"s": combos[j][0], "H": combos[j][1],
           "sensitivity": round(se_all, 3), "specificity": round(sp_all, 3)}}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "fall_clip_dev.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


def test(s, H):
    vids = gmd_videos()
    y = np.array([v["fall"] for v in vids])
    p = np.array([len(fires(*load(v["key"]), s, H)) > 0 for v in vids])
    se, sp = rates(y, p)
    t, pp = load("owner_corridor_fall")
    f = fires(t, pp, s, H)
    rep = {"frozen": {"s": s, "H": H}, "gmdcsa24": {"videos": len(vids), "falls": int(y.sum()),
           "sensitivity": round(se, 3), "specificity": round(sp, 3), "passes": bool(se >= 0.9 and sp >= 0.9)},
           "owner_corridor_fall": {"detected": bool(len(f)), "first_s": None if not len(f) else round(float(f[0]), 1)}}
    (RESULTS / "fall_clip_test.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "score":
        score()
    elif cmd == "dev":
        dev()
    else:
        test(float(sys.argv[2]), float(sys.argv[3]))
