# Live fall check (plan B), server side (written 5 Dec 2026, before the code)

## Why

The owner wants the fall alert to come while it happens, not after the whole walk is uploaded and analysed
(1-2 minutes). The board cannot run a pose model fast enough today (docs/fall-edge-spike.md), so plan B is: while it
records, the board also sends a small JPEG about twice a second; the server runs the same MediaPipe pose model and the
same fall detector on the last seconds, and alerts at once. This file is the server half; the firmware half follows
in its own change and needs the owner to flash the board.

## Requirements

| ID | Requirement | Acceptance |
| --- | --- | --- |
| LF-01 | The server shall accept `POST /api/v1/device/live-frame` from a bound camera (device key), body one JPEG (`image/jpeg`, at most `LIVE_FRAME_MAX_BYTES`, 200 kB). | Given a valid key and a JPEG, then 202 `{accepted, checked}`; no key 401; not a JPEG or too large 422. |
| LF-02 | When `LIVE_FALL` is on, the server shall find the pose in each frame, keep the last `LIVE_WINDOW_S` (15 s) of poses per camera in memory, and run the shipped fall detector (`gait_engine.stability.detect_fall`, unchanged) on that window after every frame. | Given frames showing a person lying across the picture for the detector's hold time, then one `possible_fall` alert is created before the next frame is answered. |
| LF-03 | A camera shall raise at most one live fall alert per `LIVE_ALERT_GAP_S` (120 s). | Given a lying person for a minute, then one alert. |
| LF-04 | When the walk's recording is analysed later and the engine also sees a fall, no second alert is sent; the live alert gets the recording's `session_id`, so the family can replay it. | Given a live alert and then a recording with a fall from the same camera within its time, then still one alert, now with the session. |
| LF-05 | Live frames shall never be written to disk, except the one frame that raised a live fall alert (LF-08); poses older than the window are dropped. | Test: no file after frames without a fall. |
| LF-06 | With `LIVE_FALL` off the server shall answer 202 `checked: false` and do nothing else. | Test. |
| LF-07 | The alert says it is live and experimental, with the detector's measured accuracy, as the recorded alert does (docs/stability-protocol.md §5, updated to the GMDCSA24 test). | Text test. |
| LF-08 | (owner, 5 Dec 2026, option A) The frame that raised a live fall alert shall be kept as the alert's snapshot, shown only inside the app: `GET /notifications/{id}/snapshot` for the alert's own family member, never in the push (the lock screen) and never by a link that works without signing in. It is deleted with the recordings (`FRAME_RETENTION_HOURS`). | Owner gets the JPEG; another member 404; push payload has no image; an old snapshot is purged. (owner, 20 Dec 2026) The alert of a camera recording keeps its fall frame the same way (docs/app-issues.md U90). |
| LF-09 | (owner, 5 Dec 2026) When the walk's recording joins a live alert (LF-04), the family shall get one more notification, `fall_video_ready`, telling them the video can be watched in the app. | Test: one `fall_video_ready` with the recording's session after LF-04, none twice. |
| LF-10 | (owner, 5 Dec 2026; started 6 Dec after the live alert of the second staged fall reached the phone) The live-frame answer shall say `fall: true` when this camera raised a live `possible_fall` alert in the last `LIVE_FALL_FLAG_S` (60 s), so the board knows a fall was seen even though the check runs later in the Function. | Given a live alert of camera A 10 s ago, then A's next answer has `fall: true`; camera B's has `fall: false`; an alert 61 s old gives `false`; with `LIVE_FALL` off there is no `fall` key. |
| LF-11 | While it uploads, the board shall keep the last `RING_SECONDS` (10 s) of frames at about `RING_FPS` (5) in a PSRAM ring. When an answer says `fall: true`, it keeps `RING_AFTER_MS` (5 s) more, freezes the ring and uploads it as its own recording (`last_stop_reason` `fall_clip`) before the next recording starts. The clip joins the live alert like any recording of the same fall (one fall, one alert, `FALL_MERGE_S`). | Board check on hardware: a staged fall during an upload gives one alert whose video shows the seconds before the fall. Built only until the board is tested. |
| LF-12 | (owner, 5 Dec 2026) The longest recording shall be 30 s (`RECORD_MAX_MS`, was 45 s); the recording buffer shrinks to make room for the ring. The early stops are unchanged (nobody seen 3 s, no movement 8 s). | Board log: a recording stops at 30 s with `max_time`. |
| LF-13 | (owner, 20 Dec 2026, "25秒，实时3张") The board shall send about 3 live frames a second (`LIVE_FRAME_MS` 333, was 1000) and record at most 25 s (`RECORD_MAX_MS` 25000, was 30 s, LF-12), so that fewer falls wait for the recording and a recording is ready sooner. | Before flashing: `training/evaluation/live_rate.py` replays the saved recordings through the server's own live check at 1, 3 and 5 frames a second and reports falls found and false alerts (no value is tuned on it). Board log: about 3 frames a second sent, `max_time` at 25 s, and the recording's frame rate stays within 0.5 fps of 0.12.2's. |
| LF-14 | (owner, 20 Dec 2026, "那就做") The live check shall follow the person from one live frame of a camera to the next (MediaPipe VIDEO mode, one tracker per camera), as the recorded path does. Tracking starts again after a silence of more than `TRACK_GAP_S` (3 s) or when the camera's clock goes back; a camera quiet for `TRACK_IDLE_S` (60 s) gives its memory back. `LIVE_TRACK` off = each picture alone, as before. | `backend/tests/test_live_fall.py` (one tracker per camera, restart, idle, switch); `live_rate.py server`: the server's code from JPEG to alert gives the alerts of the LF-13 tracking column. |

