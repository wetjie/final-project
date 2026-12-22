"""Owner's decision, 30 Nov 2026: the experimental fall detector (gait_engine.stability.detect_fall, frozen 26 Oct;
test sensitivity 0.72, specificity 0.88, below the 0.90 / 0.90 bar of docs/stability-protocol.md) is shipped as an
awareness alert with its measured accuracy stated. It runs on every recording with poses, including walks that fail
the gait quality checks, because a fall rarely gives a clean walk."""
import unittest
from unittest import mock

from gait_engine import pipeline
from gait_engine.schemas import (DataOrigin, GaitResult, Measurement, METRIC_UNITS, PossibleFall, QualityIssue,
                                 QualityReport)
from gait_engine.stability import FallEvent


def failed_quality():
    return QualityReport(False, 100, 40, 15.0, 6.6, 0.5, issues=(QualityIssue("too_short", "Too short."),))


class PossibleFallContract(unittest.TestCase):
    def test_a_failed_walk_may_still_carry_a_possible_fall(self):
        metrics = {n: Measurement.unavailable(u, "failed") for n, u in METRIC_UNITS.items()}
        fall = PossibleFall(time_s=3.2, reason="lying across the picture (body wider than tall)")
        r = GaitResult(DataOrigin.LOCAL_VIDEO, failed_quality(), metrics, 0, fall=fall)
        out = r.to_dict()
        self.assertEqual(out["fall"]["time_s"], 3.2)
        self.assertIn("lying across", out["fall"]["reason"])
        self.assertIn("experimental", PossibleFall.__doc__.lower())

    def test_no_fall_is_none(self):
        metrics = {n: Measurement.unavailable(u, "failed") for n, u in METRIC_UNITS.items()}
        self.assertIsNone(GaitResult(DataOrigin.LOCAL_VIDEO, failed_quality(), metrics, 0).to_dict()["fall"])


class PipelineRunsTheDetector(unittest.TestCase):
    def test_a_failed_recording_with_poses_is_checked_for_a_fall(self):
        check = pipeline.RecordingCheck(failed_quality(), pose=mock.Mock(model="pose_landmarker_heavy"))
        event = FallEvent(4.0, 1.6, -0.1, "lying across the picture (body wider than tall)")
        with mock.patch.object(pipeline, "check_recording", return_value=check), \
                mock.patch("gait_engine.stability.detect_fall", return_value=event) as detect:
            r = pipeline.analyse(lambda: None, DataOrigin.LOCAL_VIDEO)
        detect.assert_called_once()
        self.assertEqual(r.fall, PossibleFall(4.0, "lying across the picture (body wider than tall)"))

    def test_an_unreadable_recording_has_no_fall(self):
        check = pipeline.RecordingCheck(failed_quality(), pose=None)
        with mock.patch.object(pipeline, "check_recording", return_value=check):
            self.assertIsNone(pipeline.analyse(lambda: None, DataOrigin.LOCAL_VIDEO).fall)


if __name__ == "__main__":
    unittest.main()
