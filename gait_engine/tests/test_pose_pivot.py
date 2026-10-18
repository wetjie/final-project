"""PoseSequence -> myogait pivot format, the hand-over to Milestone 3."""
import json
import unittest

from gait_engine.pose import LANDMARK_NAMES
from helpers import sequence

try:
    import myogait
except ImportError:  # optional: only the Milestone 3 measurements need it
    myogait = None


class PivotTests(unittest.TestCase):
    def test_structure(self):
        pivot = sequence(n=10, pose_every=2).to_myogait_pivot()
        json.dumps(pivot)
        self.assertEqual(pivot["meta"]["fps"], 20.0)
        self.assertEqual(pivot["meta"]["n_frames"], 10)
        self.assertEqual(pivot["extraction"]["keypoint_format"], "mediapipe33")
        f0, f1 = pivot["frames"][:2]
        self.assertEqual(f0["time_s"], 0.0)
        self.assertEqual(f1["time_s"], 0.05)
        self.assertEqual(list(f0["landmarks"]), list(LANDMARK_NAMES))
        self.assertEqual(set(f0["landmarks"]["LEFT_ANKLE"]), {"x", "y", "visibility"})
        self.assertEqual(f1["landmarks"], {})   # no pose in this frame
        self.assertEqual(f1["confidence"], 0.0)

    def test_names_match_myogait(self):
        if myogait is None:
            self.skipTest("myogait not installed")
        from myogait.constants import MP_LANDMARK_NAMES
        self.assertEqual(list(LANDMARK_NAMES), list(MP_LANDMARK_NAMES))

    def test_myogait_accepts_pivot(self):
        if myogait is None:
            self.skipTest("myogait not installed")
        out = myogait.normalize(sequence(n=60).to_myogait_pivot(), filters=["butterworth"])
        self.assertEqual(len(out["frames"]), 60)
        self.assertIn("LEFT_ANKLE", out["frames"][0]["landmarks"])


if __name__ == "__main__":
    unittest.main()
