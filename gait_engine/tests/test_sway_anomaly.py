"""gait_engine.sway_anomaly scoring (docs/sway-anomaly-protocol.md). Windows are constructed test values; that the
copy matches the frozen detector on real walks is checked by training/evaluation/sway_port_check.py."""
import unittest

from gait_engine.sway_anomaly import FEATURES, HOP_S, fit, threshold, walk_score


def walk(values, start=0.0):
    return [{"t": round(start + HOP_S * j, 2), **{f: v for f in FEATURES}} for j, v in enumerate(values)]


class ScoringTests(unittest.TestCase):
    def test_robust_model_is_median_and_scaled_mad(self):
        model = fit([walk([1.0, 2.0, 3.0]), walk([4.0, 5.0])])
        med, scale = model["hip_range"]
        self.assertEqual(med, 3.0)
        self.assertAlmostEqual(scale, 1.4826 * 1.0)

    def test_score_is_held_over_three_consecutive_windows(self):
        model = {f: (0.0, 1.0) for f in FEATURES}
        score, at = walk_score(walk([0, 9, 9, 9, 0]), model)
        self.assertEqual((score, at), (9.0, 0.25))
        score, _ = walk_score(walk([0, 9, 0, 9, 0, 9]), model)          # never 3 high in a row
        self.assertEqual(score, 0.0)

    def test_windows_with_a_gap_are_not_consecutive(self):
        model = {f: (0.0, 1.0) for f in FEATURES}
        w = walk([5, 5]) + walk([5], start=1.0)                          # 0, 0.25, then 1.0
        self.assertEqual(walk_score(w, model), (None, None))
        self.assertEqual(walk_score(walk([5, 5]), model), (None, None))  # fewer than 3 windows

    def test_threshold_is_the_highest_baseline_walk(self):
        base = [walk([1, 1, 1, 1]), walk([1, 2, 2, 2]), walk([1, 1, 1, 3])]
        model = fit(base)
        self.assertEqual(threshold(base), max(walk_score(w, model)[0] for w in base))


class GuardTests(unittest.TestCase):
    def test_windows_use_iteration_9_guards_unless_frozen(self):
        from types import SimpleNamespace as S
        from unittest import mock

        import gait_engine.sway_anomaly as sa
        self.assertEqual(sa.ITERATION_9, {"max_lean": 0.5, "max_torso_change": 0.25, "min_own_proportion": 0.7})
        seq = S(frames=[S(timestamp_ms=0, landmarks=None)], source=S(width=640, height=480, fps=12.0))
        with mock.patch.object(sa, "windows_from_arrays", return_value=[]) as f:
            sa.windows(seq, None)
            self.assertEqual({k: f.call_args.kwargs[k] for k in sa.ITERATION_9}, sa.ITERATION_9)
            sa.windows(seq, None, **sa.FROZEN_7)
            self.assertTrue(all(f.call_args.kwargs[k] is None for k in sa.FROZEN_7))


if __name__ == "__main__":
    unittest.main()
