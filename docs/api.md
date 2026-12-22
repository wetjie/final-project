# GaitSafe AI API (Milestones 5 and 7)

Base URL: `http://127.0.0.1:5000/api/v1` (local). The full machine-readable description is at `/api/v1/openapi.json`, with a copy in `docs/openapi.json`.

> Abnormal-gait awareness prototype. It does not diagnose, predict or rule out stroke.

## Conventions

- **Envelope**: every response is `{"data": …, "error": null | {"code", "message", "details"?}, "meta": {"request_id", "timestamp"}}`. Errors are always JSON, never HTML.
- **Errors**: `401 unauthorized`, `403 forbidden`, `404 not_found`, `409 conflict`, `413 payload_too_large`, `422 validation_error`. A 422 lists every bad field in `error.details`.
- **IDs**: UUID4 strings. **Times**: UTC ISO 8601 ending in `Z`.
- **Pagination**: `?limit=` (1–100, default 20) and `?offset=`. The total is in `meta.total`.
- **Access**: a family member sees only elderly users linked to them. Anything else returns **404**, so other families' ids can't be probed.

## Authentication

1. `POST /auth/register` or `POST /auth/login` returns `tokens.access_token` (a JWT, valid for `ACCESS_TOKEN_MINUTES`, default 60) and `tokens.refresh_token` (valid for `REFRESH_TOKEN_DAYS`, default 7).
2. Send `Authorization: Bearer <access_token>` on every other request.
3. When the access token expires (401 "Access token expired."), call `POST /auth/refresh` with the refresh token. Each refresh token works **once**, and the response contains a new pair.
4. `POST /auth/logout` revokes the refresh token.

