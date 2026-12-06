"""docs/stability-protocol.md §7: train a MediaPipe Model Maker object detector on CAUCAFall's per-frame labels.

Runs on Google Colab with a GPU (MediaPipe Model Maker does not install on Windows). It downloads CAUCAFall
(CC BY 4.0, Mendeley version 4) itself; nothing from the owner's computer is uploaded.

Classes: CAUCAFall class 0 "nofall" -> `upright`, class 1 "fall" -> `fallen` (COCO id 0 is MediaPipe's background).
Split by person: subjects 1-7 train, 8-10 validation. MobileNet-V2 spec, default hyper-parameters, 30 epochs (18 in the 5 Dec 2026 run, see the protocol's changes).
Output: /content/fall_detector.tflite and /content/fall_detector_metrics.json (copied to Google Drive when mounted).

Two stages (5 Dec 2026, waiting for a free GPU), same data and model as one run:
    python train.py prepare   # CPU is enough: download + COCO folders, zipped to Drive (DRIVE_DIR)
    python train.py train     # GPU: unzip from Drive if needed, train, export; results to Drive
    python train.py export    # CPU: rebuild from Drive's final_ckpt, export the tflite, evaluate (5 Dec 2026)
    python train.py           # both, as before
"""
import json
import os
import re
import subprocess
import sys
import zipfile

ZIP_URL = "https://data.mendeley.com/public-api/zip/7w7fccy7ky/download/4"
ZIP = "/content/caucafall.zip"
OUT = "/content/fall_coco"
TRAIN_SUBJECTS, VAL_SUBJECTS = set(range(1, 8)), {8, 9, 10}
LONGER_SIDE = 640
EPOCHS = int(os.environ.get("EPOCHS", 30))   # 5 Dec 2026 run: EPOCHS=18 (docs/stability-protocol.md, changes)
DRIVE_DIR = "/content/drive/MyDrive/gaitsafe_fall"     # used only when Google Drive is mounted
PACK = "fall_coco.zip"


def sh(cmd):
    print("+", cmd, flush=True)
    subprocess.run(cmd, shell=True, check=True)


def download():
    if not os.path.exists(ZIP) or os.path.getsize(ZIP) < 8_000_000_000:
        sh(f"wget -q -c -O {ZIP} '{ZIP_URL}'")
    print("zip", round(os.path.getsize(ZIP) / 1e9, 2), "GB", flush=True)


