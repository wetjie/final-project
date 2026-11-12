# Living room: detect however the person walks (written 5 Nov 2026, before any recording)

## Goal

The supervisor's requirement, as the owner reports it (5 Nov 2026): in a living room the system must detect the person's walking however they walk. Agreed meaning (owner, 5 Nov 2026): **detected** = the recording passes the quality check and the system publishes gait timing (at least cadence). It does not require every metric to be accurate; accuracy is covered by `docs/accuracy-protocol.md`.

## Recordings

- Profile "Living-room free-walk test (owner, from 5 Nov)" with its own camera key (viewer launch entry `gait-viewer-freewalk`), so these walks never enter the sway test or its baselines. Same height (173 cm) and camera angle (40°) as the sway profile.
- Computer camera first (the ESP32 is on hold); the same test with the ESP32 later.
- 30 recordings, 20–30 s each, walking naturally, logged by order, 5 per kind:
  1. straight towards / away from the camera (reference);
  2. diagonal, about 45° to the camera;
  3. across the room, side-on to the camera;
  4. curved, or around furniture;
  5. stop and go (walk, stand 2–3 s, walk on);
  6. chair in view, starting far from the camera (at the door).
- A recording that goes wrong (fall, wrong kind, double recording) is logged as excluded with the reason and recorded again.

## Pass

At least **24 of 30 (80 %)** detected with the engine as it is when the recordings are made. Each kind is reported on its own; a kind with fewer than 3 of 5 detected is a named weakness even if the total passes. Changes made afterwards to reach the target are written here first and then checked on **new** recordings of the failing kinds, never only on these.

## Results
- 5 Nov 2026 19:26, first free walk (`4e40b206`, 36.5 s, 20.5 fps, small room): **detected** (front view, 12 cycles, cadence 87.5 confirmed by still-foot 91.1). Measured: four front stretches (6.7–10.3, 14.4–17.6, 23.7–29.6, 31.1–35.4 s). Not measured: two stretches walked across the picture (around 2.4 and 12.2 s), because the view is decided once per recording and these were side-on; too close to the camera (19.5–21.9 s); standing and turning (rightly).

## Change 1, mixed views (written 5 Nov 2026, before it was run)

`mixed_view_strides` (off until it passes): in a recording decided as front view, stretches walked **across** the picture are found and measured with the side method, and their strides join the front strides. A side stretch: whole body in the picture, the hip midpoint moving sideways at at least 0.25 body heights per second (1 Hz low-pass), the hips side-on (hip width / femur at most sin(20°), the side view's own limit), lasting until the hip has travelled at least 0.5 body heights (the side view's own minimum). Each stretch is measured alone with the side method (myogait Zeni); cadence, stride time and step time are then taken from the median of all strides, front and side, as the front view already does. Other metrics stay from the front method. A warning names the number of side strides.

