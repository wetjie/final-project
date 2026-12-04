# Firmware — ESP32-S3-CAM + HC-SR501 (PlatformIO)

`papa_go_cam/` is a PlatformIO project based on the owner's `PIR_Test` project. It uses the same board settings, OV5640 pin map, camera tuning and PIR pin, and adds PIR-triggered frame bursts, upload to the backend, heartbeat and frame-rate measurement.

## Hardware assumed

| Part | Detail |
| --- | --- |
| Board | ESP32-S3-DevKitC-1 with **OPI PSRAM** (`board_build.arduino.memory_type = qio_opi`), CPU at 160 MHz |
| Camera | OV5640, JPEG, VGA 640×480 |
| PIR | HC-SR501 output → GPIO 1, 5 V supply, common ground |

## Set up and flash (VS Code + PlatformIO, or the `pio` CLI)

1. Register the camera in the backend: `POST /api/v1/elderly/<elderly_id>/devices` with `{"name": "Hall camera"}`. Copy the `device_key` from the response; it's shown only once.
2. Copy `papa_go_cam/include/secrets.h.example` to `papa_go_cam/include/secrets.h` (git-ignored) and fill in:
   - Wi-Fi name and password (2.4 GHz)
   - `API_BASE_URL`: your PC's LAN address, e.g. `http://192.168.1.10:5000` (find it with `ipconfig`)
   - `DEVICE_KEY`
3. Start the backend so the board can reach it: `flask --app wsgi run --host 0.0.0.0 --port 5000`. Allow Python through Windows Firewall on private networks.
4. Build and flash:

```powershell
cd papa_go_v2\firmware\papa_go_cam
pio run                 # compile
pio run -t upload       # flash the board (USB)
pio device monitor      # serial log at 115200
```

From 0.9.1 a mounted board can be updated over Wi-Fi (ArduinoOTA, password = the device key; Windows Firewall must let the board connect back to the PC):

```powershell
$env:PAPA_GO_OTA_KEY = "<DEVICE_KEY from include/secrets.h>"
pio run -e ota -t upload --upload-port <board IP>
```

## What it does

| Step | Behaviour | Setting (`include/config.h`) |
| --- | --- | --- |
| Start | Camera init and auto-exposure settling (same as the original); Wi-Fi with a 20 s timeout (never blocks forever); heartbeat | `WIFI_CONNECT_TIMEOUT_MS` |
| On/off | Detection is off at power-up. The BOOT button, or the gait viewer's switch (`POST /detect` with `X-Device-Key`), turns it on (cyan light blinks for 10 s, then stays on) and off (light off). | `SWITCH_PIN`, `ARM_DELAY_MS` |
| Live view | `ENABLE_PREVIEW`: MJPEG at `http://<board-ip>:81/stream` for the gait viewer, about 9 fps on the owner's board. It ends when a recording starts. | `STREAM_MAX_MS` |
| Motion | PIR must stay HIGH for 200 ms (debounce) | `PIR_CONFIRM_MS` |
| Burst | JPEG frames captured into PSRAM as fast as the camera allows, each with its capture time. The PIR only starts it (0.9); the camera ends it: when the picture has not differed from the empty room (taken from still idle frames) for 3 s, when nothing at all has moved for 8 s, after 45 s, or when the 6 MB buffer is full. `/detect` shows `empty_room`, `room_diff` and `last_stop`. | `STILL_STOP_MS`, `PRESENCE_MIN_PERMILLE`, `NO_MOVEMENT_STOP_MS`, `RECORD_MAX_MS`, `BURST_BUFFER_BYTES` |
| Upload | **After** capture, so the frame rate stays steady: open session → chunks of 20 frames (PGB1 format) → finish. Each request is retried up to 3 times (1 / 2 / 4 s). From 0.9.9 a failed upload is kept and resumed from the failed chunk for up to 8 min (no new recording meanwhile; section "Upload resume" below); after that the burst is dropped and the server marks the session `upload_incomplete`. | `CHUNK_FRAMES`, `HTTP_RETRIES`, `UPLOAD_RESUME_WAIT_MS`, `UPLOAD_RESUME_WINDOW_MS` |
| Cooldown | No new burst for 20 s | `COOLDOWN_MS` |
| Heartbeat | Every 60 s and after each burst: firmware version, uptime, Wi-Fi RSSI, free heap/PSRAM, chip temperature, last burst frames and **measured fps**. The server shows the device `offline` after 180 s without contact. | `HEARTBEAT_MS` |
| Preview | Optional MJPEG preview at `http://<board-ip>/` for aiming the camera. Set `ENABLE_PREVIEW 1`. Bursts are skipped while someone is watching. | `ENABLE_PREVIEW` |