Passwords are stored as scrypt hashes, refresh tokens and device keys as SHA-256 hashes. A wrong email and a wrong password give the same error.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Real service and database status |
| POST | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Accounts and tokens |
| GET / PATCH | `/me` | My profile (name, phone, relationship) |
| GET / PUT | `/me/settings` | `notification_enabled`, `language` (`en` / `zh`, the language of the app and of this member's alerts and pushes), `alert_sway`, `alert_walking`, `alert_camera` (push that kind of alert or not; off = inbox only, and camera notices leave the inbox too; app-issues U48, U97); PUT takes any of them. GET and PUT also return the server's `camera_offline_after_s` and `recording_retention_hours` (read only; U41) |
| POST | `/auth/password-reset/request` | `email`: emails a 6-digit code (works once, 15 minutes, 5 tries; only a keyed hash is stored). The reply is `{sent: true}` for every email, so accounts cannot be probed; asking again within 60 s sends nothing new. `503 email_unavailable` when no email can be sent (`EMAIL_PROVIDER=none`, or the service refused). U86 |
| POST | `/auth/password-reset/confirm` | `email`, `code` (6 digits), `new_password` (sign-up rule): sets the password and ends every signed-in session of the account. A wrong, used or expired code, too many tries and an unknown email all give the same `400` |
| POST | `/me/password` | `current_password`, `new_password` (sign-up rule): changes the password, ends every other signed-in session and returns new `tokens` for this one (U49) |
| GET / POST | `/elderly` | Elderly users linked to me / create one |
| GET / PATCH / DELETE | `/elderly/{id}` | Profile. DELETE while other family members are linked only unlinks you and your alerts about them (`{unlinked, scope: "your_link"}`); the last linked member's DELETE removes **all** its recordings, results and devices (`{deleted, scope: "everything"}`) |
| POST | `/elderly/{id}/members` | Share with another registered family member (by email) |
| GET / POST | `/elderly/{id}/devices` | Cameras; POST returns `device_key` **once**. Each camera has `activity` `{state, estimated, note, since}`: what it is doing now, worked out from contact times (`never_seen`, `live_picture`, `uploading`, `recording` (estimated: the board makes no call while it records), `watching`, `idle`, `not_responding`, `offline`) |
| PATCH / DELETE | `/elderly/{id}/devices/{device_id}` | Rename a camera, set `camera_vfov_deg` or switch `detection_wanted` / remove it |
| POST | `/elderly/{id}/devices/{device_id}/key` | Bind the camera again: a new `device_key`, returned **once**; the old key stops working |
| POST / DELETE | `/elderly/{id}/devices/{device_id}/preview` | Start or renew the live picture (stops 15 s after the last call) / stop it and delete its frame (docs/camera-control.md) |
| GET | `/elderly/{id}/devices/{device_id}/preview.jpg` | Latest live-picture frame (`image/jpeg`, `Cache-Control: no-store`), at most 5 s old; else 404 `no_frame` |
| GET / POST | `/elderly/{id}/recordings` | List (newest first, `?status=`) / upload a video (multipart `video`, optional `origin`, optional `camera_vfov_deg`) |
| GET / DELETE | `/recordings/{id}` | Full result / delete |
| GET | `/recordings/{id}/burst` | The kept frames of a camera walk (PGB1, real capture times) to watch an alert's walk; 404 `no_recording` when not kept |
| POST | `/recordings/{id}/retry` | Retry a failed analysis (only while the video is still stored) |
| GET | `/elderly/{id}/trends?metric=&days=&simulated=` | Per-walk values and daily pooled values; `simulated=false` real walks only, `true` simulated only, absent both (the app asks for real walks: issue F5) |
| GET | `/elderly/{id}/baseline?view=side\|front&simulated=` | Today's pooled values against the person's own baseline (M8; only cadence can alert) |
| GET | `/elderly/{id}/day-assessments?days=` | The gait model on each day's walks pooled: `today` (provisional, never alerts) and final past `days` (docs/m4-daily-protocol.md) |
| GET | `/notifications`; POST `/notifications/{id}/read`, `/notifications/read-all` | Alert inbox with push status (M8, docs/m8-protocol.md). `message` is in the member's current language for alerts made after U73 (docs/language-protocol.md). `device_offline` and `device_online` are left out, also from the counts, while `alert_camera` is off (U97) |
| POST | `/device/heartbeat`, `/device/control`, `/device/preview`, `/device/sessions`, `/device/sessions/{id}/frames?index=N`, `/device/sessions/{id}/finish` | **Camera only**, with the `X-Device-Key` header (see below) |
| POST | `/device/live-frame` | Device key. One JPEG (`image/jpeg`, at most `LIVE_FRAME_MAX_BYTES`) while the camera records; optional `X-Frame-Time-Ms` (camera clock). 202 `{accepted, checked}`. With `LIVE_FALL` on, the shipped fall detector runs on the last `LIVE_WINDOW_S` and may raise `possible_fall` at once (docs/live-fall-protocol.md); frames are never stored |

## Recording lifecycle

```
POST /elderly/{id}/recordings  ->  202 {status: "queued"}
        background worker: gait engine (pose -> quality -> gait metrics)
GET /recordings/{id}           ->  status "processing" -> "done" | "failed"
```

- **done**: `analysis` holds the quality report (`passed`, `view`, `issues`), `metrics` (each with `value`, `unit`, `status`, `note`), `cycles_detected`, `warnings`, `engine_versions` and `assessment`.
- **failed**: `error.code` is `engine_unavailable` (e.g. pose model missing), `analysis_error`, `video_missing` or `too_many_attempts`.
- A recording that fails the quality checks is still **done**, with `quality.passed = false` and every metric `unavailable`. The video was readable; it just wasn't usable.
- If the server stops mid-analysis, unfinished recordings are queued again at the next start (up to 3 attempts).
- **Privacy**: the video file is deleted as soon as analysis finishes (`FRAME_RETENTION_HOURS=0`, the default), whatever the outcome. With a value above 0 it's kept that many hours, which allows retries, and then purged.
- Family uploads use `origin` `local_video` (default) or `simulated`. Camera uploads are `device`, or `simulated` from a mock device.

## Camera protocol (Milestone 7)

The camera authenticates with `X-Device-Key: <device_key>`. That's the key returned once by `POST /elderly/{id}/devices`; only its SHA-256 hash is stored. Every authenticated call updates the device's `last_seen_at`.

| Step | Request | Notes |
| --- | --- | --- |
| Heartbeat | `POST /device/heartbeat` JSON `{firmware_version, uptime_s, rssi_dbm, free_heap, free_psram, last_burst_frames, last_burst_fps, last_burst_seconds, last_stop_reason, last_upload, temperature_c}` (all optional; `last_upload`, firmware 0.9.9, at most 80 characters: where the last upload ended, e.g. `chunk 3/9 failed -11, round 2`) | Stored as `last_heartbeat` on the device |
| Control | `POST /device/control` `{detection_on, local_change?}` every 5 s → `{detection_wanted, preview}` | `local_change: true` (switched on the board) makes the board's state the setting |
| Picture | `POST /device/preview`, body one JPEG (≤ 300 KB), about every second while `preview` | Kept only as the latest frame; 409 `preview_off` once nobody watches |
| PIR fired | `POST /device/sessions` `{"motion_detected": true}` → `201 {session_id, chunk_max_frames: 60, frame_max_bytes, session_max_frames: 1800}` | Creates a recording with status `receiving` |
| Frames | `POST /device/sessions/{id}/frames?index=N`, body `application/octet-stream` in **PGB1** format | Sending the same `index` again replaces that chunk, so retries are safe |
| Done | `POST /device/sessions/{id}/finish` `{"frames": total}` → `202`, then analysis | Fails with 422 if the frame count doesn't match or timestamps aren't increasing |

**PGB1 chunk**: the 4 bytes `PGB1`, then for each frame `uint32 LE timestamp_ms` (since the burst started), `uint32 LE length`, and the JPEG bytes. Frames keep their real capture times, so the analysed frame rate is the one actually achieved.

**Device status** (`GET /elderly/{id}/devices`) is computed only from real contact:
- `never_seen`: no call yet
- `online`: in contact within `DEVICE_OFFLINE_AFTER_S` (default 180 s, i.e. three missed 60 s heartbeats)
- `offline`: otherwise

A session still `receiving` after `DEVICE_SESSION_TIMEOUT_MIN` (default 10) becomes `failed` / `upload_incomplete`, and its frames are deleted.

## Assessment

Until the alert rules of Milestone 8 exist, every assessment is `method: experimental_rules`, `outcome: not_assessed`, with the reason "assessment rules are not configured yet". There is no risk score and no "normal" label (the project rules medical-safety rules). A Random Forest score will only appear with a model trained on real labelled data (Milestone 4).

## Trends

`GET /elderly/{id}/trends?metric=cadence&days=30`

- `points`: every **measured** value from walks that passed quality, with its cycle count, view, origin and note.
- `daily`: for mean timing metrics (cadence, stride time, step time, stance %), the walks of each day pooled and weighted by gait cycles. `reliable` is true when the day's walks add up to **≥ 10 cycles**, about what a reliable mean needs (Commandeur et al. 2024; see `docs/metric-evidence.md`). Symmetry ratios and variability are not pooled: they can't be averaged from per-walk values.
- `simulated_points` counts values from simulated uploads, so the app can label them.

## Data model and the FYP1 ERD

The tables follow the ERD (Figure 4.5.1), with these deliberate deviations:

| ERD | Implemented | Reason |
| --- | --- | --- |
| Account 1–1 FamilyMember, Setting | `accounts`, `family_members`, `settings` | `alertThreshold` omitted: no validated threshold exists; the M8 rules are fixed, documented design choices |
| FamilyMember ↔ ElderlyUser | `elderly_users` + `family_elderly` link table | as in the ERD (many-to-many) |
| GaitMonitoring → GaitVideo → GaitAnalysis | `monitoring_sessions` → `gait_videos` → `gait_analyses` + `gait_metrics` | Metrics are rows with a status, because stride length, step width and speed are never measured (one uncalibrated camera) |
| GaitAssessment (FYP1 report: StrokeRiskAssessment) | `assessments` (method, outcome, reasons, disclaimer, optional RF model score) | No risk score or confidence without a validated model |
| GaitRecord, HistoricalTrend | computed by `/trends` | Avoids storing stale copies |
| AlertNotification | `notifications` (+ `dedup_key`, `details`, `push_status`) | M8: one row per family member is the in-app inbox; push is a separate channel |
| — | `devices`, `refresh_tokens` | Camera registration (M7); revocable logins |

## Example (PowerShell, `curl.exe`)

```powershell
$B = "http://127.0.0.1:5000/api/v1"
$r = curl.exe -s -X POST "$B/auth/register" -H "Content-Type: application/json" -d '{"email":"you@example.com","password":"choose-a-password","full_name":"Your Name"}' | ConvertFrom-Json
$H = "Authorization: Bearer " + $r.data.tokens.access_token
$e = curl.exe -s -X POST "$B/elderly" -H $H -H "Content-Type: application/json" -d '{"full_name":"Grandpa","age":78}' | ConvertFrom-Json
curl.exe -s -X POST "$B/elderly/$($e.data.id)/recordings" -H $H -F "video=@walk.mp4"
```

## Height and camera field of view (optional)

- `height_cm` on the elderly profile (100–220) lets the engine **estimate** distances: stride length and walking speed (side view), step width (front view).
- `camera_vfov_deg` (10–170): the vertical field of view of the recorded frames. Set it on a device (`POST`/`PATCH` devices), and its sessions copy it; or send it with an upload. The front view needs it, as well as the height, for walking speed and stride length.
- Distances are always `estimated`, never `measured`, and the note gives the assumption. Trends accept them and give each point's `status`.