Pass rule: GPJATK development front and side timing accuracy not lower by more than 0.005 and coverage not lower; the owner's home front recordings: no recording loses strides and no cadence moves by more than 1 step/min; the free walk `4e40b206` gains strides and its side-stretch cadence is within 10 % of its front-stretch cadence (they are the same person walking the same way); the 19 pilots: no recording that passes loses its pass or strides.
- 5 Nov 2026, change 1 on `4e40b206`: three side stretches found (1.3–2.7, 5.1–6.3, 10.5–12.7 s); only the 2.2 s one gave strides (2: 1.02 and 1.27 s), the others are too short for the side method's two cycles. Strides 12 -> 14, cadence 87.5 -> 91.3. Side-stretch cadence ~105 vs front ~88 steps/min, 19 % apart: **fails** the 10 % rule. In a small room a crossing lasts 1–2 s, enough for 1–2 strides only; one recording cannot tell a method error from noise. Stays off.
- 5 Nov 2026: chair change (placement-protocol.md, eleventh change) also failed; the free-walk engine stays at 0.3.9 with mixed_view_strides off.
- 6 Nov 2026, a second mixed recording (owner pointed to it): `viewer_2026-10-26_6uj94c07/7babad51` (24 Oct living room, 18.9 s, 15 fps), found with `training/evaluation/mixed_scan.py`: front walking 4.5 s and one stretch across the picture 3.8-6.5 s. Today (mixed view off) it is measured as front: 4 strides, cadence 84.7 (confirmed by autocorrelation 86.5). With change 1 on: 6 strides; the 2 side strides are 1.22 and 1.32 s (about 94 steps/min) against front strides 1.35-1.53 s (about 84): **12 % apart**, over the 10 % rule again, in the same direction as `4e40b206` (side faster, 19 %). Two recordings agreeing in direction may be a real habit (walking across the room faster than towards the camera, which ends each stretch close to it) or a bias of one method; the owner's count on the video decides. Change 1 stays off.
- 6 Nov 2026, owner's count on `7babad51`: across the picture 3.8-6.5 s **4** foot contacts; front 7.0-10.5 s **6**. Engine: side stretch (myogait) contacts 4.35, 4.88, 5.57, 6.19 s = **4, the same**; front contacts in the window 7.46, 8.05, 8.81, 9.46, 10.20 s = **5** (one missed; no step gap near 2 steps, so the miss is at an end of the window). So both methods find the contacts the owner sees, and their steps differ in the walking itself: about 0.61 s across the room against about 0.68 s towards the camera. The 12 % difference here is the owner's walking, not a method error. Change 1's rule (side cadence within 10 % of front cadence) assumed one speed in both parts, which this recording contradicts. That rule is not changed now (it was fixed before the run); a future version must be checked against the owner's counts on each part instead, written before it runs, on new free-walk recordings.

## Change 1, version 2: checked against the owner's counts (written 6 Nov 2026, before it is run)

Why: version 1's rule compared the side-stretch cadence with the front-stretch cadence of the same recording (within 10 %), assuming one walking speed. On `7babad51` the owner's counts showed both methods find the contacts and the owner walks faster across the room than towards the camera (steps about 0.61 vs 0.68 s), so that comparison cannot tell a method error from real walking. The method stays exactly as in version 1 (`mixed_view_strides`); only the check changes. It stays off until this check passes.

Pass rule:

1. **Existing recordings, no counts needed** (can run now): with `mixed_view_strides` on, against off, on the same engine (0.3.11) and cached poses: no recording of the 110 (91 home front recordings, 19 pilots) loses strides or its pass; GPJATK development front and side timing accuracy not lower by more than 0.005 and coverage not lower. Cadence changes are reported (they may be real, as above).
2. **New recordings, owner's counts**: the living-room free-walk recordings of this protocol (30 walks, 6 kinds), recorded after this rule. For every side stretch that gives strides, and for one front stretch of the same recording, the owner counts foot contacts on a clip whose window is taken from the engine's stretch times before counting; the owner is not told the engine's count. A stretch agrees when the engine's contacts are within 1 of the count. Pass: at least **80 %** of the side stretches agree, and the front stretches agree at least as often with the change as without it.
3. The two recordings already seen (`4e40b206`, `7babad51`) are reported but do not count toward rule 2.

If rule 1 or 2 fails, `mixed_view_strides` stays off and the reason is recorded here.
- 6 Nov 2026, version 2 **rule 1 passes**: with `mixed_view_strides` on, the 110 cached recordings (91 home front recordings and 19 pilots, without and with the tiles) are unchanged (strides 1266 -> 1266 and 1396 -> 1396, none fewer; none has a side stretch long enough for strides), and GPJATK development is identical in every view and metric (`_mixbase.log` vs `_mixon.log`; front cadence 0.970, side 0.969). Rule 2 waits for the new free-walk recordings; the change stays off until then.

## Test run, 9 Nov 2026 (engine 0.3.13, computer camera, profile "Living-room free-walk test")

