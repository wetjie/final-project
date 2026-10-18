# Milestones

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project structure, dependencies, configuration, README | In review |
| 2 | Video/frame input, pose estimation, landmark quality checks | Not started |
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
