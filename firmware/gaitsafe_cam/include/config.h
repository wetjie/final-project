// GaitSafe AI camera settings. Values are engineering defaults (not tuned on
// the installed camera yet); change them here, not in main.cpp.
#pragma once

#define FIRMWARE_VERSION      "0.13.0"

// ---- On/off switch ----
// The board starts with detection OFF, so plugging it in records nothing. The BOOT button turns
// detection on and off, as does the gait viewer's switch (POST /detect with X-Device-Key).
// Preview and heartbeat keep running while it is off.
#define SWITCH_PIN            0        // BOOT button, LOW when pressed; not used by the camera
#define CAMERA_WAKE_MS        300      // after standby, before the first frame is used
#define SWITCH_DEBOUNCE_MS    50
#define ARM_DELAY_MS          10000    // after switching on: time to leave, or the press itself is recorded

// ---- PIR (HC-SR501) ----
#define PIR_PIN               1        // as in the owner's original wiring
#define PIR_CONFIRM_MS        200      // PIR must stay HIGH this long to start a burst (debounce)
#define COOLDOWN_MS           0        // 0.8: none; a new recording can start right after an upload
// The ESP32's own radio makes the HC-SR501 fire (pir_check on the owner's board:
// 1 false trigger in 2 min with Wi-Fi off, 14 with Wi-Fi transmitting). So PIR
// rises within this long after the board transmitted are ignored...
#define PIR_IGNORE_AFTER_TX_MS 3000

// ---- Recording ----
// The PIR starts a recording; the camera alone then keeps it going while the picture differs from
// the empty room (taken from still idle frames), and stops a while after nobody is seen. Until the
// first empty-room picture exists, movement in the picture keeps it going instead.
// Recording into PSRAM first and uploading afterwards keeps the frame rate steady: on the owner's
// board VGA frames were ~9 KB at ~11 fps (22 Oct 2026), so 6 MB holds about 45-60 s.
#define RECORD_MAX_MS         25000    // longest recording (LF-13, owner 20 Dec 2026; was 30 s, before that 45 s)
#define RECORD_MIN_MS         4000     // always record this long (the HC-SR501 pulse can be ~1 s)
#define STILL_STOP_MS         3000     // stop when nobody was seen in the picture this long
#define PRESENCE_MIN_PERMILLE 8        // someone in view: more than this per mille differs from the empty room.
                                       //   Living room, 2 Nov 2026: empty 0 for 30 s (auto-exposure changing),
                                       //   a person 68-165, the owner walking away 2+ m from the camera 12-23
#define STILL_PERMILLE        1        // ...but stop as well when no check changed more than this for
#define NO_MOVEMENT_STOP_MS   8000     //   this long: something that changed after the empty-room picture kept a
                                       //   recording going to buffer_full (2 Nov 2026). A still room changes 0;
                                       //   the owner standing at the far end of the room also 0, for up to 3.2 s.
#define MOTION_CHECK_MS       200      // motion test ~5 times a second on an 80x60 decode of the frame
#define MOTION_PIXEL_DELTA    30       // luma change (0-255) a pixel needs to count as changed. 0.8.0 used 18:
                                       //   on the owner's board 37-50 per mille changed with nobody moving (most
                                       //   likely the RGB565 byte-order bug fixed in 0.9.5, firmware/README.md)
#define PRESENCE_PIXEL_DELTA  15       // the same, for the empty-room comparison only (0.9.5): with 30 the owner
                                       //   at the far end of the room differed by only 4-7 per mille (9 Nov 2026)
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
#define BURST_MAX_FRAMES      600      // index size (30 s at 20 fps); the server accepts up to 1800
#define RECORD_FRAME_MS       83       // keep at most one frame per 83 ms (12 fps): the sensor's auto exposure gives
                                       //   11 fps in dim light and 15-19 fps in more light (7 Dec 2026, owner's room),
                                       //   which nearly doubled the data per second and filled the buffer before 30 s
#ifdef PHOTO_TEST                      // `pio run -e photo`: a test build for still pictures only (9 Nov 2026)
#define CAMERA_FRAME_SIZE     FRAMESIZE_QSXGA     // 2560x1920, the sensor's largest 4:3 picture
#define CAMERA_JPEG_QUALITY   6
#else
#define CAMERA_FRAME_SIZE     FRAMESIZE_VGA       // 640x480, as in the original sketch
#define CAMERA_JPEG_QUALITY   16       // 0-63, lower = better quality and bigger frames
#endif
// 1 = the camera is mounted upside down: the sensor turns the picture 180 degrees (vertical AND horizontal flip
// together, so left and right are NOT mirrored and the pose model's LEFT/RIGHT labels stay correct)
#ifndef CAMERA_UPSIDE_DOWN
#define CAMERA_UPSIDE_DOWN    0        // 1 if the board is mounted upside down
#endif

// ---- Live frames (plan B, docs/live-fall-protocol.md, 0.10.0) ----
// While it records, a task on the other core sends the newest frame every LIVE_FRAME_MS to /device/live-frame, where
// the server checks for a fall at once. A frame that cannot be sent is dropped: the recording and its upload go on.
#ifndef ENABLE_LIVE_FRAMES
#define ENABLE_LIVE_FRAMES    1
#endif
#define LIVE_FRAME_MS         333      // LF-13 (owner, 20 Dec 2026; was 1000): about 3 a second, about 33 kB/s at 11 kB a frame
#define LIVE_FRAME_MAX_BYTES  120000   // a larger frame is skipped (the server refuses above 200 kB)
#define LIVE_TIMEOUT_MS       2000     // one try per frame: a late answer is worth less than the next frame
#define LIVE_CONNECT_TIMEOUT_MS 6000
#define LIVE_HANDSHAKE_TIMEOUT_S 8

