"""Participant-level gait-timing features from the Van Criekinge et al. 2023 C3D files.

Only features the camera engine also produces (docs/m4-protocol.md), with the same
definitions as gait_engine: cadence, stride / step time, stance % (higher / lower
side, label-free), swing- and stance-time symmetry ratios (larger / smaller,
Patterson et al. 2010) and stride-time CV.

Gait events come from the C3D EVENT group (Vicon Nexus "Foot Strike" / "Foot Off",
set from markers and force plates by the dataset authors).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

FEATURES = ("cadence", "stride_time", "step_time", "stance_pct_high", "stance_pct_low",
            "swing_time_symmetry_ratio", "stance_time_symmetry_ratio", "stride_time_variability")
# v2 (docs/m4-v2-protocol.md): + step-time symmetry ratio and age
FEATURES_V2 = FEATURES + ("step_time_symmetry_ratio", "age")
FEATURES_V2_NOAGE = FEATURES + ("step_time_symmetry_ratio",)

# Plausibility limits, the same as the engine's (GaitSettings): steps 0.3-1.0 s would exclude very slow
# stroke walking, so the wider stride range of the engine is used here (0.4-2.5 s) with steps up to 1.5 s.
MIN_STRIDE_S, MAX_STRIDE_S = 0.4, 2.5
MIN_STANCE, MAX_STANCE = 35.0, 85.0


def _tolerant_c3d():
    import c3d
    group = c3d.c3d.Group
    if not getattr(group, "_gaitsafe_tolerant", False):
        original = group.add_param

        def add_param(self, name, **kwargs):
            if isinstance(name, str) and name.upper() in self._params:
                return
            return original(self, name, **kwargs)
        group.add_param = add_param
        group._gaitsafe_tolerant = True
    return c3d


def read_events(path: Path) -> dict[str, dict[str, list[float]]]:
    """{"left": {"strike": [...], "off": [...]}, "right": {...}} in seconds."""
    c3d = _tolerant_c3d()
    with open(path, "rb") as fh:
        r = c3d.Reader(fh)
        ev = r.get("EVENT")
        out = {"left": {"strike": [], "off": []}, "right": {"strike": [], "off": []}}
        used = None if ev is None else ev.get("USED")
        n = 0 if used is None else int(used.int16_value)
        if n == 0:
            return out
        labels = [s.strip().lower() for s in ev.get("LABELS").string_array][:n]
        contexts = [s.strip().lower() for s in ev.get("CONTEXTS").string_array][:n]
        times = np.asarray(ev.get("TIMES").float_array).reshape(-1, 2)[:n] if \
            np.asarray(ev.get("TIMES").float_array).ndim == 1 else np.asarray(ev.get("TIMES").float_array)
        if times.shape[0] == 2 and times.shape[1] == n:     # (2, n): minutes, seconds
            times = times.T
    for (minutes, seconds), label, ctx in zip(times, labels, contexts):
        side = "left" if ctx.startswith("l") else "right" if ctx.startswith("r") else None
        kind = "strike" if "strike" in label else "off" if "off" in label else None
        if side and kind:
            out[side][kind].append(float(minutes) * 60 + float(seconds))
    for side in out.values():
        for k in side:
            side[k].sort()
    return out


@dataclass
class TrialCycles:
    strides: list[tuple[str, float, float | None]]   # side, duration, stance %
    steps: list[float]
    step_sides: list[str] | None = None               # side of the strike ending each step


def trial_cycles(ev: dict) -> TrialCycles:
    strides = []
    for side in ("left", "right"):
        hs, to = ev[side]["strike"], ev[side]["off"]
        for a, b in zip(hs, hs[1:]):
            d = b - a
            if not MIN_STRIDE_S <= d <= MAX_STRIDE_S:
                continue
            offs = [x for x in to if a < x < b]
            pct = (offs[0] - a) / d * 100 if len(offs) == 1 else None
            if pct is not None and not MIN_STANCE <= pct <= MAX_STANCE:
                pct = None
            strides.append((side, d, pct))
    merged = sorted([(t, "left") for t in ev["left"]["strike"]] + [(t, "right") for t in ev["right"]["strike"]])
    pairs = [(b[0] - a[0], b[1]) for a, b in zip(merged, merged[1:]) if a[1] != b[1] and 0.2 <= b[0] - a[0] <= 1.5]
    return TrialCycles(strides, [d for d, _ in pairs], [sd for _, sd in pairs])


def participant_features(trials: list[TrialCycles]) -> dict[str, float] | None:
    strides = [s for t in trials for s in t.strides]
    steps = [s for t in trials for s in t.steps]
    if len(strides) < 2 or len(steps) < 2:
        return None
    d = np.array([s[1] for s in strides])
    step = float(np.mean(steps))
    out = {"cadence": 60.0 / step, "stride_time": float(d.mean()), "step_time": step,
           "stride_time_variability": float(d.std() / d.mean() * 100), "n_strides": len(strides)}
    stance = {"left": [], "right": []}
    for side, dur, pct in strides:
        if pct is not None:
            stance[side].append((pct, dur))
    if not stance["left"] or not stance["right"]:
        return None
    means = {s: float(np.mean([p for p, _ in v])) for s, v in stance.items()}
    out["stance_pct_high"], out["stance_pct_low"] = max(means.values()), min(means.values())
    st = {s: float(np.mean([p / 100 * d for p, d in v])) for s, v in stance.items()}
    sw = {s: float(np.mean([(1 - p / 100) * d for p, d in v])) for s, v in stance.items()}
    out["stance_time_symmetry_ratio"] = max(st.values()) / min(st.values())
    out["swing_time_symmetry_ratio"] = max(sw.values()) / min(sw.values())
    by_side = {"left": [], "right": []}
    for t in trials:
        for d, sd in zip(t.steps, t.step_sides or []):
            by_side[sd].append(d)
    if min(len(v) for v in by_side.values()) >= 2:
        a, b = np.mean(by_side["left"]), np.mean(by_side["right"])
        out["step_time_symmetry_ratio"] = float(max(a, b) / min(a, b))
    return out
