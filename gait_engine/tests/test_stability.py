"""Sway and fall detectors (docs/stability-protocol.md) on SIMULATED pose sequences with known truth.
These check the arithmetic, not accuracy on real people (that is the protocol's job)."""
import math
import unittest
from dataclasses import replace

import numpy as np

from gait_engine.config import EngineConfig
from gait_engine.frontal import front_stretches
from gait_engine.pipeline import measure_for_view
from gait_engine.pose import PoseFrame, PoseSequence
from gait_engine.stability import detect_fall, peak_sway, trunk_sway
from gait_engine.video_input import SourceInfo
from helpers import front_walk_sequence, landmarks

CFG = EngineConfig()


def with_sway(seq, amp_torso, stride_s=1.1):
    """Add a sideways hip-and-body oscillation of +-amp torso lengths at the stride rate."""
    out = []
    w = seq.source.width
    for f in seq.frames:
        if f.landmarks is None:
            out.append(f); continue
        lm = f.landmarks.copy()
        torso_px = np.linalg.norm((lm[[11, 12], :2].mean(0) - lm[[23, 24], :2].mean(0)) * [w, seq.source.height])
        shift = amp_torso * torso_px / w * math.sin(2 * math.pi * f.timestamp_ms / 1000 / stride_s)
        lm[:, 0] += shift
        out.append(replace(f, landmarks=lm))
    return PoseSequence(seq.source, out, seq.model)


def sway_of(seq):
    m = measure_for_view(seq, "front", CFG)
    return trunk_sway(seq, front_stretches(seq, CFG.quality, CFG.gait), m.strides)


class SwayTests(unittest.TestCase):
    def test_injected_sway_is_recovered(self):
        base, _ = sway_of(front_walk_sequence(duration_s=5.0))
        big, n = sway_of(with_sway(front_walk_sequence(duration_s=5.0), 0.2))
        self.assertGreaterEqual(n, 2)
        self.assertLess(base, 0.05)                          # the simulated walker does not sway
        self.assertAlmostEqual(big, 0.4, delta=0.08)         # peak-to-peak of +-0.2 torso lengths

    def test_too_few_strides_gives_no_value(self):
        v, n = trunk_sway(front_walk_sequence(), [], [])
        self.assertIsNone(v)
        self.assertEqual(n, 0)

    def test_peak_is_the_second_highest_stride(self):          # docs/sway-alert-protocol.md
        self.assertEqual(peak_sway([0.1, 0.5, 0.12, 0.11]), 0.12)  # one odd stride alone does not count
        self.assertEqual(peak_sway([0.1, 0.5, 0.45, 0.11]), 0.45)  # a two-stride lurch does
        self.assertIsNone(peak_sway([0.1, 0.5, 0.45]))             # fewer than 4 strides

    def test_front_walk_result_carries_sway(self):
        from gait_engine.pipeline import front_sway
        seq = with_sway(front_walk_sequence(duration_s=6.0), 0.2)
        m = measure_for_view(seq, "front", CFG)
        all_strides = replace(CFG, gait=replace(CFG.gait, front_sway_skip_end_strides=0))   # a short simulated walk
        sw = front_sway(seq, "front", all_strides, m.strides)
        self.assertGreaterEqual(sw.strides, 4)
        self.assertAlmostEqual(sw.peak, 0.4, delta=0.1)
        self.assertIsNone(front_sway(seq, "side", CFG, m.strides))

    def test_recording_ends_and_turns_leave_sway(self):
        from types import SimpleNamespace as S
        from unittest import mock

        from gait_engine.stability import sway_ranges
        seq = S(frames=[S(timestamp_ms=i * 100) for i in range(100)])
        seg = S(start=0, end=100)
        strides = [S(start_s=float(a), duration_s=1.0) for a in (0, 2, 4, 6, 8)]
        signal = np.arange(100) / 10.0
        with mock.patch("gait_engine.stability.hip_sway_signal", return_value=signal):
            self.assertEqual(len(sway_ranges(seq, [seg], strides)), 5)
            self.assertEqual(len(sway_ranges(seq, [seg], strides, skip_end_strides=1)), 3)
            self.assertEqual(len(sway_ranges(seq, [seg], strides, turns=[4.5])), 4)
            self.assertEqual(len(sway_ranges(seq, [seg], strides, turns=[4.5], turn_margin_s=1.5)), 2)
            self.assertEqual(len(sway_ranges(seq, [seg], strides, turns=[4.5], turn_margin_s=1.5, skip_end_strides=1)), 0)


