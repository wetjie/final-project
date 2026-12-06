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
| LF-08 | (owner, 5 Dec 2026, option A) The frame that raised a live fall alert shall be kept as the alert's snapshot, shown only inside the app: `GET /notifications/{id}/snapshot` for the alert's own family member, never in the push (the lock screen) and never by a link that works without signing in. It is deleted with the recordings (`FRAME_RETENTION_HOURS`). | Owner gets the JPEG; another member 404; push payload has no image; an old snapshot is purged. |
| LF-09 | (owner, 5 Dec 2026) When the walk's recording joins a live alert (LF-04), the family shall get one more notification, `fall_video_ready`, telling them the video can be watched in the app. | Test: one `fall_video_ready` with the recording's session after LF-04, none twice. |
| LF-10 | (owner, 5 Dec 2026; started 6 Dec after the live alert of the second staged fall reached the phone) The live-frame answer shall say `fall: true` when this camera raised a live `possible_fall` alert in the last `LIVE_FALL_FLAG_S` (60 s), so the board knows a fall was seen even though the check runs later in the Function. | Given a live alert of camera A 10 s ago, then A's next answer has `fall: true`; camera B's has `fall: false`; an alert 61 s old gives `false`; with `LIVE_FALL` off there is no `fall` key. |
| LF-11 | While it uploads, the board shall keep the last `RING_SECONDS` (10 s) of frames at about `RING_FPS` (5) in a PSRAM ring. When an answer says `fall: true`, it keeps `RING_AFTER_MS` (5 s) more, freezes the ring and uploads it as its own recording (`last_stop_reason` `fall_clip`) before the next recording starts. The clip joins the live alert like any recording of the same fall (one fall, one alert, `FALL_MERGE_S`). | Board check on hardware: a staged fall during an upload gives one alert whose video shows the seconds before the fall. Built only until the board is tested. |
| LF-12 | (owner, 5 Dec 2026) The longest recording shall be 30 s (`RECORD_MAX_MS`, was 45 s); the recording buffer shrinks to make room for the ring. The early stops are unchanged (nobody seen 3 s, no movement 8 s). | Board log: a recording stops at 30 s with `max_time`. |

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
