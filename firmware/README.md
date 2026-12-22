# Firmware — ESP32-S3-CAM + HC-SR501 (PlatformIO)

`gaitsafe_cam/` is a PlatformIO project based on the owner's `PIR_Test` project. It uses the same board settings, OV5640 pin map, camera tuning and PIR pin, and adds PIR-triggered frame bursts, upload to the backend, heartbeat and frame-rate measurement.

## Hardware assumed

| Part | Detail |
| --- | --- |
| Board | ESP32-S3-DevKitC-1 with **OPI PSRAM** (`board_build.arduino.memory_type = qio_opi`), CPU at 160 MHz |
| Camera | OV5640, JPEG, VGA 640×480 |
| PIR | HC-SR501 output → GPIO 1, 5 V supply, common ground |

## Set up and flash (VS Code + PlatformIO, or the `pio` CLI)

1. Register the camera in the backend: `POST /api/v1/elderly/<elderly_id>/devices` with `{"name": "Hall camera"}`. Copy the `device_key` from the response; it's shown only once.
2. Copy `gaitsafe_cam/include/secrets.h.example` to `gaitsafe_cam/include/secrets.h` (git-ignored) and fill in:
   - Wi-Fi name and password (2.4 GHz)
   - `API_BASE_URL`: your PC's LAN address, e.g. `http://192.168.1.10:5000` (find it with `ipconfig`)
   - `DEVICE_KEY`
3. Start the backend so the board can reach it: `flask --app wsgi run --host 0.0.0.0 --port 5000`. Allow Python through Windows Firewall on private networks.
4. Build and flash:

```powershell
cd firmware\gaitsafe_cam
pio run                 # compile
pio run -t upload       # flash the board (USB)
pio device monitor      # serial log at 115200
```

From 0.9.1 a mounted board can be updated over Wi-Fi (ArduinoOTA, password = the device key; Windows Firewall must let the board connect back to the PC):

