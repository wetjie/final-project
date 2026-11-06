"""Front-view (corridor) detector, checked against a SIMULATED walker with known timing.

These tests show the method recovers known timing from ideal, noise-free
projected landmarks. They do not validate it on real people; that needs
real corridor recordings with a reference (manual counts or another system).
Accuracy on real people is checked against motion capture in
training/evaluation (docs/accuracy-protocol.md).
"""
import math
import unittest
from dataclasses import replace
from unittest import mock

from gait_engine.config import EngineConfig, GaitSettings, QualityThresholds
from gait_engine.frontal import front_stretches, FRONT_AWAY_NOTE, FRONT_METRICS, FRONT_NOTE, FRONT_UNVALIDATED, measure_front
from gait_engine.pipeline import measure_for_view
from gait_engine.quality import assess
from gait_engine.schemas import MeasurementStatus, SubjectInfo
from gait_engine.views import FRONT, SIDE, front_segments
from helpers import front_walk_sequence, sequence

CFG = EngineConfig()
# the distance rule as the fraction alone (no pixel floor), for tests of that rule: the simulated
# 1280-px-high camera sees a torso of at least 92 px, so with the floor every frame is near enough
FRACTION_ONLY = replace(CFG, gait=replace(CFG.gait, front_min_torso_px=0.0))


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


    def test_short_pose_dropouts_do_not_split_a_walk(self):
        # 6-frame (0.2 s) drop-outs every 0.9 s: no stretch reaches 1 s without bridging
        seq = front_walk_sequence(duration_s=5.0)
        for start in range(20, len(seq.frames) - 6, 27):
            for i in range(start, start + 6):
                seq.frames[i] = replace(seq.frames[i], landmarks=None)
        self.assertEqual(front_segments(seq, replace(CFG.quality, front_bridge_gap_s=0.0)), [])
        segs = front_segments(seq, CFG.quality)
        self.assertGreaterEqual(sum(g.end - g.start for g in segs) / 30.0, CFG.quality.min_front_walk_s)
        self.assertEqual(assess(seq, CFG.quality).view, FRONT)

    def test_long_dropouts_are_not_bridged(self):
        seq = front_walk_sequence(duration_s=5.0)
        for start in range(20, len(seq.frames) - 12, 27):     # 0.4 s gaps: longer than front_bridge_gap_s
            for i in range(start, start + 12):
                seq.frames[i] = replace(seq.frames[i], landmarks=None)
        self.assertEqual(front_segments(seq, CFG.quality), [])