## Status

- 5 Dec 2026: server side built and tested (`backend/tests/test_live_fall.py`, fake pose estimator; LF-01 to LF-07).
  Not deployed; `LIVE_FALL` is off by default. Firmware 0.10.0 sends the frames (builds, not flashed).
- **6 Dec 2026**: deployed to Azure (web app 01:36-01:40 MYT, with the §6 detector), and `LIVE_FALL=true` set on the
  web app at 02:00 MYT at the owner's request. The board runs firmware 0.11.0, which sends a frame about once a second
  while recording and while uploading (firmware/README.md "Release build 0.11.0"); the server answered 202 in two
  walks. **Still untested: a live `possible_fall` alert from a real (staged) fall** and its delay.
- 5 Dec 2026: LF-08 (snapshot in the app only, owner option A) and LF-09 (fall_video_ready) built and tested.
  The family-facing accuracy is the shipped detector's GMDCSA24 result (about 9 of 10 staged falls found, about
  4 in 10 other movements alerted; §6 since 6 Dec 2026).

## Design

- `backend/app/live_fall.py`: a per-camera ring buffer of `(time, landmarks)`; `LivePose`, a lazily opened MediaPipe
  PoseLandmarker in IMAGE mode guarded by a lock (the web app runs one worker with threads); `check(device)` builds a
  `PoseSequence` from the buffer and calls `detect_fall`. The estimator is injectable (`app.extensions["live_pose"]`)
  so tests do not need MediaPipe.
- At about 2 frames per second the detector's 5-frame running median spans about 2.5 s, so the alert comes about
  3-5 s after the person is down (to be measured on the board, not assumed).
- Bandwidth: a 320 x 240 JPEG is about 8-12 kB, so about 25 kB/s, well below the board's measured 80 kB/s.
- Limits stated with every result: one web app process (B1); the memory buffer is lost on a restart; the detector
  is the shipped one with its measured accuracy, not a validated fall detector.

## Staged-fall test on the board (6 Dec 2026, 02:23-02:26 MYT, owner, living room, firmware 0.11.0, `LIVE_FALL` on, §6 detector)

- **Result: missed.** No `possible_fall` from the live check and none from the recordings (the owner saw nothing in the
  app's alert list). The board sent every live frame (recording 1: 17 frames; upload: 26 answers; recording 2:
  11 frames; upload: 31 answers; all 202), and the web app logged no error.
