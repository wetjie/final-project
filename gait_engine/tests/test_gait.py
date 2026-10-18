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
from gait_engine.gait import NO_METRES, measure, step_time_asymmetry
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
    "step_time_asymmetry": 14.014,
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

    def test_distances_never_measured(self):
        for name in ("stride_length", "step_width", "walking_speed"):
            m = self.result.metrics[name]
            self.assertIs(m.status, UNAVAILABLE)
            self.assertEqual(m.note, NO_METRES)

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

    def test_variability_needs_enough_cycles(self):
        m = measure(load_pose_fixture(), GaitSettings(min_cycles_for_variability=LOCKED_CYCLES + 1))
        self.assertIs(m.metrics["stride_time_variability"].status, UNAVAILABLE)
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


class AsymmetryTests(unittest.TestCase):
    @staticmethod
    def events(left, right):
        return {"left_hs": [{"frame": f} for f in left], "right_hs": [{"frame": f} for f in right]}

    def test_symmetric_steps(self):
        # strikes every 15 frames, alternating R, L, R, L ...
        ev = self.events(left=[15, 45, 75, 105], right=[0, 30, 60, 90])
        self.assertAlmostEqual(step_time_asymmetry(ev, 30.0, 2), 0.0)

    def test_asymmetric_steps(self):
        # left steps 0.6 s, right steps 0.4 s -> |0.6-0.4| / 0.5 = 40 %
        ev = self.events(left=[18, 48, 78], right=[0, 30, 60, 90])
        self.assertAlmostEqual(step_time_asymmetry(ev, 30.0, 2), 40.0)

    def test_too_few_steps(self):
        self.assertIsNone(step_time_asymmetry(self.events([15], [0]), 30.0, 2))


if __name__ == "__main__":
    unittest.main()
