"""Recording input: video files, camera bursts and frame folders."""
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from gait_engine.config import InputLimits
from gait_engine.video_input import InputError, open_frame_burst, open_image_folder, open_video
from helpers import jpeg, write_video


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_metadata_and_frames(self):
        src = open_video(write_video(self.dir / "v.avi", 30, fps=15, value=100))
        self.assertEqual(src.info.kind, "video")
        self.assertAlmostEqual(src.info.fps, 15.0, places=3)
        self.assertEqual((src.info.width, src.info.height), (640, 480))
        frames = list(src.frames())
        self.assertEqual(len(frames), 30)
        self.assertEqual(frames[0].rgb.shape, (480, 640, 3))
        times = [f.timestamp_ms for f in frames]
        self.assertEqual(times[:3], [0, 67, 133])
        self.assertTrue(all(b > a for a, b in zip(times, times[1:])))

    def test_missing_file(self):
        with self.assertRaises(InputError) as cm:
            open_video(self.dir / "nope.mp4")
        self.assertEqual(cm.exception.code, "input_not_found")

    def test_not_a_video(self):
        bad = self.dir / "fake.mp4"
        bad.write_bytes(b"this is not a video")
        with self.assertRaises(InputError) as cm:
            open_video(bad)
        self.assertEqual(cm.exception.code, "unreadable_input")

    def test_too_long_is_rejected_before_reading(self):
        path = write_video(self.dir / "long.avi", 40, fps=10, value=100)
        with self.assertRaises(InputError) as cm:
            open_video(path, InputLimits(max_duration_s=2.0))
        self.assertEqual(cm.exception.code, "too_long")

    def test_frame_cap_enforced_while_reading(self):
        src = open_video(write_video(self.dir / "v.avi", 20, fps=10, value=100), InputLimits(max_frames=5))
        with self.assertRaises(InputError):
            list(src.frames())


class BurstTests(unittest.TestCase):
    def test_fps_from_timestamps_and_relative_times(self):
        burst = [(1000 + i * 50, jpeg()) for i in range(21)]  # 20 fps
        src = open_frame_burst(burst)
        self.assertAlmostEqual(src.info.fps, 20.0)
        self.assertEqual(src.info.frame_count, 21)
        self.assertEqual((src.info.width, src.info.height), (64, 48))
        frames = list(src.frames())
        self.assertEqual(frames[0].timestamp_ms, 0)
        self.assertEqual(frames[-1].timestamp_ms, 1000)

    def test_uneven_timing_is_kept(self):
        times = [0, 40, 110, 150, 230]
        src = open_frame_burst([(t, jpeg()) for t in times])
        self.assertEqual([f.timestamp_ms for f in src.frames()], times)

    def test_corrupt_frame_is_marked_not_dropped(self):
        src = open_frame_burst([(0, jpeg()), (50, b"\xff\xd8garbage"), (100, jpeg())])
        frames = list(src.frames())
        self.assertEqual(len(frames), 3)
        self.assertIsNone(frames[1].rgb)
        self.assertIsNotNone(frames[2].rgb)

    def test_invalid_timestamps(self):
        for burst in ([(0, jpeg()), (0, jpeg())], [(100, jpeg()), (50, jpeg())], [(-1, jpeg())], [(1.5, jpeg())]):
            with self.assertRaises(InputError) as cm:
                open_frame_burst(burst)
            self.assertEqual(cm.exception.code, "invalid_timestamps")

    def test_limits(self):
        with self.assertRaises(InputError) as cm:
            open_frame_burst([(0, b"x" * 11)], InputLimits(max_frame_bytes=10))
        self.assertEqual(cm.exception.code, "frame_too_large")
        with self.assertRaises(InputError) as cm:
            open_frame_burst([(i, jpeg()) for i in range(4)], InputLimits(max_frames=3))
        self.assertEqual(cm.exception.code, "too_long")
        with self.assertRaises(InputError):
            open_frame_burst([(0, jpeg()), (5000, jpeg())], InputLimits(max_duration_s=4))

    def test_empty_and_single_frame(self):
        empty = open_frame_burst([])
        self.assertEqual(empty.info.frame_count, 0)
        self.assertEqual(list(empty.frames()), [])
        self.assertIsNone(open_frame_burst([(0, jpeg())]).info.fps)


class FolderTests(unittest.TestCase):
    def test_reads_sorted_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            for i in (2, 0, 1):
                cv2.imwrite(str(Path(tmp) / f"frame_{i:03d}.jpg"), np.full((48, 64, 3), i * 50, np.uint8))
            (Path(tmp) / "notes.txt").write_text("ignored")
            src = open_image_folder(tmp, fps=10)
            frames = list(src.frames())
        self.assertEqual(src.info.frame_count, 3)
        self.assertEqual([f.timestamp_ms for f in frames], [0, 100, 200])
        self.assertLess(frames[0].rgb.mean(), frames[2].rgb.mean())


if __name__ == "__main__":
    unittest.main()