- **Why** (the two recordings were downloaded with the owner's OK to `backend/instance/kept_videos/azure_6dec_fall/`
  and run through the shipped engine locally; the result is the same, no fall):
  1. Recording `d460c6c5` (18.7 s): the owner squats on their feet with a phone from 3 s to 13 s. A squat is not a fall
     by the rule (feet well below the hips), so not firing is correct.
  2. Recording `6867282a` (12.5 s): the owner sits on the floor from about 4.5 s, **legs stretched out towards the
     camera**. Pose was found in every frame from 2 s on. The rule needs the lowest visible knee or ankle within
     0.2 torso lengths of the hips; here the knees are at -0.11 to 0.09 but the ankles, nearer the camera, are 0.28 to
     0.59 below the hips (median about 0.45), and the body's width/height stays 0.96-1.18 (the lying rule needs 1.3).
     So §6 as frozen does not cover sitting with straight legs pointing at the camera. The owner's earlier fall
     (4d220f03, cross-legged) has the feet near the hips and was found.
- **Second finding**: recording 2 ended after 12.5 s with `no_movement` while the owner sat still on the floor. Live
  frames continue only until the upload ends (about 38 s more here), so a person who stays still after a fall is
  watched for well under a minute.
- **Not changed.** Loosening the rule (for example knees only) after seeing this clip would tune on the test case, and
  knees alone also sit level with the hips on a chair. Any new rule needs new development clips and a new, separate
  test, as in docs/stability-protocol.md.

### Second staged fall (6 Dec 2026, about 02:35 MYT)

- **Live alert: sent.** The owner received the `possible_fall` push from the live check.
- **Two faults the owner saw, with their causes:**
  - Not red and no picture in the app. The phone ran the APK built on 30 Nov, which is older than the LF-08/LF-09 app
    code (4 Dec). Fix: install a current build. Not done yet.
  - No video. `alerts._check_fall` joined a live alert to its recording only when the recording's own analysis also
    found a fall; this recording did not. Fixed (not deployed): a live alert of the same camera now gets the recording
    and the `fall_video_ready` notice whatever the recording's own result. Test
    `test_the_live_alert_gets_its_recording_even_when_the_recording_shows_no_fall` failed before the change and passes
    after it; the full backend suite passes.

### Where the check runs (6 Dec 2026, owner: "改到function")

- **Why**: release firmware 0.11.0 uploaded at 121 KB/s instead of 206.5 KB/s once `LIVE_FALL` was on, and one
  live answer took 14.1 s. A likely cause, not proven: the pose model ran inside each live-frame request on the web
  app's single vCPU (B1). The owner chose to move the check to the Function without first testing with `LIVE_FALL`
  off.
- **Change**:
  - `LIVE_FALL_MODE=queue` on the web app: `/device/live-frame` only puts the frame (JSON header + JPEG, at most
    46,000 bytes; camera frames are 11-24 KB) on the Storage queue `LIVE_QUEUE_NAME` (default `live-frames`) and
    answers 202 at once.
  - The Function's `live_fall_check` takes each message and runs the same `add_frame` (`live_fall.handle_message`).
  - The Function keeps one instance (`WEBSITE_MAX_DYNAMIC_APPLICATION_SCALE_OUT=1`), so each camera's 15 s window
    stays in its memory.
  - A frame older than one already checked for that camera is skipped (messages can arrive out of order).
- **Fallback**: `LIVE_FALL_MODE=web` (default) runs the check in the web app in a background thread
  (`LIVE_FALL_ASYNC`, newest frame only).
- **Deploy steps**:
  1. Create the queue `live-frames` in the storage account.
  2. Set Function app setting `LIVE_QUEUE_NAME=live-frames`.
  3. Set web app setting `LIVE_FALL_MODE=queue`.
