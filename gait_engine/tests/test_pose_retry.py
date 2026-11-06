"""Frames where the video-mode landmarker finds nobody are retried on a crop around the person
(PoseSettings.retry_missed_with_crop). MediaPipe is replaced by fakes, so these tests check the
bookkeeping (when a retry happens, how crop coordinates map back), not detection quality."""
import unittest
from types import SimpleNamespace

import numpy as np

from gait_engine.config import PoseSettings
from gait_engine.pose import PoseEstimator
from gait_engine.video_input import Frame, SourceInfo
from helpers import landmarks

W, H = 960, 540                 # below max_dimension, so frames are not resized


def as_mp(lm):
    return [SimpleNamespace(x=float(a), y=float(b), z=float(c), visibility=float(v)) for a, b, c, v in lm]


class FakeVideo:
    def __init__(self, found):          # found[i]: list of poses the video landmarker returns
        self.found, self.calls = found, 0

    def detect_for_video(self, image, ts):
        out = self.found[self.calls]
        self.calls += 1
        return SimpleNamespace(pose_landmarks=[as_mp(p) for p in out])


class FakeImage:
    def __init__(self, pose):           # pose in CROP coordinates
        self.pose, self.crops = pose, []

    def detect(self, image):
        self.crops.append(image.numpy_view().shape)
        return SimpleNamespace(pose_landmarks=[as_mp(self.pose)] if self.pose is not None else [])


class FakeSource:
    def __init__(self, n, fps=15.0):
        self.info = SourceInfo("video", "fake", fps, n, W, H)
        self.n, self.fps = n, fps

    def frames(self):
        for i in range(self.n):
            yield Frame(i, int(i * 1000 / self.fps), np.zeros((H, W, 3), np.uint8))


def estimator(video, image, **settings):
    import mediapipe as mp
    est = PoseEstimator.__new__(PoseEstimator)
    est.settings = PoseSettings(**settings)
    est._mp, est.model_name, est._landmarker, est._retry = mp, "fake", video, image
    est._detector = est._tiles = None      # tile / detector retries (docs/placement-protocol.md) are off here
    return est


class CropRetryTests(unittest.TestCase):
    def test_missed_frame_is_retried_and_mapped_back(self):
        person = landmarks()                         # body box x 0.49-0.53, y 0.15-0.87
        crop_pose = landmarks()                      # whatever the crop detector returns, in crop coords
        image = FakeImage(crop_pose)
        seq = estimator(FakeVideo([[person], [], [person]]), image).run(FakeSource(3))
        self.assertTrue(all(f.landmarks is not None for f in seq.frames))
        self.assertEqual(len(image.crops), 1)        # only the missed frame was retried
        # square crop: side = 1.5 x the larger box side (0.72 x H px), centred on the box
        x0, x1 = float(person[:, 0].min()) * W, float(person[:, 0].max()) * W
        y0, y1 = float(person[:, 1].min()) * H, float(person[:, 1].max()) * H
        side = max(x1 - x0, y1 - y0) * 1.5
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        a0, b0 = int(cx - side / 2), int(max(0, cy - side / 2))
        a1, b1 = int(cx + side / 2), int(min(H, cy + side / 2))
        self.assertEqual(image.crops[0][:2], (b1 - b0, a1 - a0))
        got = seq.frames[1].landmarks
        np.testing.assert_allclose(got[:, 0], (crop_pose[:, 0] * (a1 - a0) + a0) / W, rtol=1e-5)
        np.testing.assert_allclose(got[:, 1], (crop_pose[:, 1] * (b1 - b0) + b0) / H, rtol=1e-5)

    def test_frames_with_a_pose_are_never_changed(self):
        image = FakeImage(landmarks(offset=0.2))
        person = landmarks()
        seq = estimator(FakeVideo([[person], [person]]), image).run(FakeSource(2))
        self.assertEqual(image.crops, [])
        np.testing.assert_array_equal(seq.frames[1].landmarks, person)

    def test_no_retry_long_after_the_person_was_seen_or_when_off(self):
        image = FakeImage(landmarks())
        # 15 fps: frames 1..6 missing; 0.35 s allows retries up to frame 5 (333 ms), not frame 6 (400 ms)
        seq = estimator(FakeVideo([[landmarks()]] + [[]] * 6), FakeImage(None)).run(FakeSource(7))
        self.assertTrue(all(f.landmarks is None for f in seq.frames[1:]))
        est = estimator(FakeVideo([[landmarks()], []]), image, retry_missed_with_crop=False)
        est._retry = None
        seq = est.run(FakeSource(2))
        self.assertIsNone(seq.frames[1].landmarks)
        self.assertEqual(image.crops, [])

    def test_retry_stops_after_the_gap_limit(self):
        image = FakeImage(None)                      # the crop never finds anyone
        estimator(FakeVideo([[landmarks()]] + [[]] * 8), image).run(FakeSource(9))
        self.assertEqual(len(image.crops), 5)        # frames 1-5 (<= 0.35 s after frame 0), not 6-8


if __name__ == "__main__":
    unittest.main()
