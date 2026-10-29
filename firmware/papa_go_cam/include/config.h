// Papa Go camera settings. Values are engineering defaults (not tuned on
// the installed camera yet); change them here, not in main.cpp.
#pragma once

#define FIRMWARE_VERSION      "0.8.3"

// ---- PIR (HC-SR501) ----
#define PIR_PIN               1        // as in the owner's original wiring
#define PIR_CONFIRM_MS        200      // PIR must stay HIGH this long to start a burst (debounce)
#define COOLDOWN_MS           0        // 0.8: none; a new recording can start right after an upload
// The ESP32's own radio makes the HC-SR501 fire (pir_check on the owner's board:
// 1 false trigger in 2 min with Wi-Fi off, 14 with Wi-Fi transmitting). So PIR
// rises within this long after the board transmitted are ignored...
#define PIR_IGNORE_AFTER_TX_MS 3000

// ---- Recording ----
// The PIR starts a recording; the camera then keeps it going while something moves in the picture
// (in a corridor that is the walker) or the PIR is HIGH, and stops a while after both are quiet.
// Recording into PSRAM first and uploading afterwards keeps the frame rate steady: on the owner's
// board VGA frames were ~9 KB at ~11 fps (22 Oct 2026), so 6 MB holds about 45-60 s.
#define RECORD_MAX_MS         45000    // longest recording
#define RECORD_MIN_MS         4000     // always record this long (the HC-SR501 pulse can be ~1 s)
#define STILL_STOP_MS         3000     // stop when there was no motion AND the PIR was LOW this long
#define MOTION_CHECK_MS       200      // motion test ~5 times a second on an 80x60 decode of the frame
#define MOTION_PIXEL_DELTA    30       // luma change (0-255) a pixel needs to count as changed. 0.8.0 used 18:
                                       //   on the owner's board 37-50 per mille changed with nobody moving
#define MOTION_MIN_PERMILLE   3        // motion = more than max(this, 2 x idle noise + MOTION_NOISE_MARGIN)
#define MOTION_NOISE_MARGIN   10       //   per mille of pixels changed between checks ...
#define IDLE_NOISE_MS         2000     // ... where the idle noise is measured this often while not recording
#define IDLE_NOISE_SAMPLES    15       //   (median of the last 15 = the last 30 s)
#define IDLE_NOISE_MIN_SAMPLES 5       // fewer: not trusted yet (0.8.1 used 1 sample taken while the board was
                                       //   being moved: 588 per mille, threshold 1186 = motion never seen)
#define IDLE_NOISE_CAP        60       // idle noise above this is someone moving, not noise
#define MOTION_MAX_THRESHOLD  150      // the motion threshold never goes above this
#define BURST_BUFFER_BYTES    (6 * 1024 * 1024)   // PSRAM for one recording; smaller is tried if this fails
#define BURST_MIN_FREE_PSRAM  (384 * 1024)        // always leave this much PSRAM free
#define CHUNK_BUFFER_BYTES    (1024 * 1024)       // one upload chunk; frames are packed to fit
#define BURST_MAX_FRAMES      900      // index size (45 s at 20 fps); the server accepts up to 1800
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
// 1 = preview at http://<board-ip>/ for aiming the camera: a page that fetches one snapshot
// (/jpg) twice a second. 0.8.3 replaced the original MJPEG stream: a browser that left without
// closing the stream kept the board "watched" and blocked every recording.
#ifndef ENABLE_PREVIEW
#define ENABLE_PREVIEW        0
#endif
