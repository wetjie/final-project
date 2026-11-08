# Home personal baseline: protocol (fixed 28 Oct 2026, before any of its data was recorded)

## Why

- The gait model (`gait_rf_v2`) compares a day's walking with healthy and post-stroke people **walking in a lab**. At home that comparison is biased.
  - In daily life, walking bouts of ≤ 10 s show about 20 times the lab step-time asymmetry in healthy older adults: 0.164 s vs 0.007 s. Only bouts over 2 minutes approach the lab value (Del Din et al. 2016, *J NeuroEng Rehabil* 13:46).
  - Lab gait does not tell what a person's daily-life gait is like (Hillel et al. 2019, *Eur Rev Aging Phys Act* 16:6).
- Our own data agrees. The owner's first real home day (25 Oct, living room) was flagged on both views (`docs/m4-daily-protocol.md`, "First real walks").
- Filtering the strides did not fix it ("Steady strides at home", Results), because the short walks themselves are the cause.
- Comparing a person with **their own** home walks removes the setting from the comparison: same home, same path, same camera, similar walk length. In-home depth-camera monitoring that tracked each person against their own recent walks found that a 7-day change was linked to later falls (Phillips et al. 2017, *Gerontology* 63(4); 23 people, preliminary).
- The personal baseline (M8, `docs/m8-protocol.md`) already does this for cadence. This protocol tests extending it to the timing patterns the gait model uses.

## What would change (only if the test below passes)

1. **Baseline-change alert for `step_time_symmetry_ratio`.** It comes from the final day values, per view, as in M8.
   - Only an **increase** counts, since more asymmetry is the concern.
   - It is used on a day only when it is `reliable` by the existing rule (`backend/app/daily.py`): from 10 strides.
   - Stance- and swing-time symmetry and stride-time CV are shown against the baseline as information and never alert. In the front-view pilot (below) they were noisier in normal walking than the ankle weight changed them.
2. **Rule** (statistical process control, not a medical threshold). Mean and SD are computed over the baseline days, as in M8: the 28 days before today, with at least 7 days. A metric is **changed** when either of these holds:
   - today > mean + 3 SD (Western Electric rule 1);
   - today and one of the 2 days before it are > mean + 2 SD (Western Electric rule 5).

   One `gait_change` alert per person, view and day, naming the metrics. The wording is as M8: a change from the person's usual walking, never a diagnosis, with the FAST advice.
3. **The cadence rule is unchanged.**
4. **The gait model's flag at home (owner's decision, recommended)**. The flag stays on the day view as information, but `gait_pattern_flag` and `gait_pattern_flag_repeated` stop sending alerts until the model passes a check on home data. Reason: its bias at home is systematic, so it would flag the same healthy person day after day, and the repeated rule cannot remove that.

## Test

**Who and where**: the owner (healthy adult) at home.
- Computer camera on a fixed spot at one end of a straight path of at least 4 m, at about chest height, looking **along the path (front view)**, as the corridor camera will be installed. The owner walks towards the camera and away from it. Front values are experimental (`gait_engine/frontal.py`, `FRONT_NOTE`); they are used because this is the real installation.
- Same spot, path, shoes and lighting every day.
- Videos keep their filming time. They are uploaded with `captured_at` to a test profile with no age.

**Each day**: 3–4 recordings in the gait viewer (computer-camera mode, uploads to the backend, recordings kept). Each recording is exactly 3 round trips: towards the camera, turn, away, turn. The day must have ≥ 20 kept front-view strides; a day with fewer is reported as not usable, and one more day is recorded.

**Recording rules** (from the pilot):
- no chair or other person-like object in the picture: the pose model locked onto a chair in the first frames of the failed pilot recordings;
- turn about 1 m before the camera, so the head stays in the picture;
- walk straight along the path, not diagonally;
- be in the picture before pressing Start, and press Start once per recording (overlapping recordings count the same walking twice).

**Phase A, normal walking, 14 usable days.**
- Days 1–7 build the baseline and are not scored.
- Days 8–14 are the **false-alarm test**: each day is scored against its preceding days, as the system would.

**Phase B, simulated impairment, 3 usable days, right after phase A.**
- An ankle weight of 1–2 kg on the **right** ankle only, the same weight every day. This is a known way to make a healthy person walk asymmetrically (e.g. Senden & Heyligers 2011, with a knee brace).
- The owner walks carefully and stops if anything hurts.
- Each day is scored against its preceding days as the system would, so a phase-B day also sees the earlier phase-B days in its baseline. This is the real behaviour: a lasting change slowly enters the baseline.

**Also reported** (they do not decide):
- each metric's distance from the baseline in SDs on every scored day;
- cadence;
- the gait model's day outcome.

