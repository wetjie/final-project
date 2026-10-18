# Firmware — ESP32-S3-CAM + HC-SR501

`papa_go_cam/papa_go_cam.ino` is your original `main.cpp`, unchanged except that the Wi-Fi name and password now come from `secrets.h`.

## Hardware assumed

| Part | Detail |
| --- | --- |
| Board | ESP32-S3 camera board with PSRAM; pin map identical to Espressif's `CAMERA_MODEL_ESP32S3_EYE` |
| Sensor | OV5640, JPEG, VGA 640×480 |
| PIR | HC-SR501 output → GPIO 1, 5 V supply, common ground |

## Build (Arduino IDE 2)

1. Install the **esp32 by Espressif** board package.
2. Board: your ESP32-S3 board (or "ESP32S3 Dev Module"); **PSRAM: OPI PSRAM**; Partition: Huge APP.
3. Copy `secrets.h.example` to `secrets.h` and fill in Wi-Fi details.
4. Open `papa_go_cam/papa_go_cam.ino`, upload, open Serial Monitor at 115200.

## Current behaviour (Milestone 1)

- MJPEG preview at `http://<board-ip>/` (VGA, ~20 fps delay loop).
- PIR rising/falling edges are only printed to Serial.

## Planned (Milestone 7)

- PIR debounce + cooldown; on motion, capture a timed JPEG burst and POST it to `/api/v1/devices/{id}/sessions` with the device key.
- Heartbeat every 60 s; retry with back-off when Wi-Fi or the server is down.
- Measure and report the real frame rate (gait timing depends on it).

Not compiled or tested on hardware — no board or Arduino toolchain is available in this session.
