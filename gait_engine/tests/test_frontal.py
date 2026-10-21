"""Front-view (corridor) detector, checked against a SIMULATED walker with known timing.

These tests show the method recovers known timing from ideal, noise-free
projected landmarks. They do not validate it on real people; that needs
real corridor recordings with a reference (manual counts or another system).
Tolerances reflect what was measured on 19 Oct 2026, including the known bias:
stance % comes out 2-3 points low.
"""
import math
import unittest
from dataclasses import replace
from unittest import mock

from gait_engine.config import EngineConfig, GaitSettings, QualityThresholds
from gait_engine.frontal import FRONT_AWAY_NOTE, FRONT_METRICS, FRONT_NOTE, FRONT_UNVALIDATED, measure_front
from gait_engine.pipeline import measure_for_view
from gait_engine.quality import assess
from gait_engine.schemas import MeasurementStatus, SubjectInfo
from gait_engine.views import FRONT, SIDE, front_segments
from helpers import front_walk_sequence, sequence

CFG = EngineConfig()


def run(**kw):
    seq = front_walk_sequence(**kw)
    q = assess(seq, CFG.quality)
    return q, measure_for_view(seq, q.view, CFG)


def value(m, name):
    x = m.metrics[name]
    assert x.status is MeasurementStatus.MEASURED, (name, x.note)
    return x.value


class ViewDetectionTests(unittest.TestCase):
    def test_walking_towards_and_away_is_front_view(self):
        for kw in ({}, {"towards": False, "start_m": 2.5}):
            q = assess(front_walk_sequence(**kw), CFG.quality)
            self.assertEqual(q.view, FRONT)
            self.assertTrue(q.passed, q.issues)

    def test_walking_across_is_side_view(self):
        self.assertEqual(assess(sequence(), CFG.quality).view, SIDE)

    def test_standing_still_is_unsupported(self):
        q = assess(sequence(travel=0.0), CFG.quality)
        self.assertIsNone(q.view)
        self.assertEqual([i.code for i in q.issues], ["unsupported_view"])

    def test_segments_need_depth_motion(self):
        slow = front_walk_sequence(speed_mps=0.1)     # body size changes too little
        self.assertEqual(front_segments(slow, CFG.quality), [])
        self.assertTrue(front_segments(slow, QualityThresholds(front_min_size_change_per_s=0.005)))


class SimulatedTimingTests(unittest.TestCase):
    def test_symmetric_walk(self):
        q, m = run()          # truth: stride 1.10 s, cadence 109.1, step 0.55 s, stance 60 %, asymmetry 0
        self.assertAlmostEqual(value(m, "stride_time"), 1.10, delta=0.03)
        self.assertAlmostEqual(value(m, "cadence"), 109.1, delta=3)
        self.assertAlmostEqual(value(m, "step_time"), 0.55, delta=0.02)
        self.assertGreaterEqual(m.cycles_detected, 4)

    def test_walking_away_is_measured_and_labelled(self):
        _, m = run(towards=False, start_m=2.5)
        self.assertAlmostEqual(value(m, "stride_time"), 1.10, delta=0.03)
        self.assertAlmostEqual(value(m, "cadence"), 109.1, delta=3)
        self.assertIn(FRONT_AWAY_NOTE, m.metrics["cadence"].note)
        self.assertIn(FRONT_AWAY_NOTE, m.warnings)

    def test_towards_only_setting_withholds_walking_away(self):
        cfg = replace(CFG, gait=replace(CFG.gait, front_directions="towards"))
        seq = front_walk_sequence(towards=False, start_m=2.5)
        m = measure_for_view(seq, assess(seq, cfg.quality).view, cfg)
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.UNAVAILABLE)
        self.assertIn("walk towards the camera", m.metrics["cadence"].note)

    def test_walking_towards_has_no_away_label(self):
        _, m = run()
        self.assertNotIn(FRONT_AWAY_NOTE, m.metrics["cadence"].note)

    def test_asymmetric_walker_keeps_correct_mean_timing(self):
        _, m = run(left_step_s=0.6)        # steps 0.6 / 0.5 s: stride still 1.10 s, mean step 0.55 s
        self.assertAlmostEqual(value(m, "stride_time"), 1.10, delta=0.03)
        self.assertAlmostEqual(value(m, "step_time"), 0.55, delta=0.02)

    def test_slow_walk(self):
        _, m = run(stride_s=1.4, stance_frac=0.65, speed_mps=0.6, duration_s=6)
        self.assertAlmostEqual(value(m, "cadence"), 85.7, delta=3)
        self.assertAlmostEqual(value(m, "stride_time"), 1.40, delta=0.03)


