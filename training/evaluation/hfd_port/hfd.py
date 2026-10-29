"""Port of the taufeeque9/HumanFallDetection fall LSTM onto MediaPipe poses (docs/stability-protocol.md §3).

Copied from https://github.com/taufeeque9/HumanFallDetection at commit 0f9fa00 (MIT, (c) 2020 Mohammad
Taufeeque and Samad Koita; see LICENSE in this folder): default_params.py, helpers.pop_and_add/last_ip/dist,
vis/inv_pendulum.py (get_kp, match_ip, feature functions), algorithms.get_all_features, vis/processor.get_bb,
model/model.LSTMModel. Changes, and only these:
  - input: MediaPipe landmarks mapped to the 17 COCO points (visibility as the confidence) instead of OpenPifPaf;
  - np.math.atan2 -> math.atan2 (np.math was removed in NumPy 2);
  - the LSTM forward pass runs in NumPy on the published weights (lstm_weights.npz, converted by
    convert_weights.py and checked against PyTorch);
  - unused code (histograms, drawing, the two-camera path) is left out.
No feature, threshold, weight or rule is changed.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WEIGHTS = HERE / "lstm_weights.npz"

# --- default_params.py -------------------------------------------------------------------------------------
DEFAULT_CONSEC_FRAMES = 36
MIN_THRESH = 0.5
HEAD_THRESHOLD = 1e-5
EMA_FRAMES = DEFAULT_CONSEC_FRAMES * 3
EMA_BETA = 1 / (EMA_FRAMES + 1)
FEATURE_SCALAR = {"ratio_bbox": 1, "gf": 1, "angle_vertical": 1, "re": 1, "ratio_derivative": 1, "log_angle": 1}
FEATURE_LIST = ["ratio_bbox", "log_angle", "re", "ratio_derivative", "gf"]
FRAME_FEATURES = 2
RESOLUTION = 0.4  # fall_detector.py --resolution default (only used for the 5-pixel box widening)

# vis/visual.py activity_dict, as indexed by prediction + 5
LABELS = {0: "FALL", 1: "Normal", 2: "Normal", 3: "Normal", 4: "Normal", 5: "Normal", 6: "Normal",
          7: "FALL Warning", 15: "None"}

# COCO-17 order (vis/visual.CocoPart) -> MediaPipe pose landmark index (same joints, person's left/right)
COCO_FROM_MEDIAPIPE = [0, 2, 5, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
Nose, LEye, REye, LEar, REar, LShoulder, RShoulder, LElbow, RElbow, LWrist, RWrist, LHip, RHip, LKnee, RKnee = range(15)


# --- adapter (new): MediaPipe frame -> the keypoint set OpenPifPaf would have given ---------------------------
def coco_keypoints(landmarks: np.ndarray) -> np.ndarray:
    """(33, 4) MediaPipe x, y, z, visibility -> (17, 3) x, y, confidence (image-normalised, as processor.py)."""
    lm = landmarks[COCO_FROM_MEDIAPIPE]
    return np.stack([lm[:, 0], lm[:, 1], lm[:, 3]], axis=1)


# --- vis/processor.py Processor.get_bb (one person) -------------------------------------------------------
def get_bb(kp: np.ndarray, width_height) -> tuple | None:
    x, y, v = kp[:15, 0], kp[:15, 1], kp[:15, 2]
    if not np.any(v > 0):
        return None
    x1, x2 = np.min(x[v > 0]), np.max(x[v > 0])
    y1, y2 = np.min(y[v > 0]), np.max(y[v > 0])
    if x2 - x1 < 5.0 / width_height[0]:
        x1 -= 2.0 / width_height[0]
        x2 += 2.0 / width_height[0]
    if y2 - y1 < 5.0 / width_height[1]:
        y1 -= 2.0 / width_height[1]
        y2 += 2.0 / width_height[1]
    return ((x1, y1), (x2, y2))


# --- helpers.py ------------------------------------------------------------------------------------------
def pop_and_add(l, val, max_length):
    if len(l) == max_length:
        l.pop(0)
    l.append(val)


def last_ip(ips):
    for i, ip in enumerate(reversed(ips)):
        if ip is not None:
            return ip, len(ips) - i


def dist(ip1, ip2):
    ip1 = ip1["keypoints"]
    ip2 = ip2["keypoints"]
    return np.sqrt(np.sum((ip1['N'] - ip2['N']) ** 2 + (ip1['B'] - ip2['B']) ** 2))


# --- vis/inv_pendulum.py ---------------------------------------------------------------------------------
def match_ip(ip_set, new_ips, lstm_set, num_matched, consecutive_frames=DEFAULT_CONSEC_FRAMES):
    len_ip_set = len(ip_set)
    added = [False for _ in range(len_ip_set)]

    new_len_ip_set = len_ip_set
    for new_ip in new_ips:
        if not is_valid(new_ip):
            continue
        cmin = [MIN_THRESH, -1]
        for i in range(len_ip_set):
            if not added[i] and dist(last_ip(ip_set[i])[0], new_ip) < cmin[0]:
                cmin[0] = dist(last_ip(ip_set[i])[0], new_ip)
                cmin[1] = i

        if cmin[1] == -1:
            ip_set.append([None for _ in range(consecutive_frames - 1)] + [new_ip])
            lstm_set.append([None, 0, 0, 0])  # Initial hidden state of lstm is None
            new_len_ip_set += 1

        else:
            added[cmin[1]] = True
            pop_and_add(ip_set[cmin[1]], new_ip, consecutive_frames)

    new_matched = num_matched

    removed_indx = []
    removed_match = []

    for i in range(len(added)):
        if not added[i]:
            pop_and_add(ip_set[i], None, consecutive_frames)
        if ip_set[i] == [None for _ in range(consecutive_frames)]:
            if i < num_matched:
                new_matched -= 1
                removed_match.append(i)

            new_len_ip_set -= 1
            removed_indx.append(i)

    for i in sorted(removed_indx, reverse=True):
        ip_set.pop(i)
        lstm_set.pop()

    return new_matched, new_len_ip_set, removed_match


def get_kp(kp):
    threshold1 = 5e-3

    # dict of np arrays of coordinates
    inv_pend = {}
    numx = (kp[LEar][2] * kp[LEar][0] + kp[LEye][2] * kp[LEye][0] +
            kp[REye][2] * kp[REye][0] + kp[REar][2] * kp[REar][0])
    numy = (kp[LEar][2] * kp[LEar][1] + kp[LEye][2] * kp[LEye][1] +
            kp[REye][2] * kp[REye][1] + kp[REar][2] * kp[REar][1])
    den = kp[LEar][2] + kp[LEye][2] + kp[REye][2] + kp[REar][2]

    if den < HEAD_THRESHOLD:
        inv_pend['H'] = None
    else:
        inv_pend['H'] = np.array([numx / den, numy / den])

    if all([kp[LShoulder], kp[RShoulder], kp[LShoulder][2] > threshold1, kp[RShoulder][2] > threshold1]):
        inv_pend['N'] = np.array([(kp[LShoulder][0] + kp[RShoulder][0]) / 2,
                                  (kp[LShoulder][1] + kp[RShoulder][1]) / 2])
    else:
        inv_pend['N'] = None

    if all([kp[LHip], kp[RHip], kp[LHip][2] > threshold1, kp[RHip][2] > threshold1]):
        inv_pend['B'] = np.array([(kp[LHip][0] + kp[RHip][0]) / 2,
                                  (kp[LHip][1] + kp[RHip][1]) / 2])
    else:
        inv_pend['B'] = None

    if kp[LKnee] is not None and kp[LKnee][2] > threshold1:
        inv_pend['KL'] = np.array([kp[LKnee][0], kp[LKnee][1]])
    else:
        inv_pend['KL'] = None

    if kp[RKnee] is not None and kp[RKnee][2] > threshold1:
        inv_pend['KR'] = np.array([kp[RKnee][0], kp[RKnee][1]])
    else:
        inv_pend['KR'] = None

    # (the upper/lower body boxes built here in the original only feed the colour histograms, not used)
    return inv_pend


def get_angle(v0, v1):
    return math.atan2(np.linalg.det([v0, v1]), np.dot(v0, v1))


def is_valid(ip):
    assert ip is not None
    ip = ip["keypoints"]
    return (ip['B'] is not None and ip['N'] is not None and ip['H'] is not None)


def get_rot_energy(ip0, ip1):
    t = ip1["time"] - ip0["time"]
    ip0 = ip0["keypoints"]
    ip1 = ip1["keypoints"]
    m1 = 1
    m2 = 5
    energy = 0
    den = 0
    N1 = ip1['N'] - ip1['B']
    N0 = ip0['N'] - ip0['B']
    d2sq = N1.dot(N1)
    w2sq = (get_angle(N0, N1) / t) ** 2
    energy += m2 * d2sq * w2sq

    den += m2 * d2sq
    H1 = ip1['H'] - ip1['B']
    H0 = ip0['H'] - ip0['B']
    d1sq = H1.dot(H1)
    w1sq = (get_angle(H0, H1) / t) ** 2
    energy += m1 * d1sq * w1sq
    den += m1 * d1sq

    energy = energy / (2 * den)
    return energy


def get_angle_vertical(v):
    return math.atan2(-v[0], -v[1])


def get_gf(ip0, ip1, ip2):
    t1 = ip1["time"] - ip0["time"]
    t2 = ip2["time"] - ip1["time"]
    ip0 = ip0["keypoints"]
    ip1 = ip1["keypoints"]
    ip2 = ip2["keypoints"]

    m1 = 1
    m2 = 15
    g = 10
    H2 = ip2['H'] - ip2['N']
    H1 = ip1['H'] - ip1['N']
    H0 = ip0['H'] - ip0['N']
    d1 = np.sqrt(H1.dot(H1))
    theta_1_plus_2_1 = get_angle_vertical(H1)
    N2 = ip2['N'] - ip2['B']
    N1 = ip1['N'] - ip1['B']
    N0 = ip0['N'] - ip0['B']
    d2 = np.sqrt(N1.dot(N1))
    theta_2_1 = get_angle_vertical(N1)
    theta_1_1 = theta_1_plus_2_1 - theta_2_1

    theta2 = theta_2_1
    theta1 = theta_1_1

    del_theta1_0 = (get_angle(H0, H1)) / t1
    del_theta1_1 = (get_angle(H1, H2)) / t2

    del_theta2_0 = (get_angle(N0, N1)) / t1
    del_theta2_1 = (get_angle(N1, N2)) / t2
    del_theta1 = 0.5 * (del_theta1_1 + del_theta1_0)
    del_theta2 = 0.5 * (del_theta2_1 + del_theta2_0)

    # (sic: "/ 0.5*(t1 + t2)" as in the original)
    doubledel_theta1 = (del_theta1_1 - del_theta1_0) / 0.5 * (t1 + t2)
    doubledel_theta2 = (del_theta2_1 - del_theta2_0) / 0.5 * (t1 + t2)

    d1 = d1 / d2
    d2 = 1

    Q_RD1 = 0
    Q_RD1 += m1 * d1 * doubledel_theta1 * doubledel_theta1
    Q_RD1 += (m1 * d1 * d1 + m1 * d1 * d2 * np.cos(theta1)) * doubledel_theta2
    Q_RD1 += m1 * d1 * d2 * np.sin(theta1) * del_theta2 * del_theta2
    Q_RD1 -= m1 * g * d2 * np.sin(theta1 + theta2)

    Q_RD2 = 0
    Q_RD2 += (m1 * d1 * d1 + m1 * d1 * d2 * np.cos(theta1)) * doubledel_theta1
    Q_RD2 += ((m1 + m2) * d2 * d2 + m1 * d1 * d1 + 2 * m1 * d1 * d2 * np.cos(theta1)) * doubledel_theta2
    Q_RD2 -= 2 * m1 * d1 * d2 * np.sin(theta1) * del_theta2 * del_theta1 + m1 * d1 * \
        d2 * np.sin(theta1) * del_theta1 * del_theta1
    Q_RD2 -= (m1 + m2) * g * d2 * np.sin(theta2) + m1 * g * d1 * np.sin(theta1 + theta2)

    return Q_RD1 + Q_RD2


def get_height_bbox(ip):
    bbox = ip["box"]
    assert isinstance(bbox, np.ndarray)
    diff_box = bbox[1] - bbox[0]
    return diff_box[1]


def get_ratio_bbox(ip):
    bbox = ip["box"]
    assert isinstance(bbox, np.ndarray)
    diff_box = bbox[1] - bbox[0]
    if diff_box[1] == 0:
        diff_box[1] += 1e5 * diff_box[0]
    assert (np.any(diff_box > 0))
    ratio = diff_box[0] / diff_box[1]
    return ratio


def get_ratio_derivative(ip0, ip1):
    time = ip1["time"] - ip0["time"]
    diff_box = ip1["features"]["ratio_bbox"] - ip0["features"]["ratio_bbox"]
    assert time != 0
    return diff_box / time


# --- model/model.py LSTMModel(input_dim=5, h_RNN=48, h_RNN_layers=2, num_classes=7), eval mode, in NumPy ----
class LSTM:
    def __init__(self, path: Path = WEIGHTS):
        w = np.load(path, allow_pickle=False)
        self.layers = [(w[f"LSTM.weight_ih_l{k}"], w[f"LSTM.weight_hh_l{k}"],
                        w[f"LSTM.bias_ih_l{k}"] + w[f"LSTM.bias_hh_l{k}"]) for k in range(2)]
        self.fc_w, self.fc_b = w["fc1.weight"], w["fc1.bias"]
        self.hidden = self.fc_w.shape[1]

    def __call__(self, x: np.ndarray, h_s=None):
        """One time step; x has 5 features. h_s = [(h, c) per layer] or None. Returns (scores of 7 classes, h_s)."""
        if h_s is None:
            h_s = [(np.zeros(self.hidden), np.zeros(self.hidden)) for _ in self.layers]
        inp, out_state = np.asarray(x, np.float32).reshape(-1), []
        for (w_ih, w_hh, b), (h, c) in zip(self.layers, h_s):
            g = w_ih @ inp + w_hh @ h + b
            i, f, gg, o = np.split(g, 4)  # PyTorch gate order
            with np.errstate(over="ignore"):  # large inputs saturate the gates: exp(-v) = inf gives 0, as torch
                i, f, o = (1 / (1 + np.exp(-v)) for v in (i, f, o))
            c = f * c + i * np.tanh(gg)
            h = o * np.tanh(c)
            out_state.append((h, c))
            inp = h
        return self.fc_w @ inp + self.fc_b, out_state


# --- algorithms.get_all_features (unchanged apart from the NumPy model call) ------------------------------
def get_all_features(ip_set, lstm_set, model):
    valid_idxs = []
    invalid_idxs = []
    predictions = [15] * len(ip_set)  # 15 is the tag for None

    for i, ips in enumerate(ip_set):
        # ip set for a particular person
        last1 = None
        last2 = None
        for j in range(-2, -1 * DEFAULT_CONSEC_FRAMES - 1, -1):
            if ips[j] is not None:
                if last1 is None:
                    last1 = j
                elif last2 is None:
                    last2 = j
        if ips[-1] is None:
            invalid_idxs.append(i)
        else:
            ips[-1]["features"] = {}
            ips[-1]["features"]["height_bbox"] = get_height_bbox(ips[-1])
            ips[-1]["features"]["ratio_bbox"] = FEATURE_SCALAR["ratio_bbox"] * get_ratio_bbox(ips[-1])

            body_vector = ips[-1]["keypoints"]["N"] - ips[-1]["keypoints"]["B"]
            ips[-1]["features"]["angle_vertical"] = FEATURE_SCALAR["angle_vertical"] * get_angle_vertical(body_vector)
            ips[-1]["features"]["log_angle"] = FEATURE_SCALAR["log_angle"] * np.log(1 + np.abs(ips[-1]["features"]["angle_vertical"]))

            if last1 is None:
                invalid_idxs.append(i)
            else:
                ips[-1]["features"]["re"] = FEATURE_SCALAR["re"] * get_rot_energy(ips[last1], ips[-1])
                ips[-1]["features"]["ratio_derivative"] = FEATURE_SCALAR["ratio_derivative"] * get_ratio_derivative(ips[last1], ips[-1])
                if last2 is None:
                    invalid_idxs.append(i)
                else:
                    ips[-1]["features"]["gf"] = get_gf(ips[last2], ips[last1], ips[-1])
                    valid_idxs.append(i)

        xdata = []
        if ips[-1] is None:
            if last1 is None:
                xdata = [0] * len(FEATURE_LIST)
            else:
                for feat in FEATURE_LIST[:FRAME_FEATURES]:
                    xdata.append(ips[last1]["features"][feat])
                xdata += [0] * (len(FEATURE_LIST) - FRAME_FEATURES)
        else:
            for feat in FEATURE_LIST:
                if feat in ips[-1]["features"]:
                    xdata.append(ips[-1]["features"][feat])
                else:
                    xdata.append(0)

        outputs, lstm_set[i][0] = model(np.array(xdata, np.float32), lstm_set[i][0])
        if i == 0:
            prediction = int(np.argmax(outputs))
            confidence = float(np.max(outputs))
            fpd = True
            if fpd:
                if prediction in [1, 2, 3, 5]:
                    lstm_set[i][3] -= 1
                    lstm_set[i][3] = max(lstm_set[i][3], 0)

                    if lstm_set[i][2] < EMA_FRAMES:
                        if ips[-1] is not None:
                            lstm_set[i][2] += 1
                            lstm_set[i][1] = (lstm_set[i][1] * (lstm_set[i][2] - 1) + get_height_bbox(ips[-1])) / lstm_set[i][2]
                    else:
                        if ips[-1] is not None:
                            lstm_set[i][1] = (1 - EMA_BETA) * get_height_bbox(ips[-1]) + EMA_BETA * lstm_set[i][1]

                elif prediction == 0:
                    if (ips[-1] is not None and lstm_set[i][1] != 0 and
                            abs(ips[-1]["features"]["angle_vertical"]) < math.pi / 4) or confidence < 0.4:
                        prediction = 7
                    else:
                        lstm_set[i][3] += 1
                        if lstm_set[i][3] < DEFAULT_CONSEC_FRAMES // 4:
                            prediction = 7
                else:
                    lstm_set[i][3] -= 1
                    lstm_set[i][3] = max(lstm_set[i][3], 0)
            predictions[i] = prediction

    return valid_idxs, predictions[0] if len(predictions) > 0 else 15


# --- the per-frame loop of algorithms.alg2_sequential / extract_keypoints_parallel (one camera) -----------
def run_sequence(frames, width: int, height: int, model: LSTM | None = None) -> list[int]:
    """frames: iterable of (time_s, landmarks (33, 4) or None). Returns the prediction of every frame
    (0 FALL, 7 FALL Warning, 1-6 Normal, 15 None), as the authors' detector would label it."""
    model = model or LSTM()
    width_height = (int(width * RESOLUTION // 16) * 16, int(height * RESOLUTION // 16) * 16)
    ip_set, lstm_set, num_matched, out = [], [], 0, []
    for t, lm in frames:
        keypoint_sets = []
        if lm is not None:
            kp = coco_keypoints(lm)
            bb = get_bb(kp, width_height)
            if bb is not None:
                box = (np.asarray([width, height]) * np.asarray(bb)).astype('int32')
                keypoint_sets.append({"keypoints": get_kp(kp.tolist()), "time": t, "box": box})
        num_matched, _, _ = match_ip(ip_set, keypoint_sets, lstm_set, num_matched, DEFAULT_CONSEC_FRAMES)
        _, prediction = get_all_features(ip_set, lstm_set, model)
        out.append(prediction)
    return out
