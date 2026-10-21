"""Scores exactly as fixed in docs/accuracy-protocol.md."""
from __future__ import annotations

import numpy as np

TEMPORAL = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right")
DISTANCES = ("stride_length", "walking_speed", "step_width")
PASS_ACCURACY = 0.80
PASS_COVERAGE = 0.80
EVENT_TOL_S = 0.080          # +-2 frames at 25 fps


def accuracy(est: float, ref: float) -> float:
    return max(0.0, 1.0 - abs(est - ref) / abs(ref))


def event_f1(detected: list[float], reference: list[float], tol: float = EVENT_TOL_S) -> tuple[int, int, int]:
    """Greedy one-to-one matching within +-tol. Returns (true pos, false pos, false neg)."""
    ref = sorted(reference)
    used = [False] * len(ref)
    tp = 0
    for d in sorted(detected):
        best, bi = None, None
        for i, r in enumerate(ref):
            if not used[i] and abs(d - r) <= tol and (best is None or abs(d - r) < best):
                best, bi = abs(d - r), i
        if bi is not None:
            used[bi] = True
            tp += 1
    return tp, len(detected) - tp, len(ref) - tp


def summarise(rows: list[dict], metrics=TEMPORAL) -> dict:
    """rows: one dict per evaluable walk with 'ref' and 'est' metric dicts (est value None = withheld)."""
    out = {}
    for name in metrics:
        pairs = [(r["est"].get(name), r["ref"][name]) for r in rows if r["ref"].get(name) is not None]
        n = len(pairs)
        got = [(e, f) for e, f in pairs if e is not None]
        if not n:
            continue
        acc = [accuracy(e, f) for e, f in got]
        diff = np.array([e - f for e, f in got]) if got else np.array([])
        out[name] = {
            "walks": n,
            "published": len(got),
            "coverage": len(got) / n,
            "mean_accuracy": float(np.mean(acc)) if acc else None,
            "within_10pct": float(np.mean([a >= 0.9 for a in acc])) if acc else None,
            "mae": float(np.mean(np.abs(diff))) if got else None,
            "bias": float(np.mean(diff)) if got else None,
            "loa": (float(np.mean(diff) - 1.96 * np.std(diff, ddof=1)),
                    float(np.mean(diff) + 1.96 * np.std(diff, ddof=1))) if len(got) > 2 else None,
        }
        s = out[name]
        s["passes"] = bool(s["mean_accuracy"] is not None and s["mean_accuracy"] >= PASS_ACCURACY
                           and s["coverage"] >= PASS_COVERAGE)
    return out


def events_summary(rows: list[dict]) -> dict:
    tp = fp = fn = 0
    for r in rows:
        for kind in ("hs", "to"):
            for side in ("left", "right"):
                a, b, c = event_f1(r.get("det_events", {}).get(f"{side}_{kind}", []),
                                   r.get("ref_events", {}).get(f"{side}_{kind}", []))
                tp, fp, fn = tp + a, fp + b, fn + c
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec,
            "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0}
