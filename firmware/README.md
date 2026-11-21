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
| Upload | **After** capture, so the frame rate stays steady: open session → chunks of 20 frames (PGB1 format) → finish. Each request is retried up to 3 times (1 / 2 / 4 s). If an upload fails, the burst is dropped and the server marks the session `upload_incomplete`. | `CHUNK_FRAMES`, `HTTP_RETRIES` |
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