- **Deployed 6 Dec 2026, 18:43-18:48 MYT**: Function published (`analyse_walk`, `live_fall_check`, `timer_tick`
  listed); queue `live-frames` created; Function `LIVE_QUEUE_NAME=live-frames`, `LIVE_FALL=true`; web app zip
  deployed (Kudu status 4, success, 10:46:56 UTC; `az webapp deploy` itself returned 504 as before), then
  `LIVE_FALL_MODE=queue`; `/api/v1/health` ok afterwards. The web zip was built from the working tree (uncommitted
  changes included). No frame has gone through the queue yet (board off).
- **Owed after deploy**:
  - 2 walks on the board: KB/s against 206.5, end of recording to `done`.
  - One staged fall: the time from the fall to the push on the phone. A cold Function may add several seconds.

### Board tests after the move to the Function (6 Dec 2026, evening, firmware 0.11.0)

- **22:46**: 125 live frames reached the Function; all failed before Python with `DecoderFallbackException`: the
  Functions host reads the (base64-decoded) queue message as text, and a JPEG is not text. Fixed: the frame travels
  as base64 text inside the queue's base64 (`live_fall.wire`, at most 36,000 bytes per frame); test
  `test_the_queue_message_is_text_the_functions_host_can_read`. Deployed 22:55-22:59.
- **22:58**: the staged fall's frames were still sent by the old web container (the new one started at 22:59:00,
  2.5 min after the deploy reported success), so they failed the same way.
- **22:59-23:07**: every camera call waited 50 s and failed with MySQL `Lock wait timeout` on `UPDATE devices SET
  last_seen_at`. Likely cause: a request wrote to the database and then waited on the recordings share (Azure Files)
  before committing. Cleared by restarting the web app and the Function (23:04-23:08). Fixed: the share is used before
  any database write (open session, chunk upload) or after the commit (stale uploads); test
  `test_the_share_is_never_used_inside_a_database_write`. Deployed 23:17-23:19.
- **23:21**: first working run. Frames 23:21:52-23:23:29, 95 of 95 checked (first 5.8 s, model load; median 28 ms).
  Live fall push sent 23:21:59; first recording analysed 23:23:06-23:23:39 and "video ready" pushed 23:23:39;
  the second recording joined the same alert (FALL_MERGE_S).
- **Owner, 23:30**: one alert per fall ("每次跌倒各一条"); only the same fall is merged. A later recording joins an
  earlier alert only when it starts with the person already down (`FALL_AT_START_S` 2 s); in the live check, the
  person upright for `STOOD_UP_S` (2 s) after an alert means they got up, and the next fall is a new alert. Tests in
  `backend/tests/test_live_fall.py`.

### Firmware 0.12.0 on the board (6-7 Dec 2026, 23:35-00:07 MYT, owner, room)

Upload speed (build `linksab`, 2 and 3 connections in turn, every recording 30 s; serial log):

| Recording | Size | Upload round | 2 connections | 3 connections |
|---|---|---|---|---|
| 23:39:46 | 3244 KB, 30.0 s | 21.4 s | 153 KB/s | 201 KB/s |
| 23:41:26 | 3058 KB, 30.0 s | 19.5 s | 157 KB/s | 222 KB/s |
| 23:48:59 | 4322 KB, 28.4 s (`buffer_full` at 16.9 fps) | 25.5 s | 166 KB/s | 208 KB/s |

All groups: 3 connections 209 KB/s, 2 connections 159 KB/s. Without the first two groups (connections opening):
261 vs 188 KB/s. Owner chose 3 (`UPLOAD_LINKS` 3). Internal heap after each round 98.9 KB free, largest block 55 KB.
Finding: at about 17 fps the 4325 KB buffer fills before 30 s.

Staged falls with `release` 0.12.0:

- 23:53:40: no alert. Owner: the fall was not in clear view.
- 23:58:45: no alert, owner in clear view. Replay of the recording (f32f2da2) on the PC: the owner sat down on the
  floor (seconds 4-11, torso upright) and did not lie down; neither the live check nor the full-recording
  `detect_fall` flags it (by design, sitting is not a fall). Also found: the live pose (IMAGE mode, one frame a
  second) found the person in 3 of 8 seconds in view, the recording's pose in nearly every frame.
