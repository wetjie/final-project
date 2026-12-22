# GaitSafe AI — AIoT-Based Vision Gait Analysis System for Abnormal Gait Awareness in Elderly Living Alone

Final Year Project, Lim Wet Jie (B240022A), Southern University College. Supervisor: Ts. So Yong Quay.

> **Not a medical device.** This prototype monitors walking patterns to raise *awareness* of possible abnormal gait. It does not diagnose, predict or rule out stroke. "No flag raised" is not evidence of normal gait.

## How it works

PIR motion → ESP32-S3-CAM captures a JPEG burst → upload to Flask backend → MediaPipe pose → gait measurements → assessment (Random Forest only if a validated model exists, otherwise experimental rules) → database → family notification → Flutter app.

## Repository layout

| Folder | Contents | Status |
| --- | --- | --- |
| `backend/` | Flask REST API, database, auth, background analysis | Accounts, people looked after, cameras, recordings, daily check, live fall check, alerts, push, password reset |
| `gait_engine/` | Pose + gait analysis package | Pose, quality checks, gait timing metrics for side and front view (`analyse()`) |
| `training/` | Random Forest training and evaluation on real labelled data, and the experiments behind each rule | v2 model in use |
| `mobile/` | Flutter app for family members (English / Chinese) | Connected to the backend; runs on an Android phone |
| `firmware/` | ESP32-S3-CAM firmware (PlatformIO) | PIR-triggered recording, live frames, chunked upload, Bluetooth binding; runs on the board |
| `tools/gait_viewer/` | Local developer page: upload a video, see skeleton, quality checks, metrics, gait events | Developer tool |
| `tools/mock_device/` | Simulated camera (same protocol as the firmware) | Data labelled simulated |
| `migrations/` | Alembic migrations | Database schema history |
| `deploy/azure/` | Azure App Service: package builder, start-up script, notes | Deployed |
| `functions/` | Azure Functions: walk analysis and timed jobs (`docs/azure-functions.md`) | Deployed |
| `docs/` | API guide, test protocols, metric evidence, issue log, licence audit | - |

## Prerequisites (Windows)

- Python **3.12** (64-bit) from python.org — tick "Add to PATH"
- Flutter (stable) + Android Studio or a connected Android phone
- PlatformIO (`pip install platformio`) to build the camera firmware
- Git

## Backend — first run (PowerShell)

The backend analyses uploads with the gait engine, so it needs the gait engine's requirements and pose model too (see [Gait engine](#gait-engine)).

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -r ..\gait_engine\requirements.txt
copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into SECRET_KEY in .env
flask --app wsgi db upgrade        # creates / updates the database (SQLite in backend\instance\)
flask --app wsgi run --port 5000
```

Check it:
- <http://127.0.0.1:5000/api/v1/health> should show `"status": "ok"` and `"database": "ok"`.
- The API description is at <http://127.0.0.1:5000/api/v1/openapi.json>, and the guide is in `docs/api.md`.

Uploads are analysed by a background worker. The upload returns at once with `202` and `status: queued`; poll `GET /api/v1/recordings/<id>` until the status is `done` or `failed`. Videos are deleted as soon as analysis finishes (`FRAME_RETENTION_HOURS=0`).

Run the tests:

```powershell
cd backend
python -m pytest
pip-audit -r requirements.txt
```

## Gait engine

Install its requirements and download the MediaPipe pose model once (about 31 MB, git-ignored):

```powershell
cd gait_engine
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

**How to record.** Use a fixed camera, never hand-held, keep the whole body in view, and use good light with one person. Two placements are supported:

| View | Camera | Walk | Method |
| --- | --- | --- | --- |
| **Side** | Beside the walking path, about 3 m away | 2–4 m across the picture | myogait's Zeni method (published; cadence cross-checked) |
| **Front** (corridor) | At the end of a corridor, about eye or waist height | Straight towards or away from the camera (walking away is less precise and is labelled so) | **Experimental** still-foot detector, cross-checked on every stretch against an independent ankle-distance method (Stenum et al. 2024). Turns are excluded automatically; a stretch is used only if both methods agree within 10%. Every value carries the note "experimental, not yet validated" |

Walking on the spot, diagonally, or with a moving camera fails with `unsupported_view`. In a front-view recording, frames where the person is too close to fit in the picture are left out of the analysis automatically.

Both views report cadence, stride and step time, stance %, swing- and stance-time symmetry ratios, and stride-time variability (from 4 cycles; labelled below 20). Checked against motion capture (GPJATK, held-out test set), cadence, stride time, step time and stance % reach 86–98 % accuracy in both views; see `docs/accuracy-protocol.md` for the numbers and their limits (healthy adults in a lab, not older adults or the ESP32). Front-view values beyond cadence, stride and step time are labelled as not validated. Values from fewer than 10 cycles are labelled low reliability, and recordings under 30 fps carry a warning. Stride length, walking speed and step width are only ever **estimated**: they need the person's height (and, for front-view speed and stride length, the camera's vertical field of view); without them they are `unavailable`. Every formula and threshold is listed with its source, or marked as an engineering default, in `docs/metric-evidence.md`.

To test with your own walking clips, put them in `gait_engine\tests\clips\`. Clips are git-ignored and never committed. Thresholds are engineering defaults in `gait_engine/config.py`, not clinical values. You can override them with environment variables such as `GAIT_QUALITY_MIN_FPS=12` or `GAIT_ANALYSIS_MIN_CYCLES=3`.

## Gait viewer (developer tool)

A local web page for inspecting the gait engine. It is **not** the family app: there's no login, and it listens on 127.0.0.1 only.

```powershell
# from the project folder
.venv\Scripts\python.exe tools\gait_viewer\app.py
```

Open <http://127.0.0.1:5050>, then choose or drag in a video (mp4 / mov / avi / webm / ogv / mkv, up to 200 MB and 60 s). The page shows:

- the video with the detected skeleton overlaid (left side blue, right side orange). If the browser can't play the format, it shows a frame-by-frame skeleton view instead.
- the quality checks, with the reason for each failure
- the gait metrics with `measured` / `unavailable` status
- a timeline of heel strikes and toe-offs; click it to jump the video to that moment.

"Diagnostic" mode also computes metrics for a recording that failed the quality checks. These are labelled as not a result and are only for debugging.

Uploaded videos stay in a temporary folder so they can be played back. They are deleted with **删除视频** (Delete video) or when the server stops. Analysis took about 45 s per 10 s of 720p video on the owner's PC. Tests: `python -m pytest tools/gait_viewer`.

## Mobile app

```powershell
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=https://<server>/api/v1
```

This opens the connected GaitSafe AI app. `flutter run -t lib/main_demo.dart` opens the sample-data app that was used for the user testing.

## Firmware

PlatformIO project in `firmware/gaitsafe_cam`. See `firmware/README.md` for setup (device key, `secrets.h`, PC address) and the `pio run` / `pio run -t upload` commands. The board needs to reach the backend, so start Flask with `--host 0.0.0.0`.

To run without hardware, use the mock device (`tools/mock_device/README.md`). Its recordings are labelled simulated.

## Configuration

All settings come from environment variables (`backend/.env`, see `.env.example`). No secrets, paths or IP addresses are hard-coded. Frames are deleted after analysis unless `FRAME_RETENTION_HOURS` is raised.

## Data labelling

Every recording is tagged `device`, `local_video` or `simulated`. Every measurement is `measured`, `estimated` (with its assumption) or `unavailable`. The app shows these labels.

## Licences

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and [`docs/license-audit.md`](docs/license-audit.md).

## Progress

See [`docs/milestones.md`](docs/milestones.md).
