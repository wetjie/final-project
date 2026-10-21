"""Contract tests. Run with `python -m pytest` or `python -m unittest`."""
import json
import unittest

from gait_engine.schemas import (
    AssessmentMethod,
    AssessmentOutcome,
    AssessmentResult,
    DataOrigin,
    GaitResult,
    Measurement,
    MeasurementStatus,
    QualityIssue,
    QualityReport,
)


def good_quality():
    return QualityReport(True, 300, 290, 15.0, 20.0, 0.82)


class MeasurementTests(unittest.TestCase):
    def test_unavailable_must_have_no_value(self):
        with self.assertRaises(ValueError):
            Measurement(1.2, "m", MeasurementStatus.UNAVAILABLE)

    def test_measured_needs_value(self):
        with self.assertRaises(ValueError):
            Measurement(None, "steps/min", MeasurementStatus.MEASURED)

    def test_estimated_must_state_assumption(self):
        with self.assertRaises(ValueError):
            Measurement(0.6, "m", MeasurementStatus.ESTIMATED)
        m = Measurement(0.6, "m", MeasurementStatus.ESTIMATED, "scaled from user height")
        self.assertEqual(m.status, MeasurementStatus.ESTIMATED)

    def test_unavailable_helper(self):
        m = Measurement.unavailable("m", "single uncalibrated camera")
        self.assertIsNone(m.value)
        self.assertEqual(m.note, "single uncalibrated camera")


class QualityTests(unittest.TestCase):
    def test_failed_report_needs_issue(self):
        with self.assertRaises(ValueError):
            QualityReport(False, 10, 0, 15.0, 0.7, None)

    def test_coverage(self):
        self.assertAlmostEqual(good_quality().pose_coverage, 290 / 300)
        self.assertEqual(QualityReport(False, 0, 0, None, None, None, (QualityIssue("empty", "No frames"),)).pose_coverage, 0.0)

    def test_view_values(self):
        self.assertEqual(QualityReport(True, 10, 10, 15.0, 0.7, 0.9, view="front").view, "front")
        with self.assertRaises(ValueError):
            QualityReport(True, 10, 10, 15.0, 0.7, 0.9, view="top")

    def test_pose_frames_cannot_exceed_total(self):
        with self.assertRaises(ValueError):
            QualityReport(True, 10, 11, 15.0, 0.7, 0.9)


class GaitResultTests(unittest.TestCase):
    def test_rejects_unknown_metric_and_wrong_unit(self):
        with self.assertRaises(ValueError):
            GaitResult(DataOrigin.SIMULATED, good_quality(), {"risk": Measurement(1, "%", MeasurementStatus.MEASURED)}, 0)
        with self.assertRaises(ValueError):
            GaitResult(DataOrigin.SIMULATED, good_quality(), {"cadence": Measurement(100, "Hz", MeasurementStatus.MEASURED)}, 0)

    def test_failed_quality_cannot_carry_measurements(self):
        bad = QualityReport(False, 100, 10, 15.0, 6.6, 0.3, (QualityIssue("no_person", "Person not visible"),))
        with self.assertRaises(ValueError):
            GaitResult(DataOrigin.DEVICE, bad, {"cadence": Measurement(100, "steps/min", MeasurementStatus.MEASURED)}, 0)
        ok = GaitResult(DataOrigin.DEVICE, bad, {"cadence": Measurement.unavailable("steps/min", "quality failed")}, 0)
        self.assertFalse(ok.quality.passed)

    def test_to_dict_is_json_serialisable_and_keeps_labels(self):
        r = GaitResult(
            DataOrigin.SIMULATED,
            good_quality(),
            {
                "cadence": Measurement(104.5, "steps/min", MeasurementStatus.MEASURED),
                "stride_length": Measurement.unavailable("m", "single uncalibrated camera"),
            },
            cycles_detected=6,
            engine_versions={"gait_engine": "0.1.0"},
        )
        d = json.loads(json.dumps(r.to_dict()))
        self.assertEqual(d["origin"], "simulated")
        self.assertEqual(d["metrics"]["cadence"]["status"], "measured")
        self.assertIsNone(d["metrics"]["stride_length"]["value"])
        self.assertAlmostEqual(d["quality"]["pose_coverage"], 0.9667, places=4)


class AssessmentTests(unittest.TestCase):
    def test_rf_requires_model_version(self):
        with self.assertRaises(ValueError):
            AssessmentResult(AssessmentMethod.RANDOM_FOREST, AssessmentOutcome.FLAGGED, ("model",), model_score=0.8)

    def test_rules_have_no_score(self):
        with self.assertRaises(ValueError):
            AssessmentResult(AssessmentMethod.EXPERIMENTAL_RULES, AssessmentOutcome.FLAGGED, ("asymmetry",), model_score=0.5)

    def test_flag_needs_reason_and_score_in_range(self):
        with self.assertRaises(ValueError):
            AssessmentResult(AssessmentMethod.EXPERIMENTAL_RULES, AssessmentOutcome.FLAGGED, ())
        with self.assertRaises(ValueError):
            AssessmentResult(AssessmentMethod.RANDOM_FOREST, AssessmentOutcome.FLAGGED, ("m",), "rf-1", 1.5)

    def test_no_flag_is_not_called_normal(self):
        values = {o.value for o in AssessmentOutcome}
        self.assertNotIn("normal", values)
        a = AssessmentResult(AssessmentMethod.EXPERIMENTAL_RULES, AssessmentOutcome.NO_FLAG_RAISED, ())
        self.assertIn("does not diagnose", a.disclaimer)


if __name__ == "__main__":
    unittest.main()


class StrideRecordSchemaTests(unittest.TestCase):
    def test_validation(self):
        from gait_engine.schemas import StrideRecord
        StrideRecord("left", 1.0, 1.1, 60.0)
        for bad in (("up", 1.0, 1.1, None), ("left", 1.0, 0.0, None), ("left", 1.0, 1.0, 120.0)):
            with self.assertRaises(ValueError):
                StrideRecord(*bad)
