# Unsteady walking and fall detection: validation protocol (fixed 26 Oct 2026, before the data was opened)

Owner's request (26 Oct 2026): a single walk should raise an alert for clearly unsteady walking (large sideways sway) or a fall. Both are **awareness only**: they never diagnose, and no alert never means "steady" or "safe".

Data, approved by the owner on 26 Oct 2026, kept local in `training/data/` (git-ignored) and cited in `THIRD_PARTY_NOTICES.md`:

- **Toronto Older Adults Gait Archive** (Mehdizadeh et al. 2022, *Scientific Data*; figshare 10.6084/m9.figshare.c.5515953, **CC0**). 14 retirement-home residents aged 75–99, walking ~13 m towards and away from two phone cameras (1080p, 30 fps), with Berg Balance Scale (BBS), Tinetti POMA and TUG scores. Video and IMU are not synchronised.
- **CAUCAFall** (Eraso Guerrero et al. 2022, *Data in Brief* 45:108610; Mendeley 10.17632/7w7fccy7ky.4, **CC BY 4.0**). 10 adults in a home, each performing 5 simulated falls (forward, backward, left, right, sitting) and 5 activities (walk, hop, kneel, pick up an object, sit down), as frame images.

## 1. Sideways sway (front view only)

**Measure** (`trunk_sway`): in each usable front-view stretch, the horizontal image position of the hip midpoint, with the slow walking-path drift removed (high-pass 0.3 Hz), divided by the torso length of the same frame. Per stride (heel strike to heel strike of the same foot): peak-to-peak range. Reported value: median over strides, in torso lengths. A side view cannot see sideways motion (it points at the camera), so the side view reports it as unavailable.

**Reference for "healthy"**: GPJATK development walks (healthy adults, front view). The alert threshold is fixed here as the **99th percentile** of their per-walk values, before any older adult is looked at.

**Checks on Toronto** (run once, after the threshold is fixed):

1. Spearman correlation of per-person median sway with BBS and with POMA (balance + gait). Expected direction: more sway, lower score.
2. Share of people flagged among those with BBS ≥ 45 (clinical fall-risk cut-off, Berg et al. 1992) and among those with BBS < 45.

**Pass rule**: the sway alert is shipped (still labelled experimental) only if (a) |ρ| ≥ 0.5 with BBS, in the expected direction, and (b) at most 1 in 5 people with BBS ≥ 45 are flagged. Otherwise the measure is shown as information only, with no alert. With 14 people this is a feasibility check, not a validation, and every result says so.

## 2. Falls (any view)

**Detector** (per recording, from the pose frames): a fall is

- a fast drop: the hip midpoint moves down by at least 30 % of the person's standing height (nose to ankles, median of the first standing second) within 1.0 s, and
- then a lying or fallen posture: the trunk (shoulder midpoint to hip midpoint) is at least 60° from vertical, or the pose is lost within 0.5 s of the drop with the hips in the lower half of the standing height, and
- it lasts: the hips stay low for at least 1.0 s, or until the recording ends.

These numbers are engineering starting values. They may be changed **only on the development subjects** (odd subject numbers 1, 3, 5, 7, 9).

**Test**: the even subjects (2, 4, 6, 8, 10), run once with the frozen detector. Per clip: sensitivity = falls detected / fall clips; specificity = activity clips without an alert / activity clips. "Fall sitting" counts as a fall; "sit down", "kneel" and "pick up object" are the hard negatives.

**Pass rule**: the fall alert is shipped (experimental) if test sensitivity ≥ 0.90 and specificity ≥ 0.90. Otherwise it is not shipped.

**Known limits, stated wherever the result is quoted**: the falls are simulated by young adults onto mats, not real falls of older people; the camera only records while the PIR and the motion rule keep it on, so a fall right after the recording stops is missed; MediaPipe often loses people lying on the floor.

## 3. Second fall detector: a published LSTM, ported (fixed 28 Oct 2026, before it was run on any data)

Our own detector failed (§2, Steps run). Owner's request (28 Oct 2026): look for an existing open system and use it as it is. No permissively licensed complete system was found: [taufeeque9/HumanFallDetection](https://github.com/taufeeque9/HumanFallDetection) (MIT) needs OpenPifPaf (AGPL); the others found have no licence, are GPL or use Ultralytics (AGPL). So only the MIT part of taufeeque9 is used: its five per-frame features and its trained LSTM (`model/lstm_weights.sav`, commit `0f9fa00`, sha256 `87bc1abd…221661b`), fed with **our MediaPipe poses** instead of OpenPifPaf.

**Port** (`training/evaluation/hfd_port/`, MIT notice kept): the feature, tracking and decision code is copied with only these changes: MediaPipe landmarks replace the COCO-17 points (same joints: nose, eyes, ears, shoulders, elbows, wrists, hips, knees; MediaPipe visibility stands in for the OpenPifPaf confidence; both are image-normalised x/W, y/H); `np.math` (removed in NumPy 2) becomes `math`; the 2-layer LSTM runs in NumPy with the published weights (checked against PyTorch on the same inputs before any CAUCAFall clip is scored, max difference ≤ 1e-5). Frames are fed at the files' own 20 fps with their real time stamps (the authors' UP-Fall videos were 18 fps). No feature, threshold, weight or rule is changed or tuned.

**Decision per clip** (fixed now): the clip is a detected fall if any frame ends as the authors' "FALL" label (class 0 after their own post-processing). Their "FALL Warning" label is reported but does not count.

**Test**: all 10 subjects (100 clips), run once. The model was never fitted to CAUCAFall and nothing is tuned, so no development split is needed. Our even subjects were already used once by our own detector; the even-subject result is also given so the two detectors can be compared on the same clips. **Pass rule** as §2 (on all 10 subjects): sensitivity ≥ 0.90 and specificity ≥ 0.90, else not shipped.

