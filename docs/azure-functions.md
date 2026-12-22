# Azure Functions: walk analysis and the timer (29 Nov 2026)

Owner's request (29 Nov 2026): move the walk analysis and the timed jobs off the web app into Azure Functions, pay
per use. Earlier (28 Nov) no measurement showed the analysis slowing the app; this is the owner's choice, not a fix
for a measured problem.

## Design

```
board / app upload --> web app (Flask, App Service B1) --(session id)--> Storage queue "walk-analysis"
                              |                                                    |
                              v                                                    v
                 Azure Files share "recordings"  <------- reads frames -------  Function analyse_walk
                 mounted at /mounts/recordings                                  (app.analysis.process)
                 in BOTH apps (UPLOAD_DIR)            Function timer_tick, every 5 min
                                                      (app.analysis.periodic)
                              \______________ MySQL (same DATABASE_URL) ______________/
```

- `ANALYSIS_MODE=queue` (backend): `submit()` sends the session id to the queue instead of the worker thread; the web
  app starts no worker or sweep thread. A failed send leaves the walk `queued`.
- `functions/function_app.py`: `analyse_walk` (queue trigger) calls the backend's own `process()`, so the analysis,
  storing, alerts and frame deletion are the same code as on the PC. `timer_tick` calls `periodic()`: the alert sweep
  (day finalising, device status, failed pushes), expired device uploads, expired recordings, and walks still
  `queued` 10 min after their session opened are sent to the queue again. One part failing does not stop the others.
- No walk is analysed twice at once: host.json takes one message at a time, the Function app has at most one
  instance, and `process()` skips a walk that is already done.
- The recordings live on an Azure Files share mounted at the same path in both apps, so the stored path is valid in
  both. Recordings stored before the switch stay in `/home/data/uploads` on the web app; they were already analysed.

## Azure resources (resource group gaitguard-rg, Malaysia West)

| Resource | Name | Notes |
| --- | --- | --- |
| Storage account | `gaitguardst240022a` | Standard LRS, TLS 1.2, no public blobs; queue `walk-analysis`, share `recordings` (20 GB quota), the Function's own storage |
| Function app | `gaitguard-fn-b240022a` | **Flex Consumption** (Linux Consumption is not offered for Python in Malaysia West), Python 3.12, 2048 MB, at most 1 instance |
| Application Insights | created with the Function app | logs |

Function app settings: `APP_ENV`, `ANALYSIS_MODE=queue`, `ANALYSIS_QUEUE_NAME`, `ANALYSIS_QUEUE_CONNECTION`,
`DATABASE_URL`, `SECRET_KEY` (both copied from the web app), `UPLOAD_DIR=/mounts/recordings/uploads`,
`INSTANCE_DIR=/tmp/papago-instance` (the code folder is read-only), `FRAME_RETENTION_HOURS`, `PUSH_PROVIDER`.
Web app: the same share mount, `UPLOAD_DIR=/mounts/recordings/uploads`, `ANALYSIS_QUEUE_*`, and `ANALYSIS_MODE=queue`
once the Function is checked.

## Deploy

```
python functions/build_package.py <stage_dir>
cd <stage_dir> && func azure functionapp publish gaitguard-fn-b240022a --python
```

On Git Bash, set `MSYS_NO_PATHCONV=1` for `az` commands with Linux paths (it otherwise rewrites `/mounts/...`).

## Rollback

Set the web app's `ANALYSIS_MODE=thread` (restart): its worker re-queues walks left `queued` at start-up and analyses
them itself; the share stays mounted, so their frames are still found.

## State, 29 Nov 2026 02:41 MYT

- Function app deployed (remote build), `analyse_walk` and `timer_tick` listed. The first timer run failed: the
  backend on this branch lacked PyMySQL (only on feat/azure-deploy); the web app deployed from it was **down from
  about 02:18 to 02:29** for the same reason. PyMySQL added to `backend/requirements.txt`, both redeployed.
- `timer_tick` at 18:35 UTC **succeeded** against Azure MySQL in 2.0 s (`sessions_checked 0, days_finalized 0,
  device_alerts 0, pushes_retried 0`; nothing to do).
- The web app was in queue mode from 02:36 to 02:39 (queue empty afterwards) and is back on **`ANALYSIS_MODE=thread`**
  overnight, because the Function's analysis has not run on a real walk yet. Both the web app's sweep thread and the
  Function's timer now sweep; the sweep is idempotent (dedup keys), so this only doubles the work.

## Open (29 Nov 2026)

- **Pushes from the Function**: `PUSH_PROVIDER=none` on the Function until the Firebase service-account file is
  placed on the share (`secrets/fcm-service-account.json`) by the owner and `FCM_SERVICE_ACCOUNT_FILE` points to it;
  until then alerts raised by the Function reach the in-app inbox only.
- **MediaPipe on the Function**: the web app needed libGL / GLib from apt (startup.sh); the Function cannot install
  system packages. Not checked yet.
- Results of the first walks analysed by the Function: not run yet.

## First analyses on the Function (29 Nov 2026, afternoon)

- 17:07 and 17:21 MYT, two walks (`b127ce50`, `9a3b75e5`): **failed** in 6 s, `OSError: libEGL.so.1: cannot open shared
  object file` when MediaPipe loads its native library. The Functions image (Debian 12) has no libglvnd and cannot install
  packages; `LD_LIBRARY_PATH` as an app setting did not reach the Python worker. Both walks are stored as failed
  (`analysis_error`); they need their status reset to be analysed again (not done).
- Fix: the libglvnd libraries of Debian 12 (libegl1, libgles2, libglvnd0, libgl1, libglx0, version 1.6.0-1, from
  deb.debian.org; MIT / Apache-2.0, copyright files in `lib/licenses/`) are shipped in the package's `lib/` and loaded by
  absolute path when `function_app.py` starts (`GAITSAFE_FUNC_LIBS` for build_package.py).
- 17:31 MYT, test upload `b473f4a0` (a 25 Oct living-room webcam video, uploaded by the owner as **simulated** to
  "Corridor test"): **analysed by the Function in 32.5 s, no error**; the app then showed its cadence 86 /min, stride
  time 1.40 s, stance left 67 % (that these appear as real values is issue F5). The web app stays on
  `ANALYSIS_MODE=queue`.
- 29 Nov 2026 21:16 MYT, the two failed board walks: with the owner's consent a temporary MySQL firewall rule for the
  PC's address (added 13:16, removed 13:17 UTC) let a one-off script reset them from `failed / analysis_error` to
  `queued` (attempts 0). The Function's timer then sent both to the queue (`requeued: 2` at 13:20 UTC) and analysed them
  one after the other: `9a3b75e5` in 11.8 s, `b127ce50` in 23.5 s, both succeeded. This also exercised the
  requeue path of `periodic()` for real.