def build():
    """Each labelled frame -> a JPEG (longer side 640) and its box in COCO form, per split."""
    import cv2
    import numpy as np
    outer = zipfile.ZipFile(ZIP)
    inner_names = [n for n in outer.namelist() if n.lower().endswith(".zip")]
    z = outer if not inner_names else zipfile.ZipFile(outer.open(inner_names[0]))   # the download wraps one zip
    names = set(z.namelist())
    frames = sorted(n for n in names if n.lower().endswith(".png"))
    coco = {s: {"images": [], "annotations": [],
                "categories": [{"id": 0, "name": "background"}, {"id": 1, "name": "upright"},
                               {"id": 2, "name": "fallen"}]} for s in ("train", "val")}
    counts = {"train": [0, 0], "val": [0, 0], "skipped": 0}
    for n in frames:
        m = re.search(r"Subject\.(\d+)/", n)
        label = n[:-4] + ".txt"
        if not m or label not in names:
            counts["skipped"] += 1
            continue
        subject = int(m.group(1))
        split = "train" if subject in TRAIN_SUBJECTS else "val" if subject in VAL_SUBJECTS else None
        rows = [r.split() for r in z.read(label).decode().splitlines() if r.strip()]
        if split is None or not rows:
            counts["skipped"] += 1
            continue
        img = cv2.imdecode(np.frombuffer(z.read(n), np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            counts["skipped"] += 1
            continue
        h, w = img.shape[:2]
        k = LONGER_SIDE / max(w, h)
        img = cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
        h, w = img.shape[:2]
        os.makedirs(f"{OUT}/{split}/images", exist_ok=True)
        image_id = len(coco[split]["images"]) + 1
        file_name = f"s{subject:02d}_{image_id:06d}.jpg"
        cv2.imwrite(f"{OUT}/{split}/images/{file_name}", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        coco[split]["images"].append({"id": image_id, "file_name": file_name, "width": w, "height": h})
        for r in rows:
            cls, cx, cy, bw, bh = int(r[0]), *map(float, r[1:5])
            box = [(cx - bw / 2) * w, (cy - bh / 2) * h, bw * w, bh * h]
            coco[split]["annotations"].append({"id": len(coco[split]["annotations"]) + 1, "image_id": image_id,
                                               "category_id": 2 if cls == 1 else 1, "bbox": box,
                                               "area": box[2] * box[3], "iscrowd": 0})
            counts[split][1 if cls == 1 else 0] += 1
    for s in ("train", "val"):
        with open(f"{OUT}/{s}/labels.json", "w") as f:
            json.dump(coco[s], f)
    print("boxes [upright, fallen]:", counts, flush=True)
    return counts


def train(counts):
    from mediapipe_model_maker import object_detector
    train_data = object_detector.Dataset.from_coco_folder(f"{OUT}/train", cache_dir="/content/cache_train")
    val_data = object_detector.Dataset.from_coco_folder(f"{OUT}/val", cache_dir="/content/cache_val")
    hparams = object_detector.HParams(export_dir="/content/exported", epochs=EPOCHS)
    options = object_detector.ObjectDetectorOptions(supported_model=object_detector.SupportedModels.MOBILENET_V2,
                                                    hparams=hparams)
    model = object_detector.ObjectDetector.create(train_data=train_data, validation_data=val_data, options=options)
    loss, metrics = model.evaluate(val_data, batch_size=4)
    model.export_model("fall_detector.tflite")
    os.system("cp /content/exported/fall_detector.tflite /content/fall_detector.tflite")
    report = {"protocol": "docs/stability-protocol.md section 7", "epochs": EPOCHS, "split": "train 1-7, val 8-10",
              "boxes": counts, "val_loss": [float(x) for x in loss],
              "val_coco": {k: float(v) for k, v in metrics.items()}}
    with open("/content/fall_detector_metrics.json", "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report, indent=1), flush=True)


def pack(counts):
    """The COCO folders as one zip on Drive, so a GPU runtime can start training at once."""
    os.makedirs(DRIVE_DIR, exist_ok=True)
    sh(f"cd /content && zip -q -r -0 /content/{PACK} fall_coco")
    sh(f"cp /content/{PACK} {DRIVE_DIR}/{PACK}")
    with open(f"{DRIVE_DIR}/counts.json", "w") as f:
        json.dump(counts, f)
    print("packed to", f"{DRIVE_DIR}/{PACK}", round(os.path.getsize(f"{DRIVE_DIR}/{PACK}") / 1e9, 2), "GB", flush=True)


def unpack():
    if not os.path.isdir(f"{OUT}/train"):
        sh(f"cp {DRIVE_DIR}/{PACK} /content/{PACK} && cd /content && unzip -q -o {PACK}")
    with open(f"{DRIVE_DIR}/counts.json") as f:
        return json.load(f)


def export_from_ckpt(counts):
    """CPU is enough: rebuild the model from Drive's final_ckpt (saved by `train`), export, then evaluate.

    5 Dec 2026: the GPU runtime ended while `train` was still computing the final COCO metrics, after
    float_ckpt had been copied to {DRIVE_DIR}/final_ckpt. Same spec, labels and default options as `train`.
    """
    from mediapipe_model_maker import object_detector
    from mediapipe_model_maker.python.vision.object_detector.model_options import ObjectDetectorModelOptions
    ckpt_dir = "/content/exported"
    os.makedirs(ckpt_dir, exist_ok=True)
    for name in ("float_ckpt.data-00000-of-00001", "float_ckpt.index"):
        sh(f"cp {DRIVE_DIR}/final_ckpt/{name} {ckpt_dir}/{name}")
    val_data = object_detector.Dataset.from_coco_folder(f"{OUT}/val", cache_dir="/content/cache_val")
    options = object_detector.ObjectDetectorOptions(supported_model=object_detector.SupportedModels.MOBILENET_V2,
                                                    hparams=object_detector.HParams(export_dir=ckpt_dir,
                                                                                    epochs=EPOCHS))
    model = object_detector.ObjectDetector(
        model_spec=object_detector.SupportedModels.get(options.supported_model),
        label_names=val_data.label_names, hparams=options.hparams,
        model_options=ObjectDetectorModelOptions())     # create() fills this default in when None
    model.restore_float_ckpt()
    model.export_model("fall_detector.tflite")         # first, so a cut-off session still leaves the model
    sh(f"cp {ckpt_dir}/fall_detector.tflite /content/fall_detector.tflite")
    save_results()
    loss, metrics = model.evaluate(val_data, batch_size=4)
    report = {"protocol": "docs/stability-protocol.md section 7", "epochs": EPOCHS, "split": "train 1-7, val 8-10",
              "boxes": counts, "restored_from": "final_ckpt (GPU runtime ended before the final metrics)",
              "val_loss": [float(x) for x in loss], "val_coco": {k: float(v) for k, v in metrics.items()}}
    with open("/content/fall_detector_metrics.json", "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report, indent=1), flush=True)


def save_results():
    if os.path.isdir("/content/drive/MyDrive"):
        os.makedirs(DRIVE_DIR, exist_ok=True)
        for name in ("fall_detector.tflite", "fall_detector_metrics.json"):
            if os.path.exists(f"/content/{name}"):
                sh(f"cp /content/{name} {DRIVE_DIR}/{name}")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage == "prepare":
        download()
        pack(build())
    elif stage == "train":
        train(unpack())
        save_results()
    elif stage == "export":
        export_from_ckpt(unpack())
        save_results()
    else:
        download()
        counts = build()
        train(counts)
        save_results()
    print("DONE", stage, flush=True)