class SteadyVariabilityTests(unittest.TestCase):
    def test_front_variability_is_per_day_and_timing_stays(self):
        seq = front_walk_sequence(duration_s=6.0)
        off = replace(CFG, gait=replace(CFG.gait, front_cv_turn_margin_s=0.0))
        a, b = measure_for_view(seq, "front", CFG), measure_for_view(seq, "front", off)
        self.assertEqual(a.metrics["cadence"].value, b.metrics["cadence"].value)
        self.assertEqual(len(a.strides), len(b.strides))
        self.assertIsNone(a.metrics["stride_time_variability"].value)
        self.assertIn("per day", a.metrics["stride_time_variability"].note)

    def test_steady_cv_drops_outliers(self):
        from gait_engine.pooled import steady_cv
        cv, n = steady_cv([1.0, 1.02, 0.98, 1.01, 0.99, 3.0])
        self.assertEqual(n, 5)
        self.assertLess(cv, 2.0)


def standing_then(fall: str | None, fps=30.0, seconds=4.0, at=2.0):
    """A person standing still; fall="across" lies down across the picture at `at`,
    fall="towards" lies towards the camera (head nearer, so lower in the image than the hips)."""
    info = SourceInfo("video", "sim", fps, int(seconds * fps), 1280, 720)
    frames = []
    for i in range(int(seconds * fps)):
        t = i / fps
        lm = landmarks()                                    # standing: nose 0.15, hips 0.55, ankles 0.85
        if fall and t >= at:
            if fall == "across":                            # body horizontal: wide, short
                ys = lm[:, 1].copy()
                lm[:, 0] = 0.3 + (0.85 - ys) * 0.7 * 720 / 1280
                lm[:, 1] = 0.8 + (ys - 0.5) * 0.05
            else:                                           # towards the camera: head below the hips
                lm[:, 1] = 0.98 - (lm[:, 1] - 0.15)            # head 0.98, hips 0.58, feet 0.26
        frames.append(PoseFrame(i, int(t * 1000), True, 120.0, 1, lm))
    return PoseSequence(info, frames)


class FallTests(unittest.TestCase):
    def test_lying_across_is_a_fall(self):
        ev = detect_fall(standing_then("across"))
        self.assertIsNotNone(ev)
        self.assertGreaterEqual(ev.aspect, 1.3)
        self.assertAlmostEqual(ev.time_s, 2.0, delta=0.2)

    def test_lying_towards_the_camera_is_a_fall(self):
        ev = detect_fall(standing_then("towards"))
        self.assertIsNotNone(ev)
        self.assertLessEqual(ev.head_hip, -0.52)

    def test_standing_is_not_a_fall(self):
        self.assertIsNone(detect_fall(standing_then(None)))

    def test_a_short_posture_is_not_a_fall(self):
        # fallen posture for 0.5 s only, then standing again
        seq = standing_then("across", seconds=4.0)
        frames = [f if not (2.5 <= f.timestamp_ms / 1000) else replace(f, landmarks=landmarks()) for f in seq.frames]
        self.assertIsNone(detect_fall(PoseSequence(seq.source, frames)))


def standing_then_low(knee_y, ankle_y, fps=30.0, seconds=4.0, at=2.0, until=None, leg_visibility=0.9):
    """Standing (legs reach 1.2 torso lengths below the hips), then from `at` (to `until`) the knees and ankles
    at the given image heights: near the hips = sitting or kneeling on the floor (§6 "low on the floor")."""
    info = SourceInfo("video", "sim", fps, int(seconds * fps), 1280, 720)
    frames = []
    for i in range(int(seconds * fps)):
        t = i / fps
        lm = landmarks()                                    # hips 0.55, shoulders 0.30: torso 0.25 of the height
        if at <= t < (until if until is not None else math.inf):
            lm[[25, 26], 1] = knee_y
            lm[[27, 28], 1] = ankle_y
            lm[[25, 26, 27, 28], 0] = [0.42, 0.58, 0.40, 0.60]   # legs spread sideways, still narrow overall
            lm[25:29, 3] = leg_visibility
        frames.append(PoseFrame(i, int(t * 1000), True, 120.0, 1, lm))
    return PoseSequence(info, frames)


