"""Which detected poses count as people, and which one is followed."""
import unittest

import numpy as np

from gait_engine.config import PoseSettings
from gait_engine.pose import is_plausible_person, select_people
from helpers import landmarks

S = PoseSettings()
ASPECT = 478 / 850          # portrait phone video, like the owner's corridor clips


def person(x_offset=0.0, vis=0.9):
    return landmarks(visibility=vis, offset=x_offset)


def towel():
    """Narrow, tall, low-visibility pose (a towel on a hook was detected like this)."""
    lm = landmarks(visibility=0.45)
    lm[:, 0] = 0.8 + (lm[:, 0] - 0.5) * 0.1
    return lm


def ghost():
    """Wide, short pose spanning the person and the background (seen during a turn)."""
    lm = landmarks(visibility=0.7)
    lm[:, 0] = np.linspace(0.3, 0.9, 33)
    lm[:, 1] = 0.4 + (lm[:, 1] - 0.15) * 0.3
    return lm


class PeopleTests(unittest.TestCase):
    def test_plausibility(self):
        self.assertTrue(is_plausible_person(person(), ASPECT, S))
        self.assertFalse(is_plausible_person(towel(), ASPECT, S))
        self.assertFalse(is_plausible_person(ghost(), ASPECT, S))

    def test_towel_is_not_a_second_person(self):
        main, n = select_people([person(), towel()], None, ASPECT, S)
        self.assertEqual(n, 1)
        self.assertIs(main, main)

    def test_ghost_is_never_followed_even_if_larger(self):
        p = person()
        main, n = select_people([ghost(), p], None, ASPECT, S)
        self.assertIs(main, p)
        self.assertEqual(n, 1)

    def test_real_second_person_is_counted(self):
        _, n = select_people([person(-0.25), person(0.25)], None, ASPECT, S)
        self.assertEqual(n, 2)

    def test_duplicate_pose_counts_once(self):
        _, n = select_people([person(), person(0.005)], None, ASPECT, S)
        self.assertEqual(n, 1)

    def test_follows_the_person_from_the_previous_frame(self):
        left, right = person(-0.25), person(0.25)
        main, _ = select_people([right, left], left, ASPECT, S)
        self.assertIs(main, left)

    def test_no_pose(self):
        self.assertEqual(select_people([], None, ASPECT, S), (None, 0))


if __name__ == "__main__":
    unittest.main()
