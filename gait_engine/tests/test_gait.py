"""Gait measurements, side view (Milestone 3; label-free cycles since 22 Oct 2026).

The regression values were produced by myogait 0.9.1 (pinned) Zeni events and
`events.cycles_from_events` from the stored landmarks of a real walking clip
(fixtures/README.md). They lock behaviour: if a change moves them, the test
fails and the change must be reviewed. They are NOT reference values for normal
gait; accuracy is checked against motion capture in training/evaluation.
"""
import unittest

import numpy as np
from scipy.signal import butter, filtfilt

from gait_engine.config import GaitSettings
from gait_engine.gait import LOW_RELIABILITY, measure, symmetry_ratio
from gait_engine.schemas import DataOrigin, GaitResult, MeasurementStatus
from helpers import load_pose_fixture

MEASURED = MeasurementStatus.MEASURED
UNAVAILABLE = MeasurementStatus.UNAVAILABLE

# myogait 0.9.1 Zeni events + label-free cycles, beach_walk_pose.npz (533 frames, 30 fps)
LOCKED = {
    "cadence": 73.77,
    "stride_time": 1.59,
    "step_time": 0.813,
    "stance_pct_left": 65.395,
    "stance_pct_right": 65.934,
    "swing_time_symmetry_ratio": 1.007,
    "stance_time_symmetry_ratio": 1.018,
    "stride_time_variability": 6.328,
}
LOCKED_CYCLES = 20


class RegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = measure(load_pose_fixture())

    def test_locked_values(self):
        self.assertEqual(self.result.cycles_detected, LOCKED_CYCLES)
        for name, value in LOCKED.items():
            with self.subTest(metric=name):
                m = self.result.metrics[name]
                self.assertIs(m.status, MEASURED)
                self.assertAlmostEqual(m.value, value, places=3)

    def test_stride_and_step_are_consistent(self):
        stride, step = self.result.metrics["stride_time"].value, self.result.metrics["step_time"].value
        self.assertAlmostEqual(stride, 2 * step, delta=0.05 * stride)

    def test_distances_need_height(self):
        for name in ("stride_length", "walking_speed"):
            m = self.result.metrics[name]
            self.assertIs(m.status, UNAVAILABLE)
            self.assertIn("height", m.note)
        self.assertIn("front view", self.result.metrics["step_width"].note)

    def test_distances_estimated_with_height(self):
        from gait_engine.schemas import SubjectInfo
        m = measure(load_pose_fixture(), GaitSettings(), SubjectInfo(height_m=1.70))
        self.assertIs(m.metrics["stride_length"].status, MeasurementStatus.ESTIMATED)
        # locked, myogait 0.9.1, engine 0.3.9 (largest ankle gap near each strike; 0.701 / 0.441 before)
        self.assertAlmostEqual(m.metrics["stride_length"].value, 0.738, places=3)
        self.assertAlmostEqual(m.metrics["walking_speed"].value, 0.464, places=3)
        # consistency: speed ~ stride length / stride time
        self.assertAlmostEqual(m.metrics["walking_speed"].value,
                               m.metrics["stride_length"].value / m.metrics["stride_time"].value, delta=0.02)
        self.assertIn("estimated from the person's height", m.metrics["stride_length"].note)
        self.assertIs(m.metrics["step_width"].status, UNAVAILABLE)

    def test_cadence_agrees_with_independent_estimate(self):
        """Stride frequency from the left-right ankle separation (no event detection)."""
        seq = load_pose_fixture()
        fps = seq.source.fps
        sig = np.array([f.landmarks[27, 0] - f.landmarks[28, 0] for f in seq.frames if f.has_pose])
        b, a = butter(2, 3 / (fps / 2))
        sig = filtfilt(b, a, sig - sig.mean())
        freqs = np.fft.rfftfreq(len(sig), 1 / fps)
        power = np.abs(np.fft.rfft(sig))
        band = (freqs > 0.3) & (freqs < 2.0)
        independent = freqs[band][np.argmax(power[band])] * 120   # strides/s -> steps/min
        resolution = 120 * fps / len(sig) / 2
        self.assertLess(abs(self.result.metrics["cadence"].value - independent), resolution + 1.0)

    def test_result_fits_the_contract(self):
        from helpers import sequence
        from gait_engine.quality import assess
        quality = assess(sequence())          # a passing report; the contract is what is checked here
        r = GaitResult(DataOrigin.LOCAL_VIDEO, quality, self.result.metrics, self.result.cycles_detected)
        self.assertEqual(r.to_dict()["metrics"]["cadence"]["status"], "measured")


