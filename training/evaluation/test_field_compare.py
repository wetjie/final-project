"""field_compare: backend-JSON input, manual counts and the pass rule (no video, no dataset)."""
import json

import pytest

import field_compare as fc


def record(cadence, stride, step, status="measured"):
    m = {"cadence": cadence, "stride_time": stride, "step_time": step}
    return {"data": {"origin": "device", "analysis": {
        "cycles_detected": 4, "quality": {"view": "front", "passed": True, "issues": []},
        "metrics": {k: {"value": v, "status": status} for k, v in m.items()}}}}


def test_backend_json_is_read(tmp_path):
    p = tmp_path / "rec.json"
    p.write_text(json.dumps(record(100.0, 1.2, 0.6)))
    cam = fc.load_camera(p, None)
    assert cam["view"] == "front" and cam["metrics"]["cadence"] == 100.0 and cam["origin"] == "device"
    p.write_text(json.dumps(record(None, None, None, status="unavailable")))
    assert fc.load_camera(p, None)["metrics"] == {}


def test_manual_count():
    ref = fc.manual_reference("8", "3.5")                    # 7 steps in 3.5 s
    assert ref["step_time"] == pytest.approx(0.5) and ref["cadence"] == pytest.approx(120.0)
    assert fc.manual_reference("", "") == {}
    with pytest.raises(ValueError):
        fc.manual_reference("2", "1.0")


def test_pass_rule_needs_five_passes_and_coverage():
    def row(cam, ref):
        return {"camera": {"metrics": {} if cam is None else {"cadence": cam}}, "side_video": {"cadence": ref}}
    four = [row(100.0, 100.0)] * 4
    assert fc.compare(four)["side_video"]["cadence"]["passes"] is False          # only 4 passes
    five = four + [row(95.0, 100.0)]
    s = fc.compare(five)["side_video"]["cadence"]
    assert s["passes"] is True and s["mean_accuracy"] == pytest.approx(0.99)
    withheld = [row(100.0, 100.0)] * 3 + [row(None, 100.0)] * 2               # 60 % coverage
    assert fc.compare(withheld)["side_video"]["cadence"]["passes"] is False
