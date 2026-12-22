"""Two people in view (supervisor's question, 6 Dec 2026, docs/two-people-protocol.md): which one is analysed.

Today a recording with a second person in more than 10 % of frames fails `multiple_people`. With `follow_walker`
the engine follows the person who walks (the longest hip path) when that is clear and the two never come close;
otherwise the recording still fails. Recordings with one person are never changed. Simulated poses only.
"""
import unittest
from dataclasses import replace

import numpy as np

from gait_engine import quality
from gait_engine.config import PoseSettings, QualityThresholds
from gait_engine.pose import PoseFrame, PoseSequence, follow_walker
from gait_engine.video_input import SourceInfo

FPS = 12.0
W, H = 640, 480


def person(cx: float, height: float = 0.6, top: float = 0.2) -> np.ndarray:
    """33 landmarks of an upright person centred at x = cx (normalised), `height` of the picture tall."""
    lm = np.zeros((33, 4), np.float32)
    lm[:, 3] = 0.95
    for i in range(33):
        t = i / 32
        lm[i, 0], lm[i, 1] = cx, top + height * t
    for j, k, dx in ((11, 0.15, -0.04), (12, 0.15, 0.04), (23, 0.5, -0.03), (24, 0.5, 0.03),
                     (25, 0.72, -0.03), (26, 0.72, 0.03), (27, 0.95, -0.03), (28, 0.95, 0.03),
                     (29, 0.97, -0.035), (30, 0.97, 0.035), (31, 1.0, -0.02), (32, 1.0, 0.02)):
        lm[j, 0], lm[j, 1] = cx + dx, top + height * k
    lm[0, :2] = (cx, top)
    return lm


def sequence(walker_x, other_x, main_is_walker=None):
    """Frames with a walker at walker_x[i] and a second person at other_x[i] (None = not in view).
    The pose estimator's choice of `main` is the other person unless main_is_walker says otherwise."""
    frames = []
    for i, (wx, ox) in enumerate(zip(walker_x, other_x)):
        poses = [p for p in ((None if wx is None else person(wx)), (None if ox is None else person(ox, 0.55)))
                 if p is not None]
        if not poses:
            frames.append(PoseFrame(i, round(i / FPS * 1000), True, 120.0, 0, None))
            continue
        main_first = main_is_walker if main_is_walker is not None else False
        if len(poses) == 2 and not main_first:
            poses = poses[::-1]
        frames.append(PoseFrame(i, round(i / FPS * 1000), True, 120.0, len(poses), poses[0], others=tuple(poses[1:])))
    return PoseSequence(SourceInfo("frame_burst", "simulated_two_people", FPS, len(frames), W, H), frames)


ON = replace(PoseSettings(), follow_walker=True)
T = QualityThresholds()


def hips_x(seq):
    return [None if f.landmarks is None else float(f.landmarks[[23, 24], 0].mean()) for f in seq.frames]


class FollowWalker(unittest.TestCase):
    def test_a_person_sitting_still_is_not_the_one_analysed(self):
        n = 120                                                   # 10 s: one walks across, one sits at the side
        seq = sequence([0.25 + 0.4 * i / n for i in range(n)], [0.85] * n)
        out, outcome = follow_walker(seq, ON, T.max_multi_person_fraction)
        self.assertEqual(outcome, "followed")
        xs = hips_x(out)
        self.assertTrue(all(x is not None and x < 0.7 for x in xs))    # every frame now holds the walker

    def test_the_quality_check_no_longer_fails_for_the_second_person(self):
        n = 120
        seq = sequence([0.25 + 0.4 * i / n for i in range(n)], [0.85] * n)
        failed = quality.assess(seq, T)
        self.assertIn("multiple_people", [i.code for i in failed.issues])
        out, outcome = follow_walker(seq, ON, T.max_multi_person_fraction)
        report = quality.assess(out, T, walker_followed=outcome == "followed")
        self.assertNotIn("multiple_people", [i.code for i in report.issues])

    def test_two_people_walking_alike_still_fail(self):
        n = 120
        seq = sequence([0.1 + 0.3 * i / n for i in range(n)], [0.6 + 0.3 * i / n for i in range(n)])
        out, outcome = follow_walker(seq, ON, T.max_multi_person_fraction)
        self.assertEqual(outcome, "unclear")
        self.assertIs(out, seq)

    def test_people_who_cross_still_fail(self):
        n = 120                                                   # the walker passes right by the standing person
        seq = sequence([0.1 + 0.8 * i / n for i in range(n)], [0.5] * n)
        out, outcome = follow_walker(seq, ON, T.max_multi_person_fraction)
        self.assertEqual(outcome, "crossed")
        self.assertIs(out, seq)

    def test_one_person_is_never_changed(self):
        n = 120
        seq = sequence([0.25 + 0.4 * i / n for i in range(n)], [None] * n, main_is_walker=True)
        out, outcome = follow_walker(seq, ON, T.max_multi_person_fraction)
        self.assertIsNone(outcome)
        self.assertIs(out, seq)

    def test_a_short_visit_by_a_second_person_is_not_touched(self):
        n = 120                                                   # second person in 8 of 120 frames (< 10 %)
        seq = sequence([0.25 + 0.4 * i / n for i in range(n)], [0.85 if i < 8 else None for i in range(n)],
                       main_is_walker=True)
        out, outcome = follow_walker(seq, ON, T.max_multi_person_fraction)
        self.assertIsNone(outcome)
        self.assertIs(out, seq)

    def test_switched_off_changes_nothing(self):
        n = 120
        seq = sequence([0.25 + 0.4 * i / n for i in range(n)], [0.85] * n)
        out, outcome = follow_walker(seq, PoseSettings(), T.max_multi_person_fraction)
        self.assertIsNone(outcome)
        self.assertIs(out, seq)


if __name__ == "__main__":
    unittest.main()
