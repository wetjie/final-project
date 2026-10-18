"""Recording quality checks with explicit failure reasons.

A recording that fails any check gets `passed=False` and one `QualityIssue`
per problem found, so the app can tell the family *why* nothing was measured
(e.g. "too dark") instead of showing an empty or misleading result.
Thresholds come from `config.QualityThresholds` (engineering defaults).
"""
from __future__ import annotations

import numpy as np

from .config import QualityThresholds
from .pose import FRAME_CHECK_LANDMARKS, LEG_LANDMARKS, VIS, X, Y, PoseSequence
from .schemas import QualityIssue, QualityReport
from .video_input import InputError


def assess(seq: PoseSequence, t: QualityThresholds = QualityThresholds()) -> QualityReport:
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
        elif coverage < t.min_pose_coverage:
            issues.append(QualityIssue(
                "low_pose_coverage",
                f"A person was detected in only {coverage:.0%} of frames; at least {t.min_pose_coverage:.0%} is needed."))

        multi = sum(f.people >= 2 for f in decoded) / len(decoded)
        if multi > t.max_multi_person_fraction:
            issues.append(QualityIssue(
                "multiple_people", f"More than one person was in view in {multi:.0%} of frames."))

    mean_vis = None
    if posed:
        stacked = np.stack([f.landmarks for f in posed])
        mean_vis = round(float(stacked[:, :, VIS].mean()), 4)
        leg_vis = float(stacked[:, LEG_LANDMARKS, VIS].mean())
        if leg_vis < t.min_leg_visibility:
            issues.append(QualityIssue(
                "low_leg_visibility",
                f"Legs and feet were not clearly visible (mean visibility {leg_vis:.2f}, "
                f"needs {t.min_leg_visibility:.2f}). Keep the whole body in view."))
        # MediaPipe extrapolates landmarks of cut-off body parts, often with high
        # visibility, so a partly framed body is caught by position, not visibility.
        xy = stacked[:, FRAME_CHECK_LANDMARKS][:, :, [X, Y]]
        out = float(((xy < 0) | (xy > 1)).any(axis=(1, 2)).mean())
        if out > t.max_out_of_frame_fraction:
            issues.append(QualityIssue(
                "body_not_in_frame",
                f"Part of the body (head, shoulders, hips or feet) was outside the picture in {out:.0%} of frames. "
                "Place the camera so the whole body is visible."))
        issues.extend(_side_view_issues(seq, stacked, t))

    return QualityReport(
        passed=not issues,
        frames_total=total,
        frames_with_pose=len(posed),
        fps=round(fps, 3) if fps else None,
        duration_s=round(duration, 3) if duration is not None else None,
        mean_landmark_visibility=mean_vis,
        issues=tuple(issues),
    )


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


def _side_view_issues(seq, stacked, t: QualityThresholds) -> list[QualityIssue]:
    deviation, travel = side_view_measures(seq, stacked)
    issues = []
    if deviation > t.max_side_view_deviation_deg:
        issues.append(QualityIssue(
            "not_side_view",
            f"The camera sees the person about {deviation:.0f} degrees off a side view "
            f"(at most {t.max_side_view_deviation_deg:g} allowed). Place the camera to the side of the walking path."))
    if travel < t.min_walk_travel_body_heights:
        issues.append(QualityIssue(
            "not_walking_across",
            "The person did not walk across the picture (moved "
            f"{travel:.2f} body heights, needs {t.min_walk_travel_body_heights:g}). "
            "Gait is measured from walking past the camera, not towards it or on the spot."))
    return issues


def from_input_error(err: InputError) -> QualityReport:
    """A failed report for a recording that could not be read at all."""
    return QualityReport(False, 0, 0, None, None, None, (QualityIssue(err.code, err.message),))
