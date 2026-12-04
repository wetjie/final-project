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

## Status

- 5 Dec 2026: server side built and tested (`backend/tests/test_live_fall.py`, fake pose estimator; LF-01 to LF-07).
  Not deployed; `LIVE_FALL` is off by default. Firmware 0.10.0 sends the frames (builds, not flashed).
- 5 Dec 2026: LF-08 (snapshot in the app only, owner option A) and LF-09 (fall_video_ready) built and tested.
  The family-facing accuracy is the shipped detector's GMDCSA24 result (about 9 of 10 staged falls found, about
  3 in 10 other movements alerted).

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
