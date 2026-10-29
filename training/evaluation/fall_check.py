"""CAUCAFall fall-detection check (docs/stability-protocol.md). Data: CC BY 4.0, kept local.

    python training/evaluation/fall_check.py cache [--workers 3]   # MediaPipe on every .avi (production settings)
    python training/evaluation/fall_check.py dev                   # odd subjects: free to iterate
    python training/evaluation/fall_check.py test                  # even subjects: run ONCE, frozen detector
    python training/evaluation/fall_check.py hfd                   # §3: ported taufeeque9 LSTM, all subjects, ONCE
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

ROOT = HERE.parent / "data" / "caucafall"
CACHE = ROOT / "pose_cache"
RESULTS = HERE / "results"


def clips() -> list[dict]:
    out = []
    for avi in sorted((ROOT / "extracted").rglob("*.avi")):
        activity = avi.parent.name
        m = re.search(r"(\d+)", avi.parent.parent.name)
        if not m:
            continue
        subject = int(m.group(1))
        out.append({"subject": subject, "activity": activity, "fall": activity.lower().startswith("fall"),
                    "video": str(avi), "key": f"s{subject:02d}_{re.sub(r'[^a-z]+', '_', activity.lower()).strip('_')}"})
    return out


def cache_one(c: dict) -> str:
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import check_recording
    from gait_engine.video_input import open_video
    out = CACHE / f"{c['key']}.npz"
    if out.exists():
        return f"{out.name} cached"
    cfg = EngineConfig.from_env()
    chk = check_recording(lambda: open_video(c["video"], cfg.limits), cfg)
    seq = chk.pose
    if seq is None:
        return f"{out.name} unreadable {[i.code for i in chk.quality.issues]}"
    lm = np.full((len(seq.frames), 33, 4), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            lm[i] = f.landmarks
    np.savez_compressed(out, landmarks=lm, timestamps_ms=np.array([f.timestamp_ms for f in seq.frames]),
                        decoded=np.array([f.decoded for f in seq.frames]),
                        luma=np.array([np.nan if f.mean_luma is None else f.mean_luma for f in seq.frames]),
                        people=np.array([f.people for f in seq.frames]), fps=seq.source.fps, width=seq.source.width,
                        height=seq.source.height, frame_count=len(seq.frames), model=seq.model, name=seq.source.name)
    posed = int(np.sum(~np.isnan(lm).all(axis=(1, 2))))
    return f"{out.name}: {len(seq.frames)} frames, pose in {posed}"


def run(split: str) -> dict:
    from evaluate import load_pose
    from gait_engine.stability import detect_fall
    keep = 1 if split == "dev" else 0
    rows = []
    for c in clips():
        if c["subject"] % 2 != keep:
            continue
        path = CACHE / f"{c['key']}.npz"
        if not path.exists():
            continue
        seq = load_pose(path)
        ev = detect_fall(seq)
        posed = sum(f.landmarks is not None for f in seq.frames) / max(1, len(seq.frames))
        rows.append({**{k: c[k] for k in ("subject", "activity", "fall", "key")}, "detected": ev is not None,
                     "time_s": None if ev is None else ev.time_s, "reason": None if ev is None else ev.reason,
                     "aspect": None if ev is None else ev.aspect, "head_hip": None if ev is None else ev.head_hip,
                     "pose_coverage": round(posed, 3)})
    falls = [r for r in rows if r["fall"]]
    adl = [r for r in rows if not r["fall"]]
    sens = sum(r["detected"] for r in falls) / len(falls) if falls else None
    spec = sum(not r["detected"] for r in adl) / len(adl) if adl else None
    rep = {"split": split, "clips": len(rows), "fall_clips": len(falls), "adl_clips": len(adl),
           "sensitivity": sens, "specificity": spec,
           "passes": bool(sens is not None and spec is not None and sens >= 0.9 and spec >= 0.9),
           "missed": [r["key"] for r in falls if not r["detected"]],
           "false_alarms": [r["key"] for r in adl if r["detected"]], "rows": rows}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"fall_{split}.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def summary(rows: list[dict]) -> dict:
    falls = [r for r in rows if r["fall"]]
    adl = [r for r in rows if not r["fall"]]
    sens = sum(r["detected"] for r in falls) / len(falls) if falls else None
    spec = sum(not r["detected"] for r in adl) / len(adl) if adl else None
    return {"clips": len(rows), "fall_clips": len(falls), "adl_clips": len(adl), "sensitivity": sens,
            "specificity": spec,
            "passes": bool(sens is not None and spec is not None and sens >= 0.9 and spec >= 0.9),
            "missed": [r["key"] for r in falls if not r["detected"]],
            "false_alarms": [r["key"] for r in adl if r["detected"]]}


def run_hfd() -> dict:
    """docs/stability-protocol.md §3: a clip is a fall if any frame ends as the authors' FALL label."""
    from hfd_port.hfd import LSTM, run_sequence
    model = LSTM()
    rows = []
    for c in clips():
        path = CACHE / f"{c['key']}.npz"
        if not path.exists():
            continue
        d = np.load(path, allow_pickle=False)
        lm, ts = d["landmarks"], d["timestamps_ms"]
        frames = [(float(ts[i]) / 1000, None if np.isnan(lm[i]).all() else lm[i]) for i in range(len(lm))]
        pred = run_sequence(frames, int(d["width"]), int(d["height"]), model)
        fall_frames = [i for i, p in enumerate(pred) if p == 0]
        rows.append({**{k: c[k] for k in ("subject", "activity", "fall", "key")}, "detected": bool(fall_frames),
                     "time_s": None if not fall_frames else round(frames[fall_frames[0]][0] - frames[0][0], 2),
                     "fall_frames": len(fall_frames), "warning_frames": sum(p == 7 for p in pred),
                     "warning_or_fall": any(p in (0, 7) for p in pred),
                     "pose_coverage": round(float(np.mean(~np.isnan(lm).all(axis=(1, 2)))), 3)})
    rep = {"split": "hfd_all", **summary(rows),
           "even_subjects": summary([r for r in rows if r["subject"] % 2 == 0]),
           "odd_subjects": summary([r for r in rows if r["subject"] % 2 == 1]),
           "warning_counted_descriptive": summary([{**r, "detected": r["warning_or_fall"]} for r in rows]),
           "rows": rows}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "fall_hfd.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def main():
    what = sys.argv[1]
    if what == "hfd":
        rep = run_hfd()
        print({k: v for k, v in rep.items() if k != "rows"})
        for r in rep["rows"]:
            print(f"  {r['key']:28s} fall={r['fall']!s:5s} detected={r['detected']!s:5s} pose={r['pose_coverage']:.2f} "
                  f"fall_frames={r['fall_frames']} warning_frames={r['warning_frames']} t={r['time_s']}")
        return
    if what == "cache":
        CACHE.mkdir(exist_ok=True)
        workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
        cs = clips()
        print(f"{len(cs)} clips", flush=True)
        with ProcessPoolExecutor(workers) as ex:
            for msg in ex.map(cache_one, cs):
                print(msg, flush=True)
        return
    rep = run(what)
    print({k: v for k, v in rep.items() if k != "rows"})
    for r in rep["rows"]:
        print(f"  {r['key']:28s} fall={r['fall']!s:5s} detected={r['detected']!s:5s} pose={r['pose_coverage']:.2f} "
              f"{r['reason'] or ''} aspect={r['aspect']} head_hip={r['head_hip']}")


if __name__ == "__main__":
    main()
