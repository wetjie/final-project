"""Exploratory, not a protocol: how much does an older adult's cadence move from day to day at home?

PhysioNet LTMM (training/data/ltmm, git-ignored): 3-day lower-back accelerometer recordings. Each 10 s window of
vertical acceleration counts as walking when it moves enough and repeats at a step period of 0.35-0.85 s. The two
limits below are engineering choices made for this look, not validated, so the numbers are a rough estimate.

    python training/evaluation/ltmm_check.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "training" / "data" / "ltmm"
FS, CHANNELS, WINDOW_S = 100, 6, 10
MIN_SD_G, MIN_REPEAT = 0.05, 0.5
DAY_S = 86400


def windows(record: str):
    """(start seconds, cadence in steps/min) of each 10 s window that looks like walking."""
    line = (DATA / f"{record}.hea").read_text().splitlines()[1].split()
    gain = float(line[2].split("(")[0])
    raw = np.memmap(DATA / f"{record}.dat", dtype="<i2", mode="r")
    v = raw[::CHANNELS]
    n = WINDOW_S * FS
    lo, hi = int(0.35 * FS), int(0.85 * FS)
    for start in range(0, len(v) - n, n):
        x = np.asarray(v[start:start + n], float) / gain
        x = x - x.mean()
        if x.std() < MIN_SD_G:
            continue
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, 2 * n)) ** 2)[:hi + 1]
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi + 1]))
        if ac[lag] >= MIN_REPEAT and lo < lag < hi:
            yield start / FS, 60.0 * FS / lag


def main() -> None:
    out = {}
    records = sorted(p.stem for p in DATA.glob("*.dat") if p.stat().st_size > 1_000_000)
    for r in records:
        rows = list(windows(r))
        days = {}
        for s, c in rows:
            days.setdefault(int(s // DAY_S), []).append(c)
        full = {d: v for d, v in days.items() if len(v) >= 12}      # at least 2 minutes of walking
        med = [float(np.median(v)) for v in full.values()]
        out[r] = {"walking_windows": len(rows), "walking_min_per_day": {d: round(len(v) * WINDOW_S / 60, 1) for d, v in days.items()},
                  "median_cadence_per_day": [round(m, 1) for m in med], "day_range": round(max(med) - min(med), 1) if med else None,
                  "within_day_iqr": [round(float(np.subtract(*np.percentile(v, [75, 25]))), 1) for v in full.values()]}
        print(r, json.dumps(out[r]), flush=True)
    (HERE / "results" / "ltmm_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
