# Spike: can the ESP32-S3 itself see a fall? (written 30 Nov 2026, before running)

## Why

The owner's supervisor asked for falls to be detected, and the owner wants it immediate. Today a walk is only seen
after the whole recording is uploaded and analysed (1-2 minutes). If the board can tell "a person is lying down" by
itself, it can send one small message and the family is told within seconds.

Falls were already tried on the server, from the uploaded walk's MediaPipe poses (`docs/stability-protocol.md`,
26-28 Oct 2026): three detectors, none passed (best on its test: sensitivity 0.72, specificity 0.88; the rule needs
0.90 / 0.90), so no fall alert is shipped. A smaller int8 model on the board is not expected to do better on its own.

The question of this spike is only whether the board is fast enough. It does not test whether falls are detected
correctly; that needs recorded (safe, simulated) falls and its own rule later.

## What runs

- A separate project, `firmware/fall_spike/`. The working camera firmware (`gaitsafe_cam`, Arduino core 2.0.17) is not
  changed.
- Espressif's ESP-DL `yolo11_pose` example (17 COCO keypoints per person; listed for ESP32-S3 with ESP-IDF 5.3 / 5.4),
  built with ESP-IDF 5.x for the owner's board (ESP32-S3, OPI PSRAM).
- First on the example's own test image, so the camera and Wi-Fi play no part: 10 inferences in a row, each timed with
  `esp_timer_get_time()` around the model call only, printed over the serial port.
- The CPU runs at 240 MHz for the spike (the camera firmware uses 160 MHz to limit heat; noted as a difference).

## Rule (fixed before the first run)

- **Pass**: the median of the 10 timed inferences is **3.0 s or less**. At that rate the board sees the person at least
  every 3 s, so "lying down for 10 s" is seen 3 or more times before an alert.
- **Fail**: median over 3.0 s, or the example does not build or run on the board (out of memory, crash).
- On a pass: the next step is a second rule for fall detection itself, then the port of the camera firmware.
- On a fail: falls are checked on the server from the uploaded walk instead (the family is told after 1-2 minutes),
  and the report says why the board could not do it.

## Results

Not run yet.
