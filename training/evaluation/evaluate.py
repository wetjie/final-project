"""Evaluate the gait engine against GPJATK motion capture (docs/accuracy-protocol.md).

    python evaluate.py --split dev            # iterate on this
    python evaluate.py --split test           # run ONCE, at the end
    python evaluate.py --split dev --fps 20   # ESP32-like frame rate (stress test)

Needs the pose cache from cache_poses.py. Writes results/<split>[_20fps].json
(per-walk rows, no video data) and prints the summary.
"""
from __future__ import annotations

import argparse
import os
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from gpjatk import MOCAP_HZ, ROOT, heights, load_camera, load_markers, sequences  # noqa: E402
from reference import reference_events, reference_metrics  # noqa: E402
from scoring import DISTANCES, TEMPORAL, events_summary, summarise  # noqa: E402

CACHE = ROOT / os.environ.get("GPJATK_POSE_CACHE", "pose_cache")   # another folder to compare pose settings
RESULTS = HERE / "results"
MARKERS = ["LHEE", "RHEE", "LTOE", "RTOE", "LPSI", "RPSI"]


def load_pose(path: Path, keep_fps: float | None = None):
    from gait_engine.pose import PoseFrame, PoseSequence
    from gait_engine.video_input import SourceInfo
    d = np.load(path, allow_pickle=False)
    lm, ts = d["landmarks"], d["timestamps_ms"]
    idx = np.arange(len(lm))
    fps = float(d["fps"])
    if keep_fps and keep_fps < fps:
        # drop frames evenly (25 -> 20 fps drops every 5th), keeping the real time stamps
        keep = np.floor(idx * keep_fps / fps) != np.floor((idx - 1) * keep_fps / fps)
        idx, fps = idx[keep], keep_fps
    info = SourceInfo("video", str(d["name"]), fps, len(idx), int(d["width"]), int(d["height"]))
    frames = [PoseFrame(j, int(ts[i]), bool(d["decoded"][i]), None if np.isnan(d["luma"][i]) else float(d["luma"][i]),
                        int(d["people"][i]), None if np.isnan(lm[i]).all() else lm[i]) for j, i in enumerate(idx)]
    return PoseSequence(info, frames, model=str(d["model"]))


def true_view(cam, sacrum_xy: np.ndarray, direction: np.ndarray) -> str:
    to_cam = cam.centre_world[:2] / 1000 - sacrum_xy
    to_cam = to_cam / np.linalg.norm(to_cam)
    ang = np.degrees(np.arccos(np.clip(direction @ to_cam, -1, 1)))
    if ang <= 30:
        return "front_towards"
    if ang >= 150:
        return "front_away"
    if 60 <= ang <= 120:
        return "side"
    return "oblique"


def engine_events(events: dict | None) -> dict:
    out = {}
    for side in ("left", "right"):
        for kind in ("hs", "to"):
            out[f"{side}_{kind}"] = [float(e["time"]) for e in (events or {}).get(f"{side}_{kind}", [])]
    return out