**Known limits**: as §2; also the LSTM was trained on OpenPifPaf poses of UP-Fall (young adults, two fixed cameras), whose licence for derived models is unclear ("used with permission" in the authors' README), so even a pass would need that cleared before shipping.

## 4. Third fall detector: more posture features, with a new test set (fixed 28 Oct 2026, before any of it was run)

Owner's choice (28 Oct 2026): (2) handle a pose that is lost after the body drops, (3) catch falls towards or away from the camera by the drop in body height, (4) combine the features in a small trained classifier.

**Data.** CAUCAFall's test clips have now been used twice (§2, §3), so all 10 CAUCAFall subjects become **development** data. The **test** is a dataset nobody on this project has opened: **GMDCSA24** (Alam et al. 2024, *Data in Brief*; GitHub `ekramalam/GMDCSA24-A-Dataset-for-Human-Fall-Detection-in-Videos`, MIT; Zenodo 10.5281/zenodo.13354453, CC BY 4.0). It has 4 subjects in 3 homes, RGB, day and night, with 79 fall and 81 activity videos. Each video is labelled fall or activity by its folder. It is downloaded only with the owner's approval, and only after both candidates below are frozen.

**Per-clip features** (MediaPipe poses as §2, the same 5-frame median; "held" means for every posed frame of a 1 s window, and needing at least half of the window posed):
- `aspect`: §2's body width / height, held.
- `head_hip`: §2's head-below-hip value, held.
- `height`: body height (vertical extent of §2's body points: nose, shoulders, hips, knees, ankles) / standing height, held at its lowest. Standing height is the 90th percentile of the clip.
- `hip_drop`: how far the hips sit below their standing level, in standing heights, held at its highest. The standing level is the median hip height over frames whose body height is ≥ 0.9 × standing.
- `drop_speed`: the fastest hip descent over 0.5 s, in standing heights per second.
- `lost_after_drop`: (2) the `hip_drop` of the last posed frame before the pose disappears for ≥ 1 s (or until the clip ends, if that is ≥ 0.5 s); 0 if the pose never goes.

A clip with fewer than 3 posed frames gets no alert.

**Candidates**, both scored by leave-one-subject-out on the 10 CAUCAFall subjects. Each fold picks its thresholds or fits its model on 9 subjects and scores the 10th; the pooled out-of-fold sensitivity and specificity are reported.
- **A, rules**: a fall if `aspect` ≥ a, or `head_hip` ≤ b, or (`height` ≤ c and `hip_drop` ≥ d), or `lost_after_drop` ≥ e. The thresholds are chosen on each fold's training subjects from a fixed grid (a 1.0–1.6, b −0.3 to −0.8, c 0.4–0.8, d and e 0.2–0.6, all in steps of 0.1; e may also be off), maximising min(sensitivity, specificity), with balanced accuracy breaking ties.
- **B, logistic regression** on the six features (standardised, `class_weight="balanced"`, C = 1, alert at probability ≥ 0.5). A missing `aspect`/`head_hip`/`height`/`hip_drop`/`drop_speed` takes the training activities' median.

**Choice and freeze.** The candidate with the higher out-of-fold min(sensitivity, specificity) is chosen (ties: balanced accuracy). It is then refitted on all 10 CAUCAFall subjects, frozen, and run **once** on all of GMDCSA24.

**Pass rule** on GMDCSA24: sensitivity ≥ 0.90 and specificity ≥ 0.90. If it passes, the fall alert may be shipped as experimental (awareness only). If it fails, nothing is shipped and the attempt ends here: no tuning on GMDCSA24.

**Known limits**: as §2. GMDCSA24 falls are staged by 4 young actors; many start from a chair, so "standing height" may come from a seated pose; some videos do not show the whole body.

## Steps run

- 26 Oct 2026, before any older-adult data was opened: **sway threshold fixed at 0.232 torso lengths**, the 99th percentile of 86 GPJATK development front walks (16 healthy adults; median 0.089, i.e. about 4–5 cm of sideways hip movement per stride; towards median 0.083, away 0.093). Values: `training/evaluation/results/sway_reference_dev.json` (git-ignored).

- 26 Oct 2026, **Toronto checks, run once** (`training/evaluation/toronto_check.py`, results in `results/toronto_check.json`, git-ignored). All 14 "bottom" videos passed the quality checks as front view, with 12–37 gait cycles each.
  - **Sway: does NOT pass.** Spearman ρ with BBS = −0.11 (p = 0.70; needed ≤ −0.5); with POMA −0.47 (p = 0.09). Flagged: 0 of 8 people with BBS ≥ 45, 1 of 6 with BBS < 45 (the 99-year-old, POMA 19, the lowest score). By the pass rule, sway is shown as information only and raises **no alert**.
  - **Front-view cadence on older adults: passes the pre-set rule** (accuracy 0.835, coverage 11/11), but every person was higher than the Xsens value (+3 to +28 steps/min, MAE 15.4). Looking at why, **after** the result: the reference cadence averaged every gap between consecutive steps over the whole 60 s, including the U-turns and pauses at the ends of the room, which the engine leaves out. Counting only straight-walking steps (pelvis heading changing < 30°/s, speed > 0.3 m/s, steps 0.3–1.0 s) gives accuracy **0.913** (median step time: 0.918). This reference change was made after seeing the result and is reported as such; the pre-set result stays 0.835. Even with it, 4 of 11 people are still 12–20 % too high (e.g. the 99-year-old: 100 vs 84 steps/min): the front detector over-counts steps for some slow, short-stepping older walkers. This is an open problem; the investigation (26 Oct) is in `docs/accuracy-protocol.md` "Changes".

- 26 Oct 2026, **CAUCAFall** (`training/evaluation/fall_check.py`; results `results/fall_dev.json`, `fall_test.json`, git-ignored). The files are 20 fps, 720×480 (the article says 23 fps, 1080×960; the files are used as they are).
  - **Development (odd subjects)**: the first detector (hip drop + trunk ≥ 60°) gave sensitivity 0.52 / specificity 0.72; it missed every backward fall, because a person falling towards or away from the camera keeps a trunk that looks upright. A hip-drop + body-height version gave 0.44 / 0.80. Per-clip features showed two postures that separate falls from the activities: **lying across the picture** (body width / height ≥ 1.3 for a whole second; activities ≤ 1.11) and **lying towards the camera** (head lower than the hips by ≥ 0.52 standing heights for a whole second; activities ≥ −0.50). With these: 0.80 / 1.00; dropping an "upright first" condition (it only lost falls whose first poses were already wrong): **0.84 / 1.00**. Frozen.
  - **Test (even subjects), run once: sensitivity 0.72 (18/25), specificity 0.88 (22/25). Does NOT pass** (needs ≥ 0.90 / ≥ 0.90). By the pass rule the fall alert is **not shipped**. Misses: 3 falls had a pose in 0–18 % of frames (subject 6 was filmed in darkness, 0 lux; subject 8 also lost); 4 more were backward, right or sitting falls that never reached either posture. False alarms: kneeling (twice) and picking up an object, at −0.53 and 1.30, just past the thresholds.

- 28 Oct 2026, **§3 ported LSTM (taufeeque9/HumanFallDetection, MIT), run once on all 10 subjects** (`training/evaluation/fall_check.py hfd`; results `results/fall_hfd.json`, git-ignored). Before scoring: the NumPy LSTM matched PyTorch to 8.4e-6, and the whole detector gave the same label on all 19,877 frames with either runtime.
  - **Sensitivity 0.66 (33/50), specificity 0.46 (23/50). Does NOT pass**, so it is not shipped. Even subjects: 0.64 / 0.36, worse than our own detector on the same clips (0.72 / 0.88).
  - Counting the authors' "FALL Warning" as well (descriptive only): 0.88 / 0.10.
  - Misses: 7 of 10 backward falls and 6 of 10 right falls. Subject 8's forward and right falls had a pose in 0–4 % of frames.
  - False alarms: on all five activities: kneel 8, walk 6, pick up 5, sit down 5, hop 3 (of 10 each).
  - Seen after the result, not acted on: 16 of the 27 false alarms start within the first second of the clip. That is while the authors' running body height is still 0, so their "upright" check is skipped. Other likely causes: MediaPipe instead of OpenPifPaf poses, and a CAUCAFall camera angle unlike UP-Fall's. Nothing was changed. A tuned version would need a new protocol and new data.

- 28 Oct 2026, **§4 development** (`training/evaluation/fall_v3.py dev`; results `results/fall_v3_dev.json`, git-ignored). Leave-one-subject-out on all 10 CAUCAFall subjects, out-of-fold:
  - **A, rules: sensitivity 0.80, specificity 0.74. B, logistic regression: 0.72 / 0.84.** A is chosen by the rule (min 0.74 vs 0.72). Neither is near 0.90.
  - A's thresholds were stable across folds: a 1.0–1.2, b −0.3 to −0.5, e 0.2–0.3. c and d sat at the edge of their grid (0.4, 0.2).
  - Extra check (same folds, not in the protocol; it changes nothing): without the pose-lost rule (2), 0.78 / 0.78. Without the height rule (3), 0.80 / 0.74, so (3) never decided a clip. With neither (§2's two postures, thresholds refitted per fold), 0.78 / 0.78.
  - So the new features did not help: (2) gained one fall and lost two activities. A fair out-of-fold estimate for posture rules on MediaPipe poses is about 0.78 / 0.78, below the 0.90 / 0.90 needed.
  - Still missed: falls whose pose was mostly lost (subject 8), forward and backward falls that never reach a lying posture in the picture, and falls from sitting. False alarms: kneeling (6 of 10) and picking up an object.
  - **Not frozen and not tested yet.** GMDCSA24 has not been downloaded or opened.

## Changes to this protocol

- 26 Oct 2026, before any Toronto pose or result was looked at (only the participant table): the **"bottom" camera** (about 111 cm, eye level) is used, because it is closest to the planned corridor camera; "top" (205 cm, tilted down) is not used. The videos are about 70 s long, so the engine's 60 s cap is raised for this check only. BBS split: 6 people below 45, 8 at or above.
- 26 Oct 2026, same time, before any result: an extra **front-view check on older adults**. For the 11 Toronto participants with usable Xsens data, the engine's cadence from the whole "bottom" video is compared with the Xsens cadence of the same session (Zeni events on the Xsens foot and toe positions, the method of `training/evaluation/reference.py`). The two are not synchronised, so this compares per-person means, not single steps. Pass: mean accuracy ≥ 0.80 and coverage ≥ 0.80, as in `docs/accuracy-protocol.md`.


- 1 Nov 2026, **Toronto rerun with engine 0.3.3** (outside the "run once" plan, for information; `results/toronto_check_engine033.json`; the 26 Oct result is kept). Front cadence accuracy 0.835 -> 0.888, mean error 15.4 -> 10.1 steps/min, 11 of 11 still published; gait cycles found rose from 12-37 to 12-87 per person. All 11 are still too high (+3.3 to +25.6). Sway does not improve: rho with BBS -0.04, peak sway rho -0.11, so sway still does not stand for balance.

- 1 Nov 2026, **Toronto, other timing metrics vs Xsens** (for information; `training/evaluation/toronto_compare.py`, `results/toronto_compare.json`; 11 people, whole-walk values, engine 0.3.3). Stride time 1.13 vs 1.26 s (accuracy 0.904); step time 0.56 vs 0.63 s (0.904); stance % 57.8 / 57.1 vs 68.1 / 67.3 (0.848, 10 points low). Stride-time variability 11.1 % against 3.6 % for Xsens without turn strides (median +- 3 MAD), about 3 times too high. Xsens with all strides gives 32.3 % because its turns are included, so that row is not a fair reference. The engine's front-view variability should not be read as real gait variability.

- 1 Nov 2026 correction: `docs/front-older-protocol.md` found that the Xsens whole-walk mean includes turn strides. Against steady Xsens strides the current front cadence error is 3.8 steps/min, not 10.1.

- 5 Dec 2026, 20:29 (12:29 UTC), **§7 epochs 30 -> 18**, before any §7 result or metric was seen. The free Colab T4
  GPU was available for only about 2 hours, and the owner asked for the run to finish inside them. Measured on the T4:
  1,651 steps per epoch at about 0.15 s per step, epoch 1 about 300 s of training plus about 30 s of validation, and
  epoch 2 estimated at 3 min 50 s. That is about 4.6 min per epoch, so 30 epochs (about 2 h 20 min) would not finish.
  The first run was stopped during epoch 2 and restarted from scratch with 18 epochs (about 83 min, ending before the
  2-hour limit with time to evaluate and export). Its epoch-1 losses were seen, but no validation metric. Everything
  else in §7 is unchanged: data, split, model, other hyper-parameters, the decision rule and the test. Fewer epochs
  may leave the detector under-trained; this is reported with its result.
  Correction (22:17): the stopped run's epoch-1 validation loss (0.504) was in the log after all; it was first read
  after the 18-epoch run had finished, so it did not affect the restart.

- 5 Dec 2026, 23:04 (15:04 UTC), **§7 development details**, written before any development or test video was scored
  by the detector:
  - Development uses CAUCAFall subjects **8-10 only** (30 clips) plus the Essex rows; subjects 1-7 trained the model.
  - The frame score is the highest `fallen` box score in that frame (0 when there is none). Frames are sampled at 5 per
    second from each video's own frame rate, as in §8's code.
  - Ties after balanced accuracy go to the larger H, then the larger s (both raise fewer alarms). §7 named no rule
    for this case.
  - Out-of-fold sensitivity and specificity (leave one subject out; Essex is one fold) are reported, as in §8.
  - The test videos (GMDCSA24 and `4d220f03`) are scored only after s and H are written here.
  Code: `training/evaluation/fall_det.py`, tests in `test_fall_det.py`.

## 5. Owner's decision: the fall alert ships below the bar (30 Nov 2026)

The owner's supervisor asked for falls to be detected, and the owner decided the fall alert must go live although no
detector passed the 0.90 / 0.90 rule above. What ships, and how it is labelled:

- The detector is §2's, unchanged (`gait_engine.stability.detect_fall`, frozen 26 Oct): its only test result is
  **sensitivity 0.72 (18/25), specificity 0.88 (22/25)** on CAUCAFall's even subjects (staged falls by young adults onto
  mats). Nothing was tuned for shipping.
- It runs on every recording with poses, including walks that fail the gait checks (engine schema 10,
  `GaitResult.fall`), and the server sends `possible_fall` once per recording when `FALL_ALERT` is on.
- Every message says the alert is experimental, gives these numbers in plain words ("about 7 of 10 staged falls",
  "about 1 in 8 other movements"), says a fall can be missed and that it is not a diagnosis. The app's About page says
  the same. Nothing says the app "detects falls".
- It arrives only after the recording is uploaded and analysed (about 1-2 minutes); it is not an emergency call.
- The known limits of §2 stand: no real falls of older people were tested; a person lying in the dark, or lost by the
  pose model, is missed; kneeling or picking something up can raise a false alert.
- On-board (immediate) detection is a separate spike: `docs/fall-edge-spike.md`.

## 6. Fourth detector: a fall that ends sitting or kneeling on the floor (fixed 4 Dec 2026, before the new data was opened)

**Why.** The shipped detector (§2, §5) only knows two lying postures. On 30 Nov the owner staged a fall in front of the
corridor camera (Azure recording `4d220f03`, kept in `backend/instance/kept_videos/azure_30nov_0930/`): she dropped to
her knees at about 11.8 s, squatted, sat cross-legged on the floor from 20 to 27 s and stood up. Nothing fired: body
width/height reached 2.16 for an instant but not for a whole second (1.21 while sitting), and her head stayed above
her hips. This clip is **not** used to choose anything below; it is scored once, with the test.

**New posture, "low on the floor".** Per posed frame, with image y growing downwards:
`low = (lowest leg point y - hip midpoint y) / torso length`, where the lowest leg point is the lowest of the knees and
ankles with visibility >= 0.5 and the torso length is shoulder midpoint to hip midpoint. Standing gives about 1.6 to
2.0 (legs below the hips); sitting or kneeling on the floor gives a small value. It is a fall when `low <= L` holds for
every posed frame of `H` seconds (after the same 5-frame running median as §2), and, if `U` is on, the person was
upright (`low >= U`) at some point in the `D = 5` s before. The candidate fires if this rule **or** either §2 posture
fires; §2's thresholds stay as frozen.

**Grid** (fixed now): L 0.2 to 1.0 in steps of 0.1; H 1, 2 or 3 s; U off, 1.2 or 1.5. Chosen by maximising
min(sensitivity, specificity), ties broken by balanced accuracy, then by the larger H.

**Development data** (may be looked at freely):
- **CAUCAFall**, all 10 subjects (used before in §2-§4; "fall sitting" is a fall, "sit down", "kneel", "pick up object"
  are the hard negatives), leave-one-subject-out: each fold chooses on 9 subjects and scores the 10th.
- **Essex posture dataset** (Ogbuitepu 2024, University of Essex, CC BY 4.0, Zenodo 10.5281/zenodo.21360087): one
  adult, long videos with labelled actions (start, end, action, is_fall). Each labelled `is_fall` row is a fall; every
  other sit, lie, bend or squat row is an activity. A detection counts for a row if it starts between the row's start
  and 3 s after its end. Scored as an 11th fold. To match the board's camera (about 11 fps, 640 px), each Essex video is resampled to
  10 fps and 640 px on its longer side before MediaPipe runs (fixed before any pose was computed).

**Test** (run once, after the choice is frozen in this file with the chosen L, H, U):
- **GMDCSA24** (Alam et al. 2024, CC BY 4.0 / MIT, Zenodo 10.5281/zenodo.13354453): 4 subjects, 79 falls, 81
  activities; per video, fall or activity by its folder. Downloaded 4 Dec 2026 and not opened before the freeze.
- The owner's corridor fall `4d220f03`, reported on its own (one clip proves nothing either way).
- **FallVision** (Islam et al. 2025, *Data in Brief* 59:111440; Harvard Dataverse doi:10.7910/DVN/75QPKK, **CC0 1.0**),
  added 4 Dec 2026 before any development result: 58 volunteers filmed with hand-held phones; falls from a bed, a
  chair and standing (`f_*`), and no-fall videos (`nf_*`). Only its per-frame keypoint CSVs are used (17 COCO points
  from the authors' own pose model, not MediaPipe), mapped to the same joints: nose 0, shoulders 5/6, hips 11/12,
  knees 13/14, ankles 15/16, the keypoint confidence standing in for MediaPipe visibility. Per video: fall or no fall
  by its folder; a video counts as detected if the candidate fires anywhere. Because the pose model and the moving
  camera differ from ours, it is reported **separately** as a robustness check; the pass rule above is judged on
  GMDCSA24. Downloaded 4 Dec 2026 and not looked at (beyond the CSV column names) before the freeze.
  The CSVs give frame numbers, not times; the article states "a minimum frame rate of 30 fps", so frames are read
  at 30 fps (a 60 fps video would make H half as long). Its camera views include floor and ceiling, which our
  postures were never meant for; this is reported with the result.

**Pass rule** on GMDCSA24 as before: sensitivity >= 0.90 and specificity >= 0.90. On a pass, this candidate replaces
the shipped detector. On a fail, the owner decides as on 30 Nov; the numbers shown to families are updated to the new
test result either way, and no threshold is changed after the test.

**Development result and freeze (4 Dec 2026, before GMDCSA24 or FallVision was opened).** 445 rows (82 falls, 363
activities: CAUCAFall's 100 clips and 345 Essex rows; `training/evaluation/results/fall_v4_dev.json`).
Leave-one-subject-out: **sensitivity 0.756, specificity 0.796**. The shipped §2 detector on the same rows: 0.707 /
0.824. Chosen on all development data and **frozen: L = 0.2, H = 1.0 s, U = off** (0.780 / 0.777). Most false alerts
are Essex rows where the actor sits or lies down on purpose (66 of 74); the posture cannot tell those from a fall.

**Known limits.** All falls are staged by adults who are not frail; one camera; sitting down on purpose on the floor
(to play with a child, to pray) looks like this posture and will alert.

**Test result (4 Dec 2026, run once with L 0.2, H 1 s, U off; `training/evaluation/results/fall_v4_test.json`).**
- GMDCSA24 (160 videos, 79 falls): **sensitivity 0.924, specificity 0.605: does NOT pass** (0.90 / 0.90). The shipped
  §2 detector on the same videos: 0.861 / 0.704 (does not pass either).
- The owner's corridor fall `4d220f03`: detected at 19.3 s (sitting on the floor); the shipped detector missed it.
- FallVision keypoints (robustness only; another pose model, hand-held phones): 4,962 videos, sensitivity 0.416,
  specificity 0.978.
- Reading: the new posture catches more falls (including ones that end sitting) at the cost of more false alerts.
  By §6 the owner decides which detector ships; the accuracy shown to families must change to these GMDCSA24 numbers
  either way.

**Owner's decision (6 Dec 2026, after §7 and §8 had also failed): §6 ships in place of §2**, still experimental and
below the bar. Reason: among the tested candidates it misses the fewest falls on GMDCSA24 (0.924) and is the only
pose-based one that caught the owner's corridor fall; §2 has the higher min(sensitivity, specificity) (0.704 against
0.605), so this trades more false alerts for fewer missed falls. Nothing was re-tuned: the engine
(`gait_engine.stability.detect_fall`) now runs §2's two postures **or** "low on the floor" with the frozen L 0.2,
H 1 s, U off. Before shipping, the engine was checked against this section's code on all 271 cached recordings
(CAUCAFall, Essex, GMDCSA24, the owner's clip): the same first firing in every one
(`training/evaluation/fall_v4.py check-s6`). The family-facing texts now say "lying or sitting on the floor" and
"about 9 of 10 staged falls found, about 4 in 10 other movements alerted". Applies to both the recorded and the live
alert (`backend/app/live_fall.py` calls the same function). Deployed to Azure on 6 Dec 2026 (owner's go-ahead):
web app 01:36 MYT (Oryx build finished about 01:40; the live-frame route then answered 401 without a device key,
so the new code was running) and the Function 01:42 (timer runs after it succeeded). Package: HEAD plus the
uncommitted §6 files; `LIVE_FALL` stays off.

## 7. Fifth candidate: a MediaPipe object detector trained on fall frames (fixed 4 Dec 2026, before any training)

**Why.** The owner asked for an object-detection model ("like YOLO") next to the pose rules. Ultralytics YOLO is
AGPL-3.0 and excluded by the project's licence rule, so the model is **MediaPipe Model Maker's object detector**
(Apache-2.0), trained on Google Colab (GPU) in the owner's account; nothing personal is uploaded.

**Training data.** CAUCAFall's own per-frame labels (about 20,000 frames, one box per frame, YOLO format: class 0
"nofall", class 1 "fall"; CC BY 4.0), downloaded by the notebook from Mendeley (version 4). Subjects 1-7 train;
subjects 8-10 are the validation split Model Maker reports on. Classes in the model: `upright` (nofall) and `fallen`
(fall). Model: the Model Maker default MobileNet-V2 spec, its default hyper-parameters, 30 epochs; exported as
float TFLite. Notebook: `training/colab/fall_detector.ipynb`.

**Decision per recording** (so it can be compared with the pose rules): a fall when a `fallen` box with score >= s
appears in every sampled frame of `H` seconds, frames sampled at 5 per second. s in {0.3, 0.4, 0.5, 0.6, 0.7}, H in
{0.6, 1.0, 2.0}; chosen to maximise min(sensitivity, specificity), ties by balanced accuracy, on CAUCAFall subjects
8-10 (whole clips, as in §2) plus the Essex labelled rows (as in §6). Frozen here before the test.

**Test, once**, the same as §6 and on the same day: GMDCSA24 (pass rule 0.90 / 0.90) and the owner's corridor fall
`4d220f03` on its own. FallVision is keypoints only and cannot be used for a detector.

**Comparison.** The §6 pose candidate and this detector are reported side by side on the same test videos. Only a
candidate that passes on GMDCSA24 replaces the shipped detector; if both pass, the one with the higher
min(sensitivity, specificity) does.

**Known limits.** One training dataset of 10 young adults in one room and one camera height; boxes say nothing about
who the person is; a person sitting on the floor on purpose may be boxed as `fallen`.

**Training result (development only, 5 Dec 2026; no test video has been scored).** 18 epochs on a Colab T4
(see the changes above). Last epoch: train total loss 0.132, validation total loss 0.560. Validation loss was lowest
after epoch 3 (0.414) and then rose while the training loss kept falling, i.e. the model over-fits subjects 1-7; no
mid-run checkpoints were kept, so the epoch-18 model is the one used. The GPU runtime ended (usage limit) while
Model Maker was still computing its COCO metrics, after `float_ckpt` had been saved to Drive; the float TFLite
(`fall_detector_18ep.tflite`, 10,906,879 bytes) was exported on CPU from that checkpoint
(`train_fall_detector.py export` logic). Validation AP was then computed locally from the TFLite through MediaPipe
Tasks with our own COCO-style code (`training/evaluation/fall_ap.py`, hand-checked in `test_fall_ap.py`), not by
Model Maker: 6,752 frames of subjects 8-10, `training/evaluation/results/fall_ap_section7.json`.

| Class | Boxes | AP50 | AP75 | AP@[0.5:0.95] |
| --- | --- | --- | --- | --- |
| upright | 4,506 | 0.915 | 0.609 | 0.547 |
| fallen | 2,246 | 0.860 | 0.505 | 0.468 |
| mean | | 0.888 | 0.557 | 0.507 |

Frame AP is not the pass rule: the per-recording decision (s, H) above is still to be chosen on development data,
then tested once.

**Development result and freeze (5 Dec 2026, 23:20; no test video scored yet;
`training/evaluation/results/fall_det_dev.json`).** 375 rows: 30 CAUCAFall clips of subjects 8-10 (15 falls) and
345 Essex rows (32 falls). **Frozen: s = 0.4, H = 1.0 s.** With it: sensitivity 0.745, specificity 0.698
(out-of-fold, leave one subject out: 0.745 / 0.677). By source: CAUCAFall 8-10 0.933 (14/15) / 1.000 (15/15);
Essex 0.656 (21/32) / 0.684 (214/313). The detector does well in the room it was trained in and poorly in Essex's
rooms; no grid point reaches 0.90 / 0.90 on development data, so a pass on GMDCSA24 is not expected.

**Test result (5 Dec 2026, 23:31, run once with s 0.4, H 1.0; `training/evaluation/results/fall_det_test.json`).**
GMDCSA24: **sensitivity 0.215 (17/79), specificity 0.889 (72/81): does NOT pass**. The owner's corridor fall
`4d220f03`: **missed**. Not shipped. Described afterwards, nothing re-tuned: the highest `fallen` score in a GMDCSA24
fall video has median 0.46 (activities 0.33), and 31 of the 79 falls never reach 0.4; the owner's clip reaches 0.71
and has 27 of 226 sampled frames at 0.4 or more, but never 5 in a row. The detector learned CAUCAFall's room and
does not carry over to other homes.

## 8. Sixth candidate: CLIP zero-shot, no training (fixed 5 Dec 2026, before any score was computed)

**Why.** The §7 detector cannot be trained yet (no free GPU). The ready-made fall models found on 5 Dec 2026 are
Ultralytics-based (AGPL-3.0), have non-commercial weights (Simuletic: CC BY-NC 4.0) or weights trained on a
non-commercial dataset (NFD: URFD), so none may be used under the project's licence rule. CLIP needs no training:
each frame is compared with fixed sentences.

**Model.** OpenAI CLIP ViT-B/32 (MIT) through `open_clip_torch` (MIT), CPU, in its own environment
(`training/.venv-clip`, not the backend's). Script: `training/evaluation/fall_clip.py`.

**Per frame.** Frames sampled at 2 per second, each scored against these sentences (fixed now): fall side "a photo of
a person lying on the floor", "a photo of a person who has fallen down", "a photo of a person sitting on the floor";
other side "a photo of a person standing", "a photo of a person walking", "a photo of a person sitting on a chair",
"a photo of a room with nobody in it". `p_fall` = the summed softmax (CLIP's scale) over the fall-side sentences.

**Per recording.** A fall when `p_fall >= s` in every sampled frame of `H` seconds. Grid (fixed now): s 0.5 to 0.9 in
steps of 0.1; H 0.5, 1 or 2 s. Chosen as in §6: maximise min(sensitivity, specificity), ties by balanced accuracy,
then the larger H; leave-one-subject-out on CAUCAFall (10 subjects, whole clips) plus the Essex rows as an 11th fold
(a detection counts for a row from its start to 3 s after its end). The choice on all development data is written
here and frozen before the test.

**Test, once.** GMDCSA24 (pass rule 0.90 / 0.90) and the owner's corridor fall `4d220f03` on its own; FallVision has
no pictures and cannot be used. Reported side by side with §2 (shipped), §6 and, once trained, §7.

**Development result and freeze (5 Dec 2026, before GMDCSA24 was scored for this candidate).** The same 445 rows as §6 (`training/evaluation/results/fall_clip_dev.json`). Leave-one-subject-out: **sensitivity 0.634, specificity 0.860**. Chosen on all development data and **frozen: s = 0.5, H = 1.0 s** (0.756 / 0.747).

**Test result (5 Dec 2026, run once; `training/evaluation/results/fall_clip_test.json`).** GMDCSA24: **sensitivity 1.000, specificity 0.099: does NOT pass**; it flags 73 of 81 activities (lying in bed, push-ups and other low postures look like a fall to it). The owner's corridor fall: detected at 11.5 s. Not shipped.

**Side by side on GMDCSA24 (160 videos, 79 falls), each run once:**

| Candidate | Sensitivity | Specificity | Owner's corridor fall |
| --- | --- | --- | --- |
| §2 shipped (lying postures) | 0.861 | 0.704 | missed |
| §6 lying or low on the floor | 0.924 | 0.605 | found at 19.3 s |
| §8 CLIP zero-shot | 1.000 | 0.099 | found at 11.5 s |
| §7 MediaPipe detector (s 0.4, H 1.0) | 0.215 | 0.889 | missed |

**Known limits.** CLIP was never trained for falls; a picture of someone sitting on the floor on purpose matches the
fall sentences; it is much heavier than the pose model (about 150 million parameters), so the server cost is a
separate question if it ever wins.

## 9. Seventh candidate: a fall along the camera's axis, "collapse" (fixed 13 Dec 2026, before any candidate score was computed)

**Why.**
- On the corridor camera, which looks down the corridor, the owner's forward and backward falls of 13 Dec 2026 raised no live alert:
  - `dc6d68ca`, about 3 s: fell forward away from the camera, then curled on the floor.
  - `771fff3b`, about 16 s: lay down on the back.
  - `41626024`, about 3 s: sat down, then lay curled.
- Measured with the live pose (IMAGE mode, 2 frames a second):
  - The person was found in nearly every frame while standing, but in only 1 of about 16 frames in the 8 s on the floor (`dc6d68ca`) and 2 of about 14 (`771fff3b`).
  - In the frames that were found, the body's vertical extent was about a quarter of the standing extent, and the hips were clearly lower in the picture. The body was never wider than tall, so §6 cannot fire.
- So the new posture must work from the few frames around the drop, and must treat "not found afterwards" as "not seen getting up".

**Candidate rule** (per recording, or per live window; image y grows downwards). It uses the raw per-frame values, with no running median: at the live check's 1 frame a second, a 5-frame median would spread over 5 s and hide the drop. The no-recovery condition below is what guards against a single wrong pose.
- `ext` = vertical extent of the BODY landmarks (nose, shoulders, hips, knees, ankles) in pixels. `hip` = hip midpoint y in pixels.
- **Collapse at posed frame i:**
  - Let `S` be the largest `ext` of the posed frames in the `R` = 3 s before `t_i`, and `hip0` the `hip` of that frame. At least one such frame must exist.
  - It is a collapse if `ext_i <= C * S` and `hip_i - hip0 >= D * S`.
- **No recovery:**
  - No posed frame in the `H` seconds after `t_i` has `ext >= 0.7 * S`. Frames with no pose count as "not seen getting up".
  - The recording or live window must reach at least `t_i + H`. In the live check, the alert therefore comes `H` s after the collapse at the earliest.
- **Result:** a fall at `t_i` when both hold. The candidate fires if this rule **or** the shipped §6 rule fires; §6 stays as frozen.
- **Fixed now:** `R` = 3 s and the recovery level 0.7. These are engineering values, not tuned.
- **Amended 13 Dec 2026, before any candidate score was computed:**
  - The first draft also had a running median, and a drop window `W` = 1.5 s with `R` = 2 s.
  - While the code was being written, those could not be met at 1 frame a second on the three clips quoted above, because the pose is found only every second or two. The rule was simplified to the version given here.

**Grid** (fixed now): `C` 0.35, 0.45 or 0.55; `D` 0.1, 0.2 or 0.3; `H` 2, 3 or 4 s.
- Chosen as in §6: maximise min(sensitivity, specificity); ties broken by balanced accuracy, then by the larger `H`, then by the smaller `C`.

**Development data** (may be looked at freely):
- **CAUCAFall:** the 100 clips, as in §6.
- **Essex:** the 345 rows, as in §6.
- **GMDCSA24:** the 160 videos. They were the §6/§8 test set; they are opened, so they can no longer be an unseen test, and they are development data here.
- **Board recordings:** every recording on Azure on 13 Dec 2026: 14 from the owner's bedroom test of 6 Dec 2026 and 14 from the corridor tests of 13 Dec 2026. Each is labelled by watching it, before any candidate score is computed: fall (any direction) or no fall. Labels go in `training/evaluation/results/fall_v7_labels.json` (written 13 Dec 2026: 11 falls, 15 no fall, 2 left out because they start with the person already on the floor). The staged fall `4d220f03` is **not** among them and stays held out.
- **Scoring:** per recording or row, as in §6. Board recordings are run through the engine's recorded path (VIDEO-mode pose, all frames) and, separately, through the live path (IMAGE-mode pose, 1 frame a second), and both are reported.

**Test** (once, after the choice is frozen in this file):
- A new staged session on the corridor camera, recorded after the freeze: at least 10 forward or backward falls, and at least 10 non-falls (walking towards and away from the camera, sitting on a chair, bending to pick something up, kneeling).
- The owner's held-out fall `4d220f03`, on its own.
- Reported side by side with §6. The pass rule stays 0.90 / 0.90, and on a fail the owner decides, as on 30 Nov and 6 Dec.

**Known limits, stated now:**
- Lying down on the floor on purpose, and bending low for longer than `H` with the person lost by the pose model, look like this posture and will alert.
- The test session has one actor, who is young and staging the falls.

**Development result and freeze (13 Dec 2026, `training/evaluation/results/fall_v7_dev.json`).** 657 rows (183 falls). Chosen on all development data and **frozen: C = 0.35, D = 0.3, H = 4 s**.

| Data | Rows (falls) | §9 candidate sens / spec | §6 shipped sens / spec |
| --- | --- | --- | --- |
| All | 657 (183) | 0.852 / 0.741 | 0.831 / 0.757 |
| CAUCAFall | 100 (50) | 0.860 / 0.760 | 0.860 / 0.840 |
| Essex | 345 (32) | 0.688 / 0.754 | 0.656 / 0.767 |
| GMDCSA24 | 160 (79) | 0.949 / 0.605 | 0.924 / 0.605 |
| Board, recorded path | 26 (11) | 0.909 / 0.933 | 0.818 / 0.933 |
| Board, live path (1 frame a second) | 26 (11) | 0.545 / 0.933 | 0.545 / 0.933 |

What the numbers mean:
- **Recorded path.** The candidate finds the forward fall `dc6d68ca` at 3.1 s, where §6 fired only at 0.0 s with the person still standing. It also finds `d8ba2b8d` at 2.8 s, which §6 missed, and `4c62d9c2` at 11.8 s, the real fall, where §6 fired at 2.9 s with the person standing by the chair.
- **Live path.** One frame a second leaves too few posed frames on the floor. The candidate adds only the backward lie-down in `771fff3b` (17.0 s); the forward fall `dc6d68ca` is still missed live.
- **New false alerts on CAUCAFall:** kneeling (1) and picking up an object (3).
- Both paths still raise the false alert on `32bcbd55`: a bare wall, nobody in the picture, fired by §6.
- **Not yet tested:** the test in this section (a new staged session) has not been recorded.

**In the engine (13 Dec 2026).**
- `gait_engine/stability.py` `detect_fall` now returns the earliest of the §2/§6 postures and the §9 collapse (C 0.35, D 0.3, H 4 s). The reason given is "sudden drop to the floor (fell towards or away from the camera)".
- `python training/evaluation/fall_v7.py check 0.35 0.3 4.0`: the engine gives the same first firing as the evaluation script on 325 of 326 cached recordings.
  - The one difference is `32bcbd55_live`: a single posed frame of 8. The engine has always skipped clips with fewer than 3 posed frames, and the script does not. It has nothing to do with §9.
- Unit tests: `gait_engine/tests/test_stability.py` `CollapseTests` (simulated poses).
- The live check also runs `detect_fall`. A §9 live alert comes at the earliest 4 s after the drop.
- Full suites after the change (13 Dec 2026): engine `Ran 195 tests ... OK`; backend 319 passed (exit 0).
- **Deployed 14 Dec 2026 01:23 MYT (Function) and 01:29 MYT (web app), on the owner's OK. Not yet tested on new recordings.**

**Extra test: EVIORA-HAR (fixed 14 Dec 2026, before the file was downloaded).**
- **Data:** EVIORA-HAR (Zenodo record 22239523, CC BY-NC 4.0; downloaded with the owner's OK).
  - Only `EVIORA_Classed.zip` (1.73 GB) is used: the authors' MediaPipe pose CSVs of the untrimmed recordings, sorted by activity. There are no videos in it.
  - Non-commercial licence: used **for this test only**, never for choosing values or training anything. Kept in `training/data/eviora/` (git-ignored).
- **Rows:** every untrimmed recording, from each of the three cameras (FV, OV, PTZ) as separate rows.
  - Falls: A06 forward, A07 sideward and A08 backward, staged by young adults in a laboratory.
  - Non-falls: A01 walk, A02 stand-sit, A03 sit-stand, A04 sit-lay and A05 lay-sit, by older adults at home.
- **Pose input:**
  - The CSVs give x, y and z per landmark with no visibility. Visibility is set to 1, so the §6 "low on the floor" leg check sees every leg as visible.
  - x and y are taken as image fractions of 1280 x 720 at 60 frames a second, as the README states. If the files show otherwise (for example pixel values), the conversion is fixed before any score is computed and noted here.
- **Scored once, with the frozen values:** detect_fall as shipped (§6) and with §9 (C 0.35, D 0.3, H 4 s).
  - Reported: sensitivity per fall direction, specificity per activity, and each camera separately.
  - Also on a copy thinned to 1 frame a second (as the live check sees it).
  - Nothing is changed after the result.
- **Known limits, stated now:**
  - The falls are young adults falling on purpose in a laboratory.
  - A04 sit-lay is lying down on purpose and is expected to alert.
  - The pose model version and settings are the authors', not ours.
  - The camera views differ from the corridor camera.

**EVIORA-HAR result (run once, 14 Dec 2026, `python training/evaluation/fall_eviora.py test`, `training/evaluation/results/fall_v7_eviora.json`).**
- Format check before the run (`peek`): x and y are image fractions (0-1); rows with no pose are "NA". No conversion was needed.
- 6,169 files (1,359 falls, 4,810 daily activities), three cameras as separate rows.

| Path | Camera | §9 sens / spec | §6 shipped sens / spec |
| --- | --- | --- | --- |
| Recorded (60 fps) | all | 0.187 / 0.851 | 0.164 / 0.852 |
| Recorded | CAM 1 | 0.243 / 0.780 | 0.212 / 0.780 |
| Recorded | CAM 2 | 0.077 / 0.983 | 0.071 / 0.983 |
| Recorded | PTZ | 0.253 / 0.789 | 0.220 / 0.789 |
| Live (1 frame a second) | all | 0.115 / 0.922 | 0.099 / 0.922 |

Per activity, recorded path, all cameras (fired / files): fall forward 18 / 470, fall sideward 150 / 433, fall backward 86 / 456; walk 0 / 992, stand-sit 1 / 957, sit-stand 1 / 939, sit-lay 445 / 975, lay-sit 268 / 947.

What it means:
- The test fails the 0.90 / 0.90 rule by a long way. §9 adds a little over §6 (0.164 to 0.187) and costs almost no specificity.
- **Most falls have no pose on the floor in the authors' files.** A check on 25 CAM 1 files per activity (after the run, no value changed): forward falls have a pose in 9 % of frames and in none of the last 30 % of the clip, where the person lies. Backward and sideward falls keep a pose in about 37 % of the last 30 %. This is the same failure as the corridor camera (the pose model loses a person on the floor), so it is a limit of the pose step, not something the rule values can fix.
- The false alerts are almost all lying down or getting up from lying (A04, A05), as stated before the run.
- Nothing was changed after the result.
