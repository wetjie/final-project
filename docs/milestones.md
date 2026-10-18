# Milestones

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project structure, dependencies, configuration, README | Done (tests run on Windows) |
| 2 | Video/frame input, pose estimation, landmark quality checks | In review (not yet run on a real person) |
| 3 | Step detection, cadence and supported gait measurements | Not started |
| 4 | Random Forest training and evaluation on real labelled data | Not started |
| 5 | Flask API, authentication, database, persistent records | Not started |
| 6 | Flutter app connected to the backend | Not started |
| 7 | PIR, ESP32-S3-CAM uploads, device status, mock device | Not started |
| 8 | Event notifications, deduplication, failure recovery | Not started |
| 9 | End-to-end tests and fixes | Not started |
| 10 | Azure deployment configuration and documentation | Not started |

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
- `gait_engine/quality.py`: explicit failure reasons: `no_frames`, `corrupt_frames`, `frame_rate_unknown`, `low_frame_rate`, `too_short`, `too_dark`, `too_bright`, `no_person`, `low_pose_coverage`, `multiple_people` and `low_leg_visibility`. All problems found are reported together.
- `gait_engine/config.py`: input limits, model path and quality thresholds, overridable by environment variables. **The thresholds are engineering defaults, not clinical or validated values.** Tune them on clips from the installed camera.
- `gait_engine.check_recording()` and the `python -m gait_engine <clip>` CLI. Unreadable input becomes a failed quality report, never a crash. A missing model raises a clear error.
- `scripts/download_pose_model.py`: fetches `pose_landmarker_heavy.task` (30,664,242 bytes, sha256 `64437af8…fcbc7b`, Apache-2.0) into the git-ignored `gait_engine/models/`.
- `analyse()` still raises `NotImplementedError` until Milestone 3 adds the measurements.

**Tests actually run** (Windows 11, Python 3.11.9, mediapipe 1.1.1, myogait 0.9.1)

- Gait engine: 49 tests: **48 passed, 1 skipped**. The 49 include the 14 contract tests from M1, plus input tests, quality-rule tests on constructed pose data, pivot-format tests and pipeline tests. The pipeline tests run the real model on synthetic recordings: a dark room, an empty/noise scene, a short clip, a non-video file, an empty burst and a burst with corrupt frames.
- myogait's `normalize()` accepts the pivot produced by `to_myogait_pivot()`.
- Backend: 10/10 still pass.

**Not tested — needs your recordings**

- **Pose detection on a real person has not been tested.** All recordings used so far are synthetic and contain no person. No real walking clip exists yet, so `RealClipTests` was skipped. Put 2–3 side-view clips in `gait_engine/tests/clips/` and run the tests again.
- The `multiple_people` and `low_leg_visibility` rules were tested only on constructed pose data, not on video with real people.
- Quality thresholds have not been tuned on footage from the ESP32-S3-CAM.
- Processing speed on long recordings was not measured. On the synthetic clips, the heavy model on this PC's CPU took about 1–2 s per 80 VGA frames, including model loading. Those frames had no person in view, so frames with a person may take longer.
