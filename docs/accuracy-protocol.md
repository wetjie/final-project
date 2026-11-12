# Accuracy evaluation protocol (fixed 21 Oct 2026, before any results were seen)

Goal set by the owner: **accuracy of at least 80 %**. This file fixes what that means and how it is measured *before* looking at results, so the target cannot be moved afterwards. Any later change to this protocol is listed at the bottom with its date and reason.

## Reference data

- **GPJATK dataset** ([Kwolek et al. 2019](https://doi.org/10.1007/s11042-019-07945-y), Zenodo record 15130800). It has four calibrated, synchronised RGB cameras (960×540, 25 fps) and Vicon motion capture (100 Hz), with 166 sequences from 32 people.
- **Licence**: CC BY-NC-ND 4.0 and the GPJATK Release Agreement, which the owner accepted on 21 Oct 2026. Scientific use only. No redistribution: the data stays in `training/data/gpjatk/` (git-ignored). No frames are committed or published. Any report using it must cite Kwolek et al. 2019.
- **Reference gait events** come from the mocap markers, not from video. The method is chosen before seeing results:
  - Heel strike and toe off use the coordinate method of [Zeni et al. 2008](https://doi.org/10.1016/j.gaitpost.2007.07.007), which was developed and validated on marker data against force plates. It takes the heel and toe markers relative to the sacrum/pelvis centre, along the walking direction (from the pelvis velocity).
  - A sequence is dropped from the reference only by automatic rules: markers missing for more than 10 % of the walk, or reference events that do not alternate left/right.
- **Reference distances**: stride length, step width and speed come straight from the marker positions, in millimetres.

## Which video counts as which view

For each sequence and camera, the view is decided by the angle between the walking direction (from the mocap pelvis, horizontal) and the horizontal direction from the person to the camera:

| Angle | View |
| --- | --- |
| ≤ 30° | **front**: walking towards the camera |
| ≥ 150° | **front**: walking away from the camera |
| 60–120° | **side** |
| anything else | **oblique**: reported, but not part of the pass/fail |

## Split, fixed in advance

People are split by ID: **odd IDs are the development set**, used for iterating; **even IDs are the test set**. The test set is run **once**, at the end, with the final code, and its result is reported whatever it is. If the code is changed after the test run, that is reported, and the test result counts as optimistic.

## What is scored

The engine runs with its **production settings**. Each metric is scored per walk (one sequence × one camera):

- **Accuracy** A = max(0, 1 − |engine − reference| / reference).
- **Coverage**: how many of the evaluable walks the engine publishes a value for. A withheld value never counts as accurate.
- **Also reported**: mean absolute error in the metric's own unit, the share of walks within ±10 %, and Bland–Altman bias and limits of agreement.
- **Event level**: F1 for heel strikes and toe offs, where a detection counts as a match if it is within ±2 frames (80 ms at 25 fps) of a reference event.

Metrics scored: cadence, stride time, step time, and stance % for the left and right leg. Distance estimates (stride length, speed, step width) are scored the same way but reported apart, because they are labelled `estimated`. They use each person's height from `ActorsData.txt` and the field of view from the camera calibration.

Symmetry ratios and stride-time CV need many strides; a lab walk of a few strides cannot give a meaningful reference for them. They are reported as **not evaluable** rather than scored.

## Pass criteria (strict)

A view (front, side) passes when, **on the test set**, every published temporal metric has:

1. mean accuracy **≥ 80 %**, and
2. coverage **≥ 80 %** of evaluable walks.

The event-level F1 target is ≥ 0.80. It is reported, but it is not a separate pass condition.

Passing would show agreement with mocap on healthy adults in a lab at 25 fps. It says nothing about older adults, stroke, the owner's corridor, or the ESP32 at about 20 fps. That limit is stated wherever the result is quoted.

As a stress test, the test set is also run with the video reduced to 20 fps, matching the ESP32. That result is reported, but it does not decide pass or fail.

## Changes to this protocol

- 22 Oct 2026, before any result was computed: the view angle is now defined against the direction from the person to the camera. The first wording used the optical axis, which reverses "towards" and "away". The thresholds are unchanged.
- 22 Oct 2026, before any result was computed: `ActorsData.txt` gives heights for only 20 of the 32 people. Distance estimates are therefore scored only for those 20. Heights are never estimated from the mocap, because the app would not have that either.
- 22 Oct 2026, a bug fix found by checking the reference on dev data before any engine result was scored: the walking direction is now taken from the pelvis path low-passed at 0.5 Hz. The per-frame pelvis velocity sways about ±8° within each step, which made the reference step width about 0.03 m when the heel markers were 0.08–0.11 m apart.
- 22 Oct 2026, implementation fix: the reference checks (missing markers, left/right alternation) now apply only inside the video window, not to the 1 s filter padding around it. Before this, 60 dev walks were dropped, mostly for stray events while the person stood still outside the video. This was found after the first dev scores, and it changes only which walks are evaluable, not how they are scored.

## Results

Code: commit `e12825b` (frozen before the test run). People with odd IDs form the development set, even IDs the test set. The test set was run **once**. Healthy adults, lab, 25 fps, 960×540. "Accuracy" = 1 − |engine − mocap| / mocap, averaged over the walks with a published value.

### Test set (held out, run once): passes

| View | Metric | Accuracy | Coverage | Within ±10 % | Mean abs. error | Bias |
| --- | --- | --- | --- | --- | --- | --- |
| Front, towards (39 walks) | cadence | 0.940 | 0.90 | 0.89 | 5.5 steps/min | +4.5 |
| | stride time | 0.963 | 0.90 | 0.91 | 0.048 s | −0.032 |
| | step time | 0.953 | 0.90 | 0.91 | 0.031 s | −0.026 |
| | stance % L / R | 0.903 / 0.906 | 0.87 / 0.85 | 0.56 / 0.64 | 6.4 / 6.2 pts | −1.3 / −0.0 |
| Front, away (39 walks) | cadence | 0.975 | 0.90 | 1.00 | 2.6 steps/min | +0.8 |
| | stride time | 0.977 | 0.90 | 1.00 | 0.027 s | −0.006 |
| | step time | 0.975 | 0.90 | 1.00 | 0.015 s | −0.004 |
| | stance % L / R | 0.877 / 0.857 | 0.90 / 0.90 | 0.34 / 0.23 | 8.2 / 9.5 pts | −8.2 / −9.5 |
| Side (78 walks) | cadence | 0.974 | 1.00 | 0.95 | 2.6 steps/min | −0.2 |
| | stride time | 0.980 | 1.00 | 0.95 | 0.024 s | −0.008 |
| | step time | 0.975 | 1.00 | 0.96 | 0.015 s | +0.002 |
| | stance % L / R | 0.939 / 0.936 | 0.96 / 0.95 | 0.80 / 0.86 | 4.1 / 4.2 pts | −4.0 / −3.4 |

Every temporal metric passes, in both views and in both front directions.

**Distance estimates** (people with a known height; the camera field of view from the calibration):

| View | Stride length | Walking speed | Step width |
| --- | --- | --- | --- |
| Front | 0.895 | 0.927 | **0.604 (fails)**, +0.047 m bias |
| Side | 0.854 | 0.823 | not available from the side |

**Event timing** (F1, ±80 ms; reported only): side 0.73, front 0.34. Front is lower mainly because far frames are not used and the front view reports no toe offs.

**20 fps stress test** (test set with every 5th frame dropped, ESP32-like): front 0.88–0.97 accuracy, 0.82–0.86 coverage; side 0.93–0.97, 0.94–1.00. All temporal metrics still pass.

### Development set (used for iterating)

Final code: front 0.85–0.97 accuracy, 0.81–0.96 coverage per direction; side 0.92–0.97, 0.81–0.88. All pass.

Before the changes (the code as of 21 Oct 2026, on the first dev walks cached):
- Side: cadence accuracy 0.71 with 56 % coverage.
- Front: 9–18 % coverage. Its strict per-stretch cross-check withheld almost everything.

### What was changed on the dev set, and why

| Change | Evidence on dev |
| --- | --- |
| Label-free cycles (`events.py`) | MediaPipe swapped the legs, so one contact counted for both feet: side cadence 148 vs 95 steps/min. |
| Front heel strikes from ankle-distance extrema | The still-foot detector was the odd one out in all 12 walks where the methods disagreed. |
| Front stance % = stance duration / stride time | Independent of ordering the contacts; coverage rose from 0.55 to 0.84. |
| Torso ≥ 8 % of frame height | Far frames made MediaPipe's feet jump by about ±50 px. |
| Turn ≥ 0.4 s | 14 % of straight-walk frames had been cut as "turns" (1–3 frame shoulder glitches). |
| Side-view limit 15° → 20° | True side views measured up to 18.6°, front views from 19.7°. Hip travel also separates them. |
| Pose coverage may be below 60 % if ≥ 2 s of walking has a person | People 6 m or more away are not detected at first. |
| Steady-state trimming off | It removed more good data than it helped on 4-stride walks. |

### Limits (stated wherever these results are quoted)

- Healthy adults (mostly 20–35 years old), a lab, good light, 25 fps. **No older adults, no stroke, not the owner's corridor, not the ESP32 camera.**
- Stance % is underestimated, by about 4 points from the side and 5–10 points walking away. Fewer than half of front walks are within ±10 %, so it is a coarse value.
- Front step width does not reach 80 % and is labelled as failing the reference check.
- The reference itself is Zeni et al. 2008 on markers, not force plates. A velocity-threshold method (Ghoussayni et al. 2004) disagreed by about 200 ms, because it marks foot-flat; it was not used.
- 23 Oct 2026, **after** the test run: in the front view the head no longer has to be inside the picture for a frame to be used, only the shoulders, hips and ankles. Leg visibility is now judged on the frames that are used. Walking towards a camera, the head leaves the top of the picture first. This was found on the owner's computer-camera walks, where one walk went from 2 to 4 cycles. GPJATK dev and test were re-run and the results were identical, because in the lab the head stays in view. The test set has now been used twice, so its result is reported as unchanged, not as a new independent check.
- 25 Oct 2026, **after** the test run, found on the owner's living-room webcam videos (10 walks, 15 fps, shiny floor), where 2 of 10 gave no result:
  - **Pose retry on missed frames** (`PoseSettings.retry_missed_with_crop`): when MediaPipe finds nobody in a frame although the person was seen within 0.35 s, the frame is tried once more on a square crop around them. Frames that already have a pose are never changed. On the owner's walks MediaPipe had lost a clearly visible walker for 3–4 frames at a time; the crop found all of them.
  - **View decision bridges pose drop-outs up to 0.3 s** (`front_bridge_gap_s`), so a few lost frames no longer cut one walk into stretches shorter than 1 s. Measurements still use only frames with a pose. A median filter on the body size was also tried and dropped: it cut two GPJATK dev walks that were exactly 1 s long.
  - All GPJATK videos were re-run through MediaPipe with the retry (`pose_cache_retry`). Dev: no walk got worse; front-away coverage 0.96 → 0.98 (one walk gained, cadence 97.6 vs mocap 97.3). Test: no walk got worse; front-away coverage 0.90 → 0.92 (one walk gained, cadence 90.7 vs 96.3, but left stance 36 % vs 70 %, so front-away left-stance accuracy 0.876 → 0.866). Every metric that passed still passes. The test set has now been used three times, so its result is reported as unchanged, not as a new independent check.
  - Dev side right-stance coverage is 0.798 (75/94) both before and after this change, just under 0.80; it was already so in the 23 Oct dev run.
- 26 Oct 2026, front view, GPJATK **dev set only** (crop-retry poses):
  - **Kept: front strides carry a stance %.** Each stride gets the stance % of the whole still-foot stance of the same foot that starts within 0.3 s of it, so front walks can be pooled per day like side walks. Published metrics are identical to before (all dev rows unchanged). Front strides with a stance %: 207/253 (before 0/253); per-side mean of these vs mocap: accuracy 0.888 (153 walk-sides).
  - **Rejected: left/right from image position** (facing the camera the left foot is on the image's right). MediaPipe's own labels already put the left ankle on the expected side in 97 % (towards) and 100 % (away) of frames (medians), so relabelling only added noise: stance accuracy fell (towards left 0.938 → 0.908) and walks with a stance symmetry ratio fell from 39 to 30.
  - **Rejected: a higher still-foot threshold for walking away** (to remove the −9 point stance bias). 0.6 / 0.7 / 0.8 raised away stance accuracy to 0.90 / 0.92 / 0.92 but cut coverage from 0.98 to 0.85 / 0.64 / 0.34 and walks with a symmetry ratio from 39 to 26 / 21 / 17. Coverage matters more here, and 0.857 already passes.
  - **Where front stances are lost** (dev, per walk): the reference has 5.8 whole stances; the engine finds 3.7–4.2 whole ones and 2.7–3.1 cut by the start or end of a usable stretch. The loss is the length of the usable stretches, which an algorithm cannot recover; longer recordings can.
- 26 Oct 2026, **older-adult cadence over-count** (Toronto: engine 12–20 % above Xsens for 4 of 11 people). The Toronto data was used for development from here on, so its numbers below are not an independent check.
  - **Ruled out**: the video time base (round trips match Xsens: e.g. 25.7 vs 26.5 s); the Xsens time base (the timecode confirms 100 Hz); missed Xsens steps (an autocorrelation of the raw Xsens foot positions gives the same cadence as its Zeni events, e.g. 98.1 vs 98.4).
  - **Found**: (1) turns made in front of the camera are not cut by the shoulder-width turn test, and their short pivot steps count as walking; (2) far, small walkers make MediaPipe's ankles jitter, which puts false extrema into the ankle-distance signal (steps of 0.1–0.25 s). The engine's three video estimates still agree with each other (e.g. 117–119 for the worst person) while both Xsens estimates say 98, so part of the gap is not explained.
  - **Tried** (settings in `GaitSettings`, all **off**): ankle low-pass 4 Hz + strict max/min alternation of the extrema (Toronto 0.913 → 0.931, dev front cadence not worse: towards 0.972 → 0.974, coverage 0.83 → 0.87) and leaving out ±1.5 s around towards/away reversals (Toronto 0.941). On the GPJATK **test** set (4th use) the first gave towards cadence 0.951 → 0.971 but coverage 0.87 → 0.82 and right-stance coverage **0.77 (below 80 %)**: three very short walks (2–3 cycles) lost a cycle. The reversal cut made 2 of the owner's 10 short walks lose their result. At 15 fps (dev) old and new were the same (both already below 80 % stance coverage walking towards).
  - **Decision**: not adopted; defaults unchanged, so every result above still stands. To re-test on longer corridor recordings (the 45 s firmware plan), where short walks no longer lose their only cycles.

## ESP32 frame rate (written 4 Nov 2026, before the change was run)

The product camera records at about 11–13 fps (owner's board, 2–4 Nov 2026). Engine 0.3.9 on the GPJATK **development** split at 12 fps: accuracy holds (front cadence 0.968–0.969, side 0.962), but front-towards timing coverage falls to **0.79** (25 fps: 0.83) and side right-stance coverage to 0.76. Of 47 towards walks, 10 have no timing at 12 fps; 5 are `unsupported_view`, 3 of which pass at 25 fps: their front walking stretches measure 1.25–1.92 s at 12 fps against `min_front_walk_s` = 2.0 s (an engineering value, never validated).

Change tried on the development split only: `min_front_walk_s` (and `min_posed_s`, set equal) 2.0 -> 1.5 s, at 25 and 12 fps. Kept only if front coverage rises at 12 fps and no front or side timing accuracy drops by more than 0.005 at either frame rate; then the test split is run once at 25 fps (13th use) and once at 12 fps (first use of 12 fps).

- 4 Nov 2026, result: at 25 fps front-towards coverage 0.83 -> 0.87 (cadence 0.976 -> 0.974); **at 12 fps nothing changed** (0.79). By the rule written above, **not kept**: the walks it was meant for still give no timing at 12 fps. Two still fail the view decision (stretches 1.25 s), three pass it but have only 3–4 cycles and the cadence cross-check rejects them (independent methods 10–40 % apart). The cross-check is doing its job: with 3–4 cycles at 12 fps the value is not reliable. **Finding for the system**: at the ESP32's ~12 fps, a straight walk needs more than about 2.5 s in view to be measured; GPJATK's walkway is near that limit. A longer straight path in the home, or a higher frame rate, is what helps, not a looser threshold.
- 8 Nov 2026, walking-away stance correction considered and **not built**. In the lab (GPJATK dev) front stance is about -1.4 points walking towards the camera and about -9 walking away (a gap of about 7.5). On the owner's home front walks (cached poses, engine 0.3.13) stance is 70.8 % towards (130 strides) and 67.1 % away (128): a gap of only **3.8**. A lab-derived +9 for away strides would put home away strides near 76 %, above towards, and raise the home values that already cause false flags. The lab bias does not carry over to the home camera, so no correction is applied; finding the home bias would need a reference (e.g. an insole or a side camera at the same time).

## Experiment: MediaPipe 3D world landmarks for front-view contacts and stance (written 8 Nov 2026, before it is run)

Why: from one frontal camera, Azhand et al. 2021 found gait parameters highly valid when the 2D skeleton is first lifted to 3D, and mixed when only 2D is used (depth is what a frontal view lacks). MediaPipe's pose landmarker already returns 3D "world" landmarks (metres, hip-centred; Apache-2.0); the engine has used only the 2D image landmarks. Method tried: Zeni's rule (heel strike at the most anterior heel position relative to the pelvis, toe off at the most posterior; Zeni et al. 2008, the method the side view uses through myogait) applied to the world landmarks, the anterior axis being the depth axis for a walk towards or away from the camera.

Data: GPJATK **development** front walks only (cameras c2 and c4), poses re-run with the world landmarks kept (the test split is not touched). Reference: the motion-capture contacts in the evaluation results.

Reported against the current front method on the same walks: stance % error (left, right), step-time and stride-time error, contact F1 (within 0.1 s), coverage. Reading, fixed now: the 3D method is worth building into the engine (behind a setting, then checked on the test split once and on the home walks) only if, on the development front walks, its stance % error is at least **2 points lower** than the current method's, its step-time error is not higher, and its coverage is at least the current method's minus 0.05. Otherwise it is reported and not built.
- 8 Nov 2026, result (`training/evaluation/cache_world.py`, `world_zeni_check.py`; 94 GPJATK development front videos re-run with world landmarks kept, 92 with a stance reference). Current front method: coverage 0.88, stance error 7.61 points, step-time error 0.018 s. **3D world-landmark Zeni: coverage 0.33, stance error 7.04 points (only 0.57 lower), step-time error 0.059 s (three times higher), heel-strike F1 0.47 (precision 0.39)**. It fails all three parts of the reading fixed above and is **not built**. Why, from the landmarks: walking away, the heel's depth relative to the pelvis peaks at the true heel strikes as Zeni's rule expects; walking towards the camera it does not (values at true heel strikes spread over the whole range, and some early frames put the heel above the hip), so MediaPipe's depth estimate along the camera axis, the one axis a front view lacks, is too weak to time contacts. Azhand et al. lifted to 3D with their own trained model; MediaPipe's world landmarks are not a substitute. The engine keeps the option to store world landmarks (`keep_world_landmarks`, off).
