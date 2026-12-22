# Milestones

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project structure, dependencies, configuration, README | Done (tests run on Windows) |
| 2 | Video/frame input, pose estimation, landmark quality checks | Done (merged in PR #1) |
| 3 | Step detection, cadence and supported gait measurements | Done (side view checked on public motion-capture data; front view stays experimental) |
| 4 | Random Forest training and evaluation on real labelled data | Done (v2 deployed; external test 0.86) |
| 5 | Flask API, authentication, database, persistent records | Done (merged in PR #5) |
| 6 | Flutter app connected to the backend | Done (runs on an Android 12 phone against Azure, with push) |
| 7 | PIR, ESP32-S3-CAM uploads, device status, mock device | Done (ran on the board 22 Oct 2026; about 10–14 fps) |
| 8 | Event notifications, deduplication, failure recovery | Done (in-app inbox and Firebase push) |
| 9 | End-to-end tests and fixes | Done (automated tests and checks on the phone and board; issues in `docs/app-issues.md`) |
| 10 | Azure deployment configuration and documentation | Done (App Service, Functions and MySQL; `deploy/azure/README.md`, `docs/azure-functions.md`) |

## Milestone 1 — results (18 Oct 2026)

**Done**

- Folder structure for backend, gait engine, training, mobile, firmware, mock device, migrations, deploy and docs.
- Backend: `create_app()` factory, environment-based config with validation (production refuses to start without a strong `SECRET_KEY`), JSON error envelope, `GET /api/v1/health` that runs a real database query.
- Gait engine: data contract that enforces measured/estimated/unavailable labels, data origin, quality gating and assessment rules.
- Your Flutter UI copied into `mobile/` (build folders excluded); your ESP32 sketch copied into `firmware/` with Wi-Fi credentials moved to a git-ignored `secrets.h`.
- README, `.env.example`, `.gitignore`, third-party notices, licence audit.

**Tests actually run**

- Gait engine contract: 14/14 passed (Python 3.13, cloud workspace; Python 3.10 on the linked PC's Linux VM).
- All Python files compile.

**Run on the owner's Windows PC (18 Oct 2026)**

Windows 11, **Python 3.11.9** (the only Python installed; the project targets 3.12), fresh `.venv` at the repo root.

- `pip install -r backend/requirements-dev.txt`: installed (Flask 3.1.3, Werkzeug 3.1.9, SQLAlchemy 2.1.5, Flask-SQLAlchemy 3.1.1, Flask-Migrate 4.1.0, waitress 3.0.2, pytest 8.4.2).
- `pip install -r gait_engine/requirements.txt`: installed (mediapipe 1.1.1, myogait 0.9.1, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, OpenCV 5.0.0); `import mediapipe, myogait, cv2` works.
- Backend tests (`cd backend; python -m pytest`): **10/10 passed** (6 config, 4 health).
- Gait engine contract (`cd gait_engine; python -m unittest discover -s tests`): **14/14 passed**.
- `pip-audit -r backend/requirements.txt`: no known vulnerabilities found.

**Not run**

- Python 3.12 install and test run: not installed on this PC.
- `requirements.lock.txt` not created yet: lock exact versions once the 3.12 install is done.
- `flutter pub get` / `flutter analyze`: Flutter is not available here.
- Firmware compile/upload: no Arduino toolchain or board here.

**Known issues carried forward**

- `mobile/test/widget_test.dart` is Flutter's default counter test; it imports `flutter_application_1` and `MyApp`, which no longer exist, so `flutter test` will fail. Replaced in Milestone 6.
- The mobile screens use hard-coded sample values (e.g. weekly walking speeds); they are not real results and will be replaced by API data in Milestone 6.
- `mobile/pubspec.yaml` pins `fl_chart ^0.68.0`; current is 1.2.0. Upgrade in Milestone 6.
- mediapipe 1.1.1 pulls in `opencv-contrib-python`, so the venv holds two OpenCV packages (`opencv-python-headless` and `opencv-contrib-python`) that both provide `cv2`. Imports work today; decide in Milestone 2 whether to drop `opencv-python-headless` from `gait_engine/requirements.txt`.

## Milestone 2 — results (18 Oct 2026)

**Done**

- `gait_engine/video_input.py`: video files (OpenCV), timestamped JPEG bursts as the camera will upload them (uneven timing kept, undecodable frames marked, not dropped), and numbered frame folders. Unreadable input raises `InputError` with a code: `input_not_found`, `unreadable_input`, `invalid_timestamps`, `frame_too_large` or `too_long`.
- `gait_engine/pose.py`: MediaPipe Tasks `PoseLandmarker` in VIDEO mode using the heavy model. It runs with `num_poses=2` so a second person can be reported; the larger person is kept. Each frame stores 33 landmarks (x, y, z, visibility), the person count and mean brightness. `to_myogait_pivot()` hands the frames to Milestone 3 in myogait's format.
- `gait_engine/quality.py`: explicit failure reasons: `no_frames`, `corrupt_frames`, `frame_rate_unknown`, `low_frame_rate`, `too_short`, `too_dark`, `too_bright`, `no_person`, `low_pose_coverage`, `multiple_people`, `low_leg_visibility` and `body_not_in_frame` (added after the clip tests below). All problems found are reported together.
- `gait_engine/config.py`: input limits, model path and quality thresholds, overridable by environment variables. **The thresholds are engineering defaults, not clinical or validated values.** Tune them on clips from the installed camera.
- `gait_engine.check_recording()` and the `python -m gait_engine <clip>` CLI. Unreadable input becomes a failed quality report, never a crash. A missing model raises a clear error.
- `scripts/download_pose_model.py`: fetches `pose_landmarker_heavy.task` (30,664,242 bytes, sha256 `64437af8…fcbc7b`, Apache-2.0) into the git-ignored `gait_engine/models/`.
- `analyse()` still raises `NotImplementedError` until Milestone 3 adds the measurements.

**Tests actually run** (Windows 11, Python 3.11.9, mediapipe 1.1.1, myogait 0.9.1)

- Gait engine: 49 tests: **48 passed, 1 skipped**. The 49 include the 14 contract tests from M1, plus input tests, quality-rule tests on constructed pose data, pivot-format tests and pipeline tests. The pipeline tests run the real model on synthetic recordings: a dark room, an empty/noise scene, a short clip, a non-video file, an empty burst and a burst with corrupt frames.
- myogait's `normalize()` accepts the pivot produced by `to_myogait_pivot()`.
- Backend: 10/10 still pass.

**Clip test: `test_walk.mp4` (18 Oct 2026)**

The owner provided this clip from the old papa_go folder. It was copied into the git-ignored `tests/clips/` folder; the old project was not changed. The clip is **a 3D-animated mannequin, not a real person** (origin = simulated). The camera orbits the figure through front, side and three-quarter views, and the figure walks on a platform. Clip details: 640×360, 24 fps, 330 frames, 13.75 s.

- `RealClipTests`: passed. With it, the full suite ran 49 tests and all 49 passed.
- Quality report: passed with no issues. A person was detected in 330/330 frames, and mean landmark visibility was 0.897 (legs 0.891; the lowest single frame was 0.278).
- Person count: 1 in 329 frames, 2 in 1 frame (0.3%, below the 10% `multiple_people` limit). That second detection is probably spurious; there is only one figure.
- Landmarks drawn on frames 40, 160 and 280 sat on the figure's joints, head and feet. A few hip and wrist points had low visibility.
- Speed: 30.7 s for 330 frames (10.7 frames/s) with the heavy model on this PC's CPU, including model loading.
- Gap found: the quality checks do not test camera angle, so a front or three-quarter view passes. Add a side-view (sagittal) check in Milestone 3, because the gait-event detection relies on a side view.

**Clip test: openly licensed real-person videos from Wikimedia Commons (18 Oct 2026)**

The owner approved downloading three clips into the git-ignored `tests/clips/` folder. They are not redistributed. The sizes match those Commons lists. The test now also picks up `.webm`, `.ogv` and `.mkv` files.

| Clip (Commons file) | Licence, author | Content | Result |
| --- | --- | --- | --- |
| `Walking in the sands.webm` | CC BY 3.0 | One person walking in shallow waves, seen from behind / three-quarter, 1280×720, 30 fps, 533 frames | **Passed**: pose in 533/533 frames, 1 person in every frame. Landmarks checked on 3 frames: on the person's joints. |
| `Reflex-Control-of-Robotic-Gait-Using-Human-Walking-Data-pone.0109959.s005.ogv` | CC BY 4.0, Macleod C, Meng L, Conway B, Porr B (PLoS ONE) | Treadmill walking with EMG sensors; only waist-down visible; EMG plots on the left half; 640×360, 25 fps | **Passed — wrongly.** Pose in 79% of frames, but with the head and torso out of view many landmarks were placed off the body. See the defect below. |
| `Effect-of-Rhythmic-Auditory-Stimulation-on-Gait-in-Parkinsonian-Patients-with-and-without-Freezing-pone.0009675.s001.ogv` | CC BY 2.5 (PLoS ONE) | Patient walking with an assistant, small in frame, caption overlays, 352×288, 25 fps | **Failed, correctly**: `low_pose_coverage` (26%). Two people were in view most of the time, but because detection mostly failed, `multiple_people` fired on only 2.6% of frames. |

Full suite with all 4 clips: 49 tests, **all passed** (183 s). Speed with the heavy model on this PC's CPU: 12–14 frames/s at 640×360 and 1280×720 with a person in view.

**This is the first real-person check, and it confirms pose detection on one clip (the beach clip).** That clip is outdoor, hand-held and not side-on, so it is not yet representative of the indoor fixed camera.

**Defects found**

1. **No check that the whole body is in frame.** On the treadmill clip, MediaPipe placed head and leg landmarks with high visibility even where no body part was visible, so the quality check passed. In 23% of that clip's pose frames a key landmark (nose, shoulders, hips or ankles) lay outside the image; the beach and animated clips had 0%. **Fixed (19 Oct 2026):** new `body_not_in_frame` issue when more than `max_out_of_frame_fraction` (default 10%, env `GAIT_QUALITY_MAX_OUT_OF_FRAME_FRACTION`) of pose frames have one of these landmarks outside the image. The 10% default is an engineering choice that separates these clips (23% vs 0%); it is not tuned on camera footage. Re-run: 50 tests, all passed. The treadmill clip now fails with `body_not_in_frame`; the other clips' results are unchanged.
2. **No side-view check** (as noted above). Both the beach clip and the animated clip pass without being side-on.

**Still needed**

- Clips of a real person walking past a fixed indoor camera, side-on, whole body in view. Ideally record them with the ESP32-S3-CAM itself, so the thresholds can be tuned on its footage.
- The `multiple_people` and `low_leg_visibility` rules were tested only on constructed pose data, not on video with real people.
- Quality thresholds have not been tuned on footage from the ESP32-S3-CAM.
- Processing speed on long recordings was not measured. On the synthetic clips, the heavy model on this PC's CPU took about 1–2 s per 80 VGA frames, including model loading. Those frames had no person in view, so frames with a person may take longer.

## Milestone 3 — results (19 Oct 2026)

**Done**

- `gait_engine/gait.py`: `measure(PoseSequence)` runs the pinned myogait 0.9.1 pipeline: left/right label correction → Butterworth filter → joint angles → Zeni heel-strike / toe-off events → gait cycles → spatio-temporal statistics.
- Metrics, all `measured` from detected events:
  - cadence = 2 × 60 / mean stride time
  - stride time and step time
  - stance % per side (myogait keeps only cycles with a plausible 35–80% stance)
  - step-time asymmetry = |L − R| / ((L + R) / 2) × 100, from alternating heel strikes; computed here because myogait's `step_time_si` actually compares stride times
  - stride-time variability = CV of cycle durations, only with at least 4 cycles
- Stride length, step width and walking speed are always `unavailable` ("single uncalibrated camera").
- **No numbers are published when the data is doubtful:**
  - fewer than 2 cycles → every timing metric `unavailable` with the reason
  - myogait's `validate_events` finds any implausible event → every timing metric `unavailable`; switch this off with `GAIT_ANALYSIS_REQUIRE_VALID_EVENTS=false`
  - unknown fps → every timing metric `unavailable`
- New quality checks:
  - `not_side_view`: camera deviation above 15°, using myogait's hip-width / femur-length method but computed in pixels. myogait's version uses normalised coordinates, which distort wide frames: it rated the oblique beach clip 14.8° (side view), while the pixel version gives 26°.
  - `not_walking_across`: hip travel under 0.5 body heights.
- `analyse(source, origin)` → `GaitResult`. It never raises for a bad recording: every metric comes back `unavailable` with the failed quality codes. `engine_versions` records gait_engine, mediapipe, myogait and the pose model. The CLI now prints the full `GaitResult`.
- Regression fixture: `tests/fixtures/beach_walk_pose.npz` holds only the pose landmarks of the CC BY 3.0 beach clip, with attribution in `THIRD_PARTY_NOTICES.md`.

**Verification**

- **Independent cadence check**: on the real-person beach clip, myogait gives 75.5 steps/min. The dominant frequency of the left–right ankle separation (no event detection involved) gives 74.3 ± 3.4 steps/min, so they agree. This is a test (`test_cadence_agrees_with_independent_estimate`).
- On the animated clip, myogait's events failed its own plausibility check (6 issues) and the two cadence estimates disagreed (131.5 vs 104.7). This is why implausible events now publish nothing.
- Regression values locked on the fixture (myogait 0.9.1): cadence 75.5 steps/min, stride time 1.59 s, step time 0.798 s, stance 65.4 % (left) / 64.2 % (right), step-time asymmetry 14.0 %, stride-time variability 6.5 %, 20 cycles. These lock behaviour; they are **not** reference values for normal gait.

| Clip | Camera deviation | Hip travel (body heights) | Quality result |
| --- | --- | --- | --- |
| Beach (CC BY 3.0, real person, oblique) | 26.3° | 1.03 | `not_side_view` |
| Pexels 5632039 (real person, side-on, tracking camera, feet cut off) | 12.2° | 0.08 | `body_not_in_frame`, `not_walking_across` |
| Treadmill (CC BY 4.0) | 23.6° | 0.22 | `body_not_in_frame`, `not_side_view`, `not_walking_across` |
| Parkinson patient (CC BY 2.5) | 25.8° | 0.36 | `low_pose_coverage`, `not_side_view`, `not_walking_across` |
| Animated mannequin | 15.0° | 0.13 | `not_side_view`, `not_walking_across` |

New clip: "Side view of a professional walking on the streets", Pexels video 5632039, Pexels free licence, 12.2 MB, downloaded with the owner's approval. It is git-ignored.

**Tests actually run** (Windows 11, Python 3.11.9): gait engine **66 tests, all passed** (226 s, including the 5 git-ignored clips); backend 10/10.

**Not tested / limitations**

- **No clip yet shows what the system is built for: a real person walking side-on past a fixed camera.** Every clip above correctly fails at least one check, so `analyse()` has not yet produced metrics end-to-end on a real recording. Only the measurement step was run on the beach landmarks directly, bypassing quality.
- The side-view angle threshold (15°) is myogait's default. One real side-on view (Pexels, 12.2°) passes it. The 0.5 body-height travel threshold comes from physical reasoning and is not tuned.
- No manual step count was done. The independent frequency check covers cadence only, not stance % or asymmetry.
- myogait's `compute_angles` warns about uncalibrated ankle angles on clips that start mid-stride. Joint angles are not used for any published metric.

## Developer tool: gait viewer (19 Oct 2026, between M3 and M4)

`tools/gait_viewer/` is a local Flask page, bound to 127.0.0.1 with no login, for uploading a video and seeing what the engine produces: the skeleton overlay on the video, quality checks with Chinese explanations, metrics with their status, a heel-strike / toe-off timeline, and an optional diagnostic view of metrics for recordings that failed quality. To support it, `pipeline.analyse_detailed()` returns the pose frames and gait events alongside the `GaitResult`; `analyse()` is unchanged.

**Tested**

- `tools/gait_viewer/test_app.py`: 4 passed. Covers the bad-request errors, path traversal on `/video/`, and a synthetic dark video run through the real model, including deleting it.
- In the in-app browser, with the beach clip (CC BY 3.0):
  - The skeleton overlay lines up with the person.
  - The timeline shows 11 heel strikes per side.
  - Quality shows `not_side_view` with its Chinese explanation, and the official metrics are `unavailable`.
  - The diagnostic panel shows cadence 75.5 steps/min, labelled as not a result.
  - The frame-by-frame fallback works when the video can't be played.
  - The narrow single-column layout works.
- Analysis time through the page: 62–79 s for the 17.8 s, 1280×720 clip.

**Not tested**: browsers other than the app's built-in Chromium pane; uploads larger than 13 MB.

## Front view (corridor) support (19 Oct 2026, owner's decision: support both views)

The owner plans to place the camera at the end of a corridor, so people walk towards or away from it. myogait's Zeni method only works for side views, so a second, **experimental** method was added. The system now chooses the method by view.

**Done**

- `gait_engine/views.py` decides the view:
  - **side**: deviation ≤ 15° and hip travel ≥ 0.5 body heights, as in Milestone 3.
  - **front**: at least 2 s of straight walking in depth. A stretch counts when the torso's size in the image changes by ≥ 8 %/s for ≥ 1 s, with the whole body in frame. Turns, standing still and too-close frames are left out.
  - Anything else gets the new issue `unsupported_view`, which replaces `not_side_view` / `not_walking_across`. For front views, `body_not_in_frame` no longer applies: out-of-frame frames are excluded instead.
- `gait_engine/frontal.py` detects stance from each foot's image speed. The speed is scaled by that frame's torso size, so distance doesn't matter. A foot slower than 30% of its 90th-percentile speed for ≥ 0.15 s is planted. Heel strike and toe-off times are interpolated between frames. Stances cut off by the start or end of a stretch are not events.
  - Cycles are HS → HS of the same foot within one stretch. They use the same plausibility rules as myogait: 0.4–2.5 s, stance 35–80%, and left/right alternation.
  - If any cycle is implausible, every timing metric is withheld, as for the side view.
  - Every front-view value carries the note "front view: experimental event detector, not yet validated", and the viewer marks it 实验性 (experimental).
- Contract: `QualityReport.view` (`side` / `front` / None); `ENGINE_SCHEMA_VERSION` 1 → 2.
- `pipeline.measure_for_view()` picks the method. The gait viewer shows the view, the measures behind it, and the experimental labels.

**Verification — simulated walker only** (a 3D figure projected through a pinhole camera; true values in brackets)

| Case | Stride (s) | Cadence (steps/min) | Stance % L / R | Step-time asymmetry % |
| --- | --- | --- | --- | --- |
| Towards camera, symmetric | 1.109 [1.10] | 108.2 [109.1] | 56.8 / 58.4 [60 / 60] | 1.4 [0] |
| Away from camera | 1.092 [1.10] | 109.9 [109.1] | 57.6 / 57.7 [60] | 2.3 [0] |
| Asymmetric steps 0.6 / 0.5 s | 1.109 [1.10] | 108.2 | — | 16.4 [18.2] |
| Asymmetric steps 0.65 / 0.45 s | 1.109 [1.10] | 108.2 | — | 34.0 [36.4] |
| Slow: stride 1.4 s, stance 65 % | 1.406 [1.40] | 85.3 [85.7] | 62.3 / 62.7 [65] | 0.2 [0] |

Known bias: stance % is 2–3 points low, and asymmetry about 10% (relative) low. The first version, which used one scale per stretch and whole-frame events, measured only 9% for the 18.2% case. Per-frame scaling and sub-frame timing fixed that.

**Owner's corridor clip** (WhatsApp video, 478×850, 29.7 fps, 10.8 s; not copied into the repo):
- It passes quality as a front view. Four straight stretches were found (1.2–3.2 s away, 3.8–4.9 s towards, 6.4–7.7 s away, 7.8–9.2 s towards), the left and right planted phases alternate, and double support is visible.
- **No metrics were published**: one cycle right after a turn had a 33% stance, so the plausibility check withheld everything.
- With that check switched off, the values disagree with each other (cadence 123 from stride time vs 141 from step time; asymmetry 42% from only 2 cycles), so withholding them was correct. The stretches are too short.

**Tests actually run** (Windows 11, Python 3.11.9):
- Gait engine: **79 tests, all passed** (297 s, including 5 git-ignored real clips).
- Viewer: 4/4.

With view detection, real-clip quality results changed:
- **Beach clip:** now passes as a **front** view (the person walks away from the camera). Only one straight stretch (2.1 s) was found and one event in it was implausible, so the metrics were withheld. A real-person comparison with the side-view cadence (myogait 75.5 / frequency estimate 74.3) was therefore not possible.
- **Other four clips:** fail with `unsupported_view`, plus `body_not_in_frame` / `low_pose_coverage` where those apply.

**Not validated**

- **No real front-view recording has been checked against a reference.** That needs corridor clips with the steps counted by hand (or timed against another system).
- Front-view thresholds were set on one clip and the simulated walker.

**Needed**: 3–5 corridor clips. Camera at the corridor end, about waist height, portrait is fine. Start walking about 5 m away, walk straight towards the camera at a normal pace, and stop about 1.5 m from it. One pass per clip, no turning in the clip. Plus 1–2 clips walking away. Count your steps or note them, so the counts can be compared.

## Evidence-based metric changes (19 Oct 2026)

Every formula was checked against opened sources (`docs/metric-evidence.md`), and the code was changed where the evidence called for it:
- symmetry ratios of swing and stance time replace the step-time symmetry index (Patterson et al. 2010)
- variability needs ≥ 20 cycles (Kroneberg et al. 2019; Commandeur et al. 2024)
- fewer than 10 cycles gives a "low reliability" note (Commandeur et al. 2024)
- recordings under 30 fps get a warning
- the front view reports only cadence, stride time and step time (Stenum et al. 2024; Mehdizadeh et al. 2021)
- every default is tagged evidence / library / engineering

Contract: schema version 3.

**Tests** (Windows, Python 3.11.9): gait engine **84/84 passed** (including 5 git-ignored real clips), viewer 4/4, backend 10/10.

**Open issues found by the review**
- The ESP32-S3-CAM streams ~18–20 fps, below every validated setting (30 fps or more).
- The 6 Hz landmark filter is a convention: Winter's residual analysis is inconclusive at 30 fps.
- Most quality thresholds remain engineering defaults until tuned on recordings from the installed camera.

## Milestone 5 — results (19 Oct 2026)

**Done**

- **Database** (SQLAlchemy + Alembic, SQLite locally): 12 tables based on the FYP1 ERD, with documented deviations (`docs/api.md`). Metrics are stored one row each with value, unit, status and note; assessments have no risk score; trends are computed instead of stored; a `devices` table was added. Migration `4004da119483`.
- **Authentication**: scrypt password hashes; JWT access tokens (60 min); single-use, revocable refresh tokens (only SHA-256 hashes stored); identical error for wrong email and wrong password.
- **Access control**: every elderly user, recording, device and trend request is checked against the signed-in family member. Data that isn't theirs returns 404. Profiles can be shared by email.
- **Recordings**: multipart video upload → 202 → background worker → gait engine → stored quality report, metrics and assessment. Failures are stored with an error code. Recordings left unfinished by a server stop are queued again (up to 3 attempts). Failed analyses can be retried while the video is kept.
- **Privacy**: the video is deleted as soon as analysis finishes (default `FRAME_RETENTION_HOURS=0`) or purged after the configured hours. Deleting a profile removes all its recordings, results, devices and files.
- **Assessment**: `experimental_rules` / `not_assessed` with the reason "rules not configured yet (Milestone 8)". No "normal" label, no risk score.
- **Trends**: measured values per walk, plus walks pooled per day and weighted by cycles; a day is `reliable` at ≥ 10 cycles (Commandeur et al. 2024). Variability and symmetry ratios are not pooled.
- **Devices**: registration with a key shown once and stored hashed; status is `never_seen` until real contact (Milestone 7). Simulated devices are allowed only in demo mode.
- **Docs**: OpenAPI 3.0 at `/api/v1/openapi.json` (a test checks every route is documented), `docs/openapi.json` and `docs/api.md`.

**Tests actually run** (Windows, Python 3.11.9):

- Backend **36/36 passed**. That's 26 new tests, covering auth, access control, profiles and devices, recordings, failure recovery, trends, persistence across restart, migration vs models and OpenAPI coverage, plus one upload through the **real** MediaPipe engine. The other 10 are from M1. `pip-audit`: no known vulnerabilities.
- **End to end on the live server** (thread mode): register → elderly profile → upload of the 7.6 MB beach clip. The upload returned in 0.1 s (202), and analysis finished in 88 s. Quality passed (front view), but the metrics were withheld because the events failed the plausibility check, the same as the engine alone. The video was deleted after analysis. The test account was removed afterwards.

**Not done / limits**

- Device uploads (frame bursts with `X-Device-Key`), heartbeats and real device status come in Milestone 7. Notifications are created in Milestone 8.
- No rate limiting on login yet; no account deletion endpoint yet.
- The background worker is a single in-process thread, which suits a single-instance prototype. Scaling out would need a real job queue.

## Milestone 7 — results (19 Oct 2026)

**Done**

- **Camera protocol** (backend, `X-Device-Key`): heartbeat; open session; frame chunks in the **PGB1** binary format (re-sending an index replaces that chunk); finish, which checks the frame count and that timestamps increase. Sessions that never finish become `failed` / `upload_incomplete` after 10 min, and their frames are deleted. Camera bursts go through the gait engine via `open_frame_burst`, so the frame rate comes from real capture times.
- **Device status from real contact only**: `never_seen`, `online` (contact within 180 s) or `offline`, plus the last heartbeat (firmware, RSSI, heap/PSRAM, temperature, last burst frames and **measured fps**). Migration `8b7f6874af26`.
- **Firmware** moved to **PlatformIO** using the owner's `platformio.ini` from `PIR_Test`:
  - same pin map, camera tuning and PIR pin
  - PIR debounce (200 ms), burst capture into PSRAM at full camera speed, stopped 1.5 s after the PIR goes LOW (max 10 s / 4 MB)
  - upload **after** capture in chunks of 20 frames with 3 retries; 20 s cooldown
  - heartbeat every 60 s; Wi-Fi with a timeout and reconnection
  - the original MJPEG preview kept as an option (`ENABLE_PREVIEW`)
  - Wi-Fi details, server address and device key in a git-ignored `include/secrets.h`
- **Mock device** (`tools/mock_device/mock_device.py`): same protocol; resamples a video to the camera's rate and VGA width; retries with back-off; recordings from devices registered as simulated are labelled `simulated`.
- Fixed while testing: the chunk endpoint read the request body twice (the second read was empty), and `load_engine()` could pick up the outer `gait_engine/` folder as an empty namespace package when run from the repository root.

**Tests actually run** (Windows, Python 3.11.9)

- Backend **47/47** (11 new): the device protocol (key required, real status online/offline, full burst → analysis, simulated labelling, chunk retry, frame-count and timestamp checks, malformed chunks, sessions bound to their device, expiry of unfinished uploads), a 4-chunk burst through the **real** MediaPipe engine (analysed at 20.0 fps), and a migration test that now compares every table's **columns**. `pip-audit`: no known vulnerabilities.
- Mock device 2/2 against a real HTTP server; gait viewer 4/4.
- **Firmware compiled** with PlatformIO 6.2: RAM 15.2%, flash 28.0% (28.9% with the preview); no warnings from `src/main.cpp`.
- **Live run on the running server with the mock device**: the device went `never_seen` → `online`; the beach clip went up as 355 frames in 18 chunks in 5.8 s, was analysed in 66 s at 20.0 fps and labelled `simulated`, and the frames were deleted afterwards. The test account was removed.

**Not tested — needs the board**

- **The firmware has not been flashed or run.** PIR triggering, the real burst frame rate, upload over Wi-Fi, heartbeats and heat under burst load are all untested on hardware.
- Camera orientation: `vflip = 1, hmirror = 0` may mirror the picture left–right if the camera is upside down, which would swap the LEFT/RIGHT labels. Check it in the preview.
- HTTPS (needed for Azure) is not in the firmware yet; that's Milestone 10.

## Front-view robustness (21 Oct 2026, on the owner's corridor videos)

The owner recorded two corridor videos: 23.3 s and 18.7 s, portrait, 29.6 fps, walking away from and back towards the phone several times (about 6–8 steps per pass, by the owner's estimate). Both passed quality as front view, but nothing was published. Splitting them into six single passes and comparing our detector with an independent method showed what was wrong.

**Problems found → fixed**

| Problem | Fix |
| --- | --- |
| A towel on a hook, and a "ghost" pose spanning the person and the background during a turn, were counted as people (`multiple_people` in 2 of 6 passes). The ghost was even **followed as the main person**, because the largest pose was chosen. | A pose is a person only if plausible: legs visible, upright, and for a second person at least half the main person's height and not a duplicate. The person followed is the one continuing from the previous frame (`pose.select_people`). Frames with 2 people in video A: from dozens to 2 of 691. |
| Implausible events near **turns** | Turns detected from the shoulder-width / torso-length ratio and excluded with a 0.5 s margin (`views.turning_mask`) |
| One bad event withheld the whole recording | Only the stretch containing it is dropped; clean stretches are kept |
| Walking **away** unreliable: the two methods disagreed in every away pass | Only walking towards the camera is measured by default (Stenum et al. 2024) |
| Published cadence (120 / stride) differed 6% from step spacing | Cadence = 60 / mean step time, and stride ≈ 2 × step must hold within 10% |
| No second opinion | Independent ankle-distance method (Stenum et al. 2024, re-implemented); publish only when both agree within 10% |
| 29.6 fps phone video flagged as "below 30 fps" | 5% tolerance (warning below 28.5 fps) |
| Found by a new test: `main in plausible` on NumPy arrays raised an error (also hit by the Parkinson clip) | Identity comparison |

**Results with the new code**

| Recording | Result |
| --- | --- |
| Pass A2 (towards) | **Published**: cadence 92.3 steps/min; the methods agree (92.3 / 92.3) |
| Pass A4 (towards) | **Published**: cadence 87.6; methods agree (87.6 / 86.7) |
| **Full video A** | **Published**: cadence 87.9, step time 0.68 s, stride time 1.36 s, from 2 clean towards-stretches (6 cycles, so labelled low reliability); methods agree (87.9 / 88.3) |
| Away passes A3, B1; Oct-19 corridor video | Withheld: "walk towards the camera" |
| Pass B2 and full video B | Withheld: stance phases detected as 86–95% (implausible), so the only towards-stretch was dropped |
| Pass A1 | Fails quality: mostly a turn near the camera; under 2 s of straight walking remains |

The published cadences (88–92 steps/min) are consistent across passes. **None of this is validated against a reference.** The owner's "6–8 steps per pass" is only an estimate, so the values remain labelled experimental.

**Tests**: gait engine **97/97** (new: person selection, turn exclusion, cross-check agreement and disagreement, stretch-level dropping, away withheld by default, fps tolerance); backend 47/47; tools 6/6.

**Still open**: why video B's towards-stretch gives implausibly long stance phases; a reference measurement (steps counted, or a stopwatch) to validate the front view.

## Front view: walking away included (21 Oct 2026, owner's decision)

The owner asked for walking away from the camera to be measured too. Simply enabling it would have let bad stretches through: on the corridor videos, every away stretch gave the still-foot detector **~1.5× too many steps** (136–147 vs 93–99 steps/min from the ankle-distance method).

**Cause and fix**: seen from behind, one stance phase was split in two (the heel lifts before the toes leave the floor, and the legs hide each other). Still periods of one foot less than **0.2 s** apart are now merged into one stance, because a real swing takes ~0.35–0.45 s. Toe-only detection was tried and was worse.

**Rules now**
- Both directions are measured, but **each stretch must pass its own cross-check**: plausible events, and cadence within 10% of the ankle-distance method.
- Results that include walking away carry the note "includes walking away from the camera, which is less precise (Stenum et al. 2024)".
- `front_directions = "towards"` restores the towards-only setting.

**Results**

| Recording | Result |
| --- | --- |
| Full video A | 87.9 steps/min (2 towards stretches; the away stretch was dropped, methods 89 vs 99) |
| **Full video B** | **84.6 steps/min**, from 1 away + 1 towards stretch (previously withheld), labelled as including walking away |
| Oct-19 corridor | Its away stretch passes, but has only 1 cycle, so it's withheld |
| Passes A2 / A4 | 92.3 / 87.6, unchanged |
| Away passes A3, B1 | Dropped: the methods disagree |

All published values fall between 84.6 and 92.3 steps/min. **Caveat**: the away stretch that passed in full video B (86 vs 93) disagreed when the same walk was cut into a separate clip (B1, 85 vs 100.5). Results near the 10% limit depend on where a stretch is cut. Still not validated against a reference.

**Tests**: gait engine **100/100** (new: away measured and labelled, towards-only setting, split-stance merging, a disagreeing stretch dropped while others are kept); backend 47/47; tools 6/6.

## All metrics computed (21 Oct 2026, owner's request)

The owner asked for the `unavailable` metrics to be computed and for the stance phase to be computed in the front view too. Details and evidence: `docs/metric-evidence.md` §7.

| Metric | Side view | Front view |
| --- | --- | --- |
| Cadence, stride time, step time | measured | measured (experimental) |
| Stance % L/R, swing/stance symmetry ratios | measured | **now measured**, labelled not validated |
| Stride-time CV | **now from 4 cycles**, labelled below 20 | **now computed**, labelled |
| Stride length, walking speed | **estimated** with height | **estimated** with height + camera vertical FOV |
| Step width | unavailable (cannot be seen from the side) | **estimated** with height |

- Engine: `SubjectInfo(height_m, camera_vfov_deg)`; `ENGINE_SCHEMA_VERSION` is now "4".
- Backend: `height_cm` on the elderly profile, `camera_vfov_deg` on devices (new `PATCH /elderly/{id}/devices/{device_id}`) and on uploads; migration `2feae9f935e6`. Trends accept estimated values and give their status.
- Viewer: optional height (cm) and vertical FOV (°) fields.

**Synthetic checks only**: a simulated front walker (truth 1.00 m/s, 1.10 m stride, 0.22 m width, 60 % stance) gave 1.003 m/s, 1.112 m, 0.221 m, 56.8 / 58.4 %. The side fixture with 1.70 m gave stride 0.701 m and 0.441 m/s. These test the arithmetic; nothing is validated on real people. The camera FOV of the phone and the ESP32 is not known and was not assumed.

**Tests**: gait engine 104/104; backend 51/51; tools 7/7.

## Accuracy against motion capture (22 Oct 2026, owner's target: ≥ 80 %)

Reference: the **GPJATK** dataset (Kwolek et al. 2019). It has video synchronised with Vicon mocap, 32 people, and front and side cameras. Licence: CC BY-NC-ND plus the release agreement, which the owner accepted. The data stays local.

The protocol was fixed before any result was seen (`docs/accuracy-protocol.md`). Iterating used only the dev set (odd IDs); the test set (even IDs) was run once, on frozen commit `e12825b`.

**Test-set result: all temporal metrics pass in both views.**
- Front: accuracy 0.86–0.98, coverage 0.85–0.90.
- Side: accuracy 0.94–0.98, coverage 0.95–1.00.
- At 20 fps: still all pass.

| | Before (21 Oct code, dev) | After (test set) |
| --- | --- | --- |
| Side cadence | accuracy 0.71, coverage 0.56 | 0.97, 1.00 |
| Front cadence | coverage 0.09–0.18 | 0.94–0.98, 0.90 |
| Front stance % | coverage ~0.1 | 0.86–0.91, 0.85–0.90 |

**Not yet good enough**:
- Front step width: 0.60, labelled as failing the check.
- Stance % runs 4–10 points low, so only a third to two thirds of front walks are within ±10 %.
- Event-time F1: front 0.34, side 0.73.
- No older adults, stroke, corridor or ESP32 data in the reference.

**Also in this change**:
- per-stride records (`gait_strides`), with daily pooling of CV and symmetry from strides
- 95 % bootstrap intervals per metric (`interval`)
- engine schema 5
- migrations `1b978fd50093` and `8cc863f8797a`

**Tests**: gait engine 120/120, backend 53/53, tools 7/7.

## Milestone 4: Random Forest (23 Oct 2026)

**Data**: Van Criekinge et al. 2023, 186 usable participants (138 able-bodied, 48 people 14–139 days after a first stroke). Data CC0, article CC BY 4.0. The protocol was fixed before the data was opened (`docs/m4-protocol.md`).

**Features**: only the camera engine's timing measures. Stance % is taken as higher/lower side, so it is label-free.

**Results**: the test set (38 people) was run once.

| | Balanced accuracy |
| --- | --- |
| Development CV | 0.94 |
| **Test** | **0.91** (95 % CI 0.79–1.00), AUC 0.95, sensitivity 0.90, specificity 0.93 |
| Age-matched (able-bodied ≥ 50) | 0.89 |
| With real front-view camera errors | 0.84 |
| With real side-view camera errors | 0.88 |

It passes the protocol, so the backend uses it (`random_forest`, `gait_rf_v1`). It needs ≥ 10 strides per walk; shorter walks are `not_assessed`. The model card is `training/reports/gait_rf_v1_model_card.md`.

**Honest limits**:
- The model mostly uses cadence and stride/step time, so it is close to a slow-walking detector, and false flags are expected in healthy slow walkers.
- It was trained on subacute stroke, not on gait before a stroke.
- The test set is small.

**Tests**: backend 58/58 (new: the model is used only with a passing, matching card; flag / no flag / not assessed).

## Milestone 4 v2 (23 Oct 2026)

**What changed**:
- Added age and a label-free step-time symmetry ratio.
- Healthy slow walkers (Schreiber & Moissenet 2019) are now in training.
- Training uses real camera errors.
- The threshold is set for specificity 0.95, and every assessment comes with an explanation.

**Data**: Voisard et al. 2025 (49 stroke, 73 healthy, other cohorts) is the **external test** and was run once (`docs/m4-v2-protocol.md`).

| External test | v1 | **v2** |
| --- | --- | --- |
| Balanced accuracy | 0.76 | **0.86** (0.79–0.92) |
| Specificity | 0.70 | **0.92** |
| With front-view camera errors | 0.70 | **0.84** |

**Internal finding**: once healthy slow walkers are included, v1's features drop from 0.93 to 0.84. v1 had largely learned "slow = stroke". v2 flags 3 % of the slowest healthy walkers; a model on v1's features flags 30 %.

**Honest limits**:
- The model is not stroke-specific: it flags 78–80 % of people with hip or knee osteoarthritis.
- Age-matched external balanced accuracy is 0.75 (v1: 0.78).

**Engine**: new `step_time_symmetry_ratio` (schema 6) and sub-frame ankle-distance peaks. GPJATK accuracy is unchanged or slightly better (front test cadence MAE 4.04 → 3.75).

**Tests**: gait engine 121/121, backend 59/59.

## Milestone 8: alerts, personal baseline, notifications (23 Oct 2026)

Rules fixed before implementation in `docs/m8-protocol.md`. They cover FYP objective 3, UC4 and UC6. Every number is a configurable design choice, not a validated threshold.

**Done**
- **Alert rules** (`backend/app/alerts.py`), run after each analysed walk:
  - `gait_pattern_flag`: the Random Forest flagged a walk (once per person per local day).
  - `gait_pattern_flag_repeated`: flags on ≥ 2 days within 7 days (once per window).
  - `gait_change`: today's pooled cadence is below the person's own baseline by more than 3 SD and by more than the engine's GPJATK error (2.6 steps/min side, 5.5 front). The baseline needs ≥ 7 reliable days in the last 28, kept apart by view and by real vs simulated. Only cadence alerts, because it is the only baseline metric validated against mocap; the others are shown as information.
  - `device_offline`: once per offline episode. The check waits one offline interval after a server restart, so a restart does not report every camera as offline.
- **Notifications**: one inbox row per linked family member. `dedup_key` is unique per member, so every check can be repeated safely. `push_status` is separate: `not_configured` (no push service yet), `muted` (the member turned notifications off; the inbox still has it), `sent` or `failed`, with up to 3 retries.
- **Failure recovery**: an alert error never fails the analysis. A sweep thread (every 5 min) re-checks finished walks from the last 24 h whose alerts never ran, checks devices and retries pushes.
- **Wording**: no "normal" and no diagnosis. Flag and change messages end with the FAST advice (call 999) and say the system cannot detect those signs. Alerts from simulated data are marked `[Simulated]`.
- **API**: `GET /elderly/{id}/baseline`, `POST /notifications/read-all`; notifications now carry `details`, `elderly_id`, `push_status`.
- **Days are local** (`LOCAL_TIMEZONE`, Asia/Kuala_Lumpur), for trends too. Before this, a "day" ran from 08:00 to 08:00 Malaysian time.
- Migration `c4e1a9d2b7f3` recreates `notifications` (it had never been written to: 0 rows) and adds `monitoring_sessions.alerts_checked_at`. The worker no longer starts when the database schema is behind the code, which had made `flask db upgrade` fail.

**Tests actually run**
- Backend **79/79** (20 new), gait engine 121/121.
- Migration tested upgrade → downgrade → upgrade on a copy of the dev database (57 recordings kept); `flask db check` reports no difference from the models. The dev database is upgraded (backup at `backend/instance/papa_go.before-m8.db`, git-ignored).
- **Dry run on the real dev data** (a copy): 53 ESP32 recordings from one day; 1 passed quality and none was assessed by the model, so **no gait alert fired, and none could have**. The ESP32 camera, offline since 22 Oct 23:15, produced exactly one `device_offline` notification over two checks.

**Not done / not tested**
- **No push notification has been sent to a phone.** Push needs Firebase and the Flutter app (M6), then Azure (M10).
- No alert rule has been tested on real older adults or on anyone before a stroke. A slow decline over weeks moves the baseline and may never alert.

## Milestone 6: Flutter app connected to the backend (23 Oct 2026)

The prototype's 13 screens with built-in sample values were replaced by an app that only shows what `/api/v1` returns. Design decisions, and which recommendations of the two design skills (ui-ux-pro-max, frontend-design) were kept or rejected, are in `mobile/DESIGN.md`.

**Done**
- **API layer** (`mobile/lib/src/api/`):
  - Reads the `{data, error, meta}` envelope; errors arrive as `ApiException` with the server's code and field details.
  - The access token is kept in memory only. The refresh token is in secure storage (Keystore / Keychain / WebCrypto).
  - Parallel calls share one refresh, because each refresh token works once.
  - The server address comes from `--dart-define=API_BASE_URL`, never from the code.
- **Screens**:
  - Sign in, register, first person.
  - Today: a 24-hour walk strip, cadence against the baseline, camera status.
  - Walks: paginated list; walk detail with outcome, reasons, server disclaimer, and every metric with Measured / Estimated / Not available and the engine's note; retry, delete, video upload.
  - Trends: chart plus table, reliable days filled; the personal baseline, side or front, real or simulated.
  - Alerts: inbox, unread badge, mark read or read all, push status.
  - Settings: profile, phone notifications switch, the person's height, cameras (the key is shown once), sharing, add a person, sign out.
- **Rules kept on screen**:
  - "No flag raised", never "normal". No model score, no percentage.
  - The not-a-diagnosis line and the FAST advice wherever an outcome or alert appears.
  - The front-view note on every front walk.
  - A "Simulated" tag (dashed outline and the word) wherever simulated data appears.
- **FYP1 prototype screens replaced**:
  - Video playback → walk measurements, because videos are deleted after analysis.
  - "Alert sensitivity" → nothing, because the rules are fixed design choices.
  - "Forgot password" → nothing, because the backend has no reset flow.
- **Backend**: optional CORS for exact origins in `CORS_ORIGINS`, needed by the web build only. It is off by default, and `*` is refused.
- Atkinson Hyperlegible font bundled (OFL). New dependencies recorded in `THIRD_PARTY_NOTICES.md`.

**Tests actually run**
- `flutter analyze`: no issues.
- `flutter test`: **19/19**:
  - API client 8;
  - wording and medical-safety rules, plus model parsing, 6;
  - WCAG contrast of every text colour in light and dark 2;
  - walk-detail widget 3.
- Backend **83/83** (4 new CORS tests).
- **Live check, Flutter web in a browser (375×812) against the local backend** (thread mode, demo mode), driven through the app's accessibility tree:
  - Registered a test family account and added a person (78, male, 165 cm). The height range check worked. Reloading the page restored the session from the stored refresh token.
  - Mock camera (simulated) uploads:
    - 3 clips from `gait_engine/tests/clips` failed quality, correctly: body out of frame, treadmill, the orbiting mannequin.
    - 3 GPJATK sequences (p10s1, cameras 1–3) passed: 2 side, 1 front.
    - All 6 were `not_assessed` by the model, with fewer than 10 cycles each.
  - The app showed all of this as the server returned it:
    - The front walk had its cadence withheld (the two front methods disagreed), with the note.
    - Trends pooled the 2 side walks into one reliable day: 10 cycles, 111 steps/min.
    - The baseline read "building, 0 of 7 days".
  - After the mock camera stopped, the server's sweep raised a real `device_offline` alert (`[Simulated]`, `push_status = not_configured`). The app showed the badge, the alert and its detail, and opening it marked it read on the server.
  - Registering a simulated camera from Settings returned its key once.
  - Dark mode was checked on Today.
- Problems found in that run and fixed:
  - Truncated title, helper and error text.
  - Dropdown text in the wrong size.
  - Overlapping strip marks.
  - "Simulated" written twice.
  - Chart axis labels overlapping.
  - A trailing comma in rows.

**Not done / not tested**
- **Android emulator (24 Oct 2026)**:
  - Debug APK built (`flutter build apk --debug`, first Gradle build about 16 min) and installed on the Android Studio emulator `Medium_Phone` (Android 17, API 37.1), using `API_BASE_URL=http://10.0.2.2:5000/api/v1`.
  - Signing in with the test account worked: the refresh token was stored in the Android Keystore.
  - Today, Walks and a walk's detail showed the same server data as on the web, with the font, the Simulated tags and the measurement labels.
  - Cleartext http is allowed in **debug builds only** (`android/app/src/debug/AndroidManifest.xml`); the release manifest now has the Internet permission and keeps cleartext blocked.
  - The emulator runs on UTC, so the walks of 23 Oct 15:59 Malaysian time showed as "Yesterday, 07:59". The app uses the phone's time zone and the server's daily values use `LOCAL_TIMEZONE`; on a phone set to Malaysian time they agree.
- **Not run on a real phone, and the upload file picker was not tried on Android.** A phone on Wi-Fi needs the backend bound to the LAN address (`--host 0.0.0.0`) and the Windows firewall opened by the owner. The Android `applicationId` is still `com.example.flutter_application_1`; set the real one before registering with Firebase.
- **No push notifications**: Firebase is not set up, so alerts are in-app only.
- No real flagged walk or `gait_change` alert has been shown in the app, because none occurred. The widget tests cover the flagged layout with test fixtures.
- Screen readers (TalkBack) not tried. Only the accessibility tree was read in the browser.
- The Flutter SDK path contains a space, which breaks `flutter test` / `flutter build`. Call it by its 8.3 short path (`mobile/README.md`).

### M6 redesign in the FYP1 prototype's style (24 Oct 2026)

The owner judged the first M6 design cluttered and without character, and asked for the look of their FYP1 prototype, named GaitSafe AI with its logo. The UI layer was rebuilt; the API client, session, wording rules and tests were kept. Decisions are in `mobile/DESIGN.md`.

- Four tabs as in the prototype: Home, Analysis, Notifications, Profile. The prototype's blue, waves, cards, stat tiles, status banner, ring, trend card and pill navigation bar are back.
- Prototype content that the rules forbid was replaced with real data:
  - risk score / "LOW RISK" → outcome badge plus a ring of today's gait cycles out of 10;
  - "High Stroke Risk" → amber "Walk flagged";
  - video → measurements;
  - speed / stride length tiles → measured timing values;
  - baseline line → the person's real baseline.
- Less clutter:
  - The not-a-diagnosis text is one line that opens the full text; the 999 box appears only on flagged walks and gait alerts.
  - Simulated data is marked once per screen plus on each detail.
  - Engine notes are folded.
- The prototype's banner green failed 4.5:1 (4.0:1) and was darkened. A fixed-ratio grid that cut off tiles at larger text was replaced. Both were found by the tests.
- **Tests**: `flutter analyze` no issues; `flutter test` 19/19.
- **Checked on the Android emulator** (Medium_Phone, time zone set to Asia/Kuala_Lumpur) against the local backend, with 3 new GPJATK walks sent through the mock camera:
  - Home: no alert today, 3 walks, 16 of 10 cycles, cadence 108 and stride time 1.12 (reliable day), "learning the usual, 1 of 7 days".
  - Analysis: 2 daily points, average 110, 2 reliable days, baseline still being learned.
  - Notifications: the offline alert from 23 Oct.
  - Profile.
  - A walk's detail.
- Not checked after the redesign: login and register screens on Android (the session was restored), the upload screen, and the web build in a browser (positional input in the canvas was unreliable).

### M6 third design pass (24 Oct 2026)

The owner still found the screens cluttered and plain, and asked for the design of well-known phone apps. The GaitSafe AI brand stays. The structure now follows Apple Health / iOS / Oura patterns (details in `mobile/DESIGN.md`):
- a flat grey page and borderless white cards;
- one card anatomy throughout, and one hero card on Home;
- grouped lists for Profile, alerts and measurements;
- a plain tab bar, a rounded segmented control, and four text sizes.

Profile and Settings were merged into one grouped screen.

- **Tests**: `flutter analyze` no issues; `flutter test` 19/19 (the contrast test now checks every category colour and the tinted notes).
- **Checked on the Android emulator** against the local backend:
  - login;
  - Home: 3 walks, "1 alert to read" (a real `device_offline` alert raised today by the server), 16 of 10 cycles, cadence 108 with a sparkline, stride 1.12, learning the usual 1 of 7;
  - Analysis: average 110, 2 reliable days, usual still being learned, compared-with-usual list;
  - Notifications with 2 offline alerts;
  - Profile;
  - a walk's detail.
- On one reinstall the app came up logged out and needed the password again. On the next reinstall the session was restored. The cause was not found; it may be the refresh-token rotation when the app is stopped mid-refresh.

## Daily pooled gait assessment (25 Oct 2026)

**Problem**: the model needs ≥ 10 strides per walk, while corridor walks have about 2–6. So in practice every walk was `not_assessed` and no flag alert could ever fire.

**Evidence first**: `training/m4/experiment_walk_length.py` scored the frozen v2 model on Voisard walks cut to 5 strides. Voisard is reused here, so this is a sensitivity analysis.
- Scoring each short walk on its own: balanced accuracy 0.83, but **34 % of healthy people would be flagged on a day of ~7 walks**.
- Pooling the day once: about 12 %.

**Rules fixed first**: `docs/m4-daily-protocol.md`.

**Done**
- `gait_engine/pooled.py`: the training features rebuilt from stored strides, with no step across a dropped stride.
- Backend:
  - `day_assessments` table, migration `de8f3bf84af5`;
  - `app/day_assessment.py`: "today so far" (never stored, never alerts) and a final check per day, view and real/simulated, once, ≥ 30 min after local midnight, after that day's walks are analysed;
  - `gait_pattern_flag` and `_repeated` now come only from final days; flagged walks no longer alert;
  - new endpoint `GET /elderly/{id}/day-assessments`.
- Privacy fix found on the way: deleting a person left their notifications behind (SQLite does not enforce the cascade). They are now deleted, with a test.
- App: a "Gait check, whole day" card on Home and a "Daily gait checks" list in Analysis.

**Tests actually run**: gait engine **128/128**; backend **93/93**; app analyze clean and 19/19. Real-data equivalence: 116 of 122 Voisard people identical, the rest within 0.8 % for the expected reason.

**Live** (dev DB, real model, simulated walks):
- 23 Oct: 10 strides, no flag.
- 24 Oct: 16 strides, flagged (score 0.203 vs 0.185), one alert.
- Today so far: flagged, and no alert sent, as designed.
- These flags are false: young GPJATK walkers against a 78-year-old test profile.
- Front walks whose timing the engine withheld add no strides, so the corridor's front view depends on the engine publishing front timing (problem 1).

**Not done / limits**
- No real older adult or ESP32 day has been assessed.
- A flag reaches the family the morning after.
- Walks uploaded after their day was finalized are not added to it.
- Found while testing, not fixed: if the server is unreachable when the app starts, the app shows the login screen even though the saved token is still valid. This is the likely cause of the earlier unexplained logouts.

## Owner's webcam walks: all 10 analysed (25 Oct 2026)

The owner recorded 10 walks in the living room (laptop webcam, 1280×720, only **15 fps** in the evening light, shiny floor with reflections): 4 side views, 6 front views. With the engine as it was, **8 of 10** gave results; 2 front-view walks failed (`body_not_in_frame`, `unsupported_view`).

**Why they failed**
- MediaPipe lost the clearly visible walker for 3–4 frames at a time (probably the reflection under the feet), so the walk was cut into pieces shorter than the 1 s a stretch needs.
- Single wrong pose frames (torso 164 → 52 → 147 px) also split one walk into two.

**Changes** (details and GPJATK re-check in `docs/accuracy-protocol.md`, "Changes")
- Pose: a frame where nobody is found, shortly after the person was seen, is retried on a crop around them. Frames with a pose are never changed.
- View decision: pose drop-outs up to 0.3 s are bridged. Measurements still use only real pose frames.
- Tried and dropped: a median filter on the body size (it cut short GPJATK walks); interpolating landmarks across gaps for the measurements (made one of the owner's walks worse and did not fix the other).

**Result**: all 10 walks give results through the real engine (`analyse()` from the video file). GPJATK: no walk got worse in dev or test, and front-away coverage rose slightly in both.

**Limits, stated honestly**
- The first front walk (01:22:59) has only **2 cycles** of usable walking (the person is lost far away and walks out of the picture near the camera). Its cadence (99) and stride time (1.42 s, about 85 steps/min) disagree, so treat it as a rough value. Most walks have fewer than 10 cycles and carry the "low reliability" warning; the daily pooled assessment exists for that reason.
- 15 fps is half the 30 fps of the validation studies; the result carries a warning.
- There is no reference (mocap or manual count) for the owner's walks, so their accuracy is unknown.

## Front view, unsteady walking and falls (26 Oct 2026)

Owner's request: improve the front-view algorithm, add alerts for clearly unsteady walking and falls, and find older-adult video data. Details and every number: `docs/accuracy-protocol.md` ("Changes", 26 Oct) and `docs/stability-protocol.md` (fixed before the new data was opened).

**Front view (GPJATK dev set)**
- Kept: each front-view stride now carries the stance % of its whole still-foot stance (207 of 253 dev strides; accuracy 0.888), so front walks count in the daily pooled symmetry. Published metrics unchanged.
- Rejected on evidence: left/right from image position (MediaPipe's own labels are already right in 97–100 % of frames; stance accuracy fell) and a separate stance threshold for walking away (coverage fell from 0.98 to 0.34–0.85).
- Finding: the reference has 5.8 whole stances per walk; about 3 are cut by the start or end of the usable stretch. Only longer recordings (the 45 s firmware plan) can recover them.

**Data, approved by the owner**: Toronto Older Adults Gait Archive (14 people aged 75–99, CC0) and CAUCAFall (10 adults, simulated falls and daily activities, CC BY 4.0). Both stay local.

**Results (run once each)**

| Check | Result | Decision |
| --- | --- | --- |
| Front cadence on older adults (Toronto, vs Xsens, 11 people) | 0.835 by the pre-set rule (passes); 0.913 after removing turns from the reference (decided after the result). 4 of 11 still 12–20 % too high | Passes, with an open problem: over-counting for some slow walkers |
| Sideways sway vs balance (Toronto, 14 people) | ρ with Berg = −0.11 (needed ≤ −0.5); 1 person flagged | **Fails**: shown as information only, **no alert** |
| Fall detector (CAUCAFall test subjects) | sensitivity 0.72, specificity 0.88 (needed ≥ 0.90 each; dev was 0.84 / 1.00) | **Fails**: **not shipped** |

Neither the sway measure nor the fall detector (`gait_engine/stability.py`) is wired into the analysis or the alerts.

**Tests**: gait engine 141/141 (incl. new `test_stability.py`, `test_pose_retry.py`), backend 93/93 (the per-chunk presence check and its 2 tests were removed: the agreed firmware plan stops recording on camera motion instead).