```powershell
$env:GAITSAFE_OTA_KEY = "<DEVICE_KEY from include/secrets.h>"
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

## Two upload connections in parallel (test build `env:parab`, written 4 Dec 2026 before the code)

- **Why**: the teacher found the upload slow. The 29 Nov run reached about 90 KB/s, which is what one connection can
  do with lwIP's 5760-byte send buffer at a 0.06 s round trip (5760 / 0.06 = 96 KB/s). That buffer is compiled into
  this Arduino core and cannot be raised without changing platform (see the section above). It is a limit **per
  connection**, so two connections may send about twice as much per round trip.
- **Server**: allows it. Chunks are stored one file per `index` and read in index order at `finish`, so their order
  of arrival does not matter; Azure runs gunicorn with 1 worker and 4 threads (`startup.sh`).
- **Change (test build only, `-DPARALLEL_AB`)**: a helper task on core 0 with its own TLS connection and its own
  512 KB chunk buffer. Chunks go in groups of two, alternating: even groups (0, 2, 4 ...) are sent one after the other
  on the usual connection, odd groups (1, 3, 5 ...) send their two chunks at the same time, one on each connection.
  A chunk that fails is sent again later, as now (the server replaces an index sent twice). Each group is logged
  as `[ab] group G serial|parallel: B bytes, T ms, X KB/s, tries`. The normal build is unchanged.
  Amended 4 Dec 2026 21:55, before any usable group: the first 3 recordings stopped after 4 s (`no_person`, the
  picture showed no change), too short for a parallel group, and live frames could not open their TLS connection
  ("esp-sha: Failed to allocate buf memory", "X509 - Allocation of memory failed"). So the test build now records
  30 s once the PIR fires and has live frames off (`-DENABLE_LIVE_FRAMES=0`), so it measures the upload alone.
  The live-frame memory failure is a separate 0.10.0 problem and must be fixed before 0.10.0 is used.
  Amended again 21:57, still before any usable parallel group: the 30 s recording stopped at 8 s (`no_movement`,
  the other stop rule), and the first parallel group failed: with the upload and control connections open the board
  had 67 KB internal heap free (largest block 51 KB); the helper's TLS connection could not be set up ("esp-sha:
  Failed to allocate buf memory"), and after that neither link could connect (3 + 3 tries, -1; heartbeat failed
  too; afterwards 104 KB free but largest block 37 KB). So the test build now also closes the kept control
  connection at the start of each upload round (its memory is then free for the second link) and has the
  `no_movement` stop off. Serial group 0 of that upload (2 chunks, first try): 94.5 KB/s.
- **Check**: walks on Azure, together at least 4 usable groups of each kind. Usable = both chunks succeeded on their
  first try; the first parallel group is left out (it includes the helper's TLS handshake). Throughput of a group =
  its bytes / its time. **Kept if the median parallel throughput is at least 1.5 x the median serial throughput**,
  every walk ends `done`, and the recording's frame rate is not lower than in 0.10.0. Also reported: free internal
  heap before and after the helper connects (each TLS connection needs internal RAM in this core).
- **If kept**: the normal build sends every chunk pair in parallel, and the time from the end of a walk to `done`
  is measured on 3 walks against 0.10.0. **If not kept**: the test build is removed and the result written here.
- **Status**: builds (4 Dec 2026, `pio run -e parab`: RAM 28.7 %, flash 48.7 %; the normal build still builds and is
  unchanged apart from `postWithRetry` now calling a shared `postWith`). Flashed over USB and run on 4 Dec 2026.
- **Result (4 Dec 2026, 21:57-22:00, board on the owner's Wi-Fi, uploads to Azure over HTTPS)**: 3 recordings with
  the build as amended at 21:57. Nobody walked (the owner left the room; the test measures the upload only), each
  recording ran the fixed 30 s, and all 3 uploads ended `done`, every chunk accepted on its first try.

  | Recording (end) | Frames, size | Serial groups, KB/s | Parallel groups, KB/s (first one left out) | End of recording to `done` |
  |---|---|---|---|---|
  | 21:57:34 | 342, 2315 KB, 18 chunks | 81.6, 73.6, 73.9, 85.7, 65.0 | (77.6), 132.8, 165.3, 151.3 | 26 s |
  | 21:58:46 | 339, 2345 KB, 17 chunks | 79.7, 75.5, 79.9, 70.9 (group 8: 1 chunk, not usable) | (168.6), 170.0, 173.8, 151.8 | 23 s |
  | 21:59:57 | 340, 2362 KB, 17 chunks | 69.5, 68.5, 74.6, 73.8 (group 8: 1 chunk, not usable) | (149.1), 176.3, 183.0, 188.9 | 24 s |

  The serial group 0 of the failed run before the amendment (94.5 KB/s) is counted too, which can only raise the
  serial median. Serial: 14 usable groups, median **74.3 KB/s**. Parallel: 9 usable groups, median **170.0 KB/s**.
  Ratio **2.29**, which meets the 1.5 x rule. Internal heap: 117.0 KB free (largest block 53.2 KB) before the helper's
  first connection, 68.9 KB (45.0 KB) with it connected. In the 2nd and 3rd uploads the helper's link was still open
  at round start: 68.6 KB free (36.9 KB) and 68.5 KB free (45.0 KB).
  **Not checked**: the frame-rate condition. All 3 recordings ran at 11.3-11.4 fps with nobody in front of the camera
  at night; 0.10.0 has never been measured on the board, so there is nothing to compare with. It is to be checked in
  the 3 walks below. Each upload here was half serial and half parallel, so 23-26 s is not the time either way would take.
  **Decision**: kept on throughput. Next, under the "If kept" plan above: the normal build sends chunk pairs in
  parallel, then 3 walks measure end-of-walk to `done` and the frame rate against 0.10.0. Before that build
  is used, the memory has to be planned: with two upload links open, about 69 KB of internal heap is left, so a
  third TLS connection (live frames) cannot also be open. This test does not show how to make room for it.

## Build with Arduino IDE and arduino-esp32 3.3.x (written 4 Dec 2026 before the code; owner's choice)

- **Why**: the owner chose to build with Arduino IDE on arduino-esp32 3.3.x, which is based on ESP-IDF 5.5. The
  PlatformIO build uses arduino-esp32 2.0.17 (ESP-IDF 4.4), the last version the official PlatformIO platform has.
  ESP-DL, which on-camera detection would need, requires ESP-IDF 5 (see the sources in the 4 Dec notes). This step
  only moves the firmware onto the new core. On-camera detection and moving TLS memory to PSRAM are not part of it.
- **Tools**: Arduino IDE 2.3.11 (winget `ArduinoSA.IDE.stable`, the official release, 12 Nov 2026) and the newest
  arduino-esp32 3.3.x from the Boards Manager. The exact version is recorded below once it is installed.
- **Change**: the same source files serve both builds. Where the 3.x API differs, the code uses
  `#if ESP_ARDUINO_VERSION_MAJOR >= 3`. The PlatformIO 2.0.17 build stays the one in use until every check below passes.
