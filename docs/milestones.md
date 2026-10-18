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

**Not run — please run on your PC**

- Backend tests (`python -m pytest`, 10 tests): Flask could not be installed in this session because package downloads are blocked.
- `pip install` of all requirements on Windows; `pip-audit`.
- `flutter pub get` / `flutter analyze`: Flutter is not available here.
- Firmware compile/upload: no Arduino toolchain or board here.

**Known issues carried forward**

- `mobile/test/widget_test.dart` is Flutter's default counter test; it imports `flutter_application_1` and `MyApp`, which no longer exist, so `flutter test` will fail. Replaced in Milestone 6.
- The mobile screens use hard-coded sample values (e.g. weekly walking speeds); they are not real results and will be replaced by API data in Milestone 6.
- `mobile/pubspec.yaml` pins `fl_chart ^0.68.0`; current is 1.2.0. Upgrade in Milestone 6.