class NotEnoughDataTests(unittest.TestCase):
    def test_short_walk_gives_no_timing(self):
        m = measure(load_pose_fixture(first_frames=45))     # 1.5 s: less than one stride
        for name in ("cadence", "stride_time", "stride_time_variability"):
            self.assertIs(m.metrics[name].status, UNAVAILABLE, name)
            self.assertTrue(m.metrics[name].note)

    def test_variability_label_follows_the_threshold(self):
        m = measure(load_pose_fixture(), GaitSettings(min_cycles_for_variability=LOCKED_CYCLES + 1))
        self.assertIn("Kroneberg", m.metrics["stride_time_variability"].note)
        self.assertIs(m.metrics["cadence"].status, MEASURED)

    def test_unknown_fps(self):
        seq = load_pose_fixture()
        seq.source = type(seq.source)(**{**seq.source.__dict__, "fps": None})
        m = measure(seq)
        self.assertIs(m.metrics["cadence"].status, UNAVAILABLE)


class ReliabilityTests(unittest.TestCase):
    def test_long_walk_has_no_low_reliability_note(self):
        m = measure(load_pose_fixture())                      # 20 cycles
        self.assertIsNone(m.metrics["cadence"].note)

    def test_short_walk_is_labelled_low_reliability(self):
        m = measure(load_pose_fixture(first_frames=200))      # 7 cycles
        self.assertEqual(m.cycles_detected, 7)
        note = LOW_RELIABILITY.format(n=10)
        for name in ("cadence", "stride_time", "step_time"):
            self.assertIs(m.metrics[name].status, MEASURED)
            self.assertEqual(m.metrics[name].note, note)
        self.assertIn(note, m.warnings)
        self.assertIn("Kroneberg", m.metrics["stride_time_variability"].note)      # < 20: labelled

    def test_variability_needs_at_least_four_cycles(self):
        m = measure(load_pose_fixture(first_frames=200))      # 7 cycles
        self.assertIs(m.metrics["stride_time_variability"].status, MEASURED)
        m = measure(load_pose_fixture(first_frames=150))      # 3 cycles
        self.assertIs(m.metrics["stride_time_variability"].status, UNAVAILABLE)
        self.assertIs(m.metrics["cadence"].status, MEASURED)


class SymmetryRatioTests(unittest.TestCase):
    def test_ratio_is_larger_over_smaller(self):
        self.assertAlmostEqual(symmetry_ratio(0.6, 0.4), 1.5)
        self.assertAlmostEqual(symmetry_ratio(0.4, 0.6), 1.5)
        self.assertAlmostEqual(symmetry_ratio(0.5, 0.5), 1.0)

    def test_needs_cycles_on_both_sides(self):
        m = measure(load_pose_fixture(), GaitSettings(min_cycles_per_side_for_symmetry=50))
        self.assertIs(m.metrics["swing_time_symmetry_ratio"].status, UNAVAILABLE)


class StrideRecordTests(unittest.TestCase):
    def test_side_strides_match_published_metrics(self):
        m = measure(load_pose_fixture())
        self.assertEqual(len(m.strides), LOCKED_CYCLES)
        self.assertTrue(all(s.side in ("left", "right") and s.duration_s > 0 for s in m.strides))
        self.assertAlmostEqual(np.mean([s.duration_s for s in m.strides]), LOCKED["stride_time"], places=2)
        # implausible stance phases (outside 35-80 %) are not kept as stance values
        self.assertTrue(all(s.stance_pct is None or 35 <= s.stance_pct <= 80 for s in m.strides))

    def test_no_strides_when_nothing_is_published(self):
        m = measure(load_pose_fixture(first_frames=40))
        self.assertEqual(m.strides, [])


if __name__ == "__main__":
    unittest.main()


class StrideStepGuardTests(unittest.TestCase):
    """docs/placement-protocol.md, eighteenth change v3: strides must last about two steps."""

    def test_regular_walk_matches(self):
        from gait_engine.events import EventCycles
        from gait_engine.gait import stride_step_mismatch
        c = EventCycles([], steps=[0.6] * 6, strides=[("left", 1.2, None, 0.0), ("right", 1.21, None, 0.6)])
        self.assertLess(stride_step_mismatch(c)[0], 0.02)

    def test_doubled_contacts_are_caught(self):
        # the 8 Nov home walk: steps 0.31 s (each step counted twice) against strides 0.86 s
        from gait_engine.config import GaitSettings
        from gait_engine.events import EventCycles
        from gait_engine.gait import stride_step_mismatch
        c = EventCycles([], steps=[0.31] * 8, strides=[("left", 0.86, None, 0.0), ("right", 0.86, None, 0.3)])
        self.assertGreater(stride_step_mismatch(c)[0], GaitSettings().side_stride_step_guard)


class StepPeriodTests(unittest.TestCase):
    def test_step_period_of_a_periodic_signal(self):
        import numpy as np
        from gait_engine.periodicity import step_period
        fps = 20.0
        t = np.arange(0, 8, 1 / fps)
        x = np.abs(np.sin(np.pi * t / 0.6))          # peaks every 0.6 s
        self.assertAlmostEqual(step_period(x, fps, 0.3, 1.0), 0.6, delta=0.03)
        self.assertIsNone(step_period(np.zeros(10), fps, 0.3, 1.0))
