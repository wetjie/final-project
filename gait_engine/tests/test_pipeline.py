"""check_recording() end to end with the real PoseLandmarker model.

Synthetic recordings exercise the failure paths. Real walking clips are not in
the repository (privacy, size): put your own side-view clips in tests/clips/
and they are checked too; without them those tests are reported as skipped.
"""
import tempfile
import unittest
from pathlib import Path

from gait_engine.config import EngineConfig
from gait_engine.pipeline import check_recording
from gait_engine.pose import ModelNotFoundError, PoseEstimator
from gait_engine.video_input import open_frame_burst, open_video
from helpers import jpeg, write_video

CONFIG = EngineConfig.from_env()
HAVE_MODEL = Path(CONFIG.pose.model_path).is_file()
CLIPS = sorted(p for p in (Path(__file__).parent / "clips").glob("*") if p.suffix.lower() in {".mp4", ".avi", ".mov", ".webm", ".ogv", ".mkv"})


def codes(result):
    return {i.code for i in result.quality.issues}


@unittest.skipUnless(HAVE_MODEL, "pose model missing: run scripts/download_pose_model.py")
class SyntheticRecordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_dark_room(self):
        r = check_recording(open_video(write_video(self.dir / "dark.avi", 80, value=8)), CONFIG)
        self.assertFalse(r.quality.passed)
        self.assertEqual(codes(r), {"too_dark", "no_person"})
        self.assertEqual(r.quality.frames_total, 80)

    def test_empty_scene(self):
        r = check_recording(open_video(write_video(self.dir / "noise.avi", 80)), CONFIG)
        self.assertIn("no_person", codes(r))
        self.assertEqual(r.quality.frames_with_pose, 0)

    def test_short_clip(self):
        r = check_recording(open_video(write_video(self.dir / "short.avi", 10, value=128)), CONFIG)
        self.assertTrue({"too_short", "no_person"} <= codes(r))

    def test_unreadable_file_becomes_report(self):
        bad = self.dir / "fake.mp4"
        bad.write_bytes(b"not a video")
        r = check_recording(lambda: open_video(bad), CONFIG)
        self.assertIsNone(r.pose)
        self.assertEqual(codes(r), {"unreadable_input"})

    def test_empty_burst(self):
        r = check_recording(open_frame_burst([]), CONFIG)
        self.assertEqual(codes(r), {"no_frames"})

    def test_burst_with_corrupt_frames(self):
        burst = [(i * 50, jpeg(120, (320, 240)) if i % 3 else b"\xff\xd8bad") for i in range(80)]
        r = check_recording(open_frame_burst(burst), CONFIG)
        self.assertTrue({"corrupt_frames", "no_person"} <= codes(r))
        self.assertEqual(len(r.pose.frames), 80)

    def test_pose_frames_keep_timing(self):
        r = check_recording(open_video(write_video(self.dir / "t.avi", 30, fps=15, value=128)), CONFIG)
        self.assertEqual([f.timestamp_ms for f in r.pose.frames[:3]], [0, 67, 133])


@unittest.skipUnless(HAVE_MODEL, "pose model missing: run scripts/download_pose_model.py")
class AnalyseTests(unittest.TestCase):
    def test_failed_recording_has_no_measurements(self):
        import json
        from gait_engine.pipeline import analyse
        from gait_engine.schemas import DataOrigin, MeasurementStatus
        with tempfile.TemporaryDirectory() as tmp:
            r = analyse(open_video(write_video(Path(tmp) / "dark.avi", 80, value=8)), DataOrigin.SIMULATED, CONFIG)
        self.assertFalse(r.quality.passed)
        self.assertEqual(r.cycles_detected, 0)
        self.assertTrue(all(m.status is MeasurementStatus.UNAVAILABLE for m in r.metrics.values()))
        self.assertIn("too_dark", r.metrics["cadence"].note)
        d = json.loads(json.dumps(r.to_dict()))
        self.assertEqual(d["origin"], "simulated")
        self.assertEqual(set(d["engine_versions"]), {"gait_engine", "mediapipe", "myogait", "pose_model"})

    def test_origin_is_required(self):
        from gait_engine.pipeline import analyse
        with self.assertRaises(TypeError):
            analyse(open_frame_burst([]), "device", CONFIG)


class ModelPathTests(unittest.TestCase):
    def test_missing_model_is_a_clear_error(self):
        from gait_engine.config import PoseSettings
        with self.assertRaises(ModelNotFoundError):
            PoseEstimator(PoseSettings(model_path=Path("does/not/exist.task")))


@unittest.skipUnless(HAVE_MODEL and CLIPS, "no real clips in tests/clips/")
class RealClipTests(unittest.TestCase):
    def test_person_detected_in_each_clip(self):
        for clip in CLIPS:
            with self.subTest(clip=clip.name):
                r = check_recording(lambda: open_video(clip, CONFIG.limits), CONFIG)
                print(f"\n{clip.name}: passed={r.quality.passed} coverage={r.quality.pose_coverage:.2f} "
                      f"issues={sorted(codes(r))}")
                self.assertGreater(r.quality.frames_with_pose, 0)


if __name__ == "__main__":
    unittest.main()
