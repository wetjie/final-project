"""docs/m4-daily-protocol.md, check 1 on real events: features from stride records
(gait_engine.pooled, what the backend will use) vs the training definition (features.participant_features),
on Voisard first-session walks, one row per person, all straight passes pooled.

Differences are expected only where a stride was outside the training limits: training still uses
its heel strikes for steps, the stride path does not (no step spans a dropped stride).

    python training/m4/check_pooled_equivalence.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))
from experiment_walk_length import load  # noqa: E402
from features import participant_features, trial_cycles  # noqa: E402

from gait_engine.pooled import MAX_STRIDE_S, MIN_STRIDE_S, pooled_features  # noqa: E402
from gait_engine.schemas import StrideRecord  # noqa: E402


def strides_from(ev) -> tuple[list[StrideRecord], int]:
    """Stride records as the engine keeps them, and how many strides were outside the limits."""
    out, dropped = [], 0
    for side in ("left", "right"):
        hs, to = sorted(ev[side]["strike"]), ev[side]["off"]
        for a, b in zip(hs, hs[1:]):
            if not MIN_STRIDE_S <= b - a <= MAX_STRIDE_S:
                dropped += 1
                continue
            offs = [x for x in to if a < x < b]
            out.append(StrideRecord(side, a, b - a, (offs[0] - a) / (b - a) * 100 if len(offs) == 1 else None))
    return out, dropped


def main():
    people = load()
    same, diff_clean, diff_dropped, both_none, one_none = 0, [], [], 0, 0
    for pid, (_, _, evs) in people.items():
        want = participant_features([trial_cycles(e) for e in evs])
        recs = [strides_from(e) for e in evs]
        got = pooled_features([r for r, _ in recs])
        dropped = sum(d for _, d in recs)
        if want is None and got is None:
            both_none += 1
            continue
        if want is None or got is None:
            one_none += 1
            continue
        keys = [k for k in want if k in got]
        worst = max(abs(got[k] - want[k]) / max(abs(want[k]), 1e-9) for k in keys)
        if worst < 1e-9 and set(want) == set(got):
            same += 1
        else:
            (diff_dropped if dropped else diff_clean).append((pid, worst, dropped))
    n = len(people)
    print(f"{n} people: identical {same}, differ {len(diff_clean) + len(diff_dropped)} "
          f"(of which with strides outside the limits {len(diff_dropped)}), no features on both paths {both_none}, "
          f"on one path only {one_none}")
    if diff_clean:
        print("differ WITHOUT dropped strides (unexpected):", diff_clean[:10])
    if diff_dropped:
        w = np.array([x[1] for x in diff_dropped])
        print(f"relative difference where strides were dropped: median {np.median(w):.4f}, max {w.max():.4f}")


if __name__ == "__main__":
    main()
