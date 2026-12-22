# Azure deployment (Milestone 10)

Development runs on the owner's PC; the family app and the camera use Azure. The web app can be switched off when it is
not needed, to save credit (below). Since 29 Nov 2026 the walk analysis and the timed jobs run in Azure Functions:
`docs/azure-functions.md`.

## Resources (resource group `gaitguard-rg`, region **Malaysia West**)

| Resource | Name | Size | Price (Azure retail, Malaysia West, Nov 2026) |
| --- | --- | --- | --- |
| App Service plan (Linux) | `gaitguard-plan-b240022a` | B1 (1 core, 1.75 GB) when testing, F1 (free) otherwise | B1 US$0.017/h |
| Web App (Python 3.12) | `gaitguard-api-b240022a` | `https://gaitguard-api-b240022a.azurewebsites.net` | - |
| Azure Database for MySQL Flexible Server 8.0 | `gaitguard-mysql-b240022a`, database `papa_go` | Burstable B1ms, 20 GB, no high availability | US$0.0234/h running; storage US$0.124/GB-month, also while stopped |

Southeast Asia had no B1 quota on this subscription (0), so the app and the database are in Malaysia West. The
subscription may only deploy to Southeast Asia, Malaysia West, Indonesia Central, Japan East and Korea Central.
The Function app and its storage account are described in `docs/azure-functions.md`.

MySQL accepts connections from Azure services only (no rule for any PC); TLS is required.

## Settings (App Service application settings, never in the repository)

First deployment, 16 Nov 2026. Changed since: `ANALYSIS_MODE=queue`, `PUSH_PROVIDER=fcm`, `FRAME_RETENTION_HOURS=168`,
`BASELINE_DAYS=60`, and `UPLOAD_DIR` on the shared recordings mount.

`APP_ENV=production`, `SECRET_KEY`, `DATABASE_URL` (`mysql+pymysql://...@gaitguard-mysql-b240022a.mysql.database.azure.com:3306/papa_go?charset=utf8mb4&ssl_ca=/etc/ssl/certs/ca-certificates.crt`),
`UPLOAD_DIR=/home/data/uploads`, `GAIT_POSE_MODEL_PATH=/home/models/pose_landmarker_heavy.task`, `ANALYSIS_MODE=thread`,
`PUSH_PROVIDER=none`, `SCM_DO_BUILD_DURING_DEPLOYMENT=true`, `WEBSITES_CONTAINER_START_TIME_LIMIT=1800`.
Frames are deleted after analysis (`FRAME_RETENTION_HOURS` unset = 0). The generated secrets are kept on the owner's PC
in `backend/instance/azure.local.env` (git-ignored).

Startup command: `sh deploy/azure/startup.sh`. It installs the EGL libraries MediaPipe needs, downloads the pose model
once to `/home/models` and checks its sha256, runs `flask db upgrade`, and starts gunicorn with one worker (the analysis
queue and the alert sweep run inside the process). Always On and the health check (`/api/v1/health`) are on.

## Deploy

```
python deploy/azure/build_package.py gaitguard-api.zip      # GAITSAFE_MODELS=<path> if training/models is elsewhere
az webapp deploy -g gaitguard-rg -n gaitguard-api-b240022a --src-path gaitguard-api.zip --type zip --async true
```

The package holds `backend/`, `gait_engine/` (no models, no tests), `migrations/`, the startup script, a root
`requirements.txt` for Oryx and the trained day models (`gait_rf_v2*`, model cards, `stance_cadence_norms.json`; training
data CC0 / CC BY 4.0). It never holds `.env`, `backend/instance/`, recordings or secrets (the builder checks).

## Switch on for a test, off afterwards

```
az mysql flexible-server start -g gaitguard-rg -n gaitguard-mysql-b240022a
az appservice plan update -g gaitguard-rg -n gaitguard-plan-b240022a --sku B1
```

```
az appservice plan update -g gaitguard-rg -n gaitguard-plan-b240022a --sku F1
az mysql flexible-server stop -g gaitguard-rg -n gaitguard-mysql-b240022a
```

A stopped MySQL server starts by itself after 30 days. Creating, changing and deleting resources needs a sign-in with
multi-factor authentication (`az login --tenant <tenant> --scope https://management.core.windows.net//.default
--claims-challenge <challenge from the error>`).

Nothing is marked tested here until it ran on the subscription; the results are recorded below.

## Results

- 16 Nov 2026, first deployment (Malaysia West; main at `f0a55af`, engine 0.3.14). Creating resources first failed until
  the owner signed in with MFA; Southeast Asia had no B1 quota; the subscription had to be registered for
  `Microsoft.DBforMySQL`. One migration (`c4e1a9d2b7f3`) dropped a foreign key's index before dropping its table, which
  MySQL refuses (error 1553); the redundant index drops were removed (SQLite migration test still passes).
  Startup on App Service: the EGL libraries installed, the pose model's sha256 matched, `flask db upgrade` ran on MySQL
  8.0.21 (`Context impl MySQLImpl`), gunicorn started; `GET /api/v1/health` returned 200.
- End-to-end check (`azure_e2e.py` in the session scratchpad): account, person and camera created; one real board
  recording (`667c168a`, 10 Nov, 325 frames) sent the way the board sends it (chunks of 20 frames, device key) in 30 s.
  The first try failed: OpenCV needed `libGL.so.1` (MediaPipe pulls in an OpenCV build that needs libGL); `libgl1` and
  `libglib2.0-0` were added to the startup script. Second try: analysis **done in 133 s** on B1, front view, quality
  passed, cadence **100.126 measured**, the same value as on the development PC.
- Afterwards the plan was scaled to F1 (Always On off) and MySQL stopped (02:52 UTC). Not tested on Azure yet: the
  ESP32 board itself (it needs HTTPS), the Flutter app against Azure, push notifications.
- 23 Nov 2026, for the demonstration (owner's approval of each change): on 23 Nov ~01:00 MYT Malaysia West had no
  B1 or B2 capacity ("No available instances", 4 tries B1, 1 try B2; async scaling needs a Dedicated SKU, so it cannot
  start from F1). At 07:39 MYT the plan scaled to **B1**. MySQL started. `FRAME_RETENTION_HOURS=168` (alert walks can
  be watched for 7 days). Deployed the main checkout's backend (camera control, Bluetooth binding, language, playback)
  with engine **0.3.20** from `.wt-turn` (staged package; PyMySQL added; the MySQL-safe `c4e1a9d2b7f3`): the Oryx build
  outlived `az webapp deploy` (504) but completed; `flask db upgrade` took MySQL from `a7d3e9b25c14` to `b7e3f1c2a9d4`;
  health 200. The development data was copied with a one-off script, not kept in the repository (target rows replaced; every table's
  count equal afterwards: 324 recordings, 2897 strides, 43 notifications ...) through a temporary firewall rule for the
  PC's address, removed right after. Not copied: video frames (their paths are on the PC), so old walks cannot be
  watched on Azure. Push stays off (`PUSH_PROVIDER=none`). Not yet checked: the app and the board against Azure.