## Pass rule

- **False alarms**: at most 1 of the 7 phase-A scored days changed (specificity ≥ 0.86).
- **Detection**: at least 2 of the 3 phase-B days changed through `step_time_symmetry_ratio` (sensitivity ≥ 0.67).

If both pass, items 1–3 are switched on as experimental. Item 4 is the owner's decision (with the supervisor) either way. The alternative to item 4 is to send `gait_pattern_flag` only when the same day also has a baseline change. If either fails, nothing is switched on, and the result is reported.

## Known limits

- One healthy young adult, wearing a weight, is **not** a person after a stroke. A pass shows that the rule notices a clear asymmetry change without crying wolf for this person at this home. It does not show stroke detection.
- 7 baseline days give a rough SD, so the first weeks may alert more or less than later ones.
- A slow decline moves the baseline with it and may never alert (as M8).
- The system starts this rule only after 7 usable days per view.
- Computer camera at about 15 fps, not the ESP32. The ESP32 result is still open (hardware).
- Front view only. Its stance % is coarse and its symmetry and CV were "not evaluable" against motion capture (`docs/accuracy-protocol.md`). So a phase-B failure cannot tell a weak rule from a weak front measurement. Side view is not tested.

## Measurement check against motion capture (28 Oct 2026, before any test recording; does not change the rule)

GPJATK **development** walks (`training/evaluation/results/dev_retry.json`; healthy adults, lab, 25 fps). Each person's walks of one view were pooled, like one day, and step-time asymmetry from the engine's foot strikes was compared with the motion-capture strikes:

| View | People | Steps per person | Ratio error (MAE) | Bias | Left/right direction agrees (r) |
| --- | --- | --- | --- | --- | --- |
| Front, towards and away together | 16 | 8–58 | 0.083 | +0.071 | 0.19 |
| Front, towards only | 10 | | 0.140 | +0.136 | −0.28 |
| Front, away only | 16 | | 0.145 | +0.140 | 0.20 |
| Side | 16 | | 0.043 | +0.019 | 0.30 |

- Per walk, the engine's left-minus-right step difference was off by 128 ms on average (front), while the true difference had a median of only 25 ms.
- **The front view adds about 0.08–0.14 of spurious asymmetry and does not get the side right.** The error is about the size of the pilot's ankle-weight change (+0.10), so that change may be partly noise.
- At home, this noise enters the day-to-day SD of the baseline. A change must then be large, roughly 3 × that SD, to alert. Phase B may therefore fail even though the rule works as designed. The result will be reported either way.
- Healthy people have little true asymmetry (mocap 1.01–1.10), so the correlations above say little; the MAE and bias are what matter.

## Pilot (28 Oct 2026, development data, not part of the test)

One session, camera fixed, front view. Normal walking first, then a 1–2 kg weight on the right ankle. Videos kept in `backend/instance/kept_videos/viewer_2026-10-28_3aaic3by` (git-ignored). Profile "Front pilot 28 Oct".

- **Passed quality**: 9 normal recordings (106 strides; two pairs overlapped in time, the shorter of each pair was left out) and 6 weighted recordings (161 strides). 4 weighted recordings failed (`body_not_in_frame`, `unsupported_view`). Drawn skeletons show the pose on the chair at the start and the head out of the picture near the camera.
- **Day-pooled values, normal → weighted**:

  | Metric | Normal | Weighted |
  | --- | --- | --- |
  | `step_time_symmetry_ratio` | 1.03 | **1.13** (expected direction) |
  | `stance_time_symmetry_ratio` | 1.23 | 1.10 |
  | `swing_time_symmetry_ratio` | 1.29 | 1.15 |
  | `stride_time_variability` | 18 % | 11 % |
  | cadence (steps/min) | 92 | 96 |

- Only step-time asymmetry moved as expected. Step time needs only foot strikes; stance and swing also need toe-off, which the front view sees poorly.
- The weighted recordings were longer and steadier than the normal ones, so this is not a clean comparison.
- **This is why the alert metric was narrowed to `step_time_symmetry_ratio`, a choice made after seeing these data and reported as such.**

## Changes to this protocol

