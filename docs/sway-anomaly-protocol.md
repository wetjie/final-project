# Personal sway anomaly detector (written 4 Nov 2026, before anything was run)

## Why

The per-stride sway rule (`docs/sway-alert-protocol.md`) failed its home test on 4 Nov 2026: 3 of 10 sway walks detected (weaving 3/5, lurch 0/5), 0 false alarms in 26 normal walks. Diagnosis: a one-stride lurch cannot pass a second-highest-stride rule; 3 walks had no strides at all (weaving broke the foot-strike timing), so a stride-based measure saw nothing. The owner asked for autonomous iteration with "AI assistance".

## Method (no stride detection, no sway walks used to build or tune it)

- Input: the cached poses of the owner's home recordings (`training/evaluation/cache_home_poses.py`), front view only.
- Usable frames: a pose with shoulders, hips and ankles in the picture (`FRONT_FRAME_LANDMARKS`), not turning (`views.turning_mask`), and more than 1.0 s from a reversal (`frontal.reversal_times`, as the frozen sway rule). Each landmark coordinate is median-filtered over 5 frames first (a single wrong pose frame must not look like a lurch).
- Windows of 1.0 s, every 0.25 s, with at least 70 % usable frames. All lengths in torso lengths (shoulder-midpoint to hip-midpoint) of that frame. Four features per window:
  1. sideways hip range: peak-to-peak of the hip-midpoint x after removing a straight line (walking towards the camera drifts slowly);
  2. trunk lean: largest |shoulder-midpoint x - hip-midpoint x| minus the walk's median of it;
  3. foot spread: largest sideways gap between the ankles;
  4. sideways hip speed: largest |d(hip x)/dt| after a 4 Hz low-pass filter.
- Personal model ("AI" part, one-class, unsupervised): for each feature, the median and MAD over all windows of the baseline walks. Window score = the largest robust z, (x - median) / (1.4826 x MAD), over the four features (only upward deviations count).
- Walk score: the highest score that holds for 3 windows in a row (0.5 s), so a short glitch does not decide.
- Walk flagged when its score exceeds **z = 5** (fixed before running; not tuned on any sway walk).

## Evaluation

1. **False alarms, leave one day out**: for each of the 5 normal test days, the baseline is the counted normal walks of the other 4 days; every counted normal walk of the held-out day is scored. Pass: at most 1 false alarm in the 50 counted normal walks, and every walk with usable windows gets a score.
2. The 10 sway walks of 4 Nov were already seen and diagnosed, so they are **reported only** (baseline: all 50 normal walks), never used to choose anything.
3. **Real test**: 10 new sway walks (5 weaving, 5 lurch), logged by order before scoring; pass = at least 8 detected, with (1) still holding. Until then nothing is switched on.

Design changes allowed before the real test: only ones decided from the normal walks (rule 1). Every change and its result is written below.

One healthy adult: a pass would show the method works for this person and room, not for older adults.

## Results