Recorded 01:44-02:16 MYT, logged by kind in order (`backend/instance/freewalk_log.json`, git-ignored). Kind 2: the owner walked 5 but only 3 reached the backend (the page was still waiting for an earlier analysis), so 2 more were recorded. Kind 5: `cc840aca` (40.5 s) was uploaded in the same second as the re-recorded `b0019ed0` (29.1 s), and its last 29 s match `b0019ed0` frame for frame (first frame difference 0.0): a second page was recording at the same time. `cc840aca` is excluded as a duplicate (it was also detected, so the result does not depend on the choice).

| Kind | Detected |
|---|---|
| 1 straight | 5/5 (cadence 97.8-102.7) |
| 2 diagonal | 5/5 (96.4-100.5; all decided front view) |
| 3 across, side-on | 4/5 (93.3-103.8; side view) |
| 4 curved / around furniture | 5/5 (98.1-103.9; all decided side view) |
| 5 stop and go | 5/5 (95.9-99.7) |
| 6 chair in view, from the door | 5/5 (94.8-100.2) |

**29 of 30 detected (96.7 %): passes** the 24-of-30 rule; no kind is below 3 of 5. The one miss, `2429043b` (kind 3, 27.7 s), failed quality: part of the body outside the picture in 13 % of frames, and the walk was 20 degrees off side-on (limit 20), so no supported view was found. Frame rates 13.7-29.4 fps. Rule 2 of change 1 version 2 (the owner's foot-contact counts) is not done yet; the owner will count later.

- 9 Nov 2026, owner's note after the run: the walks were **mixed** — within one recording the owner sometimes walked diagonally, sometimes across and sometimes straight. The kind is therefore the intended kind, not a pure one; the per-kind table is indicative only. The pass rule counts recordings, so 29/30 is unaffected. Share of each recording's time covered by measured strides (union of stride intervals / duration): kind 1 58 %, 2 53 %, 3 62 %, 4 60 %, 5 35 % (standing is rightly not measured), 6 61 %. Even the straight walks reach only 58 %, so turns, standing and recording ends account for much of the rest; with one view decided per recording, stretches walked in the other direction are also not measured (change 1, `mixed_view_strides`, still off).

## Change 1, version 2, rule 2: how the clips are made (written 9 Nov 2026 evening, before any clip is made or counted)

- Recordings: the 9 Nov free walks decided **front view** and passed (kinds 1, 2, 5, 6: 20 recordings; `cc840aca` excluded). Recordings decided side view are not touched by change 1. Poses are computed once from the stored uploads with engine 0.3.13 (the engine of the run).
- Side stretches: `views.side_stretches` on the recording; a stretch is counted only if the side method alone gives strides on it (as `_with_side_stretches` does). Engine count = heel strikes the side method finds in that stretch.
- Front stretch: **one per recording, fixed by rule**: the longest front stretch the front measurement used (ties: the earlier). Engine count = the front measurement's merged contacts (`events` left_hs + right_hs) inside the stretch, without the change and with it.
- Clip = the stretch's own time window, taken from the stored upload's frames, written at **half speed** for counting. Clips are numbered in a shuffled order (fixed seed) so the owner cannot tell side from front clips or which recording they come from; the engine counts go only into a key file the owner is not shown (`training/data/home/freewalk_count_key.json`, git-ignored).
- Owner counts every foot landing visible in the clip (a landing cut by the clip edge counts if the heel touches inside the clip). Agree = engine within 1 of the owner's count. Pass as written above: at least 80 % of side stretches agree, and front stretches agree at least as often with the change as without it.
- 9 Nov 2026 evening, rule 2 run (`training/evaluation/freewalk_count_clips.py`): in the 20 front-view recordings **no side stretch gives strides**. `views.side_stretches` finds one stretch in all 20 (`415e63c7`, 1.0 s, no strides); kinds 1, 5 and 6 have none. With the side-on limit loosened to 45° only for this look (not a change), the diagonal walks (kind 2) show three sideways stretches each of 2.2-4.2 s, i.e. the sideways parts of these walks are diagonal, not side-on, and the side method is not meant for them. So with `mixed_view_strides` on, all 20 recordings are identical to off (same strides, same front contacts). **Rule 2 cannot be judged** (no side stretch to count), and change 1 has no effect on any of these walks: it **stays off**. The owner's counts are not needed for change 1. The 20 front-stretch clips were made (`backend/instance/count_clips`, key in `training/data/home/freewalk_count_key.json`); counting them would only check front-view contact accuracy on free walks, which is optional.

## Change 2, legs hidden by furniture (written 9 Nov 2026 evening, before it is built or run)

Why: MediaPipe does not report a hidden leg as missing; it guesses its position and the guess enters the measurement. Looking at the 9 Nov free walks (exploration, `scratchpad` only): when the owner walks behind the coffee table, the mean visibility of **both** legs (knee, ankle, heel, toe) falls to 0.00-0.04 and the drawn feet sit on the table top; in the five around-furniture walks (kind 4) 10-15 % of frames are like this, and 3-9 published strides per walk overlap them (one stride 1.85 s against about 1.2 s normally). When only the far leg is hidden by the near one (side view), that leg is 0.1-0.4 but the other stays 0.5-0.8.

Change (`occlusion_max_leg_visibility`, 0 = off): for **measurement only** (quality and view decision unchanged), a frame in which the mean visibility of each leg is below **0.1** is treated as a frame without a pose (the engine already handles missing poses). The value 0.1 was chosen after looking at these frames (both legs hidden 0.00-0.04; far-leg self-occlusion 0.1-0.4 on one leg only); it is an engineering value, not a validated threshold.

Pass rule (all must hold; otherwise it stays off):
1. GPJATK development split (no furniture): front and side timing accuracy not lower by more than 0.005 and coverage not lower.
2. Home recordings already stored (the owner's sway-test profile walks and the 9 Nov free walks): no recording that passes loses its cadence; on the free walks of kinds 1, 2, 5 and 6 (no furniture in the way) no cadence moves by more than 1 step/min.
3. The five kind-4 walks: every one keeps a cadence, and no published stride overlaps a frame with both legs below 0.1.
4. Then **new recordings**: 5 walks behind the coffee table (legs hidden for part of each pass), recorded after this rule: at least 4 of 5 keep a cadence, and their cadence is within 5 % of the same session's straight walks (the owner walks at one pace). If 1-3 pass but 4 is not yet recorded, the change stays off until 4 is done.
- 9 Nov 2026 evening, change 2 run on the 30 free walks (`training/evaluation/occlusion_check.py freewalk`, poses recomputed with engine 0.3.13): **FAILS rules 2 and 3; stays off** (`occlusion_max_leg_visibility = 0.0`). Rule 2: no recording lost its cadence, but `415e63c7` (kind 2, diagonal) moved 98.5 -> 97.1 (1.4 > 1 step/min). Rule 3: the kind-4 walks keep a cadence, but strides still overlap hidden frames (3, 3, 4, 3, 2 per walk instead of 0), and three cadences moved **away** from the owner's pace of about 100: `b6804680` 103.8 -> 107.1, `d1fe8e54` 102.2 -> 108.1, `dc594c51` 103.9 -> **134.0** (10 -> 4 strides). Cause: the side method (myogait) fills frames without a pose by interpolation before finding events, so blanking the hidden frames does not stop events inside them; it replaces MediaPipe's guess with a straight-line guess, which is worse. The GPJATK check (rule 1) and new recordings (rule 4) were not run, since the change already failed. The rule is not relaxed. A different approach (leave out strides that overlap hidden frames, instead of blanking frames) would be a new change, written before it is run.
- 10 Nov 2026 02:09 MYT, owner's informal look (not a test with a pass rule, decided before recording): the owner walks however they like in front of the ESP32 board (diagonal, sudden stops, sudden front-on; not logged by kind) "to see how much the system recognises". For these recordings the board was pointed at the profile "Living-room free-walk test", so they do not enter the sway-test profile's days or baselines; afterwards it is pointed back.

## Board side view (written 10 Nov 2026 02:25 MYT, before any recording)

Why: the supervisor asks for stable detection in the living room from the **front and the side**. The ESP32 board (firmware 0.9.5, VGA about 11-12 fps, camera upside down) has recorded front walks only; the side view's guards (eighteenth change version 3, `side_stride_step_guard`) were checked on 15-30 fps recordings. The owner can walk side-on in this room only now (not for the next weeks).

- Recordings: about 10 walks with the board, engine 0.3.13, profile "Living-room free-walk test" (not a baseline). The owner walks back and forth **across** the picture, side-on, whole body in view, 20-30 s each, turning near the picture's edges. Every upload from 02:25 MYT until the owner says the set is done counts, in order; an upload with nobody in view (PIR glitch) is listed and does not count. Uploads before 02:25 (`93f92a49` 4.0 s and `5e0d7fe5` 19.4 s, both nobody in view) are not part of the set.
- Rule 1, detection: at least **8 of 10** pass quality, are decided **side view** and publish a cadence (the free-walk test's 80 %).
- Rule 2, contacts (owner's counts, done later from clips): for each walk of rule 1, the longest crossing found by `views.side_stretches` (side-on limit unchanged) is cut as a clip, its window fixed from the engine's stretch times before counting; the owner counts foot contacts without being told the engine's count. A walk agrees when the engine's heel strikes in that window are within 1 of the count. Pass: at least **80 %** agree.
- Reported only, no pass rule: cadence against the owner's front pace (about 100), stride-time variability, stance, stride length and speed (estimated from height, not measured), coverage.
- Nothing in the engine or firmware is changed during or after the run because of its results.
- 10 Nov 2026 02:34 MYT, board side view, **rule 1 passes: 9 of 10** walks passed quality, were decided side view and published a cadence (02:25-02:31 MYT, 18.9-27.6 s, 10.9-12.9 fps). The miss, `2b162e4e`, failed `body_not_in_frame` (10 % of frames). Published cadences 96.1-126.9 (median 107.4): `4589211d` 123.8 and `545ed160` 126.9 are far above the owner's front pace of about 100; whether they are over-counts is what rule 2 (the owner's counts) will tell. Clips: `training/evaluation/board_side_clips.py`.

## Change 1, version 2, rule 2 on new board recordings (written 10 Nov 2026 02:35 MYT, before any recording)

Why: in the 9 Nov free walks no crossing was long enough for the side method (rule 2 could not be judged), and the owner can walk across in this room only now. The method (`mixed_view_strides`) and the agreement rule are unchanged from version 2; only the recordings are new.

- Recordings: board walks uploaded from 02:35 MYT until the owner says the set is done (aim about 10), profile "Living-room free-walk test" (not a baseline). In each, the owner walks towards or away from the board, then **across the picture side-on for at least about 3 s** with the whole body in view, then towards or away again. An upload with nobody in view is listed and does not count.
- Recordings decided **front view**: with `mixed_view_strides` on (offline, engine 0.3.13), every side stretch that gives strides, and the longest front stretch, are cut as clips (windows fixed from the engine's times before counting), shuffled together with nothing else, and counted by the owner without the engine's counts. A stretch agrees when the engine's contacts are within 1 of the count. Pass: at least **80 %** of the side stretches agree, **and** the front stretches agree at least as often with the change as without it; at least **5** side stretches with strides are needed, otherwise rule 2 **cannot be judged** again and the change stays off.
- Recordings decided **side view** are not touched by change 1; they are reported only.
- Nothing is changed during or after the run because of its results.
- 10 Nov 2026 02:44 MYT, change 1 version 2 rule 2 on the new board recordings: 10 walks (02:36-02:43 MYT, 27.6-38.6 s, about 11 fps), all passed quality and **all were decided side view** (cadence 91.2-124.0, median 100.5; `2be4655a` 124.0). With crossings long enough, the whole recording meets the side-view decision, and change 1 only adds side stretches to recordings decided front view, so it touches none of them: **rule 2 cannot be judged** (0 side stretches from front-view recordings, 5 needed) and `mixed_view_strides` stays off. In side-view recordings the front-walking parts are measured by the side method too (a possible cause of high cadences such as 124.0); no change is made. Detection switched off at 02:44 and the board pointed back to the sway-test profile.
