"""Pooled day features (docs/m4-daily-protocol.md, check 1): rebuilt from stride records, they must
equal the training definition (training/m4/features.py `participant_features`) on the same events."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

from gait_engine.pooled import pooled_features, steady_strides
from gait_engine.schemas import StrideRecord

TRAINING = Path(__file__).resolve().parents[2] / "training" / "m4"


def events(n_strides=6, step_l=0.55, step_r=0.60, stance=(62.0, 58.0), t0=1.0, jitter=0.0, seed=0):
    """Synthetic walk: alternating heel strikes (left first), steps ending on left take step_l,
    on right step_r; toe offs at the given stance % of each stride. SIMULATED test data."""
    rng = np.random.default_rng(seed)
    strikes, t, side = [], t0, "left"
    for _ in range(2 * n_strides + 1):
        strikes.append((t, side))
        side = "right" if side == "left" else "left"
        t += (step_r if side == "right" else step_l) + rng.normal(0, jitter)
    ev = {"left": {"strike": [], "off": []}, "right": {"strike": [], "off": []}}
    for tt, s in strikes:
        ev[s]["strike"].append(tt)
    for s, pct in zip(("left", "right"), stance):
        hs = ev[s]["strike"]
        for a, b in zip(hs, hs[1:]):
            ev[s]["off"].append(a + pct / 100 * (b - a))
    return ev


def strides_from(ev) -> list[StrideRecord]:
    """What the engine stores: one record per heel strike -> next heel strike of the same foot."""
    out = []
    for side in ("left", "right"):
        hs, to = ev[side]["strike"], ev[side]["off"]
        for a, b in zip(hs, hs[1:]):
            offs = [x for x in to if a < x < b]
            out.append(StrideRecord(side, a, b - a, (offs[0] - a) / (b - a) * 100 if len(offs) == 1 else None))
    return out


def training_features(trials_events):
    sys.path.insert(0, str(TRAINING))
    try:
        from features import participant_features, trial_cycles
    finally:
        sys.path.remove(str(TRAINING))
    return participant_features([trial_cycles(ev) for ev in trials_events])


@unittest.skipUnless((TRAINING / "features.py").is_file(), "training code not present")
class EquivalenceTests(unittest.TestCase):
    def assert_same(self, walks_events):
        want = training_features(walks_events)
        got = pooled_features([strides_from(ev) for ev in walks_events])
        self.assertIsNotNone(want)
        self.assertEqual(set(got), set(want))
        for k in want:
            self.assertAlmostEqual(got[k], want[k], places=9, msg=k)

    def test_one_walk(self):
        self.assert_same([events()])

    def test_several_short_walks_pooled(self):
        self.assert_same([events(n_strides=2, t0=0.5 + i * 40, jitter=0.02, seed=i) for i in range(5)])

    def test_asymmetric_and_slow(self):
        self.assert_same([events(step_l=0.9, step_r=0.6, stance=(70.0, 60.0), jitter=0.03, seed=7)])


class DroppedStrideTests(unittest.TestCase):
    def test_no_step_spans_a_dropped_stride(self):
        ev = events(n_strides=6)
        strides = strides_from(ev)
        dropped = [s for s in strides if not (s.side == "left" and 2.0 < s.start_s < 3.5)]
        self.assertLess(len(dropped), len(strides))
        f_all = pooled_features([strides])
        f_drop = pooled_features([dropped])
        # the remaining steps are the real ones: same mean step, no long gap step
        self.assertAlmostEqual(f_drop["step_time"], f_all["step_time"], delta=0.03)
        self.assertLess(f_drop["step_time"], 0.62)

    def test_too_few_strides(self):
        self.assertIsNone(pooled_features([[StrideRecord("left", 0.0, 1.1, 60.0)]]))

    def test_needs_stance_on_both_feet(self):
        ev = events()
        strides = [StrideRecord(s.side, s.start_s, s.duration_s, s.stance_pct if s.side == "left" else None)
                   for s in strides_from(ev)]
        self.assertIsNone(pooled_features([strides]))

    def test_implausible_strides_left_out(self):
        strides = strides_from(events())
        with_bad = strides + [StrideRecord("left", 100.0, 3.5, 60.0)]
        self.assertEqual(pooled_features([with_bad])["n_strides"], pooled_features([strides])["n_strides"])


if __name__ == "__main__":
    unittest.main()


class SteadyStridesTest(unittest.TestCase):
    """Experimental steady-stride filter (docs/m4-daily-protocol.md "Steady strides at home"). SIMULATED strides."""

    def walk(self):
        # left strides start at 0, 1, 2, 3 s; right at 0.5, 1.5, 2.5 s; one wrong 0.6 s right stride at 3.5 s
        left = [StrideRecord("left", float(i), 1.0, 60.0) for i in range(4)]
        right = [StrideRecord("right", i + 0.5, 1.0, 60.0) for i in range(3)] + [StrideRecord("right", 3.5, 0.6, 60.0)]
        return left + right

    def test_off_by_default_keeps_every_stride_within_limits(self):
        self.assertEqual(len(steady_strides(self.walk())), 8)
        self.assertEqual(pooled_features([self.walk()]), pooled_features([self.walk()], False, None))

    def test_trim_ends_drops_each_foot_first_and_last(self):
        kept = steady_strides(self.walk(), trim_ends=True)
        self.assertEqual(sorted((s.side, s.start_s) for s in kept),
                         [("left", 1.0), ("left", 2.0), ("right", 1.5), ("right", 2.5)])
        self.assertEqual(steady_strides(self.walk()[:2] + self.walk()[4:6], trim_ends=True), [])  # < 3 per foot

    def test_band_drops_strides_far_from_the_walk_median(self):
        kept = steady_strides(self.walk(), band=0.25)
        self.assertEqual(len(kept), 7)
        self.assertNotIn(0.6, [s.duration_s for s in kept])

