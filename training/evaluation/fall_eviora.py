"""docs/stability-protocol.md §9, extra test: EVIORA-HAR (CC BY-NC 4.0; test only, never for choosing values).

    python training/evaluation/fall_eviora.py peek    # file layout and one CSV's header (no scores)
    python training/evaluation/fall_eviora.py test    # ONCE: shipped §6 vs §9, per activity, camera and path

Reads the authors' MediaPipe pose CSVs straight from training/data/eviora/EVIORA_Classed.zip.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))

ZIP = HERE.parent / "data" / "eviora" / "EVIORA_Classed.zip"
RESULTS = HERE / "results"
FPS, W, H = 60.0, 1280, 720                    # README: every camera 1280 x 720 at 60 FPS
FALLS = {"A06": "fall forward", "A07": "fall sideward", "A08": "fall backward"}
ADL = {"A01": "walk", "A02": "stand-sit", "A03": "sit-stand", "A04": "sit-lay", "A05": "lay-sit"}
NAME = re.compile(r"KP_Mediapipe/(?P<cam>[^/]+)/(?P<act>A0[1-8])/(?P<file>[^/]+\.csv)$", re.I)


def entries(z: zipfile.ZipFile):
    for n in z.namelist():
        m = NAME.search(n)
        if m:
            yield n, m["cam"], m["act"].upper()


def read_landmarks(text: str) -> np.ndarray:
    """(frames, 33, 4) with visibility 1; NaN where the row has no pose (all zero or empty)."""
    rows = list(csv.reader(io.StringIO(text)))
    head, body = rows[0], rows[1:]
    cols = [i for i, h in enumerate(head) if re.search(r"(^|_)(x|y|z)(_|$)|^[xyz]\d+$|^\d+_[xyz]$", h.strip(), re.I)]
    if len(cols) != 99:                        # fall back: the last 99 numeric columns
        cols = list(range(len(head) - 99, len(head)))
    lm = np.full((len(body), 33, 4), np.nan)
    for i, r in enumerate(body):
        try:
            v = np.array([float(r[c]) if r[c] not in ("", "nan", "NaN") else np.nan for c in cols]).reshape(33, 3)
        except (ValueError, IndexError):
            continue
        if np.all(np.isnan(v)) or np.all(v == 0):
            continue
        lm[i, :, :3] = v
        lm[i, :, 3] = 1.0
    return lm


def peek():
    with zipfile.ZipFile(ZIP) as z:
        es = list(entries(z))
        counts = defaultdict(int)
        for _, cam, act in es:
            counts[(cam, act)] += 1
        for k in sorted(counts):
            print(k, counts[k])
        n = es[0][0]
        text = z.read(n).decode("utf-8", "replace")
        lines = text.splitlines()
        print(n, len(lines) - 1, "rows")
        print("header:", lines[0][:400])
        print("row 1:", lines[1][:400])
        lm = read_landmarks(text)
        ok = ~np.isnan(lm).all(axis=(1, 2))
        print("posed", int(ok.sum()), "x range", np.nanmin(lm[..., 0]), np.nanmax(lm[..., 0]),
              "y range", np.nanmin(lm[..., 1]), np.nanmax(lm[..., 1]))


def _seq(lm: np.ndarray, step: int):
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.video_input import SourceInfo
    idx = np.arange(0, len(lm), step)
    fps = FPS / step
    info = SourceInfo("video", "eviora", fps, len(idx), W, H)
    return PoseSequence(info, [PoseFrame(j, int(round(i * 1000 / FPS)), True, None, 1,
                                         None if np.isnan(lm[i]).all() else lm[i]) for j, i in enumerate(idx)])


def _score(args):
    name, text = args
    from gait_engine.stability import _detect_posture, detect_fall
    lm = read_landmarks(text)
    out = {}
    for path, step in (("recorded", 1), ("live", int(FPS))):
        seq = _seq(lm, step)
        a, b = _detect_posture(seq), detect_fall(seq)
        out[path] = {"s6": a is not None, "s9": b is not None,
                     "reason": None if b is None else b.reason}
    return name, out


def test():
    with zipfile.ZipFile(ZIP) as z:
        es = list(entries(z))
        jobs = ((n, z.read(n).decode("utf-8", "replace")) for n, _, _ in es)
        meta = {n: (cam, act) for n, cam, act in es}
        res = {}
        with ProcessPoolExecutor() as ex:
            for name, out in ex.map(_score, jobs, chunksize=8):
                res[name] = out
    table = defaultdict(lambda: [0, 0, 0])            # (path, cam, act) -> [n, s6 fired, s9 fired]
    for name, out in res.items():
        cam, act = meta[name]
        for path, o in out.items():
            for c in (cam, "all"):
                t = table[(path, c, act)]
                t[0] += 1
                t[1] += o["s6"]
                t[2] += o["s9"]
    rep = {"files": len(res), "rows": {f"{p}|{c}|{a}": v for (p, c, a), v in sorted(table.items())}}
    for path in ("recorded", "live"):
        for c in sorted({k[1] for k in table}):
            f = [table[(path, c, a)] for a in FALLS if (path, c, a) in table]
            d = [table[(path, c, a)] for a in ADL if (path, c, a) in table]
            nf, nd = sum(x[0] for x in f), sum(x[0] for x in d)
            if nf and nd:
                rep[f"{path}|{c}|summary"] = {
                    "s6": [round(sum(x[1] for x in f) / nf, 3), round(1 - sum(x[1] for x in d) / nd, 3)],
                    "s9": [round(sum(x[2] for x in f) / nf, 3), round(1 - sum(x[2] for x in d) / nd, 3)],
                    "falls": nf, "activities": nd}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "fall_v7_eviora.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for k, v in rep.items():
        if k.endswith("summary"):
            print(k, v)
    print("per activity, all cameras [n, s6 fired, s9 fired]:")
    for path in ("recorded", "live"):
        for a in [*FALLS, *ADL]:
            v = table.get((path, "all", a))
            if v:
                print(path, a, {**FALLS, **ADL}[a], v)


if __name__ == "__main__":
    {"peek": peek, "test": test}[sys.argv[1]]()
