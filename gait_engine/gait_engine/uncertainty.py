"""95 % bootstrap intervals for the published timing metrics.

The walk's own strides are resampled with replacement (percentile bootstrap,
Efron & Tibshirani 1993), so the interval shows how much a value depends on
which strides happened to be captured. It says nothing about bias against a
reference system; that is what docs/accuracy-protocol.md measures.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .schemas import Measurement, MeasurementStatus, StrideRecord

N_RESAMPLES = 2000
MIN_STRIDES = 4          # fewer strides cannot give a meaningful resampling interval
SEED = 20261021          # fixed: the same recording always gives the same interval


def _ci(values: np.ndarray, stat, rng) -> tuple[float, float]:
    idx = rng.integers(0, len(values), size=(N_RESAMPLES, len(values)))
    stats = np.array([stat(values[i]) for i in idx])
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return float(lo), float(hi)


def add_intervals(metrics: dict[str, Measurement], strides: list[StrideRecord]) -> dict[str, Measurement]:
    if len(strides) < MIN_STRIDES:
        return metrics
    rng = np.random.default_rng(SEED)
    d = np.array([s.duration_s for s in strides])
    plans = {
        "stride_time": (d, np.mean),
        # cadence and step time follow the stride times (2 steps per stride)
        "cadence": (d, lambda x: 120.0 / np.mean(x)),
        "step_time": (d, lambda x: np.mean(x) / 2),
        "stride_time_variability": (d, lambda x: np.std(x) / np.mean(x) * 100),
    }
    for side in ("left", "right"):
        p = np.array([s.stance_pct for s in strides if s.side == side and s.stance_pct is not None])
        if len(p) >= MIN_STRIDES:
            plans[f"stance_pct_{side}"] = (p, np.mean)
    out = dict(metrics)
    for name, (values, stat) in plans.items():
        m = out.get(name)
        if m is None or m.status is not MeasurementStatus.MEASURED:
            continue
        lo, hi = _ci(values, stat, rng)
        lo, hi = min(lo, m.value), max(hi, m.value)     # the published value always lies inside
        out[name] = replace(m, interval=(round(lo, 3), round(hi, 3)))
    return out
