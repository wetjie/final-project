"""Field check: corridor camera (ESP32 or phone, front view) against a reference for the
same walk, as fixed in docs/field-validation.md.

    python field_compare.py passes.csv [--height-cm 168] [--out results/field.json]

passes.csv (UTF-8, one row per corridor pass):

    pass,camera,reference,steps,seconds
    1,recordings/rec_01.json,phone/side_01.mp4,,
    2,corridor/front_02.mp4,phone/side_02.mp4,8,5.1

- camera: the front-view recording: a video file, or the JSON of GET /api/v1/recordings/{id}
  saved from the backend (an ESP32 burst is deleted after analysis; its result is not).
- reference: a phone video of the same pass filmed from the side (the side view passed the
  motion-capture check with 97-98 % for cadence / stride / step time), and/or
- steps, seconds: a manual count of heel strikes and the time between the first and last
  counted strike (cadence = (steps - 1) / seconds * 60). Leave empty if not counted.

Paths are relative to the CSV. Videos are analysed with the production engine; nothing is
uploaded anywhere. Per-pass results go to --out (keep it local: it describes a person).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

from scoring import accuracy  # noqa: E402

TIMING = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right")
PASS_ACCURACY = 0.80
PASS_COVERAGE = 0.80
MIN_PASSES = 5            # docs/field-validation.md


def _published(metrics: dict) -> dict:
    return {k: v["value"] for k, v in metrics.items() if v.get("status") != "unavailable" and v.get("value") is not None}


def analyse_video(path: Path, height_cm: float | None) -> dict:
    from gait_engine.pipeline import analyse
    from gait_engine.schemas import DataOrigin, SubjectInfo
    from gait_engine.video_input import open_video
    subject = SubjectInfo(height_m=height_cm / 100) if height_cm else None
    r = analyse(lambda: open_video(str(path)), DataOrigin.LOCAL_VIDEO, subject=subject).to_dict()
    return {"view": r["quality"]["view"], "passed": r["quality"]["passed"], "cycles": r["cycles_detected"],
            "metrics": _published(r["metrics"]), "issues": [i["code"] for i in r["quality"]["issues"]]}


def load_camera(path: Path, height_cm: float | None) -> dict:
    if path.suffix.lower() == ".json":
        d = json.loads(path.read_text(encoding="utf-8"))
        d = d.get("data", d)                       # the API envelope, or the bare record
        a = d.get("analysis") or {}
        q = a.get("quality") or {}
        return {"view": q.get("view"), "passed": q.get("passed"), "cycles": a.get("cycles_detected"),
                "metrics": _published(a.get("metrics") or {}), "issues": [i["code"] for i in q.get("issues", [])],
                "origin": d.get("origin")}
    return analyse_video(path, height_cm)


def manual_reference(steps: str, seconds: str) -> dict:
    if not steps or not seconds:
        return {}
    n, t = int(steps), float(seconds)
    if n < 3 or t <= 0:
        raise ValueError("a manual count needs at least 3 heel strikes and a positive time")
    step = t / (n - 1)
    return {"cadence": 60.0 / step, "step_time": step, "stride_time": 2 * step}


def compare(rows: list[dict]) -> dict:
    """Mean accuracy and coverage per metric, against the side-video reference and the manual count."""
    out = {}
    for ref_key in ("side_video", "manual"):
        per = {}
        for name in TIMING:
            pairs = [(r["camera"]["metrics"].get(name), r[ref_key][name]) for r in rows
                     if r.get(ref_key) and r[ref_key].get(name) is not None]
            if not pairs:
                continue
            got = [(e, f) for e, f in pairs if e is not None]
            acc = [accuracy(e, f) for e, f in got]
            per[name] = {"passes_compared": len(pairs), "published": len(got), "coverage": len(got) / len(pairs),
                         "mean_accuracy": float(np.mean(acc)) if acc else None,
                         "within_10pct": float(np.mean([a >= 0.9 for a in acc])) if acc else None,
                         "bias": float(np.mean([e - f for e, f in got])) if got else None}
            per[name]["passes"] = bool(acc and len(pairs) >= MIN_PASSES and per[name]["mean_accuracy"] >= PASS_ACCURACY
                                       and per[name]["coverage"] >= PASS_COVERAGE)
        out[ref_key] = per
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--height-cm", type=float, default=None, help="optional, for distance estimates")
    ap.add_argument("--out", type=Path, default=HERE / "results" / "field.json")
    args = ap.parse_args(argv)
    base = args.csv.parent
    rows = []
    with open(args.csv, newline="", encoding="utf-8-sig") as fh:
        for line in csv.DictReader(fh):
            row = {"pass": line["pass"]}
            row["camera"] = load_camera(base / line["camera"], args.height_cm)
            if line.get("reference"):
                ref = analyse_video(base / line["reference"], args.height_cm)
                if ref["view"] != "side":
                    print(f"pass {line['pass']}: reference video is not a side view ({ref['view']}, "
                          f"{ref['issues']}); it is not used")
                    ref = None
                row["side_video"] = None if ref is None else ref["metrics"]
            row["manual"] = manual_reference(line.get("steps", ""), line.get("seconds", ""))
            rows.append(row)
            cam = row["camera"]
            print(f"pass {row['pass']}: camera view {cam['view']}, cycles {cam['cycles']}, "
                  f"cadence {cam['metrics'].get('cadence')}, side ref {(row.get('side_video') or {}).get('cadence')}, "
                  f"manual {row['manual'].get('cadence')}")
    summary = compare(rows)
    for ref_key, per in summary.items():
        if not per:
            continue
        print(f"\n== against {ref_key.replace('_', ' ')}")
        for name, s in per.items():
            acc = "  -  " if s["mean_accuracy"] is None else f"{s['mean_accuracy']:.3f}"
            print(f"  {name:18s} acc {acc}  coverage {s['coverage']:.2f} ({s['published']}/{s['passes_compared']})  "
                  f"{'PASS' if s['passes'] else ('too few passes' if s['passes_compared'] < MIN_PASSES else 'fail')}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"summary": summary, "passes": rows}, indent=1), encoding="utf-8")
    print(f"\nper-pass results: {args.out} (keep local)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
