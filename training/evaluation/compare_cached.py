"""Compare two cached pose folders recording by recording (quality + measurement with the current engine):
passes, strides and cadence, and which recordings lose strides.

    python training/evaluation/compare_cached.py <folder without> <folder with>
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cached_front import config, run  # noqa: E402


def main() -> None:
    a_dir, b_dir = Path(sys.argv[1]), Path(sys.argv[2])
    cfg = config(None)
    rows = []
    for b in sorted(x for x in b_dir.glob("*.npz") if ".part" not in x.name):
        a = a_dir / b.name
        if a.exists():
            rows.append((b.stem, run(a, cfg), run(b, cfg)))
    lost = [r for r in rows if r[2][1] < r[1][1]]
    print(f"{len(rows)} recordings; passed {sum(r[1][0] for r in rows)} -> {sum(r[2][0] for r in rows)}; "
          f"strides {sum(r[1][1] for r in rows)} -> {sum(r[2][1] for r in rows)}; fewer strides {len(lost)}; "
          f"more {sum(r[2][1] > r[1][1] for r in rows)}")
    for stem, x, y in rows:
        if x[:2] != y[:2] or (x[2] is not None and y[2] is not None and abs(x[2] - y[2]) > 0.05):
            print(f"  {stem[:20]} passed {x[0]}->{y[0]} strides {x[1]} -> {y[1]} cadence "
                  f"{x[2] and round(x[2], 1)} -> {y[2] and round(y[2], 1)}" + ("  <-- fewer" if y[1] < x[1] else ""))


if __name__ == "__main__":
    main()
