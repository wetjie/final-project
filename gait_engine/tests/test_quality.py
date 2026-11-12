"""Quality rules, tested on constructed pose sequences (no model needed)."""
import unittest

from gait_engine.config import EngineConfig, QualityThresholds
from gait_engine.quality import assess, from_input_error
from gait_engine.video_input import InputError
from helpers import sequence


def codes(report):
    return [i.code for i in report.issues]


class QualityRuleTests(unittest.TestCase):
    def test_good_recording_passes(self):
        r = assess(sequence())
        self.assertTrue(r.passed, r.issues)
        self.assertEqual((r.frames_total, r.frames_with_pose), (100, 100))
        self.assertEqual(r.duration_s, 5.0)
        self.assertAlmostEqual(r.mean_landmark_visibility, 0.9, places=3)

    def test_no_frames(self):
        r = assess(sequence(n=0))
        self.assertEqual(codes(r), ["no_frames"])
        self.assertEqual(r.pose_coverage, 0.0)

    def test_too_short(self):
        self.assertEqual(codes(assess(sequence(n=40))), ["too_short"])   # 2 s at 20 fps

    def test_low_and_unknown_frame_rate(self):
        self.assertIn("low_frame_rate", codes(assess(sequence(n=40, fps=5))))
        self.assertEqual(codes(assess(sequence(fps=None))), ["frame_rate_unknown"])

    def test_lighting(self):
        self.assertEqual(codes(assess(sequence(luma=20))), ["too_dark"])
        self.assertEqual(codes(assess(sequence(luma=250))), ["too_bright"])

    def test_person_detection(self):
        self.assertEqual(codes(assess(sequence(people=0))), ["no_person"])
        self.assertEqual(codes(assess(sequence(pose_every=3))), ["low_pose_coverage"])  # 34 %, 1.7 s
        # 50 % of frames but 2.5 s with a person: enough walking (far people are missed at first)
        self.assertNotIn("low_pose_coverage", codes(assess(sequence(pose_every=2))))
        self.assertIn("low_pose_coverage", codes(assess(sequence(n=60, pose_every=2))))      # 50 %, 1.5 s
        self.assertEqual(codes(assess(sequence(people=2))), ["multiple_people"])

    def test_legs_must_be_visible(self):
        r = assess(sequence(leg_visibility=0.2))
        self.assertEqual(codes(r), ["low_leg_visibility"])

    def test_body_must_be_in_frame(self):
        self.assertEqual(codes(assess(sequence(feet_cut_every=4))), ["body_not_in_frame"])   # 25%
        self.assertTrue(assess(sequence(feet_cut_every=20)).passed)                          # 5%, under 10%
        self.assertTrue(assess(sequence(feet_cut_every=4), QualityThresholds(max_out_of_frame_fraction=0.3)).passed)

    def test_side_view_does_not_need_the_head(self):
        # docs/placement-protocol.md, sixteenth change: the side measurement uses feet and hips
        self.assertTrue(assess(sequence(head_cut_every=4)).passed)                           # head out 25%
        old = QualityThresholds(side_view_head_fallback=False)
        self.assertEqual(codes(assess(sequence(head_cut_every=4), old)), ["body_not_in_frame"])

    def test_unsupported_view(self):
        # hips 0.15 of the width apart (front/oblique) and no walking towards the camera
        r = assess(sequence(hip_width=0.15))
        self.assertEqual(codes(r), ["unsupported_view"])
        self.assertIsNone(r.view)
        self.assertTrue(assess(sequence(hip_width=0.15), QualityThresholds(max_side_view_deviation_deg=90)).passed)

    def test_must_walk(self):
        self.assertEqual(codes(assess(sequence(travel=0.0))), ["unsupported_view"])    # walking on the spot
        self.assertEqual(codes(assess(sequence(travel=0.1))), ["unsupported_view"])
        r = assess(sequence(travel=0.4))
        self.assertTrue(r.passed)
        self.assertEqual(r.view, "side")

    def test_corrupt_frames(self):
        seq = sequence()
        for i in range(0, 100, 5):   # 20% undecodable
            f = seq.frames[i]
            seq.frames[i] = type(f)(f.index, f.timestamp_ms, False, None, 0, None)
        self.assertIn("corrupt_frames", codes(assess(seq)))

    def test_several_issues_are_all_reported(self):
        r = assess(sequence(n=10, fps=5, luma=10, people=0))   # 2 s at 5 fps
        self.assertEqual(set(codes(r)), {"low_frame_rate", "too_short", "too_dark", "no_person"})

    def test_thresholds_are_configurable(self):
        self.assertTrue(assess(sequence(n=40), QualityThresholds(min_duration_s=1.5)).passed)
        cfg = EngineConfig.from_env({"GAIT_QUALITY_MIN_FPS": "25", "GAIT_LIMIT_MAX_FRAMES": "50"})
        self.assertEqual(cfg.quality.min_fps, 25.0)
        self.assertEqual(cfg.limits.max_frames, 50)
        self.assertIn("low_frame_rate", codes(assess(sequence(), cfg.quality)))
        with self.assertRaises(ValueError):
            EngineConfig.from_env({"GAIT_QUALITY_MIN_FPS": "fast"})

    def test_input_error_report(self):
        r = from_input_error(InputError("unreadable_input", "not a video"))
        self.assertFalse(r.passed)
        self.assertEqual(codes(r), ["unreadable_input"])


if __name__ == "__main__":
    unittest.main()
