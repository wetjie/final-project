"""Front-view (corridor) detector, checked against a SIMULATED walker with known timing.

These tests show the method recovers known timing from ideal, noise-free
projected landmarks. They do not validate it on real people; that needs
real corridor recordings with a reference (manual counts or another system).
Tolerances reflect what was measured on 19 Oct 2026, including the known bias:
stance % comes out 2-3 points low.
"""
import unittest
from dataclasses import replace
from unittest import mock

from gait_engine.config import EngineConfig, GaitSettings, QualityThresholds
from gait_engine.frontal import FRONT_METRICS, FRONT_NOTE, FRONT_UNSUPPORTED, measure_front
from gait_engine.pipeline import measure_for_view
from gait_engine.quality import assess
from gait_engine.schemas import MeasurementStatus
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

    def test_walking_away_is_withheld_by_default(self):
        _, m = run(towards=False, start_m=2.5)
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.UNAVAILABLE)
        self.assertIn("walk towards the camera", m.metrics["cadence"].note)

    def test_walking_away_when_allowed(self):
        cfg = replace(CFG, gait=replace(CFG.gait, front_directions="both"))
        seq = front_walk_sequence(towards=False, start_m=2.5)
        m = measure_for_view(seq, assess(seq, cfg.quality).view, cfg)
        self.assertAlmostEqual(value(m, "stride_time"), 1.10, delta=0.03)
        self.assertAlmostEqual(value(m, "cadence"), 109.1, delta=3)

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

    def test_only_evidence_supported_metrics_are_reported(self):
        _, m = run()
        measured = {n for n, x in m.metrics.items() if x.status is MeasurementStatus.MEASURED}
        self.assertEqual(measured, set(FRONT_METRICS))
        for name in ("stance_pct_left", "swing_time_symmetry_ratio", "stride_time_variability"):
            self.assertEqual(m.metrics[name].note, FRONT_UNSUPPORTED)

    def test_frame_rate_below_validated_is_flagged(self):
        for fps, flagged in ((20.0, True), (29.6, False), (30.0, False)):   # 29.6 = a nominal 30 fps phone
            seq = front_walk_sequence(fps=fps)
            m = measure_for_view(seq, FRONT, CFG)
            self.assertEqual(any("below the 30 fps" in w for w in m.warnings), flagged, fps)

    def test_distances_never_measured(self):
        _, m = run()
        for name in ("stride_length", "step_width", "walking_speed"):
            self.assertIs(m.metrics[name].status, MeasurementStatus.UNAVAILABLE)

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