Protocol details: `docs/api.md`, section "Camera protocol".

## Things to check on the real board

- **Frame rate**: the gait validation studies used ≥ 30 fps (`docs/metric-evidence.md`). The burst loop has no artificial delay, unlike the preview's 40 ms. Read the measured fps in the serial log or in the device's `last_heartbeat`. If it stays well below 30 fps, try `FRAMESIZE_HVGA` or a higher `CAMERA_JPEG_QUALITY` number (smaller frames).
- **Orientation**: the original sketch uses `vflip = 1, hmirror = 0`. If the camera is mounted upside down, the picture ends up mirrored left–right, which swaps the pose model's LEFT/RIGHT labels (stance % left/right). Check it in the preview.
- **Heat**: bursts run the camera at full speed for up to 10 s. Watch `temperature_c` in the heartbeat.
- **Burst length**: 4 MB holds roughly 100–150 VGA frames, depending on JPEG size.

## Tested so far

- **Compiled** with PlatformIO 6.2 (espressif32, Arduino framework) on the owner's PC: RAM 15.2%, flash 28.0%; with `ENABLE_PREVIEW=1`, flash 28.9%. No warnings from `src/main.cpp`.
- **Not flashed or run on the board yet**: no hardware behaviour (PIR, capture rate, upload over Wi-Fi, heartbeat) has been tested. The same protocol was tested end to end with the mock device (`tools/mock_device`) and the backend tests.

## Byte-order fix for the motion picture (written 9 Nov 2026, before the fix is flashed)

Finding: board recordings never stopped after the person left (two runs to the 45 s limit, `max_time`). `/detect` showed the picture differing from the empty room by 27-67 per mille with nobody in view (the limit for "someone in view" is 8). A diagnostic build (`env:lumadiag`, empty living room, detection on) logged, every 2 s, the change between idle frames and the mean brightness of the 80x60 motion picture in the current RGB565 byte order and in the other one: current order **38-74 per mille** of noise, mean 121-132; other order **0**, mean 92-104 (the same frame decoded on the PC: mean 107.9). So `jpg2rgb565` gives the other byte order, and reading it the wrong way turns small colour differences into large brightness jumps.

Fix: read the RGB565 pixels in the other byte order (one line in `lumaOf`). The thresholds (`PRESENCE_MIN_PERMILLE` 8, `STILL_PERMILLE` 1, motion threshold from the idle noise) are not changed now.

