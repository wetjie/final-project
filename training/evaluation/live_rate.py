"""docs/live-fall-protocol.md LF-13: the live check replayed on saved camera recordings at 1, 3 and 5 frames a second.

    python training/evaluation/live_rate.py board <bursts_dir> [<bursts_dir> ...]   # labelled board recordings
    python training/evaluation/live_rate.py track <bursts_dir> [<bursts_dir> ...]   # the same, pose with tracking
    python training/evaluation/live_rate.py server <bursts_dir> [<bursts_dir> ...]  # the JPEGs through LivePose.track
    python training/evaluation/live_rate.py home <bursts_dir>                       # unlabelled walks: alerts raised
    python training/evaluation/live_rate.py home-track <bursts_dir>                 # the same, pose with tracking

The server's own code runs (app.live_fall.add_frame: same window, same detector, same "stood up" rule); only the pose
of each frame is computed once and reused, and the alert is collected instead of stored. Frames are picked as the
firmware picks them (the first frame at least the period after the last one). Where the picking starts is luck on the
real board, so on the labelled recordings every start within one period is replayed.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("backend", "gait_engine"):
    sys.path.insert(0, str(ROOT / p))
RESULTS = HERE / "results"
CACHE = HERE.parent / "data" / "live_rate_cache"
PERIODS = (1000, 333, 200)
EPOCH = datetime(2000, 1, 1)
# about when the fall starts, from the "what" text of results/fall_v7_labels.json (by eye, 13 Dec 2026)
FALL_S = {"d8ba2b8d": 3, "f32f2da2": 3.3, "ed56d4ed": 3, "d9864221": 7, "e1f86197": 3, "b918211f": 12, "d1a16660": 4,
          "4c62d9c2": 10, "771fff3b": 4, "dc6d68ca": 3, "41626024": 3}
EARLY_S = 1.5          # an alert whose fall time is earlier than this before the labelled fall is not that fall


def read(folder: Path):
    from app.burst_format import parse
    frames = []
    for c in sorted(folder.glob("*.pgb")):
        frames += parse(c.read_bytes(), 10_000, 10_000_000)
    return frames


def pick(times, period, start=0):
    out, last = [], None
    for i in range(start, len(times)):
        if last is None or times[i] - last >= period:
            out.append(i)
            last = times[i]
    return out


def poses(folder: Path, period: int):
    """(times ms, landmarks, w, h) of the frames the IMAGE-mode live pose saw (period 0 = every frame)."""
    out = CACHE / f"{folder.name[:8]}_{period}.npz"
    if not out.exists():
        import cv2
        cv2.setNumThreads(1)
        from flask import Flask
        import app.live_fall as lf
        frames = read(folder)
        if len(frames) < 2:
            return None
        if period:
            frames = [frames[i] for i in pick([ms for ms, _ in frames], period)]
        est, lm, size = lf.LivePose(), np.full((len(frames), 33, 4), np.nan), (0, 0)
        with Flask("pose").app_context():
            for i, (_, jpg) in enumerate(frames):
                got = est(jpg)
                if got:
                    size = got[1:]
                    if got[0]:
                        lm[i] = got[0][0]
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out, t=np.array([ms for ms, _ in frames]), lm=lm, w=size[0], h=size[1])
    d = np.load(out)
    return d["t"], d["lm"], int(d["w"]), int(d["h"])


def replay(t, lm, w, h, idx, est=None, jpegs=None):
    """The live alerts for these frames: [(fall time s, alert time s, reason)], times from the recording's start.
    With `est` and `jpegs` the poses come from that estimator, as on the server, instead of `lm`."""
    from flask import Flask
    import app.alerts as alerts
    import app.live_fall as lf
    app = Flask("replay")
    app.config.update(LIVE_WINDOW_S=15, LIVE_ALERT_GAP_S=120, LIVE_TRACK=True)      # the defaults of app/config.py
    app.extensions["live_pose"] = est or (lambda i: ([] if np.isnan(lm[i]).all() else [lm[i]], w, h))
    raised, now = [], [0.0]

    def collect(device, event, jpeg, new_fall=False, frame_at=None):
        raised.append((round(float((frame_at - EPOCH).total_seconds() - t[0] / 1000), 2),
                       round(float(now[0] - t[0] / 1000), 2),
                       event.reason))
        return True
    alerts.live_fall_alert = collect
    lf.reset()
    with app.app_context():
        for i in idx:
            now[0] = t[i] / 1000
            lf.add_frame(SimpleNamespace(id="cam"), jpegs[i] if jpegs else int(i), now[0], EPOCH + timedelta(seconds=now[0]))
    return raised


def one_board(folder):
    got = poses(Path(folder), 0)
    if got is None:
        return None
    t, lm, w, h = got
    res = {}
    for period in PERIODS:
        starts = [i for i in range(len(t)) if t[i] - t[0] < period]
        res[str(period)] = [replay(t, lm, w, h, pick(t, period, s)) for s in starts]
    return Path(folder).name[:8], res


def track(folder, periods=PERIODS + (1,), all_starts=True):
    """As one_board, but each replay's frames go through one VIDEO-mode landmarker (it tracks the person from frame to
    frame, as the recorded path does), which the live check does not do today."""
    import cv2
    cv2.setNumThreads(1)
    import app.live_fall as lf                       # noqa: F401  (load_engine's path)
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode
    from gait_engine.config import EngineConfig
    frames = read(Path(folder))
    if len(frames) < 2:
        return None
    t = np.array([ms for ms, _ in frames])

    def rgb(i):
        return cv2.cvtColor(cv2.imdecode(np.frombuffer(frames[i][1], np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    h, w = rgb(0).shape[:2]
    model = Path(EngineConfig.from_env().pose.model_path).read_bytes()
    res = {}
    for period in periods:                           # 1 ms = every frame, the most the live check could ever see
        runs = []
        for s in [i for i in range(len(t)) if t[i] - t[0] < (period if all_starts else 1)]:
            idx, lm = pick(t, period, s), np.full((len(t), 33, 4), np.nan)
            with PoseLandmarker.create_from_options(PoseLandmarkerOptions(
                    base_options=BaseOptions(model_asset_buffer=model), running_mode=RunningMode.VIDEO,
                    num_poses=1)) as marker:
                for i in idx:
                    got = marker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb(i)), int(t[i]))
                    if got.pose_landmarks:
                        lm[i] = [[p.x, p.y, p.z, p.visibility] for p in got.pose_landmarks[0]]
            runs.append(replay(t, lm, w, h, idx))
        res[str(period)] = runs
    return Path(folder).name[:8], res


def server(folder):
    """The server's own code from JPEG to alert (LF-14), at the firmware's 3 frames a second, every start."""
    import cv2
    cv2.setNumThreads(1)
    import app.live_fall as lf
    frames = read(Path(folder))
    if len(frames) < 2:
        return None
    t = np.array([ms for ms, _ in frames])
    starts = [i for i in range(len(t)) if t[i] - t[0] < 333]
    return Path(folder).name[:8], {"333": [replay(t, None, 0, 0, pick(t, 333, s), lf.LivePose(), [j for _, j in frames])
                                           for s in starts]}


def one_home(folder):
    got = poses(Path(folder), 333)
    if got is None:
        return None
    t, lm, w, h = got
    return Path(folder).name[:8], {"333": replay(t, lm, w, h, range(len(t))),
                                   "1000": replay(t, lm, w, h, pick(t, 950))}


def home_track(folder):
    got = track(folder, (1000, 333), all_starts=False)
    return got and (got[0], {p: runs[0] for p, runs in got[1].items()})


def run(fn, folders):
    with ProcessPoolExecutor(6) as pool:
        return dict(r for r in pool.map(fn, map(str, folders)) if r)


def board(dirs, fn=one_board, name="live_rate_board.json"):
    labels = json.loads((RESULTS / "fall_v7_labels.json").read_text(encoding="utf-8"))
    res = run(fn, [d for x in dirs for d in sorted(Path(x).glob("*_burst"))])
    (RESULTS / name).write_text(json.dumps(res, indent=1), encoding="utf-8")
    total = {p: [[], [], [], []] for p in next(iter(res.values()))}
    for key, r in res.items():
        lab = labels.get(key, {"exclude": "no label"})
        line = []
        for p, runs in r.items():
            fall = FALL_S.get(key)
            any_ = [len(x) > 0 for x in runs]
            right = [any(f >= fall - EARLY_S for f, _, _ in x) for x in runs] if fall else any_
            late = [min(a for f, a, _ in x if f >= fall - EARLY_S) - fall for x, ok in zip(runs, right) if ok and fall]
            line.append(f"{p}ms {sum(right)}/{len(runs)}" + (f" (any {sum(any_)})" if any_ != right else "")
                        + (f" +{np.median(late):.1f}s" if late else ""))
            if "exclude" not in lab:
                g = total[p]
                if lab["fall"]:
                    g[0].append(np.mean(right)); g[1].append(np.mean(any_)); g[3] += late
                else:
                    g[2].append(np.mean(any_))
        print(key, "EXCL" if "exclude" in lab else "FALL" if lab["fall"] else "none", " | ".join(line))
    for p, (right, any_, false, late) in total.items():
        print(f"{p} ms: falls found {sum(right):.2f} of {len(right)} (any alert {sum(any_):.2f}); non-falls alerted "
              f"{sum(false):.2f} of {len(false)}; alert after the fall, median {np.median(late):.1f} s")


def home(folder, fn=one_home, name="live_rate_home.json"):
    res = run(fn, sorted(Path(folder).glob("*_burst")))
    (RESULTS / name).write_text(json.dumps(res, indent=1), encoding="utf-8")
    for p in ("1000", "333"):
        print(p, "ms:", sum(bool(r[p]) for r in res.values()), "of", len(res), "recordings raised an alert")
    for k, r in res.items():
        if r["1000"] or r["333"]:
            print(k, "1000:", r["1000"], "333:", r["333"])


if __name__ == "__main__":
    {"board": board, "server": lambda a: board(a, server, "live_rate_server.json"), "track": lambda a: board(a, track, "live_rate_track.json"),
     "home": lambda a: home(a[0]), "home-track": lambda a: home(a[0], home_track, "live_rate_home_track.json")}[sys.argv[1]](sys.argv[2:])