class LowOnTheFloorTests(unittest.TestCase):           # docs/stability-protocol.md §6: L 0.2, H 1 s, U off
    def test_sitting_on_the_floor_is_a_fall(self):
        ev = detect_fall(standing_then_low(0.57, 0.58))     # low = (0.58 - 0.55) / 0.25 = 0.12
        self.assertIsNotNone(ev)
        self.assertEqual(ev.reason, "low on the floor (sitting or kneeling)")
        self.assertLessEqual(ev.low, 0.2)
        self.assertAlmostEqual(ev.time_s, 2.0, delta=0.2)

    def test_sitting_on_a_chair_is_not(self):
        self.assertIsNone(detect_fall(standing_then_low(0.56, 0.80)))   # ankles 1.0 torso below the hips

    def test_just_above_the_threshold_is_not(self):
        self.assertIsNone(detect_fall(standing_then_low(0.57, 0.62)))   # low = 0.28 > 0.2

    def test_half_a_second_low_is_not(self):
        self.assertIsNone(detect_fall(standing_then_low(0.57, 0.58, at=2.0, until=2.5)))

    def test_hidden_legs_cannot_fire_it(self):
        self.assertIsNone(detect_fall(standing_then_low(0.57, 0.58, leg_visibility=0.3)))

    def test_standing_low_value_and_lying_reasons_are_kept(self):
        ev = detect_fall(standing_then("across"))
        self.assertEqual(ev.reason, "lying across the picture (body wider than tall)")


def standing_then_collapse(fps=10.0, seconds=8.0, at=2.0, floor_y=0.85, up_at=None):
    """§9: standing, then at `at` one pose with the whole body squashed near `floor_y` (on the floor, seen along the
    camera's view), then no pose at all (the pose model loses the person), standing again from `up_at` if given."""
    info = SourceInfo("video", "sim", fps, int(seconds * fps), 1280, 720)
    frames = []
    for i in range(int(seconds * fps)):
        t = i / fps
        lm = landmarks()                                    # standing: nose 0.15, hips 0.55, ankles 0.85
        if up_at is not None and t >= up_at:
            pass
        elif abs(t - at) < 0.5 / fps:
            lm[:, 1] = floor_y + (lm[:, 1] - 0.5) * 0.08    # body height about 0.06 of the picture
        elif t > at:
            lm = None
        frames.append(PoseFrame(i, int(t * 1000), True, 120.0, 1, lm))
    return PoseSequence(info, frames)


class CollapseTests(unittest.TestCase):                 # docs/stability-protocol.md §9: C 0.35, D 0.3, H 4 s
    def test_a_drop_then_lost_is_a_fall(self):
        ev = detect_fall(standing_then_collapse())
        self.assertIsNotNone(ev)
        self.assertEqual(ev.reason, "sudden drop to the floor (fell towards or away from the camera)")
        self.assertAlmostEqual(ev.time_s, 2.0, delta=0.11)
        self.assertIsNone(ev.aspect)

    def test_at_one_frame_a_second_too(self):           # the live check
        ev = detect_fall(standing_then_collapse(fps=1.0, seconds=8.0, at=3.0))
        self.assertIsNotNone(ev)
        self.assertAlmostEqual(ev.time_s, 3.0, delta=0.01)

    def test_back_up_within_4_s_is_not(self):
        self.assertIsNone(detect_fall(standing_then_collapse(up_at=4.0)))

    def test_too_soon_to_tell_is_not(self):             # the recording ends 3 s after the drop
        self.assertIsNone(detect_fall(standing_then_collapse(seconds=5.0)))

    def test_hips_not_lower_is_not(self):               # squashed around the hips: hips did not drop
        self.assertIsNone(detect_fall(standing_then_collapse(floor_y=0.55)))

    def test_the_earlier_posture_wins(self):
        ev = detect_fall(standing_then("across", fps=10.0, seconds=8.0, at=2.0))
        self.assertEqual(ev.reason, "lying across the picture (body wider than tall)")


if __name__ == "__main__":
    unittest.main()