- 00:05:57: lying fall. Live alert 889185f5; board got `fall_alert` at 00:06:26 during the upload, kept 5 s more and
  uploaded the clip (73 frames, 14.7 s, 935 KB, `fall_clip`) at 00:06:43. Owner: the push reached the phone. Not yet
  checked: one alert only (clip merged), and the clip's video.
- Every test met a cold Function: the first live check came about 20 s after the recording started (host start plus
  5.9 s model load), and the instance changed within 30 s (Flex Consumption per-function scaling), so the
  "single instance keeps the window" assumption does not hold. The alert of 00:05:57 came about 20 s after the fall
  (estimated from the `no_movement` stop). Open: keep one instance warm, or other fix (owner to decide).
- **Decision, owner, 7 Dec 2026: no always-ready instance ("不开").** Price checked on the Azure Retail Prices API
  (Malaysia West): Always Ready Baseline USD 0.000005 per GB-s, so one 2 GB instance is about USD 26 a month.
  Measured timings (App Insights and the board log): 00:05:57 recording start, 00:06:17 first live check, 00:06:24
  push (27 s; about 20 s of it waiting for the Function). 23:21:52 first live check, 23:21:59 push (7 s; recording
  start not logged). Known limitation for the report: on a cold Function the live alert can come about 20 s later.
- 00:05:57 in fact had two falls: the clip shows the owner got up during the upload and lay down again. Two live
  alerts (00:06:24, 00:06:27) were right. Wrong: the first recording took both live alerts, so the clip of the second
  fall found none and raised a third possible_fall (00:07:24), and the second fall had no "video ready". Fix
  (7 Dec): a recording takes one live alert, the earliest not yet joined, from `LIVE_BEFORE_S` (60 s) before its start
  to `LIVE_MATCH_S` after it, so the clip takes the second fall's alert. Tests
  `test_each_recording_takes_one_live_alert_and_the_fall_clip_takes_the_next` (failed before the fix) and
  `test_a_recording_takes_back_its_own_live_alert_on_a_re_check`; full backend suite passed. Not deployed.

### Board test, 13 Dec 2026 (17:20-17:28 MYT, owner, five falls)

Read-only DB and App Insights:
- **17:20 fall:**
  - Live alert with picture. Push at 17:20:31.
  - The first live frame was queued at 17:20:09, but the new Function instance only started at 17:20:23, and its first frame took about 6 s (model load).
  - So the alert came about 20 s after the fall, as on 7 Dec.
- **Falls at about 17:21:10, 17:24:09, 17:24:54 and 17:27:52:**
  - No live alert and no picture. Only the recorded alert came, 13 to 56 s after the fall.
  - Every live frame was checked: no errors, dequeue count 1.
- **Cause:**
  - Each of the six recordings ran on a new Function instance, so the in-memory note that the person got up (`_stood_up`) was always empty.
  - `live_fall_alert` therefore treated each new fall within `FALL_MERGE_S` (300 s) of an earlier possible_fall as the same fall, and dropped it without a log line.
- **Fix:** the person seen upright for `STOOD_UP_S` in the window before the fall now makes it a new fall, whether or not an alert is held in memory. A person still lying from the start is merged as before.
- **Tests:**
  - New test `test_walking_in_then_falling_soon_after_an_earlier_fall_is_a_new_live_alert` failed before the fix (1 alert instead of 2).
  - After the fix: backend 318 tests passed (pytest exit 0); gait engine `Ran 189 tests ... OK`.
- **Not verified:** the logs do not record the detector's result, so it is not shown that the detector caught those four falls. A new staged fall after deployment is needed.
- **Unchanged:** the cold-start delay of about 20 s. The owner decided against an always-ready instance on 7 Dec 2026.
- **Deployed:** 13 Dec 2026, 18:20 MYT. The owner approved the deploy once the tests passed.
  - The package was built with `functions/build_package.py`. Compared with the last staged package, the only changed file is `backend/app/live_fall.py`.
  - `func azure functionapp publish gaitguard-fn-b240022a --python` reported "The deployment was successful!", with the 3 functions listed.
  - `timer_tick` succeeded at 18:20:16 and 18:25:00, with no exceptions.
  - The live path itself is not yet tested after the deploy: a new staged fall is needed.

