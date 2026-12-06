"""fall_det: the H-second rule at 5 fps and the choice of s and H (no model, no video)."""
import numpy as np

import fall_det as fd


def test_run_needs_every_frame_of_H():
    t = np.arange(10) / 5.0
    p = [0, 0.8, 0.8, 0.8, 0, 0.8, 0.8, 0, 0, 0]
    assert list(fd.fires(t, p, 0.5, 0.6)) == [0.2]               # H 0.6 s = 3 frames: only frames 1-3
    assert list(fd.fires(t, p, 0.5, 0.4)) == [0.2, 0.4, 1.0]      # 2 frames
    assert len(fd.fires(t, p, 0.9, 0.6)) == 0                    # score below s
    assert len(fd.fires(t[:2], p[:2], 0.5, 1.0)) == 0            # shorter than H


def test_score_equal_to_s_counts():
    assert len(fd.fires(np.arange(3) / 5.0, [0.5, 0.5, 0.5], 0.5, 0.6)) == 1


def test_choose_max_min_then_balanced_accuracy():
    y = np.array([True, True, False, False])
    combos = [(0.3, 0.6), (0.5, 0.6), (0.7, 0.6)]
    P = np.array([[1, 1, 1], [1, 1, 0], [1, 0, 0], [1, 0, 0]], bool)
    # combo 0: sens 1, spec 0 -> min 0; combo 1: 1, 1 -> min 1; combo 2: 0.5, 1 -> min 0.5
    assert fd.choose(y, P, combos) == 1


def test_choose_ties_prefer_larger_H_then_larger_s():
    y = np.array([True, False])
    P = np.array([[1, 1, 1, 1], [0, 0, 0, 0]], bool)               # all four combos give 1.0 / 1.0
    combos = [(0.3, 0.6), (0.7, 0.6), (0.3, 2.0), (0.5, 2.0)]
    assert fd.choose(y, P, combos) == 3
