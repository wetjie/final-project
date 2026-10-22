"""Bootstrap intervals over a walk's strides."""
import unittest

from gait_engine.schemas import Measurement, MeasurementStatus, StrideRecord
from gait_engine.uncertainty import MIN_STRIDES, add_intervals

M = MeasurementStatus.MEASURED


def strides(durations, pct=60.0):
    return [StrideRecord("left" if i % 2 else "right", float(i), d, pct) for i, d in enumerate(durations)]


class IntervalTests(unittest.TestCase):
    def test_interval_contains_value_and_shrinks_with_more_strides(self):
        few = strides([1.0, 1.1, 0.9, 1.05, 0.95, 1.0])
        many = strides([1.0, 1.1, 0.9, 1.05, 0.95, 1.0] * 6)
        width = []
        for st in (few, many):
            mean = sum(s.duration_s for s in st) / len(st)
            out = add_intervals({"stride_time": Measurement(round(mean, 3), "s", M)}, st)
            lo, hi = out["stride_time"].interval
            self.assertLessEqual(lo, out["stride_time"].value)
            self.assertGreaterEqual(hi, out["stride_time"].value)
            width.append(hi - lo)
        self.assertLess(width[1], width[0])

    def test_deterministic(self):
        st = strides([1.0, 1.2, 0.9, 1.1, 1.0])
        m = {"stride_time": Measurement(1.04, "s", M)}
        self.assertEqual(add_intervals(m, st)["stride_time"].interval, add_intervals(m, st)["stride_time"].interval)

    def test_too_few_strides_or_unavailable_gets_no_interval(self):
        st = strides([1.0] * (MIN_STRIDES - 1))
        self.assertIsNone(add_intervals({"stride_time": Measurement(1.0, "s", M)}, st)["stride_time"].interval)
        out = add_intervals({"cadence": Measurement.unavailable("steps/min", "x")}, strides([1.0] * 8))
        self.assertIsNone(out["cadence"].interval)

    def test_interval_validation(self):
        with self.assertRaises(ValueError):
            Measurement(1.0, "s", M, interval=(1.2, 0.9))
        with self.assertRaises(ValueError):
            Measurement(None, "s", MeasurementStatus.UNAVAILABLE, "x", interval=(0.9, 1.1))


if __name__ == "__main__":
    unittest.main()
