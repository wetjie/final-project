"""Gait measurements (Milestone 3).

The regression values were produced by myogait 0.9.1 (pinned) from the stored
landmarks of a real walking clip (fixtures/README.md). They lock behaviour: if
a myogait or pipeline change moves them, the test fails and the change must be
reviewed. They are NOT reference values for normal gait.
"""
import unittest
from unittest import mock

import numpy as np
from scipy.signal import butter, filtfilt

from gait_engine.config import EngineConfig, GaitSettings
from gait_engine.gait import LOW_RELIABILITY, NO_METRES, measure, phase_times, symmetry_ratio
from gait_engine.schemas import DataOrigin, GaitResult, MeasurementStatus
from helpers import load_pose_fixture

MEASURED = MeasurementStatus.MEASURED
UNAVAILABLE = MeasurementStatus.UNAVAILABLE

# myogait 0.9.1, Zeni events, beach_walk_pose.npz (533 frames, 30 fps)
LOCKED = {
    "cadence": 75.5,
    "stride_time": 1.59,
    "step_time": 0.798,
    "stance_pct_left": 65.4,
    "stance_pct_right": 64.2,
    "swing_time_symmetry_ratio": 1.027,
    "stance_time_symmetry_ratio": 1.018,
    "stride_time_variability": 6.5,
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
        self.assertAlmostEqual(m.metrics["stride_length"].value, 0.701, places=3)      # locked, myogait 0.9.1
        self.assertAlmostEqual(m.metrics["walking_speed"].value, 0.441, places=3)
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

    def test_implausible_events_publish_nothing(self):
        invalid = {"valid": False, "issues": ["Left cycle: stance ratio 25% < 30%"],
                   "n_valid_cycles_left": 0, "n_valid_cycles_right": 0}
        with mock.patch("myogait.validate_events", return_value=invalid):
            m = measure(load_pose_fixture())
        self.assertIs(m.metrics["cadence"].status, UNAVAILABLE)
        self.assertIn("plausibility", m.metrics["cadence"].note)
        with mock.patch("myogait.validate_events", return_value=invalid):
            m = measure(load_pose_fixture(), GaitSettings(require_valid_events=False))
        self.assertIs(m.metrics["cadence"].status, MEASURED)

    def test_bool_setting_from_env(self):
        self.assertFalse(EngineConfig.from_env({"GAIT_ANALYSIS_REQUIRE_VALID_EVENTS": "false"}).gait.require_valid_events)
        self.assertTrue(EngineConfig.from_env({"GAIT_ANALYSIS_REQUIRE_VALID_EVENTS": "1"}).gait.require_valid_events)
        with self.assertRaises(ValueError):
            EngineConfig.from_env({"GAIT_ANALYSIS_REQUIRE_VALID_EVENTS": "maybe"})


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

    def test_variability_below_twenty_cycles_is_labelled(self):
        m = measure(load_pose_fixture(first_frames=300))      # 11 cycles
        v = m.metrics["stride_time_variability"]
        self.assertIs(v.status, MEASURED)
        self.assertIn("Kroneberg", v.note)

    def test_variability_needs_at_least_four_cycles(self):
        m = measure(load_pose_fixture(first_frames=150))      # 4 cycles
        self.assertIs(m.metrics["stride_time_variability"].status, MEASURED)
        m = measure(load_pose_fixture(), GaitSettings(min_cycles_variability_any=LOCKED_CYCLES + 1))
        self.assertIs(m.metrics["stride_time_variability"].status, UNAVAILABLE)


class SymmetryRatioTests(unittest.TestCase):
    def test_ratio_is_larger_over_smaller(self):
        self.assertAlmostEqual(symmetry_ratio(0.6, 0.4), 1.5)
        self.assertAlmostEqual(symmetry_ratio(0.4, 0.6), 1.5)
        self.assertAlmostEqual(symmetry_ratio(0.5, 0.5), 1.0)

    def test_phase_times_use_plausible_cycles_only(self):
        cycles = [
            {"side": "left", "duration": 1.0, "stance_pct": 60.0},
            {"side": "right", "duration": 1.0, "stance_pct": 70.0},
            {"side": "right", "duration": 1.0, "stance_pct": 20.0},     # implausible: dropped
        ]
        ph = phase_times(cycles, GaitSettings())
        self.assertEqual(ph["stance"]["left"], [0.6])
        self.assertAlmostEqual(ph["swing"]["right"][0], 0.3)
        self.assertEqual(len(ph["stance"]["right"]), 1)

    def test_needs_cycles_on_both_sides(self):
        m = measure(load_pose_fixture(), GaitSettings(min_cycles_per_side_for_symmetry=50))
        self.assertIs(m.metrics["swing_time_symmetry_ratio"].status, UNAVAILABLE)


if __name__ == "__main__":
    unittest.main()