def evaluate_walk(s: dict, cam_name: str, cfg, keep_fps=None) -> dict | None:
    from gait_engine.pipeline import measure_for_view
    from gait_engine.quality import assess
    from gait_engine.schemas import MeasurementStatus, SubjectInfo
    pose_path = CACHE / f"{s['id']}_{cam_name}.npz"
    if not pose_path.exists():
        return None
    seq_dir = ROOT / "Sequences" / s["id"]
    cam = load_camera(seq_dir / "Calibration" / f"{cam_name}.xml")
    mk, first = load_markers(seq_dir / "MoCap" / f"{s['id']}.c3d", MARKERS)
    # video frame v <-> mocap sample v*4 - (first - 1); crop to the video window +- 1 s for filtering
    i0 = s["start"] * 4 - (first - 1)
    i1 = i0 + s["frames"] * 4
    pad = int(MOCAP_HZ)
    a, b = max(0, i0 - pad), min(len(mk["LHEE"]), i1 + pad)
    m = {"sacrum": (mk["LPSI"][a:b] + mk["RPSI"][a:b]) / 2 / 1000,
         "l_heel": mk["LHEE"][a:b] / 1000, "r_heel": mk["RHEE"][a:b] / 1000,
         "l_toe": mk["LTOE"][a:b] / 1000, "r_toe": mk["RTOE"][a:b] / 1000}
    t_video0 = (i0 - a) / MOCAP_HZ                       # reference time of video frame 0
    t_video1 = t_video0 + s["frames"] / 25.0
    ref = reference_events(m, MOCAP_HZ, window=(t_video0, t_video1))
    rmet = reference_metrics(ref, t_video0, t_video1)
    sac_mid = np.nanmean(m["sacrum"][i0 - a:i1 - a, :2], axis=0)
    view = true_view(cam, sac_mid, ref.direction) if ref.direction.any() else "unknown"
    height = heights().get(s["person"])
    if height is not None:
        rmet.update({"stride_length": ref.stride_length_m, "walking_speed": ref.speed_mps,
                     "step_width": ref.step_width_m})
    ref_ev = {f"{side}_{kind}": [float(x - t_video0) for x in getattr(ref, kind)[side]
                                 if t_video0 <= x <= t_video1]
              for side in ("left", "right") for kind in ("hs", "to")} if ref.hs else {}

    seq = load_pose(pose_path, keep_fps)
    q = assess(seq, cfg.quality)
    est, det_ev, warnings, cycles = {}, {}, [], 0
    if q.passed:
        subject = SubjectInfo(height_m=height, camera_vfov_deg=cam.vfov_deg) if height else \
            SubjectInfo(camera_vfov_deg=cam.vfov_deg)
        mm = measure_for_view(seq, q.view, cfg, subject)
        est = {k: v.value for k, v in mm.metrics.items() if v.status is not MeasurementStatus.UNAVAILABLE}
        det_ev = engine_events(mm.events) if est.get("cadence") is not None else {}
        warnings, cycles = list(mm.warnings), mm.cycles_detected
    return {"seq": s["id"], "person": s["person"], "cam": cam_name, "true_view": view, "engine_view": q.view,
            "quality_passed": q.passed, "quality_issues": [i.code for i in q.issues], "ref": rmet,
            "ref_problems": ref.problems, "est": est, "cycles": cycles, "warnings": warnings,
            "ref_events": ref_ev, "det_events": det_ev}


def report(rows: list[dict]) -> dict:
    out = {}
    for view in ("front_towards", "front_away", "front", "side", "oblique"):
        sel = [r for r in rows if (r["true_view"].startswith("front") if view == "front" else r["true_view"] == view)
               and not r["ref_problems"]]
        if not sel:
            continue
        out[view] = {"walks": len(sel), "temporal": summarise(sel, TEMPORAL), "distances": summarise(sel, DISTANCES),
                     "events": events_summary([r for r in sel if r["det_events"]]),
                     "excluded_reference_problems": sum(1 for r in rows if r["true_view"] == view and r["ref_problems"])}
    return out


def print_report(rep: dict):
    for view, v in rep.items():
        print(f"\n== {view}: {v['walks']} walks (reference problems excluded: {v['excluded_reference_problems']})")
        for group in ("temporal", "distances"):
            for name, s in v[group].items():
                acc = "  -  " if s["mean_accuracy"] is None else f"{s['mean_accuracy']:.3f}"
                w10 = "  -  " if s["within_10pct"] is None else f"{s['within_10pct']:.2f}"
                mae = "  -  " if s["mae"] is None else f"{s['mae']:.3f}"
                bias = "  -  " if s["bias"] is None else f"{s['bias']:+.3f}"
                print(f"  {name:18s} acc {acc}  cover {s['coverage']:.2f} ({s['published']}/{s['walks']})  "
                      f"<=10% {w10}  MAE {mae}  bias {bias}  {'PASS' if s['passes'] else 'fail'}")
        e = v["events"]
        print(f"  events F1 {e['f1']:.3f} (P {e['precision']:.2f} R {e['recall']:.2f}, tp {e['tp']} fp {e['fp']} fn {e['fn']})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("dev", "test"), required=True)
    ap.add_argument("--fps", type=float, default=None)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    if args.split == "test":
        print("TEST SET: run once, with the final code (docs/accuracy-protocol.md)")
    from gait_engine.config import EngineConfig
    cfg = EngineConfig.from_env()
    seqs = [s for s in sequences() if s["mocap"] and (s["person"] % 2 == (1 if args.split == "dev" else 0))]
    rows = []
    for s in seqs[:args.limit]:
        for cam in ("c1", "c2", "c3", "c4"):
            try:
                r = evaluate_walk(s, cam, cfg, args.fps)
            except Exception as exc:          # a broken file must not hide the rest; it is reported
                print(f"{s['id']} {cam}: ERROR {type(exc).__name__}: {exc}")
                continue
            if r:
                rows.append(r)
    rep = report(rows)
    RESULTS.mkdir(exist_ok=True)
    name = f"{args.split}{'_%dfps' % args.fps if args.fps else ''}{os.environ.get('GPJATK_RESULTS_SUFFIX', '')}.json"
    (RESULTS / name).write_text(json.dumps({"report": rep, "rows": rows}, indent=1), encoding="utf-8")
    print_report(rep)


if __name__ == "__main__":
    main()
