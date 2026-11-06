"""docs/placement-protocol.md, chair/bag problem: how often does the pose sit on a still object, and do strides fall there?

Splits each cached home recording into pose tracks at pose jumps (hip midpoint moves more than 0.5 torso lengths
sideways between posed frames, or the torso length changes by more than 40 %). A track of at least 1 s whose hip
midpoint and torso size barely change while the recording has another, moving track is a candidate object.
Prints the candidates and the stored strides that start inside them, and saves a contact sheet per candidate for
looking at. Diagnosis only; nothing in the engine changes.

    python training/evaluation/object_pose_scan.py
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DB = ROOT / "backend" / "instance" / "papa_go.db"
CACHE = ROOT / "training" / "data" / "home" / "pose_cache"
JUMP, SIZE_JUMP = 0.5, 0.4
STILL_RANGE = 0.15       # torso lengths: hip range of a still track
MIN_TRACK_S = 1.0


def tracks(t, lm, w, h):
    posed = np.where(~np.isnan(lm[:, 0, 0]))[0]
    px = lm[:, :, :2] * [w, h]
    torso = np.linalg.norm(px[:, [11, 12]].mean(1) - px[:, [23, 24]].mean(1), axis=1)
    hip = px[:, [23, 24], 0].mean(1)
    out, cur = [], []
    for i in posed:
        if cur:
            j = cur[-1]
            if (abs(hip[i] - hip[j]) > JUMP * max(torso[i], 1) or
                    abs(torso[i] - torso[j]) > SIZE_JUMP * max(torso[j], 1) or t[i] - t[j] > 0.5):
                out.append(cur)
                cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    res = []
    for tr in out:
        tr = np.array(tr)
        dur = t[tr[-1]] - t[tr[0]]
        med = np.median(torso[tr])
        res.append({"start": float(t[tr[0]] - t[0]), "end": float(t[tr[-1]] - t[0]), "dur": float(dur),
                    "hip_range": float(np.ptp(hip[tr]) / med) if med > 0 else np.inf,
                    "size_range": float(np.ptp(torso[tr]) / med) if med > 0 else np.inf, "frames": len(tr)})
    return res


def main() -> None:
    c = sqlite3.connect(DB)
    n_rec = n_obj = n_strides_in = n_strides = 0
    for f in sorted(CACHE.glob("*.npz")):
        d = np.load(f)
        if "view" not in d.files or str(d["view"]) != "front":
            continue
        n_rec += 1
        tr = tracks(d["t"], d["landmarks"], float(d["width"]), float(d["height"]))
        moving = [x for x in tr if x["dur"] >= MIN_TRACK_S and x["hip_range"] > STILL_RANGE * 3]
        objects = [x for x in tr if x["dur"] >= MIN_TRACK_S and x["hip_range"] < STILL_RANGE
                   and x["size_range"] < STILL_RANGE] if moving else []
        strides = [s for (s,) in c.execute("select st.start_s from gait_strides st join gait_analyses a on "
                                           "a.id = st.analysis_id where a.session_id = ?", (f.stem,))]
        t0 = float(d["t"][0])
        rel = [s - t0 if s > 1e6 else s for s in strides]          # stored start_s may be absolute or relative
        n_strides += len(rel)
        if objects:
            n_obj += 1
            inside = [s for s in rel if any(o["start"] - 0.2 <= s <= o["end"] for o in objects)]
            n_strides_in += len(inside)
            print(f.stem[:8], [(round(o["start"], 1), round(o["end"], 1), round(o["hip_range"], 2)) for o in objects],
                  "strides inside", len(inside), "of", len(rel))
    print(f"{n_rec} front recordings; {n_obj} with a still-object track; strides inside them {n_strides_in} of {n_strides}")


if __name__ == "__main__":
    main()