- **Board settings** (from `platformio.ini`): ESP32S3 Dev Module, PSRAM "OPI PSRAM", flash QIO, CPU 160 MHz,
  default partition scheme, USB CDC on boot off (the board's serial port is the CH343 UART on COM5).
- **Check** (both builds on the same board, same place, same light, within one hour):
  1. Both builds compile: PlatformIO `pio run` and `pio run -e parab` as before, and Arduino 3.3.x with no errors.
  2. With 3.3.x the board boots, finds the PSRAM, starts the camera, joins Wi-Fi and gets 200 for the heartbeat from Azure.
  3. 3 recordings with the 3.3.x test build (`PARALLEL_AB`, fixed 30 s, nobody walking) all end `done` with every
     chunk accepted.
  4. Frame rate: the median of those 3 recordings is not lower than the median of 3 recordings with the 2.0.17 test
     build made in the same hour. A difference of up to 0.2 fps counts as equal (on 4 Dec the three 2.0.17
     recordings spanned 0.09 fps).
  5. Also reported, with no pass mark: the free internal heap at round start and with two TLS links open, and the
     serial and parallel upload KB/s, compared with the 2.0.17 numbers above.
  6. Added 22:55, before anything ran on the board: binding still works. Bluetooth changed from Bluedroid (2.0.17) to
     NimBLE (3.3.13, its `sdkconfig`). The app binds the camera over Bluetooth, and the board then joins Wi-Fi and
     reaches Azure.
- **Found before the board test** (4 Dec 2026, 22:40-22:55):
  - 3.3.13 is installed. Its esp32s3 `sdkconfig` has a TCP send buffer of 5744 bytes (2.0.17: 5760) and TLS memory
    in internal RAM (as 2.0.17). So this change alone does not make one connection faster or free TLS memory.
  - The normal build compiled first time with no errors: program 1,467,505 bytes, static RAM 84,988 bytes
    (2.0.17: 1,625,853 and 94,116).
  - The `default_8MB.csv` partition tables are identical apart from a final newline, so the saved Wi-Fi and binding
    settings (NVS) stay in place.
  - The sketch entry is `gaitsafe_cam.ino`, and `src/` uses `#include "../include/..."`. The PlatformIO build still
    compiles (`pio run`, 22:40).
  - Board settings for arduino-cli: `esp32:esp32:esp32s3:PSRAM=opi,FlashMode=qio,FlashSize=8M,PartitionScheme=default_8MB,CPUFreq=160,CDCOnBoot=default`.
- **Fix found on the board** (23:14): with 3.3.13 the camera did not start ("cam_dma_config: frame buffer malloc
  failed"). `camera_config_t` was not zeroed, and 3.3.13's driver has a new field `jpeg_buffer_size`, which then held a
  random size. `initCamera()` now starts from `camera_config_t config = {};` (0 = the driver's default; the same
  for 2.0.17).
- **Result (4 Dec 2026, 23:20-23:34; the same board, place and Wi-Fi (the owner's phone hotspot); test builds
  `PARALLEL_AB`, live frames off, fixed 30 s, the owner waved at the PIR to start each recording)**:

  | Check | 3.3.13 (23:20-23:26) | 2.0.17 (23:28-23:35) | Pass? |
  |---|---|---|---|
  | 1 Compiles | yes, no errors (10 deprecation warnings in our code) | yes | pass |
  | 2 Boot, PSRAM, camera, Wi-Fi, heartbeat 200 | yes, after the camera fix. One brownout reset when Wi-Fi first started after power-on; it then started normally | yes | pass, the brownout to watch |
  | 3 Three recordings end `done`, every chunk on its first try | yes (18, 32, 19 chunks) | yes (18, 27, 23 chunks) | pass |
  | 4 Frame-rate median not lower (0.2 fps counts as equal) | 11.48, 20.88, 12.41: median **12.41** | 11.44, 17.96, 14.92: median **14.92** | **fail** (2.51 lower) |
  | 5 Internal heap at the first upload round, free (largest block) | 87.4 KB (43.0 KB); with the helper link 37.9 KB (25.6 KB) | 116.8 KB (55.3 KB); with the helper link 69.0 KB (45.0 KB) | reported: **29-31 KB less** with 3.3.13 |
  | 5 Control call after the upload | failed (-1) after all 3 uploads | no failure | reported |
  | 5 Serial / parallel KB/s, medians (usable groups) | 62.5 (18) / 120.8 (13), ratio 1.93 | 61.4 (18) / 135.6 (12), ratio 2.21 | reported |
  | 5 End of recording to `done` | 33 s, 57 s, 36 s (2.3, 4.4, 2.6 MB) | 40 s, 44 s, 42 s (2.2, 3.7, 3.1 MB) | reported |
  | 6 Binding over Bluetooth | not run here; passed on 6 Dec 2026 with the `s3tls` build (3.3.13, see "Live frames during the upload") | - | pass (s3tls) |

  In both builds the frame rate changed with what was in front of the camera (11.4 to 20.9 fps within one build), so
  check 4 cannot tell the build apart from the scene. The rule was fixed before the run, though, and by that rule 3.3.13
  does not pass. The heap result is the important one. 3.3.13 leaves about 30 KB less internal RAM, and the control
  call then fails after every upload, because two TLS links leave no room for a third. That makes the memory problem
  this work was meant to help with worse, not better.
- **Decision**: not passed. The PlatformIO 2.0.17 build stays the one in use. The camera fix (`config = {}`), the
  `.ino` entry and the relative includes are kept, because they do no harm to the 2.0.17 build and let Arduino IDE
  build the sketch. ESP-IDF 5 (for on-camera detection) stays future work.
  Note for later runs: after every flash (PlatformIO or arduino-cli) the first pyserial open of COM5 hung and could not
  be killed until the USB cable was replugged. A PowerShell `System.IO.Ports.SerialPort` logger worked after a replug.
- **If it passes**: the Arduino 3.3.x build becomes the one in use and this README's set-up steps are updated.
  **If not**: stay on 2.0.17 and write the result here.

## Room for live frames: at most two TLS links, Bluetooth memory freed (written 4 Dec 2026 before the code; owner's choice)

- **Owner's decision (4 Dec 2026, 23:40)**: keep working on arduino-esp32 3.3.13 although it did not pass the check
  above (frame rate, and less internal heap). That result stands as written. The owner asked for items 1, 2 and 5
  of the memory list, leaving room for live frames, because the live fall alert needs the live-frame link
  (docs/live-fall-protocol.md). On the board that link has never connected (4 Dec: "esp-sha: Failed to allocate buf
  memory").
- **Why**: each TLS link takes about 49 KB of internal RAM (measured 4 Dec: 116.5 -> 68.9 KB on 2.0.17, 87.0 -> 37.9 KB
  on 3.3.13). Links stay open after use, so in 0.10.0 a recording had the control, upload and live links open (3),
  and in the parallel test build the helper link stayed open after the upload, so the next control call failed.
- **Change**:
  1. The helper's upload link (test build) is closed at the end of every upload round.
  2. In normal running (not binding mode), the Bluetooth controller memory is released at boot
     (`esp_bt_controller_mem_release`). Bluetooth is only used in binding mode, which starts after a restart. The
     3.3.13 core keeps this memory whenever the BLE library is linked; its own comment says about 36 KB (not measured).
  3. Links follow the phase, so no more than two are open at once: when a recording starts, the upload and control
     links are closed and only the live link is used. When it ends, the live link is closed before the upload starts.
     The upload uses the upload link plus, in the test build, the helper. Idle uses the upload link (heartbeat) and
     the control link.
  5. Free internal heap (and largest block) is logged after each boot step, at recording start, at upload-round start,
     and after the upload. The first live answer of each recording is logged with its delay from the recording start
     and its HTTP code.
- **Check** (3.3.13, test build `PARALLEL_AB` with live frames **on**, fixed 30 s, 3 recordings):
  1. Builds with no errors: Arduino 3.3.13 test build and normal build, and PlatformIO 2.0.17 `pio run`.
  2. Boot log shows the heap after each step, and the Bluetooth release frees memory (before/after reported).
  3. In every recording the live link gets an HTTP answer (any code above 0), with no TLS allocation error.
     `/device/live-frame` is not deployed on Azure, so 404 is expected and counts. Only the connection is tested here.
     Reported: delay from recording start to the first live answer.
  4. All 3 uploads end `done`, the helper connects in every upload, and no control call fails after an upload.
  5. Reported: heap at recording start, at round start, with the helper connected, after the upload; serial and
     parallel KB/s.
  Before 3.3.13 is used, check 6 of the section above (binding over Bluetooth) must also pass.
- **Result** (5 Dec 2026, 00:34–00:40, room, 3 recordings; log copied from serial with PC timestamps): **checks 1–4
  pass; check 5 reported**. Check 6 of the section above (binding) has not run yet, so 3.3.13 is still not ready for use.
  1. All three builds compile (3.3.13 test build 1,470,581 bytes, 3.3.13 normal 1,468,461 bytes, 2.0.17 PlatformIO
     1,627,149 bytes).
  2. Boot heap, internal RAM, free / largest block (KB): boot 247.1 / 188.4; Bluetooth released 249.0 / 188.4;
     camera 223.8 / 172.0; live task 210.6 / 155.6; buffers and helper task 192.6 / 147.4; Wi-Fi 148.8 / 106.5;
     web server 132.6 / 90.1; OTA 124.9 / 81.9; first heartbeat (upload link open) 73.3 / 31.7.
     The Bluetooth release freed **only about 2 KB** (247.1 -> 249.0 KB), not the 36 KB the core comment suggests. The
     code is kept (it does no harm), but it is not where the room came from; closing links by phase is.
  3. The live link answered in all 3 recordings with no TLS allocation error: first answer 1417, 1409 and 1346 ms after
     the recording start, 28, 30 and 29 answers, all 404 as expected (the board counts them as "failed" because the
     route is not deployed), link closed at the end of each recording. **This is the first time the live link connected
     from the board.** The live-fall alert itself is still untested (server route not deployed, `LIVE_FALL` off).
  4. All 3 uploads ended `done`: recordings 1 and 2 by the serial log (18 chunks in 24 s, 33 chunks in 45 s, both
     `finished (202)`, 0 resume). For recording 3 the PC's serial logger stalled after group 4 (00:39:58, all codes 200)
     while the board kept running (its web page answered at 00:43 and 00:44); the owner saw the recording in the app
     with an analysis result ("no one seen"), and the server analyses only after the board's `finish` call, so it
     ended `done`. The helper connected in every upload. No control call failed (0 `[control]` errors in the log).
  5. Heap (free / largest block, KB): recording start 122.0 / 34.8, then 120.9 / 34.8 in recordings 2 and 3; upload
     round start the same; before the helper connects 71.7–72.3 / 31.7; **with the helper connected 23.2 / 10.7**;
     upload round end 72.2 / 31.7 (the helper link is closed, as changed). Upload speed: serial median 90.0 KB/s (17
     groups, 68.9–104.5), parallel median 180.2 KB/s (14 groups, 81.2–214.9). Frame rate 11.31, 21.96 and 12.27 fps
     with the same frame size (6.9–7.1 KB); the cause of the high second recording is not checked.
- **Still open**: with the helper connected only 23.2 KB is free and the largest block is 10.7 KB, so a third link
  during the upload would not fit, and anything else that needs a block over 10.7 KB then fails. The live link fits
  only because it is used while recording, when the upload links are closed.

## Live frames during the upload: TLS buffers in PSRAM (written 5 Dec 2026 before the code; owner's choice)

- **Owner's request (5 Dec 2026)**: falls must still be checked while a recording uploads. Until now the camera sees
  nothing from the end of a recording to the end of its upload (24-45 s in the test above): live frames are sent only
  while recording, and no new recording starts while one waits. The owner chose to move the TLS memory to PSRAM
  (pioarduino, downloaded with the owner's OK) over giving up the parallel upload.
- **Why it did not fit**: with the upload and helper links open, only 23.2 KB of internal RAM was free (largest block
  10.7 KB); a third link needs about 49 KB. The 3.3.13 core is built with `CONFIG_MBEDTLS_INTERNAL_MEM_ALLOC=y`,
  which Arduino IDE cannot change.
- **Change**:
  1. New PlatformIO env `s3tls`: pioarduino 55.03.313 (arduino-esp32 3.3.13 on ESP-IDF 5.5.6) with Hybrid Compile and
     `custom_sdkconfig` `CONFIG_MBEDTLS_EXTERNAL_MEM_ALLOC=y`, so mbedTLS takes its buffers from PSRAM. Test build
     flags as before (`PARALLEL_AB`, live frames on) plus `LIVE_DURING_UPLOAD`.
  2. `LIVE_DURING_UPLOAD`: while an upload round runs, the live task grabs the newest camera frame itself every
     `LIVE_FRAME_MS` (the loop is busy uploading, so nothing else uses the camera) and sends it on the live link, which
     stays open for the round. The upload is not changed. Without the flag nothing changes.
  3. PIR after an upload: **no change**. Planned at first because a rise during an upload looked ignored. Reading the
     loop again before coding: `now` is taken at the top of `loop()`, before `serviceUpload()`, and every upload POST
     sets `lastRadioMs` later than that. So a rise first seen right after the upload gives `now - lastRadioMs` below
     zero, which wraps to a huge unsigned value, and the rise counts. A person who walked in during the upload and is
     still in view should therefore be recorded at once. The same wrap would also let a radio-caused rise count
     (a recording with nobody in view). Not changed now; check 7 observes it.
- **Check** (env `s3tls`, room, fixed 30 s recordings, 3 recordings; all must hold, else the change is reported as
  failed):
  1. `pio run -e s3tls` builds; the existing env `esp32-s3-devkitc-1` (2.0.17) still builds.
  2. Boot heap logs as before; reported against the Arduino IDE 3.3.13 build (73.3 KB free at the first heartbeat).
  3. During every recording the live link answers as before (404 counts; the route is not deployed).
  4. During every upload round the live link also answers: at least one HTTP answer per upload, no TLS allocation
     error. Reported: delay from round start to the first answer, number of answers, and the median gap between them.
  5. All 3 uploads end `done`, the helper connects in every upload, and no control call fails after an upload.
  6. Reported: heap with three links open, serial and parallel KB/s against 90.0 / 180.2 KB/s, end of recording to
     `done`, and recording fps.
  7. Observation, not pass/fail: the owner walks in during an upload and stays in view; reported whether and when a
     new recording starts after the upload ends, and any recording that starts with nobody in view.
  Check 6 of "Build with Arduino IDE and arduino-esp32 3.3.x" (binding over Bluetooth) is still needed before any
  3.3.13 build is used.
- **Result** (6 Dec 2026, 01:13–01:20, room, 3 recordings of 30 s; serial log with PC timestamps): **checks 1–5
  pass; check 6 reported; check 7 observed**. Binding (check 6 of the 3.3.x section) ran afterwards and passed
  (see "Binding result" below).
  1. `pio run -e s3tls` builds: 1,503,423 bytes flash, 85,568 bytes RAM. To get there, the 2.0.17 package folder was
     renamed to `framework-arduinoespressif32@4.20017.260907+sha.dcc1105b` (both envs use the same package name), and
     the env is built from a copy of the project in a path with no spaces (ESP-IDF refuses spaces). After the rename
     the 2.0.17 env `esp32-s3-devkitc-1` still builds (01:26, 1,627,149 bytes flash, 94,124 bytes RAM, `SUCCESS`).
  2. Boot heap, free / largest block (KB): boot 246.4 / 188.4; Bluetooth released 248.3 / 188.4; camera 223.1 / 172.0;
     live task 209.8 / 155.6; buffers and helper task 191.9 / 147.4; Wi-Fi 148.1 / 106.5; web server 131.9 / 90.1;
     OTA 124.2 / 81.9; **first heartbeat (upload link open) 121.0 / 77.8**, against 73.3 / 31.7 with the Arduino IDE
     3.3.13 build. The TLS buffers of the open link are no longer in internal RAM.
  3. Live link during recording: answered in all 3, first answer 1402, 1691 and 1647 ms after the start, 29, 28 and
     28 answers, all 404 as expected. No TLS allocation error.
  4. Live link during the upload round: answered in all 3. First answer 281, 131 and 310 ms after the round start;
     34 answers in 34.7 s, 33 in 32.9 s, 34 in 33.6 s; median gap 1014, 1021 and 1019 ms (max 1083, 1157, 1460).
     All 404 as expected. No TLS allocation error. **The camera now sends a picture about once a second through the
     whole upload.** Whether the server's live-fall check works on them is still untested: the route is not deployed
     and `LIVE_FALL` is off.
  5. All 3 uploads ended `done` (18, 18 and 17 chunks, all codes 200, `finished (202)`, 0 resume). The helper
     connected in every upload. No control call failed after an upload. One control call failed before the first
     recording (01:16:01, code -11 = read timeout, detection still off). The next call succeeded and the app's switch
     turned detection on at 01:16:30.
  6. Heap with three links open (upload, helper, live), free / largest block: **119.4 / 77.8, 119.3 / 77.8 and
     119.3 / 77.8 KB**, against 23.2 / 10.7 KB with two links in the Arduino IDE build. Upload round end 120.0 / 77.8 KB
     each time. Upload speed: serial median 104.9 KB/s (15 groups, 86.6–114.1), parallel median 206.5 KB/s (12 groups,
     123.2–227.8), against 90.0 / 180.2. The live link did not slow the upload in this test (one room, one evening).
     The first parallel group of each upload is the slowest (135.8, 124.2, 123.2) because it includes the helper's
     connection. End of recording to `done`: 35, 33 and 34 s. Frame rate 11.47, 11.49 and 11.32 fps.
  7. Observation. The owner walked in during the uploads. After uploads 1 and 2 a new recording started 7 s and 6 s
     after `done`. Upload 3 was the last, and detection was switched off at 01:20:11. In both cases the first PIR
     rise after the upload was ignored, 2342 and 719 ms after a transmission (the heartbeat sent right after `done`).
     The recording started on the next rise 3 s later. So the wrap described in "Change" item 3 did not let the rise
     through: the heartbeat after the upload resets the radio time.
     **New finding:** before recording 3 the idle-noise samples were taken with the owner in view (103 and 155 per
     mille in the idle lines). The motion threshold of recording 3 rose to 130 per mille (normally 10). The walk still
     passed it once (134 per mille at 5.6 s), so the recording ran, but a slower walk could fall under it. No recording
     started with nobody in view: every one shows motion in its first seconds. Not changed. Recorded for the owner to
     decide.
- **Binding result** (check 6 of the 3.3.x section, `s3tls` build with NimBLE; 6 Dec 2026, 01:25, room, the owner's
  phone and the GaitSafe app): **pass**. BOOT held at 01:25:01, board restarted into binding mode ("Bluetooth on,
  camera off"), saw 1 Wi-Fi network, advertised as `PapaGo-DE60` from 01:25:06. The app's settings arrived and the
  board tried them at 01:25:27 and reported `bound` at 01:25:32 (5 s), then restarted. Normal boot with "settings
  bound from the app", Wi-Fi joined (same IP; RSSI -62 dBm, so full tx power 20.0 dBm by the existing rule),
  heartbeat 200 at 01:25:42: 41 s from BOOT to the server. Boot heap the same as before binding (first heartbeat
  120.9 / 77.8 KB). One binding only: Bluetooth range and repeat reliability are not tested. With this, every check
  for the `s3tls` build has passed in this one-room test. It is still a test build (`PARALLEL_AB`, fixed 30 s,
  `LIVE_DURING_UPLOAD`).

## Release build 0.11.0: TLS in PSRAM, parallel upload, live frames during the upload (written 6 Dec 2026 before the code; owner's request "改正式版")

- **Why**: the `s3tls` test build passed every check above. As a test build, it still alternates serial and parallel
  chunk groups and records a fixed 30 s whatever happens in front of the camera. The release build keeps what was
  tested and drops what was only there for the test.
- **Change**:
  1. New flag `PARALLEL_UPLOAD`: the helper task and its second upload link are built in, and **every** chunk group is
     sent in parallel (two chunks at once; the last group may hold one chunk). `PARALLEL_AB` still means the A/B test
     (it turns `PARALLEL_UPLOAD` on and alternates), so the test build is unchanged.
  2. New env `release`: the `s3tls` platform and `custom_sdkconfig` (pioarduino 55.03.313 = arduino-esp32 3.3.13, mbedTLS
     in PSRAM) with `PARALLEL_UPLOAD` and `LIVE_DURING_UPLOAD`. Without `PARALLEL_AB` the recording stops by the normal
     rules again: nobody seen for `STILL_STOP_MS`, nothing moving for `NO_MOVEMENT_STOP_MS`, or `RECORD_MAX_MS`.
  3. Version 0.11.0. `RECORD_MAX_MS` stays 45 s: the owner's 30 s maximum comes with the ring-buffer work (LF-10).
  4. The 2.0.17 env `esp32-s3-devkitc-1` is not changed (no `PARALLEL_UPLOAD`, no TLS in PSRAM), so it is the fallback.
- **Check** (env `release`, the owner's board and room; all must hold, else the release is not used):
  1. `pio run -e release`, `-e s3tls` and `-e esp32-s3-devkitc-1` build.
  2. Boot log: version 0.11.0, the helper started, heartbeat 200, free internal heap at the first heartbeat not lower
     than the `s3tls` result (121.0 KB) by more than 2 KB.
  3. At least 2 real walks: each recording stops by a normal rule (`no_person` or `no_movement`, not after a fixed
     30 s), every chunk group is parallel, and the upload ends `done`.
  4. The live link answers during every recording and every upload round, with no TLS allocation error.
  5. Reported: the stop reason and length of each recording, KB/s per group against the `s3tls` parallel median
     206.5 KB/s, end of recording to `done`, fps, and the heap with three links open.
- **Result** (6 Dec 2026, 01:59–02:04, room, 2 walks; `LIVE_FALL` had been turned on on Azure at 02:00, so the server
  now runs the fall check on every live frame): **checks 1–4 pass; check 5 reported. The board now runs 0.11.0.**
  1. All three envs build: `release` 1,503,259 bytes flash, `s3tls` and the 2.0.17 env also build with the new code
     (2.0.17: 1,627,149 bytes, unchanged).
  2. Boot: version 0.11.0, "helper started: every chunk group in parallel", heartbeat 200, first heartbeat 121.0 /
     77.8 KB (s3tls 121.0 / 77.8).
  3. Walk 1: 14.7 s, stop `no_person`, 10 chunks in 5 parallel groups, `done`. Walk 2: 6.9 s, stop `no_person`,
     5 chunks in 3 groups (the last one chunk), `done`. Every group parallel, every chunk on its first try.
  4. Live link: recording 1 had 8 answers (all 202) and 1 read timeout (-11), first answer 2955 ms after the start;
     recording 2 had 6 answers (202), first after 1808 ms. During upload 1 there were 12 answers in 25.0 s, but the
     first came only **14.1 s** after the round start. During upload 2 there were 11 answers in 10.0 s, the first
     after 36 ms. No TLS allocation error.
  5. Parallel speed: median 121.2 KB/s (7 two-chunk groups, 90.5–154.4) against 206.5 in the s3tls test. End of
     recording to `done`: 25 s and 10 s. Frame rate 13.00 and 11.66 fps. Heap with three links open: 119.4 / 77.8 and
     112.2 / 69.6 KB.
  **Not explained, to watch**: the slower upload, the 14.1 s first live answer and the read timeout came with the
  server's fall check now running. A possible cause is the web app's one worker running the pose model on every live
  frame on a 1-vCPU B1 plan. This is not checked; 2 walks are too few to separate it from Wi-Fi.

## 0.12.0 and 0.12.1 (6-7 Dec 2026, owner's requests; results in `docs/live-fall-protocol.md`)

- 0.12.0: three upload connections (`UPLOAD_LINKS` 3, chosen from the `linksab` test: 3 connections 209 KB/s, 2
  connections 159 KB/s), the 10 s fall clip ring during uploads (LF-10/LF-11, `FALL_CLIP`) and a 30 s maximum
  recording (LF-12). On the board 6-7 Dec: the clip of a fall seen during an upload was kept and uploaded.
- 0.12.1: at most 12 fps kept (`RECORD_FRAME_MS` 83). The sensor's auto exposure gave 11 fps (90 ms a frame) in one
  recording and 15-19 fps (55 ms) in others the same night, so the data per second nearly doubled and a 30 s recording
  filled the 4325 KB buffer at 28.4 s. Flashed 7 Dec. Board check 00:42: 196 frames in 16.6 s, 11.77 fps, 1930 KB; frame gaps median 86 ms, 153 of 195 between 83 and 88 ms (the cap at work; the sensor alone gave 55 or 90 ms).
- 0.12.2 (20 Dec 2026, owner: "改成GaitSafe"): the Bluetooth name in binding mode is `GaitSafe-XXXX` instead of `PapaGo-XXXX`
  (XXXX = the last two bytes of the board's MAC). Nothing else changed; the app finds the camera by its service UUID, not by
  name. Env `release` built and flashed over USB 20 Dec; boot log: version 0.12.2, binding kept, camera ready. Wi-Fi was not
  reached in that first log. Same night: the phone listed `GaitSafe-DE60`, the owner bound it to another Wi-Fi from the
  app, heartbeat 200, and the app showed the camera online. Walks were recorded with 0.12.2 on 20 Dec, 02:35-03:05.
- 0.13.0 (20 Dec 2026, owner: "25秒，实时3张"; LF-13): recordings of at most 25 s (was 30 s) and about 3 live frames a
  second (was 1). Env `release` builds. **Flashed 20 Dec 2026, about 22:29** (esptool, hash verified): the boot log
  shows 0.13.0, the binding kept, camera ready, live frames every 333 ms. First fall recorded at 22:40 (11.3 fps):
  alerted live, but live frames came at about 1 a second, not 3 (the board waits for each answer). The replay in `docs/live-fall-protocol.md` shows that 3 a
  second needs pose tracking on the server, or false alerts rise; the server got it the same evening (LF-14).
- 22 Dec 2026 (project renamed to GaitSafe AI, not flashed yet): the stored settings moved to the Preferences
  namespace `gaitsafe`. A board flashed with this build no longer finds its Wi-Fi and device key: bind it again once.