Check (all must hold, else the fix is reported as failed):
1. Empty room, detection on, 1 minute: median idle noise (the `[idle]` log) at most 2 per mille, and `/detect` room_diff at most 8 while nobody is in view.
2. A new board recording of a walk (owner walks in, walks 20-30 s, leaves the picture): the recording stops with `no_person` or `no_movement`, at most 8 s after the person is last seen by the gait engine (last frame with a pose), and the engine still sees the person in the same share of the walking time as before (the walk passes quality as the 23:17 test walk did).
3. Exploration before flashing (PC decode, not the board's): on the two kept test walks (`44baaeec`, `7c371492`), simulate the stop rule with the corrected brightness and an empty frame from the walk's own end as the empty room; report when it would stop. This is not a pass condition, since the PC decode differs from the board's.
- 9 Nov 2026, exploration result (check 3), before flashing: with the corrected brightness and the pixel limit of 30, both test walks would stop **mid-walk** (7.4 and 8.1 s; the person is seen until 27.6-27.8 s): at the far end of the room the picture differs from the empty room by only 4-7 per mille for about 4 s. With a pixel limit of 15 for the empty-room comparison only, the far end gives 12-16 and the empty room after the walk 0. Amendment, written before flashing: the empty-room comparison (presence and `/detect` room_diff) uses `PRESENCE_PIXEL_DELTA` 15; the frame-to-frame motion check keeps 30. The value 15 was chosen on these two walks, so only a **new** recording (check 2) can pass it; check 1 applies with the new limit.
- 9 Nov 2026 23:30-23:32, 0.9.5 flashed, **check 1 passes**: empty room (picture checked before and after), detection on: `[idle]` noise 0 per mille every time (median 0, motion threshold 10, down from 92-130), `/detect` room_diff 0 for a minute. One recording started on its own at the start (a PIR trigger with nobody in view) and stopped after 5.4 s with `no_person`, as it should; it is excluded. Check 2 (a new walk) is next.
- 9 Nov 2026 23:33, **check 2 passes** on a new walk (`652206aa`, excluded from baselines as a test): the recording stopped with `no_person` after 29.4 s, **3.7 s** after the gait engine last saw the person (person seen 2.1-25.8 s; longest gap without a pose inside the walk 2.4 s, so it did not stop mid-walk). 343 frames at 11.6 fps, quality passed (front view), cadence 101.4 confirmed (autocorrelation 109.3, still-foot 98.6/106.2). Before the fix the two test walks ran to the 45 s limit. **The fix (0.9.5) is kept.** One walk only; the 15 pixel limit is still to be watched on more walks (far end of a larger room, darker light).

## Control and binding from the app (0.9.6 / 0.9.7, written 21 Nov 2026; not yet run on the board)

See `docs/camera-control.md`.

- **Control (0.9.6)**: the board asks `POST /device/control` every 5 s (every 30 s while detecting, because each
  call blinds the PIR for 3 s) and follows the app's detection switch; BOOT and the gait viewer's `/detect` still
  work and their choice becomes the app's setting. While the family watches the live picture, it sends one JPEG a
  second to `POST /device/preview`, and records no walks.
- **Binding (0.9.7)**: hold BOOT for 5 s; the board restarts into binding mode (blinking blue, Bluetooth only,
  camera off, at most 5 min). The app sends the Wi-Fi, the backend address and the device key; the board tries both
  and saves them in flash (NVS) only if they work, then restarts (green). A board never bound uses `secrets.h`.
- Not checked yet on the board: Bluetooth range and reliability, free memory and the recording buffer size with the
  BLE library linked (boot log `[psram] recording buffer ... KB` against the earlier value).

## Upload resume after a lost connection (0.9.9, written 29 Nov 2026 before the code; issue F4 in `docs/app-issues.md`)

Finding: all 4 board recordings sent to Azure on 23 Nov 2026 (board on the phone hotspot) ended `failed` /
`upload_incomplete`: the session was opened, but the board never finished the chunks. Each chunk (20 frames, about
220 KB at VGA) is one HTTPS POST tried 3 times (1 / 2 / 4 s apart, 15 s timeout); after the third failure the board
dropped the whole recording. That evening 1 in 4 pings from a phone on a hotspot to the Azure front end were lost
(`docs/mobile-performance.md`). **Where the upload stopped is not known**: there is no serial log of those uploads,
and the server keeps nothing of a session it expires. So this change does two things, and does not change the chunk
size or the timeouts until a log shows which request fails and how.

Rule:
1. **Keep the recording and resume.** When a request of the upload (open session, a chunk or finish) still fails
   after its 3 tries, the board keeps the recording in PSRAM with its session id, chunk index and first frame, and
   tries again from that chunk after 15 s, then 30 s, then every 60 s (`UPLOAD_RESUME_WAIT_MS`). Chunks already sent
   are not sent again (the server replaces a chunk sent twice under the same index, so a repeat is harmless).
2. **Stop in time.** It gives up 8 min after the session was opened (`UPLOAD_RESUME_WINDOW_MS`), or 8 min after the
   recording ended if no session could be opened, so that it never sends to a session the server has already expired
   (`DEVICE_SESSION_TIMEOUT_MIN`, 10 min from opening). A 4xx answer (session gone, expired, refused) also ends it:
   retrying cannot help. Then the recording is discarded, as before.
3. **No new recording while one waits.** The buffer holds the waiting recording, so no new walk is recorded until
   it is sent or given up. Heartbeats, control calls and the BOOT button keep working between tries, so the server
   does not see the board as offline.
4. **Say where it stopped.** Each chunk is logged with its size, time and HTTP result, and the heartbeat reports the
   last upload's outcome as `last_upload` (for example `chunk 3/9 failed -11, round 2` or `done, 9 chunks, 1 resume`),
   which the server keeps with the heartbeat. So the next run on Azure shows where an upload stops without a USB
   cable.

Check on the board (all must hold, else the change is reported as failed):
1. PC backend, normal Wi-Fi: a walk uploads in one round as before (`last_upload` `done`, no resume) and is analysed.
2. PC backend, Wi-Fi cut during the upload (the PC's hotspot switched off for about 30 s after the first chunks,
   then back on): the same session is finished after the link returns, no chunk is sent twice under a new index,
   and the walk is analysed with every frame (`frame_count` equal to the burst's frames).
3. Azure, the same hotspot as 23 Nov: at least 3 walks; reported whether each is analysed and, if not, the
   `last_upload` line. Not a pass rule (the network is not under our control), but it answers where F4 stops.
- 29 Nov 2026, check 3 (Azure, board on the "OPPO A93" hotspot, 0.9.9 flashed over USB, rebound from the app):
  **2 walks recorded, both uploaded in full in the first round** (no resume needed). `55450a57`: 71 frames, 5.9 s,
  11.8 fps, 4 chunks of 134-249 KB taking 3.3-10.1 s each. `d9dcabb8`: 169 frames, 15.1 s, 11.2 fps, 9 chunks, 3.3-10.6 s
  each except chunk 7, which took **130 s**: its first try failed to connect (-1) and the second hung about two minutes
  before it succeeded. That stall is longer than `HTTP_TIMEOUT_MS` (15 s), so the request timeout does not cover it
  (the TLS handshake timeout of WiFiClientSecure defaults to 120 s). A few such stalls in one recording would pass the
  server's 10 min and give `upload_incomplete`, which fits 23 Nov but is not shown by it. Between the two walks the
  board restarted with a power-on reset (`rst:0x1 POWERON`, no crash message). During the same 10 min, the 5 s control
  call (`CONTROL_TIMEOUT_MS` 3 s) failed every time it was logged (4 of 4, `start_ssl_client: -1`), while heartbeats
  (5 s connect timeout) got 200; the TCP connection to Azure from the board often takes longer than 3 s.
  Third walk, logged afterwards: `e98123b5`, 9 chunks (40-213 KB), **uploaded in full in the first round**; chunk 1 took
  46 s, chunk 3 failed once while sending (-3, "Failed to send chunk") and went through on its second try, the others
  2.3-14.8 s. So on Azure **3 of 3 walks uploaded in full**, about 2 min per 15 s walk, without needing a resume.

## Control call on one kept connection (0.9.10, written 29 Nov 2026 before the code)

Finding (0.9.9 on Azure, board on the "OPPO A93" hotspot): the control call (`POST /device/control`, every 5 s, every
30 s while detecting) **never got an answer**: 16 of 16 logged calls failed, 15 with `start_ssl_client: -1` and 1 with
-11. In this core, that -1 without another error line is the TCP connection not being set up within the call's 3 s
(`CONTROL_TIMEOUT_MS`, also used as the connect timeout). Heartbeats (5 s connect timeout) got 200. The PC on the same
hotspot connected to Azure in 0.05-0.16 s in 5 of 6 tries and 7.1 s in one. Every control call opens a new TCP and TLS
connection. So the app's detection switch and live picture never reach a board on Azure.

Change: the control call keeps **one connection open and reuses it** (HTTP/1.1 keep-alive, as the live picture already
does). Azure keeps such a connection: two requests from curl went over one connection (`Reusing existing https:
connection`). Only a new connection (the first call, or after the old one was closed) waits for the connection to be
set up, for up to `CONTROL_CONNECT_TIMEOUT_MS` (8 s). The answer still has to come within 3 s. After a failed call
the next one waits `CONTROL_RETRY_MS` (30 s) instead of 5 s, so a missing server blocks the board for at most 8 s in
every 38 s. Certificate checking is unchanged (see the finding below).

Check on the board (all must hold, else the change is reported as failed):
1. Azure, same hotspot, detection off, 5 min of serial log: at least 90 % of the control calls get 200.
2. The app's detection switch reaches the board on Azure: switched on and off 3 times, each change shows on the board
   (`[switch]` line or the cyan light) within 15 s.
3. Reported, not a pass rule: the live picture's frame rate on Azure.

Finding recorded, not changed now: with `http.begin(url)` and no CA certificate, this core calls `setInsecure()`, so
the board does **not check the server's certificate**. On a shared network someone could pose as the server and read
the device key. Fixing it (Azure's root certificate or the CA bundle) is a separate change.
- 29 Nov 2026, 0.9.10 flashed over USB, Azure, same hotspot, 5 min of serial log after a reset:
  - Check 1: **1 failed control call logged** (-11) in 5 min, against 16 of 16 failing with 0.9.9. Successful calls
    print nothing, so the share is estimated from the call interval (5 s while off, 30 s while on): about 20 or more
    calls, so at least about 95 % answered. **Passes, with that estimate.**
  - Check 2: the owner switched detection on and off 3 times each in the app, about 20 s apart. The board showed
    **4 of the 6 changes** (`[switch]` on, off, on, off). The lines carry no time, so the delay was not measured.
    **Not met as written.** Likely reason, not checked: while detection is on the board asks only every 30 s
    (`CONTROL_DETECTING_MS`, so the PIR is not blinded more often), so a change undone within 20 s can be missed.
    The 15 s limit of check 2 did not take that interval into account. Not changed after the result.
  - One heartbeat try failed to connect (-1) and the retry got 200.

## Faster switch while detecting, bounded upload stalls (0.9.11, written 29 Nov 2026 before the code; owner's choice)

Findings (0.9.9 / 0.9.10 on Azure): (a) with detection on, the board asks for the app's switch every 30 s, so a change
can take 30 s and one undone within that time is never seen (4 of 6 changes seen). (b) Upload requests open a new TCP
and TLS connection each; one chunk hung 130 s, because in this core the TLS handshake has its own 120 s timeout that
`HTTP_TIMEOUT_MS` does not cover; one failed with -3, because sending must progress within the connect timeout
(default 5 s, also the TLS write timeout).

Change:
1. `CONTROL_DETECTING_MS` 30 s -> **10 s**. Cost, accepted by the owner: each call blinds the PIR for 3 s
   (`PIR_IGNORE_AFTER_TX_MS`), so while detecting it is blind 30 % of the time instead of 10 %; a walk whose PIR rise
   falls in that time is not recorded.
2. Uploads (heartbeat, open, chunks, finish) use **one kept connection** with a **15 s TLS handshake timeout**
   (`UPLOAD_HANDSHAKE_TIMEOUT_S`) and an **8 s connect and write timeout** (`UPLOAD_CONNECT_TIMEOUT_MS`). After a failed
   try the connection is closed, so the next try starts a fresh one. Chunk size and retries are unchanged.
   Certificate checking is unchanged (none).

Check on the board (Azure, same hotspot):
1. Switch changes in the app 20 s apart, detection on: 6 of 6 seen by the board.
2. 3 walks: all uploaded in full, and no chunk takes longer than 60 s (3 tries x (15 s handshake + 8 s) would allow
   more only if every try stalls).
3. Reported: upload time per walk against 0.9.9 (about 2 min for 15 s of walking).

## Modem sleep off while uploading (0.9.12, written 29 Nov 2026 before the code; owner: "上传时关省电测速度")

Finding: on Azure the board uploads at about 30 KB/s (0.9.9-0.9.11: 28 chunks, median 23 KB/s, middle half 17-37 KB/s,
retries included). In this core lwIP's TCP send buffer is 5760 bytes (`CONFIG_LWIP_TCP_SND_BUF_DEFAULT`, compiled in), so
TCP can send at most 5760 bytes per round trip: 0.2 s gives 29 KB/s. The PC on the same hotspot reaches Azure in
0.05-0.10 s. Assumption to test: Wi-Fi modem sleep (`WIFI_MODEM_SLEEP` true) makes the board's round trip longer, because
the radio wakes only at the access point's beacons.

Change: modem sleep is off from the start of an upload round to its end, then back to the usual setting (off while
the app watches the live picture, else `WIFI_MODEM_SLEEP`).

Check, written before it is run: test build `env:sleepab` alternates modem sleep per chunk in one upload (chunk 1, 3,
5 ... off; 2, 4, 6 ... on), so both halves see the same network. One walk of at least 15 s (at least 8 chunks).
Throughput = chunk size / time, chunks that succeeded on their first try only. **Kept if the median throughput with
sleep off is at least 1.5 x the median with sleep on.** Reported: both medians, chip temperature in the next heartbeat.

Literature checked before the run (29 Nov 2026):
- Espressif, "Wi-Fi Performance and Power Save" / "Low Power Mode in Wi-Fi Scenarios" (ESP-IDF docs): with Modem-sleep
  (default `WIFI_PS_MIN_MODEM`) the delay in receiving Wi-Fi data can be up to the AP's DTIM period; turning it off
  costs power but minimises that delay. The same guide says throughput depends mostly on memory settings (TCP window,
  Wi-Fi buffers), so sleep off may only remove part of the limit.
- esp32.com "esp_http_client extremely slow upload speed compared to iperf": the same symptom (about 25 kB/s uploads to
  a cloud service; Wireshark showed small bursts with waits for ACKs), and the send buffer was named as the limit.
- esp32.com "Why are WebSockets so painfully slow?": a few hundred ms packet latency with power save, about 15 ms without.
- So the expected gain from this change is real but bounded by the 5760-byte send buffer; a larger buffer needs a
  rebuilt ESP-IDF configuration (not possible with the precompiled Arduino core used here) and is not tried now.
- 29 Nov 2026 18:2x MYT, result (`env:sleepab`, Azure, "OPPO A96" hotspot, RSSI -63 dBm so full 20 dBm power): one walk,
  287 frames, 14.0 s, 15 chunks, every chunk on its first try. Sleep off (8 chunks): 56.5, 84.2, 84.9, 88.0, 92.4, 94.0,
  96.1, 102.9 KB/s, **median 90.2**; sleep on (7 chunks): 42.5, 48.5, 55.9, 78.2, 79.1, 85.6, 93.2 KB/s, **median 78.2**.
  Ratio **1.15 < 1.5: not kept**; the firmware stays at 0.9.11 (test env and the sleep change removed). Finding: both
  halves ran 3-4 x faster than the 23 KB/s of 0.9.9-0.9.11 on the "OPPO A93" hotspot at 8.5 dBm, and this 14 s walk
  uploaded in about 40 s. So the earlier slowness came mainly from the network path or the lowered transmit power, not
  from modem sleep; which of the two was not separated (both changed between the runs).

## Live frames for the server's fall check (0.10.0, written 5 Dec 2026; plan B, `docs/live-fall-protocol.md`)

- **Why**: a fall alert should come while it happens, not 1-2 minutes later after the whole walk is uploaded.
- **What**: while it records, `captureBurst` offers the newest frame every `LIVE_FRAME_MS` (1 s); a task on core 0
  (`liveTask`) sends it on its own connection to `POST /api/v1/device/live-frame` with `X-Frame-Time-Ms` (the board's
  clock). One try per frame, `LIVE_TIMEOUT_MS`; a frame that cannot be sent, or is offered while the last one is
  being copied, is dropped. The recording, the motion rules and the upload after it are unchanged. `ENABLE_LIVE_FRAMES`
  0 turns it off. The burst log ends with `[live] N frames sent, M failed`.
- **Budget**: a VGA frame at quality 16 is about 15-30 kB, so about 25 kB/s, below the measured 80 kB/s upload.
- **Status**: builds (`pio run`, 5 Dec 2026: RAM 28.7 %, flash 48.6 %). **Not flashed or run on the board yet.**
  To check on the board, with `LIVE_FALL=true` on the server: frames reach the server while walking (server log /
  `[live]` line), the recording's frame rate stays as before (compare the `[burst] ... fps measured` line with
  0.9.11), and a staged fall onto a mat raises the live alert; measure the delay from landing to the phone's push.
