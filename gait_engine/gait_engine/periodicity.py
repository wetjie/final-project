"""Stride time from the periodicity of a walking signal (autocorrelation).

A third, event-free estimate used as a cross-check: the left-minus-right ankle
signal repeats once per stride and flips sign once per step, so its
autocorrelation has a peak at the stride time and a trough at the step time.
The same idea is used for trunk accelerometry (Moe-Nilssen & Helbostad 2004,
"step and stride regularity"); applying it to pose landmarks is our adaptation
and is checked against the reference data in docs/accuracy-protocol.md.

It needs no individual events, so it does not depend on where a stretch is cut
or on one missed foot contact.
"""
from __future__ import annotations

import numpy as np


def autocorr(x: np.ndarray) -> np.ndarray:
    """Unbiased, normalised autocorrelation for lags 0..n-1 (r[0] = 1)."""
    x = np.asarray(x, float) - np.mean(x)
    n = len(x)
    full = np.correlate(x, x, mode="full")[n - 1:]
    full = full / np.arange(n, 0, -1)          # unbiased: divide by the number of overlapping samples
    return full / full[0] if full[0] > 0 else full


def step_period(signal: np.ndarray, fps: float, min_s: float, max_s: float, min_peak: float = 0.3) -> float | None:
    """Step time (s) from a signal that repeats once per STEP (e.g. the distance between the ankles, which does not
    depend on which ankle is called left): the first autocorrelation peak in [min_s, max_s] with r >= `min_peak`,
    with at least 1.5 steps of overlap; None if there is none (docs/placement-protocol.md, eighteenth change)."""
    n = len(signal)
    if n < 4 or not fps:
        return None
    r = autocorr(signal)
    lo, hi = int(np.floor(min_s * fps)), int(np.ceil(max_s * fps))
    hi = min(hi, int(n / 1.5))
    if hi <= lo + 2:
        return None
    peaks = [i for i in range(max(lo, 1), min(hi, n - 2) + 1) if r[i] >= r[i - 1] and r[i] >= r[i + 1] and r[i] >= min_peak]
    if not peaks:
        return None
    k = peaks[0]
    if k <= lo or k >= hi:
        return None
    y0, y1, y2 = r[k - 1], r[k], r[k + 1]
    denom = y0 - 2 * y1 + y2
    shift = 0.5 * (y0 - y2) / denom if denom != 0 else 0.0
    return float((k + max(-0.5, min(0.5, shift))) / fps)


def stride_period(signal: np.ndarray, fps: float, min_s: float, max_s: float,
                  min_peak: float = 0.3) -> float | None:
    """Stride time (s) from the left-right signal, or None if it is not clearly periodic.

    Requirements: a peak at a lag in [min_s, max_s] with r >= `min_peak`, a
    trough near half that lag (the opposite foot's step, r < 0), and at least
    1.5 strides of signal so the lag is supported by real overlap.
    """
    n = len(signal)
    if n < 4 or not fps:
        return None
    r = autocorr(signal)
    lo, hi = int(np.floor(min_s * fps)), int(np.ceil(max_s * fps))
    hi = min(hi, int(n / 1.5))
    if hi <= lo + 2:
        return None
    # local maxima in the stride range; take the FIRST one that is nearly as high as the
    # highest, so a multiple of the stride (2x, 3x) is never chosen over the stride itself
    peaks = [i for i in range(max(lo, 1), min(hi, n - 2) + 1) if r[i] >= r[i - 1] and r[i] >= r[i + 1]]
    peaks = [i for i in peaks if r[i] >= min_peak]
    if not peaks:
        return None
    best = max(r[i] for i in peaks)
    k = next(i for i in peaks if r[i] >= 0.8 * best)
    if k <= lo or k >= hi:
        return None
    half = r[max(1, int(round(k * 0.35))):int(round(k * 0.65)) + 1]
    if half.size == 0 or float(np.min(half)) >= 0:
        return None
    # parabolic interpolation around the peak for sub-frame precision
    y0, y1, y2 = r[k - 1], r[k], r[k + 1]
    denom = y0 - 2 * y1 + y2
    shift = 0.5 * (y0 - y2) / denom if denom != 0 else 0.0
    return float((k + max(-0.5, min(0.5, shift))) / fps)