### Board test, 13 Dec 2026 (18:32-18:35 MYT): live alerts joined to the wrong recording

- **What happened:**
  - Both live alerts came with the right picture: both snapshots show the owner lying across the corridor.
  - But each alert was joined to the wrong video. The 18:32 alert got the earlier 8 s recording `1204bf7e`, filmed 18:32:02-18:32:10, with no fall in it. The 18:34 alert got `771fff3b`, which is the recording of the 18:32 fall.
- **Cause:**
  - `_live_alert_for` joined each recording to the earliest live alert created from 60 s before its `captured_at` to 120 s after it.
  - With recordings one after another, the first recording analysed took the alert.
  - Also, a device recording's `captured_at` is when its upload began, right after filming, because the board records first. So the window was centred on the wrong end of the recording.
- **Fix (LF-04):**
  - The web app stamps each live frame with the time it arrived (`seen_at`, UTC). The stamp goes through the queue message, as `"w"` in its header.
  - The live alert keeps the time its fall was seen as `frame_at`: the arrival time of the alerting frame, less the camera-clock time back to the fall's first frame.
  - A recording takes the alert only if `frame_at` lies in its filming time, from `captured_at - duration` to `captured_at`, with `LIVE_FRAME_SLACK_S` = 3 s on each side. A live frame reached the server about 1.4 s after filming on 5 Dec.
  - Alerts raised before this change, which have no `frame_at`, and recordings without a duration keep the old window.
- **Tests:**
  - `test_a_live_alert_goes_to_the_recording_that_was_filming_its_fall` failed before the fix: the earlier recording took the alert, and the recording that filmed the fall raised a second alert.
  - The queue-message test now also checks `seen_at`.
- **Tests after the fix:** backend 319 tests passed (pytest exit 0); gait engine `Ran 189 tests ... OK`.
- **Deploy:** the web app and the Function must both be deployed, because the web app adds the stamp.

**Deployed 14 Dec 2026 (owner: "部署吧").** The video-matching fix above and the §9 collapse rule (docs/stability-protocol.md §9) went out together.
- **Function:** `func azure functionapp publish`, 01:23 MYT. The tool reported "The deployment was successful!" and all three functions were listed. The package differed from the 13 Dec one only in `gait_engine/stability.py`.
- **Web app:** `az webapp deploy`, which returned 504 as on 7 Dec. Kudu's deployment record `91c2d7ec` finished at 01:29:34 MYT with status 4 (success), and `/api/v1/health` returned 200.
  - Its zip matched the repo for every `backend/app` and `gait_engine` Python file.
  - Against the 7 Dec zip, it differed only in `alerts.py`, `api/device.py`, `live_fall.py` and `stability.py`.
- **After the deploy:** `timer_tick` succeeded at 01:25 MYT. One "request stream was aborted" exception at 01:22:46 came from the Function host restarting during the publish.
- **Not yet checked on a real fall:** whether a live alert now carries the recording that filmed it, and whether the §9 rule fires on the board.

**LF-13 replay, 20 Dec 2026 (`training/evaluation/live_rate.py`, nothing tuned, nothing deployed or flashed).** The saved recordings went through the server's own `live_fall.add_frame`.
- **Labelled board recordings** (26 of §9: 11 falls, 15 without a fall; every possible start of the frame picking, averaged). A fall counts only when the alert's fall time is not more than 1.5 s before the labelled fall.

| Frames a second | Falls found, pose as today (each picture alone) | Falls found, pose with tracking (VIDEO mode) | Non-falls alerted, today / tracking |
| --- | --- | --- | --- |
| 1 | 5.2 of 11 | 6.3 of 11 | 0.2 / 0.3 of 15 |
| 3 (`LIVE_FRAME_MS` 333) | 5.5 of 11 | 8.0 of 11 | 1.0 / 1.2 of 15 |
| 5 | 6.7 of 11 | 9.7 of 11 | 1.0 / 1.0 of 15 |
| every frame (about 11) | not run | 10 of 11 | 0 of 15 |

