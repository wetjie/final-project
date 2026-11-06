"""Which way was the person filmed? Side view, front view, or neither.

- SIDE  the person walks across the picture, seen side-on (camera beside the
        walking path). Measured with myogait's validated Zeni method.
- FRONT the person walks straight towards or away from the camera (camera at
        the end of a corridor). Measured with the experimental front-view
        detector in `frontal.py`.

Front-view walking is found as stretches where the body's size in the image
changes steadily (approaching = growing, receding = shrinking). Standing still
is left out, and so are turns: while turning the body is side-on, so its
shoulder width shrinks relative to its torso length (`turning_mask`). Frames where part of the body is outside the
picture are left out too, because a person walking up to the camera always
ends up too close to it. For this decision only, drop-outs shorter than
`front_bridge_gap_s` are bridged, so a few lost pose frames do not cut one walk
into pieces.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
from scipy.signal import butter, filtfilt

from .config import QualityThresholds
from .pose import FRAME_CHECK_LANDMARKS, FRONT_FRAME_LANDMARKS, X, Y, PoseSequence

SIDE = "side"
FRONT = "front"


@dataclass(frozen=True)
class WalkSegment:
    start: int          # frame index, inclusive
    end: int            # frame index, exclusive
    direction: str      # "towards" | "away"


@dataclass
class ViewAssessment:
    view: str | None                    # SIDE, FRONT or None (unsupported)
    side_deviation_deg: float
    side_travel_body_heights: float
    front_walk_s: float                 # total front-view walking time found
    segments: list[WalkSegment] = field(default_factory=list)   # front-view walking stretches


def in_frame_mask(seq: PoseSequence, landmarks=FRAME_CHECK_LANDMARKS) -> np.ndarray:
    """Frames with a pose whose `landmarks` (default nose, shoulders, hips, ankles) are all inside the image."""
    mask = np.zeros(len(seq.frames), bool)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            xy = f.landmarks[list(landmarks)][:, [X, Y]]
            mask[i] = bool(((xy >= 0) & (xy <= 1)).all())
    return mask


def side_view_measures(seq: PoseSequence, stacked: np.ndarray) -> tuple[float, float]:
    """(camera deviation from a pure side view in degrees, hip travel across the frame in body heights).

    Deviation uses the hip-width / femur-length ratio of myogait's
    detect_sagittal_alignment (in a side view the hips overlap), computed here
    in pixels so a wide or tall frame does not distort the ratio.
    """
    w, h = seq.source.width or 1, seq.source.height or 1
    px = stacked[:, :, [X, Y]] * [w, h]
    hip_width = np.linalg.norm(px[:, 23] - px[:, 24], axis=1)
    femur = (np.linalg.norm(px[:, 23] - px[:, 25], axis=1) + np.linalg.norm(px[:, 24] - px[:, 26], axis=1)) / 2
    ok = femur > 1e-6
    ratio = float(np.mean(hip_width[ok] / femur[ok])) if ok.any() else 0.0
    deviation = float(np.degrees(np.arcsin(min(ratio, 1.0))))
    hip_x = px[:, [23, 24], 0].mean(axis=1)
    travel = float(np.percentile(hip_x, 95) - np.percentile(hip_x, 5))
    feet_y = stacked[:, [27, 28], Y].max(axis=1)
    body_h = float(np.median(feet_y - stacked[:, 0, Y])) * h   # nose to lower ankle
    return deviation, (travel / body_h if body_h > 0 else 0.0)


def torso_lengths(seq: PoseSequence) -> np.ndarray:
    """Shoulder-midpoint to hip-midpoint distance in pixels per frame (NaN without pose).

    Used as the scale for front-view walking: unlike full height it does not
    depend on the feet being in view.
    """
    w, h = seq.source.width or 1, seq.source.height or 1
    out = np.full(len(seq.frames), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            px = f.landmarks[:, [X, Y]] * [w, h]
            out[i] = np.linalg.norm(px[[11, 12]].mean(0) - px[[23, 24]].mean(0))
    return out


def turning_mask(seq: PoseSequence, t: QualityThresholds) -> np.ndarray:
    """Frames during a turn (body side-on: shoulder width / torso length drops), plus a margin.

    Only a drop lasting `front_min_turn_s` counts: shorter dips and spikes of the
    ratio are shoulder-landmark glitches, and cutting a margin around each of them
    removed 14 % of the frames of straight motion-capture walks (GPJATK dev set)."""
    fps = seq.source.fps or 1.0
    w, h = seq.source.width or 1, seq.source.height or 1
    ratio = np.full(len(seq.frames), np.nan)
    for i, f in enumerate(seq.frames):
        if f.landmarks is not None:
            px = f.landmarks[:, [X, Y]] * [w, h]
            torso = np.linalg.norm(px[[11, 12]].mean(0) - px[[23, 24]].mean(0))
            if torso > 0:
                ratio[i] = np.linalg.norm(px[11] - px[12]) / torso
    if np.all(np.isnan(ratio)):
        return np.zeros(len(seq.frames), bool)
    med = float(np.nanmedian(ratio))
    low = ratio < t.front_turn_ratio_fraction * med
    margin = int(round(t.front_turn_margin_s * fps))
    min_len = max(1, int(round(t.front_min_turn_s * fps)))
    out = np.zeros(len(ratio), bool)
    for a, b in runs(low):
        if b - a >= min_len:
            out[max(0, a - margin):b + margin] = True
    return out


def standing_mask(seq: PoseSequence, min_still_s: float, size_rate: float, sideways: float,
                  edge_min_still_s: float = 0.0) -> np.ndarray:
    """Frames in a stretch of at least `min_still_s` where the body neither changes size nor moves sideways.
    `edge_min_still_s` > 0: a still stretch that holds the first or last frame with a pose (standing cut by the
    start or end of what the camera saw) counts from this many seconds in view (docs/placement-protocol.md)."""
    out = np.zeros(len(seq.frames), bool)
    fps = seq.source.fps
    w, h = seq.source.width or 1, seq.source.height or 1
    torso = torso_lengths(seq)
    ok = ~np.isnan(torso) & (np.nan_to_num(torso) > 0)
    b, a = butter(2, min(1.0 / ((fps or 1.0) / 2), 0.99))
    if not fps or ok.sum() <= 3 * max(len(a), len(b)):
        return out
    t = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    hip = np.array([(f.landmarks[[23, 24], X].mean() * w if f.landmarks is not None else np.nan) for f in seq.frames])
    size = filtfilt(b, a, np.interp(t, t[ok], np.log(torso[ok])))
    across = filtfilt(b, a, np.interp(t, t[ok], hip[ok] / torso[ok]))
    still = (np.abs(np.gradient(size, t)) < size_rate) & (np.abs(np.gradient(across, t)) < sideways)
    seen = np.flatnonzero(ok)
    first, last = int(seen[0]), int(seen[-1])
    for s, e in runs(still):
        if (e - s) / fps >= min_still_s:
            out[s:e] = True
        elif edge_min_still_s > 0 and (s <= first < e or s <= last < e):
            in_view = (min(e, last + 1) - max(s, first)) / fps      # frames before / after the pose are interpolated
            if in_view >= edge_min_still_s:
                out[s:e] = True
    return out


def front_segments(seq: PoseSequence, t: QualityThresholds) -> list[WalkSegment]:
    fps = seq.source.fps
    if not fps:
        return []
    body = FRAME_CHECK_LANDMARKS if t.front_view_needs_head else FRONT_FRAME_LANDMARKS
    usable = in_frame_mask(seq, body) & ~turning_mask(seq, t)  # view decision: whole body; measurement relaxes this
    torso = torso_lengths(seq)
    usable &= np.nan_to_num(torso) > 0
    log_torso = np.log(np.where(usable, torso, 1.0))
    seen = usable.copy()
    gap = int(round(t.front_bridge_gap_s * fps))
    for s, e in runs(~usable):
        if s > 0 and e < len(usable) and e - s <= gap:
            usable[s:e] = True                     # short drop-out inside a walk: size interpolated below
    b, a = butter(2, min(t.front_size_filter_hz / (fps / 2), 0.99))
    segments = []
    for s, e in runs(usable):
        if (e - s) / fps < t.front_min_segment_s or e - s <= 3 * max(len(a), len(b)):
            continue
        idx = np.arange(s, e)
        x = np.interp(idx, idx[seen[s:e]], log_torso[s:e][seen[s:e]])
        log_size = filtfilt(b, a, x)
        rate = np.gradient(log_size) * fps          # relative size change per second
        for s2, e2 in runs(np.abs(rate) > t.front_min_size_change_per_s):
            if (e2 - s2) / fps >= t.front_min_segment_s:
                direction = "towards" if rate[s2:e2].mean() > 0 else "away"
                segments.append(WalkSegment(s + s2, s + e2, direction))
    return segments


def side_stretches(seq: PoseSequence, t: QualityThresholds, min_speed_bh: float = 0.25) -> list[tuple[int, int]]:
    """[start, end) frame ranges walked ACROSS the picture inside a recording (docs/livingroom-freewalk-protocol.md,
    change 1): whole body in view, hips side-on (hip width / femur within the side view's deviation limit), hip
    moving sideways at >= `min_speed_bh` body heights/s (1 Hz low-pass), travelling >= the side view's minimum."""
    fps = seq.source.fps
    if not fps:
        return []
    w, h = seq.source.width or 1, seq.source.height or 1
    n = len(seq.frames)
    hip_x, body_h, ratio = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    inframe = in_frame_mask(seq)
    for i, f in enumerate(seq.frames):
        if f.landmarks is None or not inframe[i]:
            continue
        px = f.landmarks[:, [X, Y]] * [w, h]
        hip_x[i] = px[[23, 24], 0].mean()
        body_h[i] = max(px[[27, 28], 1].max() - px[0, 1], 1.0)
        femur = (np.linalg.norm(px[23] - px[25]) + np.linalg.norm(px[24] - px[26])) / 2
        ratio[i] = np.linalg.norm(px[23] - px[24]) / femur if femur > 0 else np.nan
    ok = ~np.isnan(hip_x)
    if ok.sum() <= 12:
        return []
    tt = np.array([f.timestamp_ms / 1000 for f in seq.frames])
    b, a = butter(2, min(1.0 / (fps / 2), 0.99))
    out = []
    for s, e in runs(ok):
        if e - s <= 3 * max(len(a), len(b)):
            continue
        hx = filtfilt(b, a, hip_x[s:e])
        bh = float(np.median(body_h[s:e]))
        vx = np.gradient(hx, tt[s:e]) / bh
        side_on = np.nan_to_num(ratio[s:e], nan=9.0) <= np.sin(np.radians(t.max_side_view_deviation_deg))
        sign = np.sign(vx)
        moving = (np.abs(vx) >= min_speed_bh) & side_on
        for s2, e2 in runs(moving):
            # one direction only (a reversal ends a stretch)
            for s3, e3 in runs(sign[s2:e2] > 0) + runs(sign[s2:e2] < 0):
                a3, e3_ = s + s2 + s3, s + s2 + e3
                if abs(hx[e3_ - 1 - s] - hx[a3 - s]) / bh >= t.min_walk_travel_body_heights:
                    out.append((a3, e3_))
    return sorted(out)


def assess_view(seq: PoseSequence, stacked: np.ndarray, t: QualityThresholds) -> ViewAssessment:
    deviation, travel = side_view_measures(seq, stacked)
    segments = front_segments(seq, t)
    fps = seq.source.fps or 1.0
    front_s = sum(s.end - s.start for s in segments) / fps
    if deviation <= t.max_side_view_deviation_deg and travel >= t.min_walk_travel_body_heights:
        view = SIDE
    elif front_s >= t.min_front_walk_s:
        view = FRONT
    else:
        view = None
    if view is None and t.front_view_head_fallback and t.front_view_needs_head:
        # close to the camera the head leaves the picture first (docs/placement-protocol.md)
        return assess_view(seq, stacked, replace(t, front_view_needs_head=False))
    return ViewAssessment(view, deviation, travel, front_s, segments if view == FRONT else [])


def runs(mask) -> list[tuple[int, int]]:
    """[start, end) index pairs of consecutive True values."""
    out, start = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and start is None:
            start = i
        elif not m and start is not None:
            out.append((start, i))
            start = None
    return out
