# Camera control from the app (written 21 Nov 2026, before any code)

Owner's request: the camera's switches move from the PC tools (gait viewer, the board's own web page) into the app.
Wi-Fi setup by QR code (`docs/qr-provisioning.md`) comes later, after its spike has run on the board.

The path is **app → backend (PC or Azure) → camera**. The camera never accepts commands from the app directly, so the
app never holds the device key and every request is access-checked against the family account.

## Requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| C1 | The app shall show each camera's status (online / offline / never seen), its last contact and whether detection is on as last reported by the camera. | Must |
| C2 | A family member shall turn the camera's detection on or off in the app; while online the camera shall follow within 10 s when detection is off and within 35 s when it is on, and keep the choice after a restart. | Must |
| C3 | A family member shall see the camera's live picture in the app, as fast as camera and network allow, with the measured frames per second shown, while the picture page is open. (Owner, 22 Nov 2026: "live, real time"; first version sent one frame a second.) | Must |
| C4 | The live picture shall stop when the page is left (back, another page, screen locked, app in the background) or closed with its button, and within 15 s if the app stops asking (lost network, crash). | Must |
| C5 | Picture frames shall not be stored beyond the latest one, which is deleted when the picture stops. | Must |
| C6 | Detection switched on the board itself (BOOT button, gait viewer) shall become the app's setting too. | Should |

Acceptance (Given–When–Then):

- C2: Given an online camera with detection off, when the family member turns it on, then the next control call of
  the camera (every 5 s while off, every 30 s while on) returns `detection_wanted = true`, and after the camera
  reports it, the app shows "on".
- C2: Given a camera of another family, when anyone else tries to change it, then 404 (no information leaks).
- C3: Given an open picture page, when the camera uploads a frame, then the app's next fetch returns that JPEG; a
  frame older than 5 s is not returned.
- C4: Given an active picture, when no "still watching" call arrives for 15 s, then the camera's next control call
  returns `preview = false` and an upload is refused (409 `preview_off`) and the frame is deleted.
- C5: Given a stopped picture, then no frame file for that camera exists.
- C6: Given detection off in the app, when the camera reports `detection_on = true` with `local_change = true`, then
  `detection_wanted` becomes true.

## Design

Device table: `detection_wanted` (bool, default false), `detection_on` + `detection_reported_at` (what the camera last
said), `preview_until` (end of the current "still watching" lease; none = no picture).

| Call | Who | What |
| --- | --- | --- |
| `PATCH /elderly/<id>/devices/<id>` `{detection_wanted}` | family | set the switch |
| `POST /elderly/<id>/devices/<id>/preview` | family | start or renew the picture: lease = now + 15 s (the app calls every 5 s) |
| `DELETE /elderly/<id>/devices/<id>/preview` | family | stop the picture; the frame is deleted |
| `GET /elderly/<id>/devices/<id>/preview.jpg` | family | latest frame (`image/jpeg`), only if ≤ 5 s old and the picture is on; else 404 `no_frame` |
| `POST /device/control` `{detection_on, local_change?}` | camera, every 5 s (30 s while detecting) | returns `{detection_wanted, preview}` |
| `POST /device/preview` (body: one JPEG, ≤ 300 KB) | camera, frame after frame on one kept-alive connection while `preview` | stores it as the one latest frame and returns `{preview, detection_wanted}`; 409 `preview_off` when the lease has ended |

Why the camera asks less often while detecting: its own radio sets off the PIR sensor, so PIR rises within 3 s
after the board transmits are ignored (`PIR_IGNORE_AFTER_TX_MS`). Asking every 5 s would blind the PIR 60 %
of the time; every 30 s blinds it 10 %, on top of the 60 s heartbeat (5 %). For the same reason **no walk is recorded
while the live picture is open** (the board sends frames continuously); the picture is for aiming the camera.
Control and picture calls are tried once with a 3 s timeout, so a missing server never stalls the board.

The latest frame is kept in the server's memory only, one per camera, replaced by each upload and dropped when the
picture stops or its lease runs out; it never touches the disk. (The first version used a file: on Windows, replacing it
while the app read it failed with "access denied" at 7-8 frames a second, 22 Nov 2026.) The picture therefore needs
the server to run as one process, as the dev server and the Azure setup (one gunicorn worker) do. The camera skips picture uploads while it is recording a walk, so recordings are not slowed.

Tests: `backend/tests/test_camera_control.py`; app tests in `mobile/test/camera_screen_test.dart`.

## Binding a camera by Bluetooth (written 21 Nov 2026, before any code; owner's choice over a setup hotspot)

The family member binds the camera from the app: it gets the home Wi-Fi, the backend address and its device key
over Bluetooth Low Energy, so nothing is compiled into `secrets.h` any more and a new Wi-Fi or backend (PC or Azure)
needs no new firmware. Bluetooth is used only while binding; afterwards everything goes through the backend, so the
app works from anywhere the backend can be reached.

| ID | Requirement | Priority |
| --- | --- | --- |
| B1 | Holding the camera's BOOT button for 5 s shall put it in binding mode (light blinks blue) for at most 5 min; it then restarts normally. | Must |
| B2 | In binding mode the app shall find the camera over Bluetooth, list the Wi-Fi networks the camera can see, and send the chosen network's name and password, the backend address and the device key. | Must |
| B3 | The camera shall try the Wi-Fi and the backend before saving anything, and report to the app within 30 s: bound, wrong password / network not found, or backend not reachable. On success it saves the settings in its own flash and restarts. | Must |
| B4 | A camera already bound (new Wi-Fi, new backend) shall be bound again from its page; the server then issues a new device key and the old one stops working. | Must |
| B5 | Without saved settings the camera shall use `secrets.h` as before (existing boards keep working). | Must |
| B6 | Bluetooth shall be off outside binding mode. The Wi-Fi password is typed only by the family member and never stored by the app or the server. | Must |

Acceptance (Given–When–Then):
- B3: Given binding mode, when the app sends a wrong Wi-Fi password, then within 30 s the app shows "wrong password"
  and the camera stays in binding mode with its old settings.
- B3: Given binding mode, when the app sends a working Wi-Fi and backend, then the app shows "bound", the camera
  restarts, and its status in the app becomes online.
- B4: Given a bound camera, when the family member asks for a new key, then `POST .../devices/<id>/key` returns a new
  key once and the old key gets 401.

Design: one BLE service with three characteristics: `networks` (read: JSON list of the Wi-Fi networks the camera
scanned), `config` (write: JSON `{ssid, password, api, key}`, MTU raised to 512 by the app), `status` (read + notify:
`waiting`, `trying`, `bound`, `wifi_failed`, `server_failed`). The settings go to NVS (`Preferences`). Binding mode
is a separate boot: the camera module is not started, so Bluetooth has the memory. App packages:
`flutter_reactive_ble` (BSD-3-Clause) and `permission_handler` (MIT), owner's approval 21 Nov 2026; the firmware
uses the BLE and Preferences libraries of the Arduino-ESP32 core already in use.
Known limit: BLE without pairing is not encrypted, so the Wi-Fi password crosses a few metres of air in clear text,
only during the 5 min the owner opened with the button.

## Results on the board (21-22 Nov 2026, firmware 0.9.7, owner's phone OPPO A93, PC backend on the same Wi-Fi)

- **Binding** (B1-B3): after two fixes it worked: the camera received the settings over Bluetooth, joined the Wi-Fi,
  reached the backend (heartbeat 200) and restarted with the settings from flash. Failures seen on the way, now told
  apart in the app: the first app version showed a misleading message after a Bluetooth problem; then the Wi-Fi
  refused the camera with reason 5 (`ASSOC_TOOMANY`: too many devices connected), shown now as "Wi-Fi is full".
- **Recording buffer** unchanged with the Bluetooth library linked: `[psram] recording buffer 6144 KB`.
- **Live picture** (C3), board log, VGA JPEG about 11 KB: one frame a second at first; frames back to back 5-6 fps;
  with modem sleep off while watched 7.3-9.3 fps (camera 8-10 ms, upload 77-106 ms per frame); the app showed 5-8 fps.
  Full Wi-Fi power while watched was tried and **removed**: uploads varied 88-252 ms (3.6-8.4 fps), less steady.
  The upload over this shared Wi-Fi is the limit. A server error found on the way (the frame file being replaced
  while read on Windows) was fixed by keeping the frame in memory.