- 4 Nov 2026, iteration 1 (as written above): **fails rule 1**, 26 false alarms in 50 normal walks; normal walk scores median 5.25, top 139–239. The seen sway walks: 9 of 10 flagged, which means nothing while normal walks flag half the time. The top normal windows hold impossible values (hips 30 torso lengths sideways within 1 s, sideways speed above 100 torso lengths/s, trunk lean 1 torso length): the pose jumped (another object, or a far, tiny body), not sway.
- Iteration 2, written before it was run, decided from the normal walks only:
  1. usable frames must also be near enough: torso at least `front_min_torso_fraction` x height or `front_min_torso_px` (the measurement's own floor);
  2. a frame whose hip midpoint moved more than 0.5 torso lengths sideways since the previous posed frame is a pose jump and is not usable (0.5 torso lengths in one frame at 15 fps is above 4 m/s);
  3. the fixed z = 5 is replaced by a threshold from the baseline itself: the highest walk score among the baseline walks, each scored against the same baseline model.
- 4 Nov 2026, iteration 2: rule 1 passes (1 false alarm), but the thresholds are 61–68 because a few normal walks still score 47–70 with impossible values (sideways hip speed ~50 torso lengths/s). Cause found in the code: hip speed was computed on a signal interpolated across gaps (turns, unusable frames), and a window could hold frames from both sides of a gap. With thresholds that high, none of the seen sway walks (scores 5–20) would flag.
- Iteration 3, written before it was run, decided from the normal walks only: features come only from continuous runs of usable frames (no gap above 0.2 s); a window must lie inside one run; hip speed is filtered per run, never across a gap.
- 4 Nov 2026, iteration 3: 1 false alarm, thresholds 54–67, normal top scores 48–60; seen sway walks 0 of 10. Frames of the top normal windows were looked at: (a) close to the camera the head and chest leave the picture and MediaPipe folds the skeleton onto one leg (tiny torso, huge lean); (b) far away, the small body's pose jitter is magnified. Both are pose errors, not sway.
- Iteration 4, written before it was run, decided from those normal walks only: a frame is usable only if (1) its torso is at least 0.35 x the mean hip-to-ankle length (the body's own proportion is about 0.6, Winter 2009; a folded skeleton is far below) and (2) shoulders and hips have MediaPipe visibility of at least 0.5.
- 4 Nov 2026, iteration 4: 1 false alarm, thresholds 28–47; normal top scores 50, 33, 27. Looked at: `fd761dde` (1 Nov evening) is the pose locked on a bag after the person left the picture; `558a3b22` is a **bug in iteration 1–4**: the hip feature divided the hip's absolute image x (~500 px) by the torso, so walking towards the camera (torso 77 -> 96 px) changed it by more than a torso length with no sideways movement at all.
- Iteration 5, written before it was run: sideways hip range = peak-to-peak of the detrended hip x in **pixels** divided by the window's median torso; sideways hip speed = |d(hip x in pixels)/dt| divided by that frame's torso; trunk lean and foot spread were already differences, so they stay. Nothing else changes.
- 4 Nov 2026, iteration 5: `558a3b22` fixed (normal median score 4.05 -> 3.00), but `f4023f10` now scores 132: in its first second the pose sits on another object (x ~780 px), then jumps 300 px to the person; the jump check dropped only the one frame, and the stretches on both sides stayed one run.
- Iteration 6, written before it was run: a pose jump (iteration 2's 0.5 torso lengths) also **ends the continuous run**, so no window or filtered speed joins frames from both sides of a jump.
- 4 Nov 2026, iteration 6: the start-of-recording jump is gone; 4 false alarms, all on the 1 Nov evening (the other room), all at the end of a recording: after the person left the picture the pose stayed on a bag and drifted slowly (no jump), with ankles 1.5–1.7 torso lengths apart.
- Iteration 7, written before it was run: a frame is usable only inside the view decision's front walking stretches (`views.front_segments`: the body size changes steadily, i.e. someone is walking towards or away from the camera). A pose on a still object has no such trend. Same rule the rest of the front-view system uses.
- 4 Nov 2026, iteration 7: **rule 1 passes**: 1 false alarm in 50 normal walks (leave one day out; `deb6cbeb`, 1 Nov, 9.1 vs 5.77), every normal walk scored, normal median 2.13, thresholds 5.8–9.4 per held-out day, 8.96 with all 50. Seen sway walks (report only, not a test): 7 of 10 flagged, weaving 5/5 (10.0–25.4), lurch 2/5 (15.5, 9.0; the other three 2.9–4.8).
- **Frozen at iteration 7** (sway_anomaly.py sha256 starts 2901fa7c34a532bb). All seven iterations were decided from normal walks only. Any further change would be steered by the seen sway walks, so none is made before the real test (rule 3: 10 new sway walks, 5 weaving and 5 lurch, logged by order, plus normal walks the same day to check false alarms on a new day). Nothing is wired into the backend until that test passes. Code: `training/evaluation/sway_anomaly.py`.

## Real test (rule 3), 5 Nov 2026

- Recorded 18:47–19:00 MYT in the same room: 5 normal walks, then 5 weaving, then 5 lurch, logged by order before scoring (`sway_round2` in the log; backup `sway_home_log.before-5nov.json`). Two same-second duplicates excluded as before (`ab3746cd`, `a220e6d4`, the longer of each pair). Normal walk `c65fe262` failed quality at 9.1 fps (frame rates today 9.1–17.7 fps, lower than earlier days' 12.5–29.6).
- Frozen script checked before running: sha256 starts `2901fa7c34a532bb` (unchanged).
- **False alarms (leave one day out, 55 normal walks over 6 days): 1** (`deb6cbeb`, 1 Nov, 8.56 vs 5.96), allowed 1. Today's 5 normal walks score 1.69–4.23 against a threshold of 8.96.
- **New sway walks (threshold 8.42 from all 55 normal walks): 8 of 10 flagged**: weaving 5/5 (13.6–22.5), lurch 3/5 (12.2, 13.1, 12.9; missed `6c62db80` 7.51 and `9d988da6` 5.72).
- **Passes rule 3** (at least 8 of 10, at most 1 false alarm). Limits: one healthy adult acting sway in one room, 10 sway walks; lurch detection 3/5 (6/10 over both rounds) is the weak part. Not yet wired into the backend: that is a separate step (backend scoring, a per-person baseline of at least 20 walks, the alert text, and keeping `SWAY_ALERT` off until the owner and supervisor agree).

## Wiring into the backend (written 6 Nov 2026, before the code)

The frozen detector (`sway_anomaly.py`, sha256 starts `2901fa7c34a532bb`) is copied, unchanged in its logic, into the engine and the backend:

- **Engine** (`gait_engine/sway_anomaly.py`): the same per-window features (`windows`) computed on each front-view walk while its poses still exist (frames are deleted after analysis), returned in `GaitResult.sway_windows`; and the same `fit`, `threshold` and `walk_score`. The training script stays as it is (frozen).
- **Backend**: each analysis stores its windows (`gait_analyses.sway_windows`, JSON). When a front-view walk is analysed, its score is compared with the person's own baseline: their earlier front-view walks on **earlier local days** (not the same day, so an unsteady day does not raise its own threshold; the test also scored each day against other days), real and simulated kept apart, excluded walks left out, the most recent 60 walks, at least **20** walks with windows. Threshold = the highest baseline walk score, as frozen. A walk with a score above it raises `sway_change` (once per person, view and day), only when `SWAY_ALERT` is on.
- `SWAY_ALERT` stays **off** by default until the owner and the supervisor agree. The earlier peak-sway rule (`sway_limit`, failed its real test 3/10) no longer drives the alert; its stored values and functions stay for the record.
- **Check before use**: the engine port must give the same windows and scores as the frozen script on every cached walk of the real test (55 normal + 20 sway walks); the result is written here. Alert text: an unusual amount of side-to-side movement compared with the person's own walks, experimental, not a diagnosis, with the FAST advice.
- 6 Nov 2026, wiring result. Engine copy vs frozen script on the 75 cached walks of the real test (`sway_port_check.py`): identical (1793 windows, largest difference 0, threshold 8.419331 both, 15 of 20 sway walks flagged both). Profile re-analysed with engine 0.3.11 (91 recordings, windows stored). **Replay of the backend rule** (`sway_backend_replay.py`: each walk scored as the system would have scored it live, earlier-day baseline, 20-60 walks): acted sway walks **15 of 20 flagged** (weaving 10/10, lurch 5/10), the same as the frozen test. Normal walks: 38 scored, **9 flagged, all on 1 Nov**, the first day with 20 earlier-day walks: its baseline was 26 walks from only two days (29 and 31 Oct), the threshold 3.23 (the leave-one-day-out test had 5.8-9.4 from about 45 walks over five days), and the 1 Nov evening walks were filmed in the other room. From 2 Nov on (baseline three or more days) no normal walk was flagged. So 20 walks from two days in one setting are **not** enough for a live baseline, and a camera moved to another room needs a new baseline; the leave-one-day-out test could not show either, because each held-out day was scored against all other days, later ones included. `SWAY_ALERT` stays off. A change (e.g. a minimum number of baseline days, and a baseline per camera position) must be written here before it is tried, and checked on days recorded after it.

## Baseline, version 2 (written 6 Nov 2026, before the code; after the replay showed 9 false alarms on 1 Nov)

Why the replay alarmed: 1 Nov's own feature levels matched the other days (medians hip_range 0.068, trunk_lean 0.054, foot_spread 0.262, hip_speed 0.395); its threshold was the highest score among only 26 walks from two quiet days (3.23), and six of the nine were filmed in the other room (driven by foot_spread). The rule is changed in two ways, both taken from how the threshold was validated, not from the 1 Nov scores:

1. **Same size as the validated baselines.** In the real test every held-out day was scored against the other five days, 41-50 walks. The backend now scores a walk only when its baseline has walks from at least **5 different local days** and at least **40 walks** (it still uses the most recent 60, earlier days only).
2. **One camera placement.** A device gets `placed_at`, set when the family says the camera was moved (`POST /api/v1/elderly/<id>/devices/<device_id>/moved`). The baseline then holds only walks from the **same device**, captured after its latest `placed_at`; a walk from a moved camera starts a new baseline. Walks without a device (uploaded videos) form their own baseline.

Check: a replay on the existing walks is reported as a reference only (1 Nov has been seen). The test that counts is on days recorded after this rule: at least 5 normal days at one placement with no false alarm allowed beyond 1 in the scored walks, then new weaving and lurch walks (at least 8 of 10 flagged, as rule 3). `SWAY_ALERT` stays off until that test passes and the owner and supervisor agree.
- 6 Nov 2026, baseline version 2 coded (`app.alerts.sway_anomaly`: at least 40 walks from at least 5 earlier days, one device after its latest `placed_at`; `POST .../devices/<id>/moved`; migration `a7d3e9b25c14`; backend tests 136 passed). Replay on the existing walks (reference only): **nothing is scored** — the profile has only four normal days so far (29 and 31 Oct, 1 and 2 Nov; 4 Nov holds only acted walks, and 5 Nov's four normal walks are not "earlier" for themselves). So neither the 1 Nov false alarms nor the acted walks are scored under version 2; the rule can only be judged on days recorded from now on, as written above.