- **238 older home recordings** (not labelled; mostly walks, some may hold sitting or lying down): recordings that raise an alert. Today: 8 at 1 a second, 25 at 3. Tracking: 17 at 1, 16 at 3.
- **What it means:** 3 a second alone finds hardly more falls and raises about 3 times as many alerts on the home recordings. One likely reason, from the code: `MEDIAN_FRAMES` is 5 frames, so it smooths over about 5 s at 1 a second but about 1.5 s at 3. 3 a second with tracking finds about 3 more of the 11 falls than today, with about twice today's alerts on the home recordings.
- **Limits:** one young actor, staged falls, 11 of them, and the same recordings the §9 rule was chosen on. The live frames sent during the upload are not replayed.
- **Firmware:** 0.13.0 (25 s, 3 a second) builds (`pio run -e release`, SUCCESS). Flashed 20 Dec 2026, about 22:29 (esptool write, hash verified): boot log shows 0.13.0, the binding kept, camera ready, live frames every 333 ms. Not yet connected: the hotspot it is bound to was not on, so no live frame or recording has been checked.

**Delays of 20 Dec 2026, 02:35-03:06 MYT (database and Application Insights).**
- The fall of 03:04: recorded 03:04:29-03:04:44, upload done 03:05:45 (61 s for 1.8 MB), analysis started 03:06:03 (the Function started first) and took 14 s; 93 s from the end of the recording to the result. A walk of the same size at 02:35 took 37 s (upload 10 s, start 14 s, analysis 13 s).
- The live alert of 03:04 came about 5 s after the recording had ended and about 17 s after the fall: the Function started only at 03:04:42.

**25 s against 30 s (LF-13), 20 Dec 2026 (`training/evaluation/cut_25s.py`).** 68 saved recordings are longer than 25 s; each was analysed at its first 30 s and its first 25 s.
- Cadence available: 58 at 30 s, 57 at 25 s (lost: `ab3746cd`). In the 57 with both, the median change is 0.1 steps/min; 48 change by at most 2, the largest change is 12.6 (`2be4655a`). Which of the two values is right is not known (no reference count was used).
- Possible falls: 8 at 30 s, 7 at 25 s. The one lost starts at 24.9 s (`64838b1d`, a home recording without a label).

**First fall with firmware 0.13.0 and tracking (LF-13 + LF-14), 20 Dec 2026, 22:40 MYT (one fall, on a phone hotspot).** Times from the web app log, the Function log and the database; the recording's start is the upload's start minus its length.

| Step | Time (MYT) |
| --- | --- |
| Recording, 15.9 s at 11.3 fps (180 frames, 2.35 MB) | 22:40:42-22:40:58 |
| The fall, by the recorded analysis (4.8 s into it) | about 22:40:47 |
| First live frame reached the server | 22:40:53 (11 s after the start) |
| Live check began (Function start 16 s) | 22:41:10 |
| Live alert, push sent | 22:41:16 (about 29 s after the fall) |
| Upload done (35 s, 66 KB/s) | 22:41:33 |
| Analysis (start 17 s, run 22 s), "video ready" push | 22:41:51-22:42:13 (75 s after the recording ended) |

- **Not met: 3 live frames a second.** 5 frames arrived during the 16 s recording; over the whole test the median gap was 0.79 s (0.12.2 the night before: 1.0-1.3 a second while recording, first frame within 1 s). The board sends a frame only after the answer to the one before it, so the round trip sets the limit. Why the first frame took 11 s is not known; the board was not on USB, so there is no serial log.
- **Met:** the recording's frame rate (11.3 against 11.1-11.7 with 0.12.2), and the live alert and "video ready" pushes arrived at Firebase.
- **Not checked:** the 25 s limit (no recording was that long) and U90's picture (it is for falls the live check misses).
- Upload times with 0.12.2, 20 Dec: 10-11 s (137-178 KB/s) at 02:35-02:37, then 21-61 s (30-55 KB/s) at 02:59-03:04 on the same firmware, so the speed follows the network more than the firmware.