class StandingStillTests(unittest.TestCase):
    def standing_after_walk(self):
        """A walk, then 3 s of the last pose with the ankles jittering, as a person standing at the far end."""
        seq = front_walk_sequence(duration_s=5.0, towards=False, start_m=2.5)     # away: still in the picture at the end
        last = seq.frames[-1]
        for k in range(1, 91):
            lm = last.landmarks.copy()
            lm[27, 1] += 0.004 * (-1) ** (k // 5)
            lm[28, 1] -= 0.004 * (-1) ** (k // 5)
            seq.frames.append(replace(last, index=last.index + k, timestamp_ms=last.timestamp_ms + round(k * 1000 / 30),
                                      landmarks=lm))
        return seq

    def test_standing_leaves_the_timing_frames(self):
        seq = self.standing_after_walk()
        fps = seq.source.fps
        on = front_stretches(seq, CFG.quality, CFG.gait)
        off = front_stretches(seq, CFG.quality, replace(CFG.gait, front_min_still_s=0.0))
        self.assertGreater(off[-1].end / fps, 7.5)
        self.assertLess(on[-1].end / fps, 6.0)

    def test_a_walk_without_standing_is_unchanged(self):
        seq = front_walk_sequence(duration_s=5.0)
        off = front_stretches(seq, CFG.quality, replace(CFG.gait, front_min_still_s=0.0))
        self.assertEqual(front_stretches(seq, CFG.quality, CFG.gait), off)


class SimulatedTimingTests(unittest.TestCase):
    def test_strides_carry_the_whole_stance(self):
        # simulated truth: stance 60 % of every stride; strides are pooled per day by the backend.
        # Fraction rule only: with the pixel floor the stretch starts at the first frame, and its
        # first stride (0.6 s) gives 66.3 %, a filter edge effect (stance % is FRONT_UNVALIDATED)
        seq = front_walk_sequence()
        m = measure_for_view(seq, assess(seq, CFG.quality).view, FRACTION_ONLY)
        pcts = [s.stance_pct for s in m.strides if s.stance_pct is not None]
        self.assertGreaterEqual(len(pcts), len(m.strides) // 2)
        for p in pcts:
            self.assertAlmostEqual(p, 60.0, delta=6.0)

    def test_symmetric_walk(self):
        q, m = run()          # truth: stride 1.10 s, cadence 109.1, step 0.55 s, stance 60 %, asymmetry 0
        self.assertAlmostEqual(value(m, "stride_time"), 1.10, delta=0.03)
        self.assertAlmostEqual(value(m, "cadence"), 109.1, delta=3)
        self.assertAlmostEqual(value(m, "step_time"), 0.55, delta=0.02)
        # with the pixel floor the first ~0.6 s (torso < 8 % of the frame height, but >= 92 px) are used
        self.assertGreaterEqual(m.cycles_detected, 2)
        self.assertAlmostEqual(value(m, "stance_pct_left"), 60, delta=4)          # truth 60 %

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

    def test_step_time_symmetry_ratio(self):
        _, m = run(left_step_s=0.6, duration_s=6)      # truth 0.6 / 0.5 = 1.2
        self.assertAlmostEqual(value(m, "step_time_symmetry_ratio"), 1.2, delta=0.06)
        _, m = run(duration_s=6)                        # symmetric: 1.0
        self.assertAlmostEqual(value(m, "step_time_symmetry_ratio"), 1.0, delta=0.05)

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
        self.assertIn("experimental", m.events["method"])

    def test_extra_metrics_are_computed_and_labelled_unvalidated(self):
        _, m = run(duration_s=6)
        for name in FRONT_METRICS:
            self.assertNotIn(FRONT_UNVALIDATED, m.metrics[name].note)
        for name in ("stance_pct_left", "stance_pct_right", "swing_time_symmetry_ratio",
                     "stance_time_symmetry_ratio"):
            self.assertIs(m.metrics[name].status, MeasurementStatus.MEASURED, name)
            self.assertIn(FRONT_UNVALIDATED, m.metrics[name].note)
        self.assertIn("per day", m.metrics["stride_time_variability"].note)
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
        self.assertIn("no usable front-view walking", m.metrics["cadence"].note)


class CrossCheckTests(unittest.TestCase):
    def test_all_methods_agree_on_the_simulated_walker(self):
        _, m = run()
        xc = m.events["cross_check"]
        for k in ("cadence_autocorrelation", "cadence_still_foot"):
            self.assertAlmostEqual(xc[k], xc["cadence_ankle_distance"], delta=0.1 * xc["cadence_ankle_distance"], msg=k)
        self.assertTrue(any("cadence confirmed" in w for w in m.warnings))

    def test_one_agreeing_method_is_enough(self):
        with mock.patch("gait_engine.frontal.independent_cadences",
                        return_value={"autocorrelation": 150.0, "still_foot": 108.0}):
            _, m = run()
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.MEASURED)
        self.assertTrue(any("still_foot 108.0" in w for w in m.warnings))

    def test_unconfirmed_cadence_publishes_nothing(self):
        with mock.patch("gait_engine.frontal.independent_cadences",
                        return_value={"autocorrelation": 150.0, "still_foot": 150.0}):
            _, m = run()
        self.assertIs(m.metrics["cadence"].status, MeasurementStatus.UNAVAILABLE)
        self.assertIn("not confirmed", m.metrics["cadence"].note)

    def test_no_independent_estimate_publishes_nothing(self):
        with mock.patch("gait_engine.frontal.independent_cadences", return_value={}):
            _, m = run()
        self.assertIn("no independent estimate", m.metrics["cadence"].note)

    def test_split_stances_are_merged(self):
        from gait_engine.frontal import Stance, merge_split_stances
        a = Stance("left", 0, 10, 0, False, False, 0.00, 0.33)
        b = Stance("left", 13, 20, 0, False, False, 0.43, 0.66)     # 0.10 s gap: same stance
        c = Stance("left", 33, 40, 0, False, False, 1.10, 1.33)     # 0.44 s gap: a real swing
        merged = merge_split_stances([a, b, c], 0.2)
        self.assertEqual([(m.start_s, m.end_s) for m in merged], [(0.00, 0.66), (1.10, 1.33)])

    def test_far_frames_are_not_used(self):
        from gait_engine.frontal import front_stretches
        seq = front_walk_sequence()
        strict = replace(FRACTION_ONLY.gait, front_min_torso_fraction=0.12)
        self.assertGreater(front_stretches(seq, CFG.quality, strict)[0].start,
                           front_stretches(seq, CFG.quality, FRACTION_ONLY.gait)[0].start)

    def test_pixel_floor_only_adds_frames(self):
        from gait_engine.frontal import front_stretches
        seq = front_walk_sequence()
        strict = replace(FRACTION_ONLY.gait, front_min_torso_fraction=0.12)
        start = lambda s: front_stretches(seq, CFG.quality, s)[0].start
        self.assertLess(start(replace(strict, front_min_torso_px=1.0)), start(strict))
        # a floor above the fraction changes nothing: it never makes the rule stricter
        self.assertEqual(start(replace(strict, front_min_torso_px=1e6)), start(strict))

    def test_pixel_floor_falls_back_when_its_walk_is_not_confirmed(self):
        import gait_engine.frontal as frontal
        seq = front_walk_sequence()
        cfg = replace(CFG, gait=replace(CFG.gait, front_min_torso_px=43.2, front_cv_turn_margin_s=0.0))
        real = frontal.measure_front
        good = real(seq, frontal.front_stretches(seq, CFG.quality, FRACTION_ONLY.gait), FRACTION_ONLY.gait)
        failed = replace(good, strides=[], warnings=["not confirmed"])
        seen = []

        def fake(seq_, segs, s, subject=None):
            seen.append(s.front_min_torso_px)
            return failed if s.front_min_torso_px > 0 else real(seq_, segs, s, subject)

        with mock.patch("gait_engine.frontal.measure_front", side_effect=fake):
            m = measure_for_view(seq, FRONT, cfg)
        self.assertEqual(seen, [43.2, 0.0])
        self.assertEqual(len(m.strides), len(good.strides))
        self.assertTrue(any("front_min_torso_px" in w for w in m.warnings))


class TurnTests(unittest.TestCase):
    def test_turn_frames_are_excluded_with_a_margin(self):
        from gait_engine.frontal import front_stretches
        from gait_engine.views import turning_mask
        seq = front_walk_sequence(duration_s=4)
        for i in range(55, 73):                       # body side-on for 0.6 s: shoulders overlap
            lm = seq.frames[i].landmarks
            lm[12, :2] = lm[11, :2]
        mask = turning_mask(seq, CFG.quality)
        margin = int(round(CFG.quality.front_turn_margin_s * seq.source.fps))
        self.assertTrue(mask[55 - margin] and mask[72 + margin])
        self.assertFalse(mask[55 - margin - 2] or mask[72 + margin + 2])
        segs = front_stretches(seq, CFG.quality, CFG.gait)
        self.assertTrue(all(not (g.start <= 60 < g.end) for g in segs))   # no stretch spans the turn

    def test_short_shoulder_glitch_is_not_a_turn(self):
        from gait_engine.views import turning_mask
        seq = front_walk_sequence(duration_s=4)
        for i in range(55, 58):                       # 0.1 s: a landmark glitch, not a turn
            lm = seq.frames[i].landmarks
            lm[12, :2] = lm[11, :2]
        self.assertFalse(turning_mask(seq, CFG.quality).any())


if __name__ == "__main__":
    unittest.main()


class StrideRecordTests(unittest.TestCase):
    def test_front_strides_match_the_published_metrics(self):
        _, m = run()
        self.assertEqual(len(m.strides), m.cycles_detected)
        self.assertAlmostEqual(sum(s.duration_s for s in m.strides) / len(m.strides), value(m, "stride_time"), places=2)
        self.assertEqual([s.start_s for s in m.strides], sorted(s.start_s for s in m.strides))


class StrikeCleaningTests(unittest.TestCase):
    """Ankle-distance extrema: the vertical ankle distance changes sign at every step."""

    def test_alternation_drops_jitter_extrema(self):
        import numpy as np
        from gait_engine.frontal import _alternating
        d = np.zeros(100)
        found = [(10, 1), (14, -1), (16, 1), (30, -1), (50, 1), (52, 1), (70, -1)]
        for i, sg in found:
            d[i] = sg * (1.0 if i in (16, 30, 50, 70) else 0.2)    # the big ones are the real steps
        kept = _alternating(found, d, min_gap=9)
        self.assertEqual(kept, [(16, 1), (30, -1), (50, 1), (70, -1)])

    def test_turn_near_the_camera_is_left_out_when_enabled(self):
        # walk towards the camera, turn, walk away: the turn (size peak) is cut when the margin is on
        towards = front_walk_sequence(duration_s=4.0)
        away = front_walk_sequence(duration_s=4.0, towards=False, start_m=towards_end_m())
        seq = concat(towards, away)
        on = replace(CFG.gait, front_reversal_margin_s=1.0)
        from gait_engine.frontal import front_stretches
        frames_on = sum(g.end - g.start for g in front_stretches(seq, CFG.quality, on))
        frames_off = sum(g.end - g.start for g in front_stretches(seq, CFG.quality, CFG.gait))
        self.assertLess(frames_on, frames_off)

    def test_peak_dip_peak_near_the_camera_is_one_turn(self):
        # the torso is cut off during a turn near the camera: one turn at 8 s shows as peak, dip, peak
        import numpy as np
        from types import SimpleNamespace
        from gait_engine.frontal import reversal_times
        t = np.arange(0, 16, 0.05)
        log_size = -np.abs(t - 8) * 0.25 - 2 * np.exp(-((t - 8) / 1.2) ** 2)
        frames = [SimpleNamespace(timestamp_ms=x * 1000) for x in t]
        seq = SimpleNamespace(frames=frames, source=SimpleNamespace(fps=20.0))
        found = reversal_times(seq, np.exp(log_size), 3.0)
        self.assertEqual(len(found), 1)
        self.assertAlmostEqual(found[0], 8.0, delta=0.2)
        self.assertEqual(len(reversal_times(seq, np.exp(log_size), 0.1)), 3)


def towards_end_m():
    return 6.5 - 1.0 * 4.0          # front_walk_sequence defaults: start 6.5 m, 1 m/s


def concat(a, b):
    from gait_engine.pose import PoseSequence
    off = a.frames[-1].timestamp_ms + round(1000 / a.source.fps)
    frames = list(a.frames) + [replace(f, index=f.index + len(a.frames), timestamp_ms=f.timestamp_ms + off) for f in b.frames]
    return PoseSequence(replace(a.source, frame_count=len(frames)), frames, a.model)
