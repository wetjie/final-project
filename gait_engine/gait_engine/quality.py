"""Recording quality checks with explicit failure reasons.

A recording that fails any check gets `passed=False` and one `QualityIssue`
per problem found, so the app can tell the family *why* nothing was measured
(e.g. "too dark") instead of showing an empty or misleading result.
Thresholds come from `config.QualityThresholds` (engineering defaults).
"""
from __future__ import annotations

import numpy as np

from .config import QualityThresholds
from .pose import FRAME_CHECK_LANDMARKS, FRONT_FRAME_LANDMARKS, LEG_LANDMARKS, VIS, X, Y, PoseSequence
from .views import FRONT, assess_view, in_frame_mask, side_view_measures  # noqa: F401  (re-exported)
from .schemas import QualityIssue, QualityReport
from .video_input import InputError


def assess(seq: PoseSequence, t: QualityThresholds = QualityThresholds(), walker_followed: bool = False) -> QualityReport:
    """walker_followed: pose.follow_walker already chose the walking person, so a second person is not a failure."""
    frames = seq.frames
    total = len(frames)
    fps = seq.source.fps
    if total == 0:
        return QualityReport(False, 0, 0, fps, 0.0, None, (
            QualityIssue("no_frames", "The recording contains no frames."),
        ))

    duration = total / fps if fps else None
    decoded = [f for f in frames if f.decoded]
    posed = [f for f in frames if f.has_pose]
    issues: list[QualityIssue] = []

    corrupt = (total - len(decoded)) / total
    if corrupt > t.max_corrupt_fraction:
        issues.append(QualityIssue(
            "corrupt_frames", f"{total - len(decoded)} of {total} frames could not be decoded."))

    if fps is None:
        issues.append(QualityIssue("frame_rate_unknown", "The frame rate of the recording could not be determined."))
    else:
        if fps < t.min_fps:
            issues.append(QualityIssue(
                "low_frame_rate", f"Frame rate is {fps:.1f} fps; at least {t.min_fps:g} fps is needed."))
        if duration < t.min_duration_s:
            issues.append(QualityIssue(
                "too_short", f"Recording is {duration:.1f} s long; at least {t.min_duration_s:g} s of walking is needed."))

    if decoded:
        dark = sum(f.mean_luma < t.dark_luma for f in decoded) / len(decoded)
        bright = sum(f.mean_luma > t.bright_luma for f in decoded) / len(decoded)
        if dark > t.max_bad_light_fraction:
            issues.append(QualityIssue("too_dark", f"{dark:.0%} of frames are too dark. Improve the lighting."))
        if bright > t.max_bad_light_fraction:
            issues.append(QualityIssue("too_bright", f"{bright:.0%} of frames are washed out. Reduce glare or backlight."))

        coverage = len(posed) / total
        if not posed:
            issues.append(QualityIssue("no_person", "No person was detected in the recording."))
        elif coverage < t.min_pose_coverage and not (fps and len(posed) / fps >= t.min_posed_s):
            # a short fraction is fine when there is still enough walking: a person far down a
            # corridor is often not detected at first (GPJATK dev set: 43-59 % coverage, 2.3-3.6 s usable)
            issues.append(QualityIssue(
                "low_pose_coverage",
                f"A person was detected in only {coverage:.0%} of frames ({len(posed) / fps if fps else 0:.1f} s); "
                f"at least {t.min_pose_coverage:.0%} of frames or {t.min_posed_s:g} s is needed."))

        multi = sum(f.people >= 2 for f in decoded) / len(decoded)
        if multi > t.max_multi_person_fraction and not walker_followed:
            issues.append(QualityIssue(
                "multiple_people", f"More than one person was in view in {multi:.0%} of frames."))

    mean_vis = None
    view = None
    if posed:
        stacked = np.stack([f.landmarks for f in posed])
        mean_vis = round(float(stacked[:, :, VIS].mean()), 4)
        view = assess_view(seq, stacked, t)
        # front view: judge the legs on the frames that are used (walking towards the camera always
        # ends with the feet out of the picture; those frames are left out of the analysis anyway)
        used = stacked
        if view.view == FRONT:
            mask = in_frame_mask(seq, FRONT_FRAME_LANDMARKS)
            used_frames = [f.landmarks for f, m in zip(seq.frames, mask) if m]
            if used_frames:
                used = np.stack(used_frames)
        leg_vis = float(used[:, LEG_LANDMARKS, VIS].mean())
        if leg_vis < t.min_leg_visibility:
            issues.append(QualityIssue(
                "low_leg_visibility",
                f"Legs and feet were not clearly visible (mean visibility {leg_vis:.2f}, "
                f"needs {t.min_leg_visibility:.2f}). Keep the whole body in view."))
        if view.view != FRONT:
            # MediaPipe extrapolates landmarks of cut-off body parts, often with high
            # visibility, so a partly framed body is caught by position, not visibility.
            # (A front-view walk always ends too close to the camera; there the
            # out-of-frame frames are simply left out of the analysis.)
            xy = stacked[:, FRAME_CHECK_LANDMARKS][:, :, [X, Y]]
            out = float(((xy < 0) | (xy > 1)).any(axis=(1, 2)).mean())
            if out > t.max_out_of_frame_fraction and t.side_view_head_fallback and view.view is not None:
                # side view: the measurement uses feet and hips, not the head; a low or close camera cuts the
                # head first (docs/placement-protocol.md, sixteenth change)
                xy = stacked[:, FRONT_FRAME_LANDMARKS][:, :, [X, Y]]
                out = float(((xy < 0) | (xy > 1)).any(axis=(1, 2)).mean())
            if out > t.max_out_of_frame_fraction:
                issues.append(QualityIssue(
                    "body_not_in_frame",
                    f"Part of the body (head, shoulders, hips or feet) was outside the picture in {out:.0%} of frames. "
                    "Place the camera so the whole body is visible."))
        if view.view is None:
            issues.append(QualityIssue(
                "unsupported_view",
                "Could not find walking in a supported direction. Either walk across in front of the camera, "
                f"seen side-on (found {view.side_deviation_deg:.0f} degrees off side view, at most "
                f"{t.max_side_view_deviation_deg:g}; moved {view.side_travel_body_heights:.2f} body heights across, "
                f"needs {t.min_walk_travel_body_heights:g}), or walk straight towards or away from it with the whole "
                f"body in view (found {view.front_walk_s:.1f} s, needs {t.min_front_walk_s:g} s)."))

    return QualityReport(
        passed=not issues,
        frames_total=total,
        frames_with_pose=len(posed),
        fps=round(fps, 3) if fps else None,
        duration_s=round(duration, 3) if duration is not None else None,
        mean_landmark_visibility=mean_vis,
        issues=tuple(issues),
        view=view.view if view else None,
    )


def from_input_error(err: InputError) -> QualityReport:
    """A failed report for a recording that could not be read at all."""
    return QualityReport(False, 0, 0, None, None, None, (QualityIssue(err.code, err.message),))