**Why fewer than 3 a second (board log over USB, 20 Dec 2026, 22:54, a hand waved at the camera, same hotspot).** The connection, not the sending rule:

- Recording 14.7 s, 11.73 fps: 6 live frames sent, 0 failed, first answer 6.5 s after the start, then about one in 1.4 s.
- Upload of the same recording, 105 s in all: the first group went at 10.6 KB/s with broken and refused TLS connections, the third at 231 KB/s 30 s later. Wi-Fi signal to the phone was strong (-43 dBm), so the weak part is after it, most likely the phone's mobile data (not measured on the phone).
- Once the link recovered, the median gap between live answers was **372 ms (2.7 a second)**, so 0.13.0 reaches about 3 a second on a good link.
- Two things make a slow link hurt more: a frame of about 13 KB needs about 3 round trips (TCP send buffer 5744 bytes, compiled in), and the live link is opened anew at every recording (first answer 1.4-1.7 s on 5 Dec, 6.5 and 11 s today).

**After binding again, 20 Dec 2026, 23:09 MYT (board log; same IP address as before, so probably the same hotspot).** Recording 14.7 s, 11.50 fps, 1.79 MB, 23:09:08-23:09:23:

- Live frames: 20 in the recording (first answer 2.4 s after the start, then about 1.6 a second), 39 in the upload (median gap 406 ms, 2.5 a second).
- Upload 19.7 s (92-130 KB/s, no retry); analysis finished 48 s after the recording ended.
- A possible fall 7.0 s into it: live alert 23:09:35, about 20 s after it (Function start included). Whether it was a real staged fall or the waving hand is for the owner to say.
- The 22:54 recording, a hand waved at the camera, also raised a possible fall ("lying across the picture"), from the recorded check. A hand close to the camera is not a case the rule was made for.

**Later recordings the same evening, 20 Dec 2026 (board log and database; no fall flagged; whether any was a staged fall is not known).**

| Recording ended (MYT) | Length | Upload | Live frames in the recording | Ready after the recording |
|---|---|---|---|---|
| 23:18:11 | 13.7 s | 19 s | 34 | 43 s |
| 23:18:50 | 4.0 s | 8.5 s | 6 | 13 s |
| 23:22:41 | 13.4 s | 29 s | 30 | 56 s |
| 23:25:32 | 4.1 s | 15 s | 3 | 44 s |

Other than the network: live frames sent during the 23:22 upload were about 0.6 MB beside a 1.5 MB recording; the web app's CPU stayed at 6-42 % a minute, so the server is not the slow part. Suspected, not tested: the lowered transmit power (`WIFI_TX_POWER` 8.5 dBm). The owner chose not to change it for now (20 Dec).

Recordings deleted at the owner's request, 20 Dec 2026 about 23:45 MYT: the 14 made from 22:55 to 23:25 that evening, with their analyses, 6 notifications and 2 pictures. The 22:40 fall and its clip are kept. The numbers above were read before that.

**LF-14, tracking in the live check (20 Dec 2026, deployed to the Function 22:23 MYT; host running, `timer_tick` succeeded 22:25 and 22:30; not yet tried on a real fall).**
- Tests written first: the 4 new ones failed before the change and pass after it.
- `live_rate.py server` (JPEGs through `live_fall.add_frame` and `LivePose.track`, 3 frames a second, every start): the same alerts as the tracking replay on all 30 recordings (times within 0.01 s): 8.0 of 11 falls, 1.15 of 15 non-falls alerted.
- The detector rule is unchanged. On the 238 home recordings, tracking at 3 a second raises alerts on 16 (8 today).
- To go live it needs the Function deploy and firmware 0.13.0 together: at 1 frame a second, tracking alone raised alerts on 17 home recordings and found 6.3 of 11 falls.
- Full backend suite: exit 0. Before that, `test_a_busy_check_keeps_only_the_newest_frame_and_still_alerts` failed in the full runs ("no such savepoint"): its two threads share the one connection of the in-memory SQLite. The test now lets them take turns; what it asserts is unchanged.
