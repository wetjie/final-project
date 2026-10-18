# Papa Go v2 — AIoT Vision Gait Analysis for Stroke Risk Awareness

Final Year Project, Lim Wet Jie (B240022A), Southern University College. Supervisor: Ts. So Yong Quay.

> **Not a medical device.** This prototype monitors walking patterns to raise *awareness* of possible abnormal gait. It does not diagnose, predict or rule out stroke. "No flag raised" is not evidence of normal gait.

## How it works

PIR motion → ESP32-S3-CAM captures a JPEG burst → upload to Flask backend → MediaPipe pose → gait measurements → assessment (Random Forest only if a validated model exists, otherwise experimental rules) → database → family notification → Flutter app.

## Repository layout

| Folder | Contents | Status |
| --- | --- | --- |
| `backend/` | Flask REST API, config, tests | M1: app factory, health check, JSON envelope |
| `gait_engine/` | Pose + gait analysis package | M3: input, pose, quality checks, gait timing metrics (`analyse()`) |
| `training/` | Random Forest training/evaluation on real labelled data | M4 |
| `mobile/` | Flutter app for family members (from your UI prototype) | UI only, static data; wired to API in M6 |
| `firmware/` | ESP32-S3-CAM Arduino sketch | Your MJPEG + PIR code; upload in M7 |
| `tools/mock_device/` | Simulated camera for development | M7 |
| `migrations/` | Alembic migrations | M5 |
| `deploy/azure/` | Azure configuration | M10 |
| `docs/` | Architecture, milestones, licence audit | Ongoing |

## Prerequisites (Windows)

- Python **3.12** (64-bit) from python.org — tick "Add to PATH"
- Flutter (stable) + Android Studio or a connected Android phone
- Arduino IDE 2 with "esp32 by Espressif"
- Git

## Backend — first run (PowerShell)

```powershell
cd papa_go_v2\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into SECRET_KEY in .env
flask --app wsgi run --debug
```

Check it: open <http://127.0.0.1:5000/api/v1/health> — expect `"status": "ok"` and `"database": "ok"`.

Run the tests:

```powershell
cd papa_go_v2\backend
python -m pytest
pip-audit -r requirements.txt
```

## Gait engine

Install its requirements and download the MediaPipe pose model once (about 31 MB, git-ignored):

```powershell
cd papa_go_v2\gait_engine
pip install -r requirements.txt
python scripts\download_pose_model.py
```

Run the tests:

```powershell
python -m unittest discover -s tests -v
```

Analyse a walking recording. This prints the full result as JSON: quality report, gait metrics with `measured` / `unavailable` status, and engine versions. Exit code 0 means the recording passed the quality checks; 1 means it did not.

```powershell
python -m gait_engine path\to\clip.mp4
python -m gait_engine path\to\frames_folder --fps 20
python -m gait_engine path\to\clip.mp4 --origin simulated
```

**How to record:** use a fixed camera beside the walking path, so the view is side-on. Keep the whole body in view, from head to feet, and walk 2–4 m across the picture. Walking towards the camera, on the spot, or with a moving camera fails the `not_side_view` / `not_walking_across` checks.

Only timing metrics are measured: cadence, stride and step time, stance %, step-time asymmetry and stride-time variability. Stride length, step width and walking speed are always `unavailable`, because one uncalibrated camera cannot measure metres.

To test with your own walking clips, put them in `gait_engine\tests\clips\`. Clips are git-ignored and never committed. Thresholds are engineering defaults in `gait_engine/config.py`, not clinical values. You can override them with environment variables such as `GAIT_QUALITY_MIN_FPS=12` or `GAIT_ANALYSIS_MIN_CYCLES=3`.

## Mobile app

```powershell
cd papa_go_v2\mobile
flutter pub get
flutter run
```

The screens still show built-in sample data; they are connected to the backend in Milestone 6.

## Firmware

See [`firmware/README.md`](firmware/README.md). Copy `secrets.h.example` to `secrets.h` before building.

## Configuration

All settings come from environment variables (`backend/.env`, see `.env.example`). No secrets, paths or IP addresses are hard-coded. Frames are deleted after analysis unless `FRAME_RETENTION_HOURS` is raised.

## Data labelling

Every recording is tagged `device`, `local_video` or `simulated`. Every measurement is `measured`, `estimated` (with its assumption) or `unavailable`. The app shows these labels.

## Licences

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and [`docs/license-audit.md`](docs/license-audit.md).

## Progress

See [`docs/milestones.md`](docs/milestones.md).
