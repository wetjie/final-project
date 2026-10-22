// Papa Go camera settings. Values are engineering defaults (not tuned on
// the installed camera yet); change them here, not in main.cpp.
#pragma once

#define FIRMWARE_VERSION      "0.7.4"

// ---- PIR (HC-SR501) ----
#define PIR_PIN               1        // as in the owner's original wiring
#define PIR_CONFIRM_MS        200      // PIR must stay HIGH this long to start a burst (debounce)
#define COOLDOWN_MS           20000    // no new burst for 20 s after an upload
// The ESP32's own radio makes the HC-SR501 fire (pir_check on the owner's board:
// 1 false trigger in 2 min with Wi-Fi off, 14 with Wi-Fi transmitting). So PIR
// rises within this long after the board transmitted are ignored...
#define PIR_IGNORE_AFTER_TX_MS 3000

// ---- Burst capture ----
#define BURST_MAX_MS          10000    // longest burst
#define BURST_TAIL_MS         1500     // keep recording this long after the PIR goes LOW
#define BURST_MIN_MS          8000     // always record this long: with the delay knob at minimum the
                                       //   HC-SR501 pulses only ~1 s, which cut walks to ~2 s
#define BURST_BUFFER_BYTES    (3 * 1024 * 1024)   // PSRAM for one burst (~100-150 VGA frames)
#define CHUNK_BUFFER_BYTES    (1024 * 1024)       // one upload chunk; frames are packed to fit
#define BURST_MAX_FRAMES      600      // index size; the server accepts up to 1800 per session
#define CAMERA_FRAME_SIZE     FRAMESIZE_VGA       // 640x480, as in the original sketch
#define CAMERA_JPEG_QUALITY   16       // 0-63, lower = better quality and bigger frames

// ---- Upload ----
#define CHUNK_FRAMES          20       // frames per POST (server allows up to 60)
#define HTTP_TIMEOUT_MS       15000
#define HTTP_RETRIES          3        // per request, with 1 s / 2 s / 4 s back-off

// ---- Status light (so you can see when it records) ----
// ESP32-S3-CAM boards (Freenove pin map) usually have an RGB LED on GPIO 48 and
// some a plain LED on GPIO 2; neither pin is used by the camera. -1 = not fitted.
// Colours: red = recording, blue = uploading, green flash = uploaded,
// 3 white flashes at boot (to check the LED works).
#define STATUS_RGB_PIN        48
#define STATUS_LED_PIN        2
#define STATUS_BRIGHTNESS     40       // 0-255, the RGB LED is very bright

// ---- Status ----
#define HEARTBEAT_MS          60000    // server marks the device offline after 180 s without contact
#define WIFI_CONNECT_TIMEOUT_MS 20000
#define WIFI_RETRY_MS         10000
// ...and the radio transmits at lower power (default is ~20 dBm). 8.5 dBm still
// gave -36 to -55 dBm at the router in the owner's flat; raise it if uploads fail.
#define WIFI_TX_POWER         WIFI_POWER_8_5dBm

// ---- Live preview (for aiming the camera) ----
// 1 = MJPEG preview at http://<board-ip>/ like the original sketch. Bursts are
// skipped while someone is watching, because both would compete for the camera.
#ifndef ENABLE_PREVIEW
#define ENABLE_PREVIEW        0
#endif
