"""EXPERIMENTAL: sideways sway while walking, and falls (docs/stability-protocol.md).

The fall detector is not wired in. Sway values are computed for every front-view walk
(`GaitResult.sway`), but only alert once docs/sway-alert-protocol.md passes (backend SWAY_ALERT).

- `trunk_sway` / `peak_sway`: front view only. The hip midpoint's sideways image position, with the slow
  drift of the walking path removed (high-pass), in torso lengths; per stride the peak-to-peak
  range; the walk's value is the median over strides. A side view cannot see sideways motion.
- `detect_fall`: any view. The person spends at least a second in a fallen posture: lying across the picture (much wider than tall), lying towards the camera
  (head lower in the image than the hips), or low on the floor (sitting or kneeling: legs hardly below the hips; §6,
  shipped 6 Dec 2026).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, filtfilt

from .pose import VIS, X, Y, PoseSequence
from .views import WalkSegment, torso_lengths

SWAY_HIGHPASS_HZ = 0.3        # protocol: removes the walking-path drift, keeps the stride-rate sway
MIN_SWAY_STRIDES = 2


def hip_sway_signal(seq: PoseSequence, seg: WalkSegment) -> np.ndarray | None:
    """Sideways hip-midpoint position in torso lengths, high-passed, for one stretch (None if too short)."""
    fps = seq.source.fps
    b, a = butter(2, SWAY_HIGHPASS_HZ / (fps / 2), btype="high")
    bs, as_ = butter(2, min(1.0 / (fps / 2), 0.99))
    n = seg.end - seg.start
    if n <= 3 * max(len(a), len(b)):
        return None
    w = seq.source.width or 1
    lm = np.stack([seq.frames[i].landmarks for i in range(seg.start, seg.end)])
    hip_x = lm[:, [23, 24], X].mean(axis=1) * w
    torso = np.exp(filtfilt(bs, as_, np.log(torso_lengths(seq)[seg.start:seg.end])))
    return filtfilt(b, a, hip_x) / torso


def sway_ranges(seq: PoseSequence, segments: list[WalkSegment], strides, turns=(), turn_margin_s: float = 0.0,
                skip_end_strides: int = 0) -> list[float]:
    """Per-stride peak-to-peak sideways hip sway in torso lengths (front view), in time order.

    `strides`: StrideRecord-like objects with start_s and duration_s (from the front-view measurement).
    `skip_end_strides`: left out at each end of the recording (starting and stopping are not sway).
    `turns`: reversal times; a stride within `turn_margin_s` of one is left out (the body swings sideways there)."""
    times = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    found = []
    for seg in segments:
        sig = hip_sway_signal(seq, seg)
        if sig is None:
            continue
        t = times[seg.start:seg.end]
        for st in strides:
            inside = (t >= st.start_s) & (t <= st.start_s + st.duration_s)
            if st.start_s >= t[0] and st.start_s + st.duration_s <= t[-1] and inside.sum() >= 3:
                found.append((st, float(np.ptp(sig[inside]))))
    found.sort(key=lambda x: x[0].start_s)
    if skip_end_strides:
        found = found[skip_end_strides:len(found) - skip_end_strides]
    return [r for st, r in found
            if not any(st.start_s - turn_margin_s <= x <= st.start_s + st.duration_s + turn_margin_s for x in turns)]


def trunk_sway(seq: PoseSequence, segments: list[WalkSegment], strides) -> tuple[float | None, int]:
    """(median per-stride sideways hip sway in torso lengths, strides used)."""
    ranges = sway_ranges(seq, segments, strides)
    if len(ranges) < MIN_SWAY_STRIDES:
        return None, len(ranges)
    return float(np.median(ranges)), len(ranges)


MIN_PEAK_STRIDES = 4          # docs/sway-alert-protocol.md


def peak_sway(ranges: list[float]) -> float | None:
    """The walk's second-highest stride sway (docs/sway-alert-protocol.md): a sudden lurch of two strides
    shows, a single wrong pose stride does not. None below MIN_PEAK_STRIDES strides."""
    if len(ranges) < MIN_PEAK_STRIDES:
        return None
    return float(sorted(ranges)[-2])


# ---------------------------------------------------------------- falls
# Chosen on the CAUCAFall development subjects only (docs/stability-protocol.md). Two postures
# mean "on the floor", whichever way the person fell:
#  - lying ACROSS the picture: the body is much wider than tall (daily activities on dev: <= 1.11);
#  - lying TOWARDS the camera: the body still looks tall, but the head is lower in the image
#    than the hips (dev: forward falls -0.45 to -0.64 standing heights; activities >= -0.50).
FALL_ASPECT = 1.3             # body width / body height
FALL_HEAD_BELOW_HIP = -0.52   # (hip y - nose y) / standing height
FALL_HOLD_S = 1.0             # the posture must hold for every posed frame of this long
MEDIAN_FRAMES = 5             # removes single wrong pose frames
BODY = [0, 11, 12, 23, 24, 25, 26, 27, 28]
# §6 "low on the floor" (frozen 4 Dec 2026: L 0.2, H 1 s, U off; shipped on the owner's decision 6 Dec 2026):
# (lowest visible knee/ankle y - hip midpoint y) / torso length; standing is about 1.6-2.0, sitting or
# kneeling on the floor is small.
FALL_LOW = 0.2
LEGS = (25, 26, 27, 28)       # MediaPipe knees and ankles
LEG_VISIBILITY = 0.5
# §9 "collapse" (frozen 13 Dec 2026: C 0.35, D 0.3, H 4 s): a fall along the camera's view, where the body is never
# wider than tall and the pose model loses the person on the floor. Raw per-frame values, no running median.
COLLAPSE_REF_S = 3.0          # the standing reference: tallest posed frame of the 3 s before
COLLAPSE_HEIGHT = 0.35        # C: body height drops to this share of the reference or less
COLLAPSE_DROP = 0.3           # D: and the hips drop by this share of the reference or more
COLLAPSE_HOLD_S = 4.0         # H: and no posed frame of the next 4 s is back up (no pose = not seen getting up)
COLLAPSE_RECOVER = 0.7        # "back up": at least this share of the reference


@dataclass(frozen=True)
class FallEvent:
    time_s: float             # start of the first second spent in a fallen posture
    aspect: float | None      # body width / height: lowest value in that second
    head_hip: float | None    # (hip y - nose y) / standing height: highest value in that second
    reason: str
    low: float | None = None  # §6 value: highest in that second (None if no leg was visible)


def _median(x: np.ndarray, k: int) -> np.ndarray:
    """Running median over posed frames (NaN where there is no pose)."""
    out = np.full_like(x, np.nan)
    ok = np.flatnonzero(~np.isnan(x))
    vals = x[ok]
    half = k // 2
    for n, i in enumerate(ok):
        out[i] = np.median(vals[max(0, n - half):n + half + 1])
    return out


def detect_fall_people(seq: PoseSequence, settings) -> FallEvent | None:
    """The first fall of anyone in view (owner, 6 Dec 2026: two people in view, one falls;
    docs/two-people-protocol.md, version 2).

    The followed person is checked exactly as before (detect_fall on `seq`), so with nobody else ever seen the result
    is detect_fall(seq). Every other person tracked (pose.person_tracks) counts only after being an upright person
    (pose.is_plausible_person) for at least settings.fall_track_min_s; version 1 without that rule raised a fall for a
    pose on a bed. The earliest event is returned."""
    first = detect_fall(seq)
    if not any(f.others for f in seq.frames):
        return first
    from .pose import is_plausible_person, person_tracks, track_sequence
    w, h = seq.source.width or 1, seq.source.height or 1
    events = [first] if first is not None else []
    followed = {id(f.landmarks) for f in seq.frames if f.landmarks is not None}
    for tr in person_tracks(seq, settings):
        ks = sorted(tr["poses"])
        if all(id(tr["poses"][k]) in followed for k in ks):
            continue                                       # the followed person: already checked above
        upright = [k for k in ks if is_plausible_person(tr["poses"][k], w / h, settings)]
        if not upright:
            continue
        t_up = seq.frames[upright[0]].timestamp_ms / 1000
        span = (seq.frames[upright[-1]].timestamp_ms - seq.frames[upright[0]].timestamp_ms) / 1000
        if span < settings.fall_track_min_s:
            continue
        event = detect_fall(track_sequence(seq, tr["poses"]))
        if event is not None and event.time_s >= t_up + settings.fall_track_min_s:
            events.append(event)
    return min(events, key=lambda e: e.time_s) if events else None


def _first_collapse(t: np.ndarray, ext: np.ndarray, hip: np.ndarray) -> int | None:
    """Index of the first §9 collapse (raw per-frame body height `ext` and hip y `hip`, pixels), or None."""
    posed = ~np.isnan(hip) & (ext > 0)
    idx = np.flatnonzero(posed)
    if not len(t):
        return None
    end = t[-1]
    for i in idx:
        ti = t[i]
        ref = idx[(t[idx] >= ti - COLLAPSE_REF_S) & (t[idx] < ti)]
        if not len(ref):
            continue
        j = ref[np.argmax(ext[ref])]
        tall = ext[j]
        if not (ext[i] <= COLLAPSE_HEIGHT * tall and hip[i] - hip[j] >= COLLAPSE_DROP * tall):
            continue
        if end < ti + COLLAPSE_HOLD_S:
            continue
        after = idx[(t[idx] > ti) & (t[idx] <= ti + COLLAPSE_HOLD_S)]
        if len(after) and np.any(ext[after] >= COLLAPSE_RECOVER * tall):
            continue
        return int(i)
    return None


def detect_fall(seq: PoseSequence) -> FallEvent | None:
    """The first fall in the recording, or None. Image y grows downwards.

    The earliest of the §2/§6 postures (held for a second) and the §9 collapse."""
    first = _detect_posture(seq)
    fps = seq.source.fps
    if not fps or not seq.frames:
        return first
    h = seq.source.height or 1
    n = len(seq.frames)
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    ext, hip = np.full(n, np.nan), np.full(n, np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            y = f.landmarks[:, Y] * h
            ext[i], hip[i] = np.ptp(y[BODY]), y[[23, 24]].mean()
    c = _first_collapse(t, ext, hip)
    if c is None or (first is not None and first.time_s <= t[c]):
        return first
    return FallEvent(float(t[c]), None, None,
                     "sudden drop to the floor (fell towards or away from the camera)")


def _detect_posture(seq: PoseSequence) -> FallEvent | None:
    """The first §2/§6 fallen posture held for a second, or None."""
    fps = seq.source.fps
    if not fps or not seq.frames:
        return None
    w, h = seq.source.width or 1, seq.source.height or 1
    n = len(seq.frames)
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    nose, hip, ext, wid, low = (np.full(n, np.nan) for _ in range(5))
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            y, x = f.landmarks[:, Y] * h, f.landmarks[:, X] * w
            nose[i], hip[i] = y[0], y[[23, 24]].mean()
            ext[i], wid[i] = np.ptp(y[BODY]), np.ptp(x[BODY])
            torso = float(np.hypot(x[[11, 12]].mean() - x[[23, 24]].mean(), y[[11, 12]].mean() - y[[23, 24]].mean()))
            legs = [y[j] for j in LEGS if f.landmarks[j, VIS] >= LEG_VISIBILITY]
            if torso > 0 and legs:
                low[i] = (max(legs) - hip[i]) / torso
    nose, hip, ext, wid, low = (_median(v, MEDIAN_FRAMES) for v in (nose, hip, ext, wid, low))
    posed = ~np.isnan(hip) & (ext > 0)
    if posed.sum() < 3:
        return None
    standing = float(np.nanpercentile(ext, 90))
    aspect = np.where(posed, wid / np.where(ext > 0, ext, np.nan), np.nan)
    head_hip = (hip - nose) / standing
    # no "upright first" rule: on dev it only lost falls whose first poses were already wrong,
    # and someone found on the corridor floor at the start of a recording needs an alert too
    k = max(1, int(round(FALL_HOLD_S * fps)))
    for i in range(n - k + 1):
        win = slice(i, i + k)
        if posed[win].sum() < k / 2:
            continue
        a, hh = float(np.nanmin(aspect[win])), float(np.nanmax(head_hip[win]))    # the whole second
        lw = low[win]
        lmax = float(np.nanmax(lw)) if np.any(~np.isnan(lw)) else None
        lv = None if lmax is None else round(lmax, 2)
        if a >= FALL_ASPECT:
            return FallEvent(float(t[i]), round(a, 2), round(hh, 2), "lying across the picture (body wider than tall)", lv)
        if hh <= FALL_HEAD_BELOW_HIP:
            return FallEvent(float(t[i]), round(a, 2), round(hh, 2), "head lower than the hips (lying towards the camera)",
                             lv)
        if lmax is not None and lmax <= FALL_LOW:
            return FallEvent(float(t[i]), round(a, 2), round(hh, 2), "low on the floor (sitting or kneeling)", lv)
    return None