class LabellingTests(unittest.TestCase):
    def test_every_front_value_is_marked_experimental(self):
        _, m = run()
        for name, x in m.metrics.items():
            if x.status is MeasurementStatus.MEASURED:
                self.assertTrue(x.note.startswith(FRONT_NOTE), name)
        self.assertIn(FRONT_NOTE, m.warnings)
        self.assertEqual(m.events["method"], "front_still_foot (experimental)")

    def test_extra_metrics_are_computed_and_labelled_unvalidated(self):
        _, m = run()
        for name in FRONT_METRICS:
            self.assertNotIn(FRONT_UNVALIDATED, m.metrics[name].note)
        for name in ("stance_pct_left", "stance_pct_right", "swing_time_symmetry_ratio",
                     "stance_time_symmetry_ratio", "stride_time_variability"):
            self.assertIs(m.metrics[name].status, MeasurementStatus.MEASURED, name)
            self.assertIn(FRONT_UNVALIDATED, m.metrics[name].note)
        self.assertAlmostEqual(value(m, "stance_pct_left"), 60, delta=5)          # truth 60 %
        self.assertAlmostEqual(value(m, "swing_time_symmetry_ratio"), 1.0, delta=0.06)

    def test_frame_rate_below_validated_is_flagged(self):
        for fps, flagged in ((20.0, True), (29.6, False), (30.0, False)):   # 29.6 = a nominal 30 fps phone
            seq = front_walk_sequence(fps=fps)
            m = measure_for_view(seq, FRONT, CFG)
            self.assertEqual(any("below the 30 fps" in w for w in m.warnings), flagged, fps)

    def test_distances_need_height(self):
        _, m = run()
        for name in ("stride_length", "step_width", "walking_speed"):
            self.assertIs(m.metrics[name].status, MeasurementStatus.UNAVAILABLE)
            self.assertIn("height", m.metrics[name].note)

    def test_distances_are_estimated_from_height_and_fov(self):
        # the simulated camera has a focal length of 1 image height (vertical FOV 2*atan(0.5)),
        # and its torso is 0.47 m, so the matching height is 0.47 / 0.288
        subj = SubjectInfo(height_m=0.47 / 0.288, camera_vfov_deg=math.degrees(2 * math.atan(0.5)))
        seq = front_walk_sequence()
        m = measure_for_view(seq, assess(seq, CFG.quality).view, CFG, subj)
        truth = {"walking_speed": 1.00, "stride_length": 1.10, "step_width": 0.22}
        for name, expected in truth.items():
            self.assertIs(m.metrics[name].status, MeasurementStatus.ESTIMATED, name)
            self.assertAlmostEqual(m.metrics[name].value, expected, delta=0.05 * expected, msg=name)
            self.assertIn("pinhole" if name != "step_width" else "height", m.metrics[name].note)

    def test_step_width_needs_only_height(self):
        seq = front_walk_sequence()
        m = measure_for_view(seq, assess(seq, CFG.quality).view, CFG, SubjectInfo(height_m=0.47 / 0.288))
        self.assertIs(m.metrics["step_width"].status, MeasurementStatus.ESTIMATED)
        self.assertIs(m.metrics["walking_speed"].status, MeasurementStatus.UNAVAILABLE)
        self.assertIn("field of view", m.metrics["walking_speed"].note)

    def test_short_walk_gives_no_timing(self):
        seq = front_walk_sequence(duration_s=1.5)
        m = measure_front(seq, front_segments(seq, CFG.quality), GaitSettings())
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.UNAVAILABLE)

    def test_no_segments(self):
        seq = front_walk_sequence()
        m = measure_front(seq, [], GaitSettings())
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.UNAVAILABLE)
        self.assertIn("no straight front-view walking", m.metrics["cadence"].note)