// ---- Fall clip (LF-11, docs/live-fall-protocol.md; build flag FALL_CLIP, needs LIVE_DURING_UPLOAD) ----
// While it uploads, the board keeps the last RING_SECONDS of frames at about 1000/RING_FRAME_MS fps. When a live
// answer names a new fall alert, it keeps RING_AFTER_MS more, then uploads the ring as its own recording
// (stop reason "fall_clip") before the next recording.
#define RING_SECONDS          10
#define RING_FRAME_MS         200      // about 5 fps
#define RING_AFTER_MS         5000
#define RING_BUFFER_BYTES     (1024 * 1024)
#define RING_MAX_FRAMES       128      // 15 s at 5 fps is 75

// ---- Upload ----
// Upload connections used at once with PARALLEL_UPLOAD (README "Two upload connections in parallel"); 3 = two
// helper tasks (owner, 6 Dec 2026: add the third, measure the speed first: env linksab alternates 2 and 3).
#ifndef UPLOAD_LINKS
#define UPLOAD_LINKS          3
#endif
#define CHUNK_FRAMES          20       // frames per POST (server allows up to 60)
#define HTTP_TIMEOUT_MS       15000
#define HTTP_RETRIES          3        // per request, with 1 s / 2 s / 4 s back-off
// Upload requests share one kept connection (README 0.9.11): a TLS handshake may take at most this long (the core's
// default is 120 s), and connecting and each write must progress within UPLOAD_CONNECT_TIMEOUT_MS.
#define UPLOAD_HANDSHAKE_TIMEOUT_S 15
#define UPLOAD_CONNECT_TIMEOUT_MS  8000
// An upload that still fails after its retries is kept and resumed from the failed chunk (README "Upload resume"):
// 15 s, then 30 s, then every UPLOAD_RESUME_WAIT_MS, until UPLOAD_RESUME_WINDOW_MS after the session was opened
// (the server expires an unfinished session 10 min after opening: DEVICE_SESSION_TIMEOUT_MIN).
#define UPLOAD_RESUME_WAIT_MS   60000
#define UPLOAD_RESUME_WINDOW_MS 480000

// ---- Status light (so you can see when it records) ----
// ESP32-S3-CAM boards (Freenove pin map) usually have an RGB LED on GPIO 48 and
// some a plain LED on GPIO 2; neither pin is used by the camera. -1 = not fitted.
// Colours: red = recording, blue = uploading, green flash = uploaded, cyan = detection on
// (blinking during ARM_DELAY_MS), off = detection off, 3 white flashes at boot (to check the LED works).
#define STATUS_RGB_PIN        48
#define STATUS_LED_PIN        2
#define STATUS_BRIGHTNESS     40       // 0-255, the RGB LED is very bright

// ---- Status ----
#define HEARTBEAT_MS          60000    // server marks the device offline after 180 s without contact
// Camera control from the app (docs/camera-control.md): the board asks the server for the family's switch.
// Each call blinds the PIR for PIR_IGNORE_AFTER_TX_MS, so it asks less often while detecting.
#define CONTROL_IDLE_MS       5000     // detection off: follow the app within about 5 s
#define CONTROL_DETECTING_MS  10000    // detection on: 3 s of 10 s blind (30 %); owner chose speed (0.9.11)
#define CONTROL_TIMEOUT_MS    3000     // one try only; the answer must come within this
#define CONTROL_CONNECT_TIMEOUT_MS 8000 // a NEW connection only (it is kept and reused): on Azure it often takes > 3 s
#define CONTROL_RETRY_MS      30000    // after a failed call: a missing server blocks at most 8 s in every 38 s
#define PREVIEW_EVERY_MS      50       // live picture: the next JPEG right after the last (short gap for the buttons)

// ---- Binding from the app over Bluetooth (docs/camera-control.md, B1-B6) ----
#define BIND_HOLD_MS          5000     // hold BOOT this long: restart into binding mode
#define BIND_WINDOW_MS        300000   // binding mode lasts at most 5 min, then a normal restart
#define BIND_WIFI_TIMEOUT_MS  20000    // trying the new Wi-Fi
#define BIND_SERVER_TIMEOUT_MS 8000    // then the backend, with the new key
#define BIND_MAX_NETWORKS     15       // Wi-Fi networks listed for the app
#define BIND_MAX_LIST_BYTES   500      // the list must fit one Bluetooth value (512 bytes at most)
#define WIFI_CONNECT_TIMEOUT_MS 20000
#define WIFI_RETRY_MS         10000
// ...and the radio transmits at lower power (default is ~20 dBm). 8.5 dBm gave -36 to -55 dBm at the router in
// the owner's flat. On a phone hotspot (9 Nov 2026) 60 % of pings were lost at first; most of that turned out to be
// the hotspot's own settings. Modem sleep (true) keeps the chip cooler but can delay incoming requests.
#define WIFI_TX_POWER         WIFI_POWER_8_5dBm
// Lower power only when the link is at least this strong (the flat: -36 to -55 dBm worked; -71 dBm failed, 23 Nov 2026).
#define WIFI_LOW_POWER_MIN_RSSI  -60
#define WIFI_MODEM_SLEEP      true

// ---- Live preview (for aiming the camera) ----
// 1 = preview at http://<board-ip>/ for aiming the camera: a page that fetches one snapshot
// (/jpg) twice a second. 0.8.3 replaced the original MJPEG stream: a browser that left without
// closing the stream kept the board "watched" and blocked every recording.
// The gait viewer uses the live stream at http://<board-ip>:81/stream; it stops for any recording.
#define STREAM_MAX_MS         600000   // one stream lasts at most 10 min; the viewer reconnects
#ifndef ENABLE_PREVIEW
#define ENABLE_PREVIEW        0
#endif
