"""docs/stability-protocol.md §7: validation AP of the exported detector, computed locally.

The Colab run (5 Dec 2026) lost its GPU runtime while Model Maker was still computing the COCO metrics, so the
validation AP is computed here instead, from the exported tflite (the model that would ship) through MediaPipe Tasks.
It is not Model Maker's own number: MediaPipe applies the tflite's own post-processing (NMS, score calibration).

Validation frames are taken exactly as training/colab/train_fall_detector.py builds them: CAUCAFall subjects 8-10,
every PNG with a non-empty label file, longer side resized to 640 (INTER_AREA), JPEG quality 90.
Classes: label 0 -> upright, label 1 -> fallen.

AP is COCO-style, written here (pycocotools is not installed): greedy matching by score, 101-point interpolated
precision, AP@0.5 and AP@[0.5:0.95] per class and their mean. No area ranges, at most 100 detections per image.

    .venv/Scripts/python training/evaluation/fall_ap.py [path/to/model.tflite]
"""
from __future__ import annotations

import json
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
ZIP = DATA / "caucafall" / "raw" / "CAUCAFall.zip"
MODEL = DATA / "fall_detector" / "fall_detector_18ep.tflite"
RESULTS = HERE / "results"
VAL_SUBJECTS = {8, 9, 10}
LONGER_SIDE = 640
CLASSES = {0: "upright", 1: "fallen"}
IOU_THRESHOLDS = [round(0.5 + 0.05 * i, 2) for i in range(10)]
MAX_DETS = 100


# ---------------------------------------------------------------- AP (pure, tested in test_fall_ap.py)

def iou(a, b):
    """Boxes as [x, y, w, h]."""
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0.0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def average_precision(dets, gts, thr):
    """dets: [(image_id, score, box)], gts: {image_id: [box, ...]} for one class. COCO 101-point AP."""
    n_gt = sum(len(v) for v in gts.values())
    if n_gt == 0:
        return float("nan")
    used = {k: [False] * len(v) for k, v in gts.items()}
    tp = []
    for image_id, _, box in sorted(dets, key=lambda d: -d[1]):
        best, best_j = thr, -1
        for j, g in enumerate(gts.get(image_id, [])):
            if not used[image_id][j]:
                o = iou(box, g)
                if o >= best:
                    best, best_j = o, j
        if best_j >= 0:
            used[image_id][best_j] = True
        tp.append(best_j >= 0)
    tp = np.array(tp, dtype=float)
    ctp, cfp = np.cumsum(tp), np.cumsum(1.0 - tp)
    recall = ctp / n_gt
    precision = ctp / np.maximum(ctp + cfp, np.finfo(float).eps)
    for i in range(len(precision) - 2, -1, -1):           # precision envelope, non-increasing
        precision[i] = max(precision[i], precision[i + 1])
    points = np.linspace(0.0, 1.0, 101)
    idx = np.searchsorted(recall, points, side="left")
    return float(np.mean([precision[i] if i < len(precision) else 0.0 for i in idx]))


def summarise(dets_by_class, gts_by_class):
    out = {}
    for name in CLASSES.values():
        aps = [average_precision(dets_by_class[name], gts_by_class[name], t) for t in IOU_THRESHOLDS]
        out[name] = {"AP50": aps[0], "AP75": aps[5], "AP": float(np.mean(aps)),
                     "boxes": sum(len(v) for v in gts_by_class[name].values())}
    out["mean"] = {k: float(np.mean([out[c][k] for c in CLASSES.values()])) for k in ("AP50", "AP75", "AP")}
    return out


# ---------------------------------------------------------------- data and model

def val_frames():
    """(image_id, RGB image, {class: [box]}) for subjects 8-10, built as the Colab script builds them."""
    import cv2
    outer = zipfile.ZipFile(ZIP)
    inner = [n for n in outer.namelist() if n.lower().endswith(".zip")]
    z = outer if not inner else zipfile.ZipFile(outer.open(inner[0]))
    names = set(z.namelist())
    for n in sorted(x for x in names if x.lower().endswith(".png")):
        m = re.search(r"Subject\.(\d+)/", n)
        label = n[:-4] + ".txt"
        if not m or int(m.group(1)) not in VAL_SUBJECTS or label not in names:
            continue
        rows = [r.split() for r in z.read(label).decode().splitlines() if r.strip()]
        if not rows:
            continue
        img = cv2.imdecode(np.frombuffer(z.read(n), np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            continue
        h, w = img.shape[:2]
        k = LONGER_SIDE / max(w, h)
        img = cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
        img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])[1], cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        boxes = {c: [] for c in CLASSES.values()}
        for r in rows:
            cls, cx, cy, bw, bh = int(r[0]), *map(float, r[1:5])
            boxes[CLASSES[1 if cls == 1 else 0]].append([(cx - bw / 2) * w, (cy - bh / 2) * h, bw * w, bh * h])
        yield n, cv2.cvtColor(img, cv2.COLOR_BGR2RGB), boxes


def detector(model_path):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    det = vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(model_path)), running_mode=vision.RunningMode.IMAGE,
        max_results=MAX_DETS, score_threshold=0.0))

    def run(rgb):
        res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        out = []
        for d in res.detections:
            b = d.bounding_box
            out.append((d.categories[0].category_name, d.categories[0].score,
                        [b.origin_x, b.origin_y, b.width, b.height]))
        return out
    return run


def main():
    model = Path(sys.argv[1]) if len(sys.argv) > 1 else MODEL
    run = detector(model)
    dets = {c: [] for c in CLASSES.values()}
    gts = {c: {} for c in CLASSES.values()}
    t0, n, unknown = time.time(), 0, set()
    for image_id, rgb, boxes in val_frames():
        for c, bs in boxes.items():
            gts[c][image_id] = bs
        for name, score, box in run(rgb):
            if name in dets:
                dets[name].append((image_id, score, box))
            else:
                unknown.add(name)
        n += 1
        if n % 500 == 0:
            print(n, "frames", round(time.time() - t0), "s", flush=True)
    report = {"protocol": "docs/stability-protocol.md section 7", "model": model.name,
              "model_bytes": model.stat().st_size, "how": "tflite via MediaPipe Tasks, local COCO-style AP code",
              "split": "validation subjects 8-10", "frames": n, "max_dets": MAX_DETS,
              "unknown_labels": sorted(unknown), "ap": summarise(dets, gts),
              "seconds": round(time.time() - t0)}
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / "fall_ap_section7.json"
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    print("written", out)


if __name__ == "__main__":
    main()
