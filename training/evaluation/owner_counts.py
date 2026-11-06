"""docs/placement-protocol.md, fifteenth change: distinct foot contacts the engine finds in each stretch the owner
counted on the video, against the owner's count (midpoint of a range).

    python training/evaluation/owner_counts.py [--gait front_min_step_s=0.25]
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from cached_front import config  # noqa: E402
from cache_tile_poses import load  # noqa: E402

FULL = ROOT / "training" / "data" / "home" / "pose_cache_full"
SEG = ROOT / "training" / "data" / "home" / "pose_cache_seg"
# (label, pose cache file glob, start s, end s, owner's count) — counts given by the owner on 6 Nov 2026
COUNTS = [
    ("limp a73d", SEG / "on" / "webcam_a73d030f5e62.npz", 32.9, 39.7, 17.5),
    ("limp a73d", SEG / "on" / "webcam_a73d030f5e62.npz", 42.0, 46.8, 13.5),
    ("limp 283b", SEG / "off" / "webcam_283b820bae6b.npz", 7.0, 12.3, 8),
    ("limp 7a4e", SEG / "off" / "webcam_7a4e6381d356.npz", 12.6, 18.7, 9),
    ("limp 7a4e", SEG / "off" / "webcam_7a4e6381d356.npz", 19.6, 22.7, 5),
    ("normal c05a", SEG / "off" / "webcam_c05ab18c8a9a.npz", 1.5, 7.5, 8),
    ("normal c05a", SEG / "off" / "webcam_c05ab18c8a9a.npz", 10.4, 15.8, 6.5),
    ("weaving 08fd", FULL / "off" / "08fdfe4b-dac3-4116-b906-cc5c6d24ed27.npz", 10.0, 15.1, 10),
    ("weaving 5fb6", FULL / "off" / "5fb66eed-d43c-4808-ac2b-6ca19aa84e98.npz", 8.5, 13.1, 11),
    ("lurch 8fb3", FULL / "off" / "8fb319e5-3b0c-47d9-b511-0acd907b58f4.npz", 2.0, 6.7, 7),
    ("lurch 8fb3", FULL / "off" / "8fb319e5-3b0c-47d9-b511-0acd907b58f4.npz", 8.0, 11.9, 7),
    ("weaving 7fe2", FULL / "on" / "7fe24e45-d708-431a-b7c4-98331ab2632c.npz", 0.0, 6.8, 14),
]


def contacts(path: Path, cfg, cache={}) -> list[float]:
    key = (path, cfg.gait.front_min_step_s)
    if key not in cache:
        from gait_engine.pipeline import measure_for_view
        from gait_engine.quality import assess
        seq = load(path)
        q = assess(seq, cfg.quality)
        m = measure_for_view(seq, q.view, cfg) if q.passed else None
        ev = (m.events or {}) if m is not None else {}
        # the listed strikes are already the engine's merged contacts (events.cycles_from_events); shown times
        # are moved to a still-foot onset within 0.3 s, which can move one across a stretch edge
        cache[key] = sorted(e["time"] for side in ("left_hs", "right_hs") for e in ev.get(side, []))
    return cache[key]


def main() -> None:
    gait = sys.argv[sys.argv.index("--gait") + 1] if "--gait" in sys.argv else None
    cfg = config(gait)
    total = 0.0
    for label, path, a, b, count in COUNTS:
        n = sum(a <= t <= b for t in contacts(path, cfg))
        total += abs(n - count)
        print(f"{label:13s} {a:5.1f}-{b:5.1f} s  owner {count:4}  engine {n:2d}  off by {n - count:+.1f}")
    print(f"total distance {total:.1f} (front_min_step_s {cfg.gait.front_min_step_s})")


if __name__ == "__main__":
    main()