- 28 Oct 2026, before any recording: owner's decision, **front view instead of side view**, because the corridor camera will look along the corridor. The camera is set up and the limits changed as above; nothing else changed.
- 28 Oct 2026, after the pilot and before any test recording: alert metric narrowed to `step_time_symmetry_ratio`; recording rules added (see Pilot); option of combining the model flag with a baseline change added to item 4.
- 29 Oct 2026: **asymmetry alert dropped** for the front view, as `docs/livegait-protocol.md` fixed in advance. Its question 1 failed (AUC 0.625 < 0.70), and engine stance asymmetry did not follow the IMU reference (ρ about 0). `BASELINE_ASYMMETRY_ALERT` stays off; this home test is not run. The sway alert test (`docs/sway-alert-protocol.md`) is unaffected.
- 6 Nov 2026, why the 25 Oct living-room day was flagged (owner's question; kept copies of 6 of its 10 walks, engine 0.3.11, `scratchpad` checks, no database change). (1) **Short walks in a small room**: front strides 1.07-1.53 s; the first and last stride of each straight run are the speeding-up and slowing-down ones (e.g. 1.07 s at the start of `1bdfb1aa`). Front stride-time CV 8.5 % over all strides, **5.2 %** over the middle strides of each run, against a lab healthy typical 2.09 %. (2) **Detection errors in a side walk**: `9382ea08` has strides of 0.79 and 0.86 s at 7.0-7.5 s between strides of 1.05-1.25 s, while the hip moves steadily across the picture with no turn (an extra contact found near 7.5 s), and a pose jump at 8.7 s; side CV stays 15.7 % without the run ends. (3) **Asymmetry from very few stances**: a whole stance was seen on only 4 of 16 front strides and 6 of 19 side strides, so the stance- and step-time ratios (1.12-1.19) rest on one to three strides per side. (4) The model learned from steady 12 m lab walks, and in daily life short bouts show far more asymmetry (Del Din et al. 2016). None of these is a change in the owner's walking; they are the reasons the model's flags do not alert at home (`MODEL_FLAG_ALERTS=off`).
- Steady strides for the day's model input, written 7 Nov 2026 before it was run (owner's choice after the literature search). Common practice leaves out the speeding-up and slowing-down at the ends of a walk: the first and last 2-3 steps (or about 2-2.5 m), and at least six consecutive steady strides are suggested for variability. Change, tried on the stored strides only: a "run" is a sequence of strides whose starts are at most `max_step_s` (1.0 s) apart; the first 2 and the last 2 strides of every run (they hold its first and last two steps) are left out before the day's features are pooled; nothing else changes (same model, threshold, at least 10 strides). Reported for every stored real day and view (all profiles): outcome, score and strides, without and with the change. Reading, fixed now: the change is worth building only if, on the owner's healthy days (sway-test profile 29 Oct-5 Nov, living-room profile 25 Oct, corridor and webcam tests), no day that was not flagged becomes flagged, at least one flagged day becomes not flagged, and the days left with fewer than 10 strides (`not_assessed`) are counted and reported. The ankle-weight day (28 Oct pilot) is reported only: one healthy adult with a weight is not a stroke test.
- 7 Nov 2026, result (`training/evaluation/steady_day_check.py`, log `_steady_day_check.log`; the baseline reproduces every stored day result, e.g. 29 Oct 0.305, 2 Nov 0.203, 25 Oct 0.493 / 0.365): with steady strides only, **2 Nov goes from no flag (0.203) to flagged (0.45)**, 1 Nov stays unflagged (0.169 -> 0.22), the 28 Oct ankle-weight pilot stays flagged (0.322 -> 0.43), and **6 of 9 days become `not_assessed`** (29 Oct, 31 Oct, 25 Oct front and side, both 5 Nov days). No flagged healthy day becomes unflagged; they only become unassessable. **Fails** the rule above; not built. Why: the home walks are too short for the practice. Of 252 straight runs in the stored real walks, 158 have 4 strides or fewer (nothing left after 2 + 2) and only **10 have 10 strides or more** (six steady strides after trimming); the few strides left make the asymmetry ratios noisier, not cleaner. The literature's "about 8 m of path for six steady steps" (older adults) does not fit these rooms; only longer paths or many more walks per day could.
- 8 Nov 2026, stance at home (owner: improve stance). Checks first: (a) GPJATK development at 25, 20, 15 and 12 fps: the front-view stance bias is about -1.6 to +1.7 points walking towards the camera and about -8 to -9 walking away, at every frame rate, so the engine does **not** read stance too high and frame rate is not the cause; (b) healthy adults in SM at 0.8-1.2 m/s (cadence about 101) have stance about 64-66 %, so the owner's home 65-71 % at cadence 97-100 is only 0-5 points above healthy at the same pace (the model explanation's "typical 62.4" pools all speeds); (c) the owner's per-day left/right stance difference **changes side** between days (31 Oct right +9, 2 Nov right +5, 7 Nov left +7) with 4-21 stances per side: noise from few stances, not an asymmetry.
- Seventeenth change, written 8 Nov 2026 before it was run: for the day's model input, the stance-based features (stance % high/low, stance- and swing-time symmetry) are computed from the stances of the **last 7 local days** of the same person and view (the day's own strides for every other feature), **median per side**, and only when each side has at least **20** stances; otherwise as today. Why these numbers: a week of home walks (the Toronto dementia-unit study pooled two weeks of walks per person) and 20 stances per side, about twice what a lab participant in the training data has. Checked on the stored days only (no code change yet): on the owner's healthy days the left/right stance difference must stop changing side and the number of model-flagged days must not rise; the 28 Oct ankle-weight pilot is reported. If it passes, it is built behind a setting, off, and checked again on new days.
- 8 Nov 2026, seventeenth change checked on the stored days (`training/evaluation/stance_window_check.py`, log `_stance_window.log`). Model flags on the owner's healthy days: **7 Nov flagged 0.419 -> no flag 0.277**; 31 Oct, 1 Nov and 2 Nov stay unflagged (0.28 -> 0.23, 0.17 -> 0.24, 0.20 -> 0.17); 29 Oct (first day, 14 left stances) and 25 Oct (3-7 per side) have too few stances in their week and stay as they were (flagged); no day becomes flagged. Left/right stance difference (right minus left): one day at a time +8.7, +0.2, +4.7, +3.2, -7.2 points (31 Oct, 1, 2, 5, 7 Nov); pooled over 7 days +1.7, +2.9, +3.2, +5.0, -0.6: the swings shrink from up to 9 points to at most 5, but 7 Nov still changes side by 0.6 points, so the first criterion as written ("must stop changing side") is **not met to the letter**. The 28 Oct ankle-weight pilot stays flagged (0.322 -> 0.46). The stance-time ratio over 7 days stays 1.08-1.16 on most days (healthy about 1.01). Not built yet: the owner decides whether a 0.6-point change of side counts, and any revised criterion must be judged on days recorded after it is written.
- 8 Nov 2026, owner's decision: build the seventeenth change behind a setting (`DAY_STANCE_WINDOW_DAYS`, 0 = off; 7 when on; at least 20 stances per side) and judge it on **new days only**. Check, written before any new day is recorded: on at least 3 new normal days of the owner's sway-test profile, recorded with the setting's effect computed alongside (the day's stored result stays the one without it until it passes), (a) the model flags no more of those days with the setting than without it, and (b) every day's 7-day left/right stance difference stays within 5 points (the largest seen on the stored days). Both must hold; if either fails, it stays off.
- 8 Nov 2026, what pooling does to stance accuracy, against motion capture (GPJATK development, engine 0.3.12 poses as in `dev_mixbase.json`; each person's walks of one view pooled by median, the idea of the seventeenth change): **front** one walk: stance error 7.5 points (accuracy about 0.88), left/right difference error 6.5 points (83 walks); pooled per person (2-14 walks): 5.2 points (about 0.92), difference error **3.3** (16 people). **Side** one walk: 4.4 points (about 0.93), difference error 4.2; pooled (2-8 walks): 3.7 points (about 0.94), difference error **1.9**. Pooling halves the left/right difference error in both views; it cannot remove the front view's walking-away bias (about -9 points), which is why the stance level stays less accurate than the side view. Accuracy here = 1 - mean absolute error / 62 (a typical stance %), for reading only.
- 8 Nov 2026, seventeenth change extended, written before the code: GPJATK development shows pooling a person's walks also halves the **step-time asymmetry** error (rebuilt from contact events: front 0.195 per walk -> 0.087 pooled, side 0.107 -> 0.044; healthy ratio about 1.02). So the 7-day window (`DAY_STANCE_WINDOW_DAYS`, still off) also gives the day's step-time symmetry ratio: steps taken within each walk of the window (as today), **median per side**, at least 20 steps per side; otherwise the day's own value stays. The check on new days written above is unchanged and judges both together. Cadence, stride and step time and stride-time variability stay from the day itself.
- 8 Nov 2026, extended window on the stored days (computed alongside, setting still off): 31 Oct 0.28 -> 0.216, 1 Nov 0.169 -> 0.237, 2 Nov 0.203 -> 0.159 (all unflagged), **7 Nov 0.419 flagged -> 0.312 flagged** (stance only: 0.277 unflagged). On 7 Nov the day's own step-time ratio was 1.002 (a lucky near-perfect value from few steps); the 7-day value is 1.016, close to the healthy typical 1.02, yet the score rises across the threshold: the day sits near the model's threshold because of other inputs (stride-time variability 4.4 %, stance 70-71 %). The pooled value is the more accurate one by the GPJATK check, so it is kept in the window; whether the window as a whole passes is decided on the new days as written.
