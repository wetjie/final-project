"""fall_ap: IoU and COCO-style AP on cases worked out by hand (no model, no dataset)."""
import math

import pytest

import fall_ap as fa


def test_iou():
    assert fa.iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert fa.iou([0, 0, 10, 10], [5, 0, 10, 10]) == pytest.approx(50 / 150)
    assert fa.iou([0, 0, 10, 10], [20, 20, 5, 5]) == 0.0


def test_perfect_detection_is_ap_1():
    assert fa.average_precision([("a", 0.9, [0, 0, 10, 10])], {"a": [[0, 0, 10, 10]]}, 0.5) == 1.0


def test_false_positive_ranked_first_halves_ap():
    # FP (score 0.9) then TP (0.8): at recall 1 the precision is 1/2, so every recall point gets 0.5.
    dets = [("a", 0.9, [50, 50, 10, 10]), ("a", 0.8, [0, 0, 10, 10])]
    assert fa.average_precision(dets, {"a": [[0, 0, 10, 10]]}, 0.5) == pytest.approx(0.5)


def test_false_positive_ranked_last_does_not_hurt():
    dets = [("a", 0.9, [0, 0, 10, 10]), ("a", 0.1, [50, 50, 10, 10])]
    assert fa.average_precision(dets, {"a": [[0, 0, 10, 10]]}, 0.5) == 1.0


def test_missed_box_caps_recall():
    # 2 boxes, 1 found: recall points 0.00..0.50 (51 of 101) have precision 1, the rest 0.
    dets = [("a", 0.9, [0, 0, 10, 10])]
    assert fa.average_precision(dets, {"a": [[0, 0, 10, 10]], "b": [[0, 0, 10, 10]]}, 0.5) == pytest.approx(51 / 101)


def test_duplicate_detection_counts_as_false_positive():
    dets = [("a", 0.9, [0, 0, 10, 10]), ("a", 0.8, [0, 0, 10, 10])]
    gts = {"a": [[0, 0, 10, 10]]}
    assert fa.average_precision(dets, gts, 0.5) == 1.0           # the duplicate comes after full recall
    dets_low_first = [("a", 0.9, [0, 0, 10, 10]), ("a", 0.8, [0, 0, 10, 10]), ("b", 0.7, [0, 0, 10, 10])]
    gts2 = {"a": [[0, 0, 10, 10]], "b": [[0, 0, 10, 10]]}
    # TP, FP (duplicate), TP: precision at recall 1 is 2/3; envelope gives 1 up to recall 0.5, then 2/3.
    assert fa.average_precision(dets_low_first, gts2, 0.5) == pytest.approx((51 * 1 + 50 * 2 / 3) / 101)


def test_iou_threshold_applies():
    det = [("a", 0.9, [5, 0, 10, 10])]                            # IoU 1/3 with the box
    assert fa.average_precision(det, {"a": [[0, 0, 10, 10]]}, 0.3) == 1.0
    assert fa.average_precision(det, {"a": [[0, 0, 10, 10]]}, 0.5) == 0.0


def test_no_boxes_is_nan():
    assert math.isnan(fa.average_precision([], {"a": []}, 0.5))
