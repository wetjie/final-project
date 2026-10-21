"""Autocorrelation stride period (third front-view method)."""
import unittest

import numpy as np

from gait_engine.periodicity import stride_period


class StridePeriodTests(unittest.TestCase):
    def test_recovers_period_not_a_multiple(self):
        fps = 25
        t = np.arange(0, 4, 1 / fps)
        rng = np.random.default_rng(0)
        for period in (0.7, 0.9, 1.1, 1.4):
            sig = np.sin(2 * np.pi * t / period) + 0.2 * rng.normal(size=t.size)
            self.assertAlmostEqual(stride_period(sig, fps, 0.6, 2.0), period, delta=0.03)

    def test_noise_and_short_signals_give_none(self):
        self.assertIsNone(stride_period(np.random.default_rng(1).normal(size=100), 25, 0.6, 2.0))
        self.assertIsNone(stride_period(np.sin(np.arange(20)), 25, 0.6, 2.0))


if __name__ == "__main__":
    unittest.main()
