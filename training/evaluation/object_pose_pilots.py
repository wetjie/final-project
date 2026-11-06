"""Chair problem on the 19 living-room pilot recordings (a chair stood in the picture): pose tracks split at jumps
(object_pose_scan.tracks), still tracks while another track moves, and whether any measured stride starts inside a
still track. Saves a contact sheet of each still track's frames for looking at. Diagnosis only.

    python training/evaluation/object_pose_pilots.py [--workers 3]
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "gait_engine"))
sys.path.insert(0, str(HERE))
from object_pose_scan import MIN_TRACK_S, STILL_RANGE, tracks  # noqa: E402

VIDEOS = sorted((ROOT / "backend" / "instance" / "kept_videos").glob("viewer_2026-10-28_*/*.webm"))
SHEETS = HERE / "results" / "object_pose_sheets"


def one(path: str) -> str:
    import cv2
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording, measure_for_view
    from gait_engine.video_input import open_video
    cfg = EngineConfig.from_env()
    chk = check_recording(lambda: open_video(path, cfg.limits), cfg)
    seq, q = chk.pose, chk.quality
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    tr = tracks(t, lm, seq.source.width, seq.source.height)
    moving = [x for x in tr if x["dur"] >= MIN_TRACK_S and x["hip_range"] > STILL_RANGE * 3]
    still = [x for x in tr if x["dur"] >= 0.3 and x["hip_range"] < STILL_RANGE and x["size_range"] < STILL_RANGE]
    strides = measure_for_view(seq, q.view, cfg).strides if q.passed else []
    inside = [s.start_s for s in strides if any(o["start"] - 0.2 <= s.start_s - t[0] <= o["end"] for o in still)]
    name = Path(path).name
    if still:
        cap = cv2.VideoCapture(path)
        ims = []
        for o in still[:2]:
            for k in range(3):
                ts = o["start"] + k * (o["end"] - o["start"]) / 2
                cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000)
                ok, im = cap.read()
                if ok:
                    i = int(np.argmin(abs(t - t[0] - ts)))
                    if not np.isnan(lm[i, 0, 0]):
                        for a, b in ((11, 12), (23, 24), (11, 23), (12, 24), (23, 27), (24, 28)):
                            cv2.line(im, tuple(int(v) for v in lm[i, a, :2] * im.shape[1::-1]),
                                     tuple(int(v) for v in lm[i, b, :2] * im.shape[1::-1]), (0, 255, 0), 3)
                    ims.append(cv2.resize(im, (320, 180)))
        if ims:
            SHEETS.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(SHEETS / f"{name}.jpg"), np.hstack(ims))
    return (f"{name} passed {q.passed} strides {len(strides)} moving {len(moving)} still "
            f"{[(round(o['start'], 1), round(o['end'], 1)) for o in still]} strides inside still {len(inside)}")


def main() -> None:
    n = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
    with ProcessPoolExecutor(n) as ex:
        for msg in ex.map(one, [str(p) for p in VIDEOS]):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