class CrossCheckTests(unittest.TestCase):
    def test_both_methods_agree_on_the_simulated_walker(self):
        _, m = run()
        xc = m.events["cross_check"]
        self.assertAlmostEqual(xc["cadence_still_foot"], xc["cadence_ankle_distance"], delta=0.1 * xc["cadence_still_foot"])
        self.assertTrue(any("confirmed by a second method" in w for w in m.warnings))

    def test_a_disagreeing_stretch_is_dropped(self):
        from gait_engine.frontal import measure_front
        seq = front_walk_sequence(duration_s=6)
        segs = front_segments(seq, CFG.quality)
        two = [replace(segs[0], end=segs[0].start + 90), replace(segs[0], start=segs[0].start + 90)]
        real = __import__("gait_engine.frontal", fromlist=["ankle_distance_strikes"]).ankle_distance_strikes

        def second(seq_, g, s_):          # second method gives nonsense for the second stretch only
            return [g.start / 30 + 0.3 * i for i in range(8)] if g.start == two[1].start else real(seq_, g, s_)
        with mock.patch("gait_engine.frontal.ankle_distance_strikes", side_effect=second):
            m = measure_front(seq, two, GaitSettings())
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.MEASURED)
        self.assertEqual(len(m.events["kept_stretches"]), 1)
        self.assertTrue(any("methods disagree" in w for w in m.warnings))

    def test_split_stances_are_merged(self):
        from gait_engine.frontal import Stance, merge_split_stances
        a = Stance("left", 0, 10, 0, False, False, 0.00, 0.33)
        b = Stance("left", 13, 20, 0, False, False, 0.43, 0.66)     # 0.10 s gap: same stance
        c = Stance("left", 33, 40, 0, False, False, 1.10, 1.33)     # 0.44 s gap: a real swing
        merged = merge_split_stances([a, b, c], 0.2)
        self.assertEqual([(m.start_s, m.end_s) for m in merged], [(0.00, 0.66), (1.10, 1.33)])

    def test_disagreeing_methods_publish_nothing(self):
        # second method finds strikes every 0.4 s (150 steps/min) instead of ~0.55 s
        with mock.patch("gait_engine.frontal.ankle_distance_strikes", side_effect=lambda seq, g, s: [0.4 * i for i in range(12)]):
            _, m = run()
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.UNAVAILABLE)
        self.assertIn("disagree", m.metrics["cadence"].note)

    def test_second_method_must_find_steps(self):
        with mock.patch("gait_engine.frontal.ankle_distance_strikes", return_value=[]):
            _, m = run()
        self.assertIn("too few steps", m.metrics["cadence"].note)

    def test_only_implausible_stretches_are_dropped(self):
        from gait_engine.frontal import measure_front
        seq = front_walk_sequence(duration_s=6)
        segs = front_segments(seq, CFG.quality)
        real = __import__("gait_engine.frontal", fromlist=["_stretch_events"])._stretch_events

        def flaky(stances, k, s):
            strides, steps, problems = real(stances, k, s)
            return strides, steps, (["fake problem"] if k == 1 else problems)
        two = [replace(segs[0], end=segs[0].start + 90), replace(segs[0], start=segs[0].start + 90)]
        with mock.patch("gait_engine.frontal._stretch_events", side_effect=flaky):
            m = measure_front(seq, two, GaitSettings())
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.MEASURED)
        self.assertEqual(len(m.events["kept_stretches"]), 1)
        self.assertTrue(any("dropped: fake problem" in w for w in m.warnings))


class TurnTests(unittest.TestCase):
    def test_turn_frames_are_excluded_with_a_margin(self):
        from gait_engine.views import turning_mask
        seq = front_walk_sequence(duration_s=4)
        for i in range(55, 65):                       # body side-on for 1/3 s: shoulders overlap
            lm = seq.frames[i].landmarks
            lm[12, :2] = lm[11, :2]
        mask = turning_mask(seq, CFG.quality)
        margin = int(round(CFG.quality.front_turn_margin_s * seq.source.fps))
        self.assertTrue(mask[55 - margin] and mask[64 + margin])
        self.assertFalse(mask[55 - margin - 2] or mask[64 + margin + 2])
        segs = front_segments(seq, CFG.quality)
        self.assertTrue(all(not (g.start <= 60 < g.end) for g in segs))   # no stretch spans the turn


if __name__ == "__main__":
    unittest.main()
