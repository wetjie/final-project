"""Front-view (corridor) detector, checked against a SIMULATED walker with known timing.

These tests show the method recovers known timing from ideal, noise-free
projected landmarks. They do not validate it on real people; that needs
real corridor recordings with a reference (manual counts or another system).
Tolerances reflect what was measured on 19 Oct 2026, including the known bias:
stance % comes out 2-3 points low.
"""
import unittest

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

    def test_walking_away(self):
        _, m = run(towards=False, start_m=2.5)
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
        for fps, flagged in ((20.0, True), (30.0, False)):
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


if __name__ == "__main__":
    unittest.main()
