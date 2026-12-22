"""A fall while two people are in view (owner, 6 Dec 2026, after the supervisor's question; docs/two-people-protocol.md).

Before: the fall check looked only at the person followed (the first, tallest one), and a person lying down does not
count as a person, so a second person who fell was never checked. Now every person tracked for at least
`fall_track_min_s` is checked. A recording with one person is checked exactly as before. Simulated poses only.
"""
import unittest

import numpy as np

from gait_engine.config import PoseSettings
from gait_engine.pose import PoseFrame, PoseSequence
from gait_engine.stability import detect_fall, detect_fall_people
from gait_engine.video_input import SourceInfo

FPS = 12.0
W, H = 640, 480


def upright(cx: float) -> np.ndarray:
    lm = np.zeros((33, 4), np.float32)
    lm[:, 3] = 0.95
    for i in range(33):
        lm[i, 0], lm[i, 1] = cx, 0.2 + 0.6 * i / 32
    for j, k, dx in ((11, 0.15, -0.04), (12, 0.15, 0.04), (23, 0.5, -0.03), (24, 0.5, 0.03),
                     (25, 0.72, -0.03), (26, 0.72, 0.03), (27, 0.95, -0.03), (28, 0.95, 0.03)):
        lm[j, 0], lm[j, 1] = cx + dx, 0.2 + 0.6 * k
    lm[0, :2] = (cx, 0.2)
    return lm


def lying(cx: float) -> np.ndarray:
    """Lying across the floor, hips at cx (as backend/tests/test_live_fall.py)."""
    lm = np.zeros((33, 4), np.float32)
    lm[:, 3] = 0.9
    for i in range(33):
        lm[i, 0], lm[i, 1] = cx - 0.3 + 0.6 * i / 32, 0.8
    for j, k in ((23, 0.5), (24, 0.5), (25, 0.7), (26, 0.7), (27, 0.9), (28, 0.9), (11, 0.25), (12, 0.25)):
        lm[j, 0], lm[j, 1] = cx - 0.3 + 0.6 * k, 0.8 + (0.01 if j % 2 else -0.01)
    lm[0, :2] = (cx - 0.32, 0.79)
    return lm


def falling(cx: float, p: float) -> np.ndarray:
    """Upright (p <= 0) to lying (p >= 1), in between linearly: a fall takes about half a second."""
    p = min(1.0, max(0.0, p))
    return (1 - p) * upright(cx) + p * lying(cx)


def seq_of(frames_poses):
    frames = []
    for i, poses in enumerate(frames_poses):
        main = poses[0] if poses else None
        frames.append(PoseFrame(i, round(i / FPS * 1000), True, 120.0, len(poses), main, others=tuple(poses[1:])))
    return PoseSequence(SourceInfo("frame_burst", "simulated", FPS, len(frames), W, H), frames)


S = PoseSettings()


class FallWithTwoPeople(unittest.TestCase):
    def test_the_second_person_falling_is_found(self):
        n = 120                                   # A stands at 0.25 throughout; B stands at 0.75, falls over 0.5 s
        poses = [[upright(0.25), falling(0.75, (i - 48) / 6)] for i in range(n)]
        seq = seq_of(poses)
        self.assertIsNone(detect_fall(seq))       # the old check, on the followed person only
        event = detect_fall_people(seq, S)
        self.assertIsNotNone(event)
        self.assertGreaterEqual(event.time_s, 3.5)

    def test_both_standing_raises_nothing(self):
        seq = seq_of([[upright(0.25), upright(0.75)] for _ in range(120)])
        self.assertIsNone(detect_fall_people(seq, S))

    def test_one_person_is_checked_exactly_as_before(self):
        poses = [[upright(0.5) if i < 48 else lying(0.5)] for i in range(120)]
        seq = seq_of(poses)
        self.assertEqual(detect_fall_people(seq, S), detect_fall(seq))

    def test_a_pose_seen_only_for_a_moment_is_ignored(self):
        n = 120                                   # a "ghost" lying pose in 5 frames (0.4 s) next to one person
        poses = [[upright(0.25)] + ([lying(0.75)] if 60 <= i < 65 else []) for i in range(n)]
        self.assertIsNone(detect_fall_people(seq_of(poses), S))

    def test_a_lying_pose_never_seen_upright_is_ignored(self):
        """Version 1 failed on 0412b506: a pose on the bed next to a standing person became a 'fall'."""
        poses = [[upright(0.25), lying(0.75)] for _ in range(120)]
        self.assertIsNone(detect_fall_people(seq_of(poses), S))

    def test_the_followed_person_is_checked_as_before_even_with_someone_else_there(self):
        n = 120                                   # the followed person falls; the other stands
        poses = [[upright(0.25) if i < 48 else lying(0.3), upright(0.8)] for i in range(n)]
        seq = seq_of(poses)
        self.assertEqual(detect_fall_people(seq, S), detect_fall(seq))

    def test_works_at_one_frame_a_second_as_the_live_check(self):
        frames = []
        for i in range(15):                      # 15 s at 1 fps: A stands, B stands 5 s then lies 10 s
            frames.append(PoseFrame(i, i * 1000, True, 120.0, 2, upright(0.25),
                                    others=(upright(0.75) if i < 5 else lying(0.75),)))
        seq = PoseSequence(SourceInfo("frame_burst", "live", 1.0, 15, W, H), frames)
        self.assertIsNotNone(detect_fall_people(seq, S))


if __name__ == "__main__":
    unittest.main()
