// Papa Go v2 camera firmware (Milestone 7).
// Based on the owner's original PIR_Test main.cpp: same OV5640 pin map, camera
// tuning and PIR pin. Adds PIR-triggered frame bursts, chunked upload to the
// backend with the device key, heartbeat and frame-rate measurement.
//
// Flow (0.9): PIR HIGH for PIR_CONFIRM_MS -> capture JPEG frames into PSRAM as fast
// as the camera allows -> keep going while the picture differs from the empty room (80x60,
// ~5 times a second; the PIR plays no part in stopping); stop when nobody has been seen for
// STILL_STOP_MS, or after RECORD_MAX_MS, or when the buffer is full -> upload
// (POST session, PGB1 chunks, finish). Uploading after capture keeps the frame rate steady.
//
// Protocol: docs/api.md ("Camera protocol"). Compiled with PlatformIO; not
// tested on hardware by the developer tooling.

#include <Arduino.h>
#include <ArduinoOTA.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>

#include <utility>

#include "binding.h"
#include "config.h"
#include "esp_camera.h"
#include "esp_http_server.h"
#include "img_converters.h"
#include "secrets.h"

// ================= OV5640 pin map (unchanged from the original) =================
#define PWDN_GPIO_NUM  -1
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM  15
#define SIOD_GPIO_NUM  4
#define SIOC_GPIO_NUM  5
#define Y9_GPIO_NUM    16
#define Y8_GPIO_NUM    17
#define Y7_GPIO_NUM    18
#define Y6_GPIO_NUM    12
#define Y5_GPIO_NUM    10
#define Y4_GPIO_NUM    8
#define Y3_GPIO_NUM    9
#define Y2_GPIO_NUM    11
#define VSYNC_GPIO_NUM 6
#define HREF_GPIO_NUM  7
#define PCLK_GPIO_NUM  13

// ================= Burst buffer (PSRAM) =================
struct FrameRef {
  uint32_t ts_ms;   // ms since the burst started
  uint32_t offset;  // into burstBuf
  uint32_t len;
};

static uint8_t* burstBuf = nullptr;
static size_t burstBufSize = 0;
static FrameRef* frameRefs = nullptr;
static uint8_t* chunkBuf = nullptr;
static size_t chunkBufSize = 0;

static volatile bool capturing = false;

static uint32_t lastHeartbeat = 0;
static uint32_t lastUploadDone = 0;
static uint32_t lastWifiAttempt = 0;
static uint32_t lastRadioMs = 0;      // last time this board transmitted (PIR interference)
static uint32_t ignoredPir = 0;
static int lastBurstFrames = 0;
static float lastBurstFps = 0;
static float lastBurstSeconds = 0;
static const char* lastStopReason = "none";
static String lastUpload;                 // where the last upload ended, sent with the heartbeat (README "Upload resume")
static bool cameraOk = false;
static Settings cfg;                      // Wi-Fi, backend and key: bound from the app, else secrets.h

// ================= Status light =================
enum Light { OFF, RECORDING, UPLOADING, DONE, WHITE, DETECTING };

static void light(Light l) {
  static Light shown = OFF;
  if (l == shown) return;                 // the loop asks for the light about 50 times a second
  shown = l;
  uint8_t b = STATUS_BRIGHTNESS;
#if STATUS_RGB_PIN >= 0
  switch (l) {
    case RECORDING: neopixelWrite(STATUS_RGB_PIN, b, 0, 0); break;
    case UPLOADING: neopixelWrite(STATUS_RGB_PIN, 0, 0, b); break;
    case DONE:      neopixelWrite(STATUS_RGB_PIN, 0, b, 0); break;
    case WHITE:     neopixelWrite(STATUS_RGB_PIN, b, b, b); break;
    case DETECTING: neopixelWrite(STATUS_RGB_PIN, 0, b, b); break;
    default:        neopixelWrite(STATUS_RGB_PIN, 0, 0, 0); break;
  }
#endif
#if STATUS_LED_PIN >= 0
  digitalWrite(STATUS_LED_PIN, l == OFF ? LOW : HIGH);
#endif
}

// ================= Camera =================
static bool initCamera() {
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 24000000;  // 24 MHz: about 12 fps on the owner's board; 20 MHz about 10, 32 MHz no faster
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size = CAMERA_FRAME_SIZE;
  config.jpeg_quality = CAMERA_JPEG_QUALITY;
  config.fb_count = 2;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.grab_mode = CAMERA_GRAB_LATEST;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("[camera] init failed: 0x%x\n", err);
    return false;
  }
  sensor_t* s = esp_camera_sensor_get();
  if (s != nullptr) {
    // Same orientation and exposure settings as the original sketch.
    // Upright mount: vflip 1, hmirror 0 (as in the original sketch). Upside-down mount
    // (CAMERA_UPSIDE_DOWN): both flipped, which is a 180-degree turn, not a mirror, so the
    // pose model's LEFT/RIGHT labels stay correct. Check the orientation in the preview.
    s->set_vflip(s, CAMERA_UPSIDE_DOWN ? 0 : 1);
    s->set_hmirror(s, CAMERA_UPSIDE_DOWN ? 1 : 0);
    s->set_exposure_ctrl(s, 1);
    s->set_aec2(s, 1);
    s->set_ae_level(s, 2);
    s->set_gain_ctrl(s, 1);
    s->set_agc_gain(s, 16);
    s->set_brightness(s, 2);
    s->set_gainceiling(s, (gainceiling_t)GAINCEILING_16X);
  }
  for (int i = 0; i < 15; i++) {  // let auto-exposure settle
    camera_fb_t* fb = esp_camera_fb_get();
    if (fb) esp_camera_fb_return(fb);
    delay(50);
  }
  Serial.println("[camera] ready");
  return true;
}

// ================= Wi-Fi (never blocks forever) =================
static volatile int wifiReason = 0;          // the driver's last disconnect reason (wifi_err_reason_t)

static void connectWifi(uint32_t timeoutMs) {
  if (WiFi.status() == WL_CONNECTED) return;
  static bool watching = false;
  if (!watching) {
    watching = true;
    WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) { wifiReason = info.wifi_sta_disconnected.reason; },
                 ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  }
  wifiReason = 0;
  lastWifiAttempt = millis();
  WiFi.mode(WIFI_STA);
  WiFi.begin(cfg.ssid.c_str(), cfg.password.c_str());
  Serial.print("[wifi] connecting");
  uint32_t start = millis();
  uint32_t held = 0;                         // the BOOT hold for binding also counts while waiting here (B1)
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) {
    delay(250);
    Serial.print(".");
    if (digitalRead(SWITCH_PIN) != LOW) {
      held = 0;
    } else if (held == 0) {
      held = millis();
    } else if (millis() - held >= BIND_HOLD_MS) {
      restartIntoBinding();
    }
  }
  lastRadioMs = millis();
  if (WiFi.status() == WL_CONNECTED) {
    WiFi.setSleep(WIFI_MODEM_SLEEP);   // see config.h
    // lower power only on a strong link: at -71 dBm (23 Nov 2026) the board joined but no request got through
    if (WiFi.RSSI() >= WIFI_LOW_POWER_MIN_RSSI) WiFi.setTxPower(WIFI_TX_POWER);
    Serial.printf("\n[wifi] connected, IP %s, RSSI %d dBm, tx power %.1f dBm\n", WiFi.localIP().toString().c_str(),
                  WiFi.RSSI(), WiFi.getTxPower() / 4.0f);
  } else {
    // which network and why (201 not found, 15/202/204 password, 5 full); never the password
    Serial.printf("\n[wifi] not connected to \"%s\" (status %d, reason %d); will retry\n", cfg.ssid.c_str(),
                  (int)WiFi.status(), (int)wifiReason);
  }
}

// ================= HTTP with retries =================
// Returns the HTTP status (or a negative HTTPClient error) and fills `response`.
// The kept connection for uploads (README 0.9.11): TLS for an https backend, plain TCP otherwise. The server's
// certificate is not checked, as before (README "Control call on one kept connection", finding).
static WiFiClient& uploadClient() {
  static WiFiClientSecure tls;
  static WiFiClient plain;
  static bool setUp = false;
  if (!setUp) {
    tls.setInsecure();
    tls.setHandshakeTimeout(UPLOAD_HANDSHAKE_TIMEOUT_S);
    setUp = true;
  }
  if (cfg.api.startsWith("https://")) return tls;
  return plain;
}

static int postWithRetry(const String& path, const char* contentType, const uint8_t* body, size_t len,
                         String* response) {
  static HTTPClient http;
  static bool reuseSet = false;
  if (!reuseSet) {
    http.setReuse(true);
    reuseSet = true;
  }
  int code = -1;
  for (int attempt = 1; attempt <= HTTP_RETRIES; attempt++) {
    if (WiFi.status() != WL_CONNECTED) connectWifi(WIFI_CONNECT_TIMEOUT_MS);
    if (WiFi.status() == WL_CONNECTED) {
      http.setTimeout(HTTP_TIMEOUT_MS);
      http.setConnectTimeout(UPLOAD_CONNECT_TIMEOUT_MS);
      if (http.begin(uploadClient(), cfg.api + path)) {
        http.addHeader("X-Device-Key", cfg.key);
        http.addHeader("Content-Type", contentType);
        code = http.POST(const_cast<uint8_t*>(body), len);
        lastRadioMs = millis();
        if (response != nullptr) *response = code > 0 ? http.getString() : String();
        http.end();                          // keeps the connection open for the next request
        if (code <= 0) uploadClient().stop();   // a failed try starts the next one on a fresh connection
        if (code >= 200 && code < 300) return code;
        if (code >= 400 && code < 500) {  // client error: retrying will not help
          Serial.printf("[http] %s -> %d\n", path.c_str(), code);
          return code;
        }
      }
    }
    lastRadioMs = millis();
    Serial.printf("[http] %s attempt %d failed (%d)\n", path.c_str(), attempt, code);
    delay(1000UL << (attempt - 1));  // 1 s, 2 s, 4 s
  }
  return code;
}

static int postJson(const String& path, const String& json, String* response) {
  return postWithRetry(path, "application/json", (const uint8_t*)json.c_str(), json.length(), response);
}

// One try, short answer timeout: for the frequent control call (docs/camera-control.md). The connection is kept open
// and reused (README "Control call on one kept connection"): only a new one waits CONTROL_CONNECT_TIMEOUT_MS to be set
// up, which a board on Azure often needs more than 3 s for.
static int postOnce(const String& path, const char* contentType, const uint8_t* body, size_t len, String* response) {
  if (WiFi.status() != WL_CONNECTED) return -1;
  static HTTPClient http;
  static bool reuseSet = false;
  if (!reuseSet) {
    http.setReuse(true);
    reuseSet = true;
  }
  http.setTimeout(CONTROL_TIMEOUT_MS);
  http.setConnectTimeout(CONTROL_CONNECT_TIMEOUT_MS);
  if (!http.begin(cfg.api + path)) return -1;
  http.addHeader("X-Device-Key", cfg.key);
  http.addHeader("Content-Type", contentType);
  int code = http.POST(const_cast<uint8_t*>(body), len);
  lastRadioMs = millis();
  if (response != nullptr) *response = code > 0 ? http.getString() : String();
  http.end();
  return code;
}

// true / false for "key":true / "key":false in the server's JSON; `fallback` when absent.
static bool jsonBool(const String& json, const char* key, bool fallback) {
  String needle = String("\"") + key + "\":";
  int at = json.indexOf(needle);
  if (at < 0) return fallback;
  return json.startsWith("true", at + needle.length());
}

// Minimal extraction of "key":"value" from the server's JSON (avoids a JSON library).
static String jsonString(const String& json, const char* key) {
  String needle = String("\"") + key + "\":\"";
  int start = json.indexOf(needle);
  if (start < 0) return String();
  start += needle.length();
  int end = json.indexOf('"', start);
  return end < 0 ? String() : json.substring(start, end);
}

// ================= Heartbeat =================
static void sendHeartbeat() {
  String json = String("{\"firmware_version\":\"") + FIRMWARE_VERSION + "\"" +
                ",\"uptime_s\":" + String(millis() / 1000) +
                ",\"rssi_dbm\":" + String(WiFi.RSSI()) +
                ",\"free_heap\":" + String(ESP.getFreeHeap()) +
                ",\"free_psram\":" + String(ESP.getFreePsram()) +
                ",\"last_burst_frames\":" + String(lastBurstFrames) +
                ",\"temperature_c\":" + String(temperatureRead(), 1);
  if (lastBurstFrames > 1) json += ",\"last_burst_fps\":" + String(lastBurstFps, 2);
  if (lastBurstFrames > 1) json += ",\"last_burst_seconds\":" + String(lastBurstSeconds, 1);
  json += String(",\"last_stop_reason\":\"") + lastStopReason + "\"";
  if (lastUpload.length() > 0) json += ",\"last_upload\":\"" + lastUpload + "\"";   // no quotes in it
  json += "}";
  int code = postJson("/api/v1/device/heartbeat", json, nullptr);
  Serial.printf("[heartbeat] %d\n", code);
}

// ================= Motion (is someone still walking in the picture?) =================
#define MOTION_W 80
#define MOTION_H 60
static uint8_t* motionRgb = nullptr;      // 80x60 RGB565 decode of a frame
static uint8_t motionPrev[MOTION_W * MOTION_H];
static uint8_t motionCur[MOTION_W * MOTION_H];
#ifdef LUMA_DIAG
static uint8_t lumaAlt[MOTION_W * MOTION_H], lumaAltPrev[MOTION_W * MOTION_H];
static bool lumaAltHave = false;
#endif
static bool motionHavePrev = false;
static int idleNoise[IDLE_NOISE_SAMPLES];
static int idleNoiseCount = 0, idleNoiseNext = 0;

// Median per mille of changed pixels between idle checks: the scene's own noise (sensor noise,
// light flicker), measured while nobody triggered a recording. 0 until measured.
static int noiseFloor() {
  if (idleNoiseCount < IDLE_NOISE_MIN_SAMPLES) return 0;
  int tmp[IDLE_NOISE_SAMPLES];
  memcpy(tmp, idleNoise, sizeof(int) * idleNoiseCount);
  for (int i = 1; i < idleNoiseCount; i++)
    for (int j = i; j > 0 && tmp[j - 1] > tmp[j]; j--) std::swap(tmp[j - 1], tmp[j]);
  return tmp[idleNoiseCount / 2] < IDLE_NOISE_CAP ? tmp[idleNoiseCount / 2] : IDLE_NOISE_CAP;
}

static int motionThreshold() {
  int t = 2 * noiseFloor() + MOTION_NOISE_MARGIN;
  if (t > MOTION_MAX_THRESHOLD) t = MOTION_MAX_THRESHOLD;
  return t > MOTION_MIN_PERMILLE ? t : MOTION_MIN_PERMILLE;
}

// Decodes the JPEG at 1/8 scale (VGA -> 80x60) into 8-bit luma. False if it cannot.
static bool lumaOf(const camera_fb_t* fb, uint8_t* out) {
  if (fb->width / 8 != MOTION_W || fb->height / 8 != MOTION_H) return false;
  if (!jpg2rgb565(fb->buf, fb->len, motionRgb, JPG_SCALE_8X)) return false;
  for (int i = 0; i < MOTION_W * MOTION_H; i++) {
    // jpg2rgb565 writes the low byte first. Reading it the other way round (before 0.9.5) turned small colour
    // differences into brightness jumps: an empty room changed by 38-74 per mille every 2 s (firmware/README.md)
    uint8_t lo = motionRgb[2 * i], hi = motionRgb[2 * i + 1];
    int r = (hi >> 3) << 3, g = (((hi & 0x07) << 3) | (lo >> 5)) << 2, b = (lo & 0x1F) << 3;
    out[i] = (uint8_t)((77 * r + 150 * g + 29 * b) >> 8);
#ifdef LUMA_DIAG
    {   // the other byte order, for the diagnostic build only
      uint8_t h2 = lo, l2 = hi;
      int r2 = (h2 >> 3) << 3, g2 = (((h2 & 0x07) << 3) | (l2 >> 5)) << 2, b2 = (l2 & 0x1F) << 3;
      lumaAlt[i] = (uint8_t)((77 * r2 + 150 * g2 + 29 * b2) >> 8);
    }
#endif
  }
  return true;
}

// Per mille of pixels of `a` and `b` whose brightness differs by more than MOTION_PIXEL_DELTA, after
// removing an overall brightness change (auto-exposure, lights).
static int changedPermille(const uint8_t* a, const uint8_t* b, int delta = MOTION_PIXEL_DELTA) {
  long sumA = 0, sumB = 0;
  for (int i = 0; i < MOTION_W * MOTION_H; i++) {
    sumA += a[i];
    sumB += b[i];
  }
  int shift = (int)((sumA - sumB) / (MOTION_W * MOTION_H));
  int changed = 0;
  for (int i = 0; i < MOTION_W * MOTION_H; i++) {
    if (abs((int)a[i] - (int)b[i] - shift) > delta) changed++;
  }
  return changed * 1000 / (MOTION_W * MOTION_H);
}

// Change since the last check (fills motionCur). -1: frame not decoded or no reference yet;
// -2: no reference yet, but motionCur holds this frame.
static int motionPermille(const camera_fb_t* fb) {
  if (motionRgb == nullptr || !lumaOf(fb, motionCur)) return -1;
  int result = motionHavePrev ? changedPermille(motionCur, motionPrev) : -2;
  memcpy(motionPrev, motionCur, sizeof(motionPrev));
  motionHavePrev = true;
  return result;
}

// Empty-room picture: taken from idle frames while nothing moves, so a recording can tell whether
// someone is still in view, however slowly or far away they walk (frame-to-frame change missed a
// person walking away 2+ m from the camera, 2 Nov 2026).
static uint8_t background[MOTION_W * MOTION_H];
static bool haveBackground = false;
static volatile int roomDiff = -1;        // last idle frame vs the empty room (shown by /detect)

// ================= Burst capture =================
#if ENABLE_LIVE_FRAMES
// ---- Live frames for the server's fall check (plan B, docs/live-fall-protocol.md) ----
// captureBurst (core 1) offers a frame every LIVE_FRAME_MS; liveTask (core 0) sends the newest one on its own
// connection. Neither waits for the other: a frame offered while the last one is being copied is skipped.
static uint8_t* liveBuf = nullptr;
static volatile size_t liveLen = 0;
static volatile uint32_t liveTs = 0;
static volatile bool liveFresh = false;
static SemaphoreHandle_t liveLock = nullptr;
static volatile uint32_t liveSent = 0, liveFailed = 0, liveSkipped = 0;

static void liveOffer(const camera_fb_t* fb) {
  if (liveBuf == nullptr || fb->len > LIVE_FRAME_MAX_BYTES || cfg.key.length() == 0) {
    liveSkipped++;
    return;
  }
  if (xSemaphoreTake(liveLock, 0) != pdTRUE) {
    liveSkipped++;
    return;
  }
  memcpy(liveBuf, fb->buf, fb->len);
  liveLen = fb->len;
  liveTs = millis();
  liveFresh = true;
  xSemaphoreGive(liveLock);
}

static void liveTask(void*) {
  uint8_t* sendBuf = (uint8_t*)ps_malloc(LIVE_FRAME_MAX_BYTES);
  WiFiClientSecure tls;
  WiFiClient plain;
  tls.setInsecure();
  tls.setHandshakeTimeout(LIVE_HANDSHAKE_TIMEOUT_S);
  HTTPClient http;
  http.setReuse(true);
  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(50));
    if (sendBuf == nullptr || !liveFresh || WiFi.status() != WL_CONNECTED) continue;
    if (xSemaphoreTake(liveLock, pdMS_TO_TICKS(20)) != pdTRUE) continue;
    size_t len = liveLen;
    uint32_t ts = liveTs;
    memcpy(sendBuf, liveBuf, len);
    liveFresh = false;
    xSemaphoreGive(liveLock);
    WiFiClient& client = cfg.api.startsWith("https://") ? static_cast<WiFiClient&>(tls) : plain;
    http.setTimeout(LIVE_TIMEOUT_MS);
    http.setConnectTimeout(LIVE_CONNECT_TIMEOUT_MS);
    if (!http.begin(client, cfg.api + "/api/v1/device/live-frame")) {
      liveFailed++;
      continue;
    }
    http.addHeader("X-Device-Key", cfg.key);
    http.addHeader("Content-Type", "image/jpeg");
    http.addHeader("X-Frame-Time-Ms", String(ts));
    int code = http.POST(sendBuf, len);
    http.end();
    if (code <= 0) client.stop();             // the next frame starts on a fresh connection
    lastRadioMs = millis();
    if (code >= 200 && code < 300) liveSent++;
    else liveFailed++;
  }
}

static void startLive() {
  liveBuf = (uint8_t*)ps_malloc(LIVE_FRAME_MAX_BYTES);
  liveLock = xSemaphoreCreateMutex();
  if (liveBuf == nullptr || liveLock == nullptr) {
    Serial.println("[live] not started: no memory");
    return;
  }
  xTaskCreatePinnedToCore(liveTask, "live", 12288, nullptr, 1, nullptr, 0);
  Serial.printf("[live] frames every %d ms to /device/live-frame\n", LIVE_FRAME_MS);
}
#endif

static int captureBurst() {
  if (!cameraOk) {
    Serial.println("[burst] skipped: camera not initialised (see [camera] at boot)");
    return 0;
  }
  capturing = true;
  size_t used = 0;
  int n = 0;
  int grabFailures = 0;
  int motionChecks = 0, motionMax = 0;
  uint32_t motionMs = 0;
  uint32_t start = millis();
  uint32_t lastSeen = start, lastMoving = start, lastCheck = 0, lastLog = start;
#if ENABLE_LIVE_FRAMES
  uint32_t lastLive = 0;
  const uint32_t liveSent0 = liveSent, liveFailed0 = liveFailed;
#endif
  motionHavePrev = false;
  lastStopReason = "no_person";
  const int threshold = motionThreshold();
  Serial.printf("[motion] threshold %d per mille (idle noise %d from %d samples), background %s\n", threshold,
                noiseFloor(), idleNoiseCount, haveBackground ? "yes" : "no");
  while (true) {
    uint32_t now = millis();
    if (now - start >= RECORD_MAX_MS) {
      lastStopReason = "max_time";
      break;
    }
    if (n >= BURST_MAX_FRAMES) {
      lastStopReason = "max_frames";
      break;
    }
    // The PIR only starts a recording; the camera alone decides when nobody is left in view.
    if (now - start >= RECORD_MIN_MS && now - lastSeen >= STILL_STOP_MS) break;
    // Nothing at all moves: whatever still differs from the empty room changed while nobody was
    // recorded (a door, a moved chair), so the picture is taken as empty.
    if (now - start >= RECORD_MIN_MS && now - lastMoving >= NO_MOVEMENT_STOP_MS) {
      lastStopReason = "no_movement";
      // the still picture now is the room; the old empty-room picture may hold someone who stood still in
      // view before the PIR fired (2 Nov 2026: the PIR fired only near the camera)
      memcpy(background, motionCur, sizeof(background));
      haveBackground = true;
      break;
    }
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
      grabFailures++;
      continue;
    }
    if (used + fb->len > burstBufSize) {  // buffer full: stop, keep what we have
      esp_camera_fb_return(fb);
      lastStopReason = "buffer_full";
      break;
    }
    memcpy(burstBuf + used, fb->buf, fb->len);
#if ENABLE_LIVE_FRAMES
    if (now - lastLive >= LIVE_FRAME_MS) {   // plan B: the server sees the walk while it is recorded
      lastLive = now;
      liveOffer(fb);
    }
#endif
    frameRefs[n] = {millis() - start, (uint32_t)used, (uint32_t)fb->len};
    used += fb->len;
    n++;
    if (now - lastCheck >= MOTION_CHECK_MS) {
      lastCheck = now;
      uint32_t t0 = millis();
      int pm = motionPermille(fb);
      // someone in view: the picture differs from the empty room, or (no empty-room picture yet) it moves
      int present = (pm != -1 && haveBackground) ? changedPermille(motionCur, background, PRESENCE_PIXEL_DELTA) : -1;
      motionMs += millis() - t0;
      if (pm >= 0) {
        motionChecks++;
        if (pm > motionMax) motionMax = pm;
        if (pm > STILL_PERMILLE) lastMoving = now;
      }
      if (present >= PRESENCE_MIN_PERMILLE || (!haveBackground && pm >= threshold)) lastSeen = now;
      if (now - lastLog >= 1000) {  // once a second, so the thresholds can be tuned from the log
        lastLog = now;
        Serial.printf("[motion] t=%.1fs changed=%d permille (threshold %d, max %d), differs from empty room %d "
                      "(needs %d) pir=%d\n", (now - start) / 1000.0f, pm, threshold, motionMax, present,
                      PRESENCE_MIN_PERMILLE, digitalRead(PIR_PIN));
      }
    }
    esp_camera_fb_return(fb);
  }
  capturing = false;
#if ENABLE_LIVE_FRAMES
  Serial.printf("[live] %u frames sent, %u failed during this recording (%u skipped in all)\n",
                (unsigned)(liveSent - liveSent0), (unsigned)(liveFailed - liveFailed0), (unsigned)liveSkipped);
#endif
  motionHavePrev = false;            // the idle noise starts from a fresh reference
  float span = n > 1 ? (frameRefs[n - 1].ts_ms - frameRefs[0].ts_ms) / 1000.0f : 0;
  lastBurstFrames = n;
  lastBurstFps = span > 0 ? (n - 1) / span : 0;
  lastBurstSeconds = span;
  Serial.printf("[burst] %d frames, %.1f s, %.2f fps measured, %u KB of %u KB, stop: %s "
                "(%d grab failures; %d motion checks, %.1f ms each)\n", n, span, lastBurstFps,
                (unsigned)(used / 1024), (unsigned)(burstBufSize / 1024), lastStopReason, grabFailures,
                motionChecks, motionChecks ? (float)motionMs / motionChecks : 0.0f);
  return n;
}

// How many frames from `first` fit in one chunk (at most CHUNK_FRAMES, at least 1 if it fits at all).
static int framesThatFit(int first, int n) {
  size_t need = 4;
  int count = 0;
  while (first + count < n && count < CHUNK_FRAMES) {
    size_t add = 8 + frameRefs[first + count].len;
    if (need + add > chunkBufSize) break;
    need += add;
    count++;
  }
  return count;
}

// Builds one PGB1 chunk: "PGB1" then per frame uint32-LE timestamp, uint32-LE length, JPEG bytes.
static size_t buildChunk(int first, int count) {
  size_t need = 4;
  for (int i = first; i < first + count; i++) need += 8 + frameRefs[i].len;
  if (need > chunkBufSize) return 0;
  memcpy(chunkBuf, "PGB1", 4);
  size_t pos = 4;
  for (int i = first; i < first + count; i++) {
    memcpy(chunkBuf + pos, &frameRefs[i].ts_ms, 4);  // ESP32 is little-endian
    memcpy(chunkBuf + pos + 4, &frameRefs[i].len, 4);
    memcpy(chunkBuf + pos + 8, burstBuf + frameRefs[i].offset, frameRefs[i].len);
    pos += 8 + frameRefs[i].len;
  }
  return pos;
}

// ================= Upload with resume (README "Upload resume", issue F4) =================
// A recording whose upload fails is kept in PSRAM with its session and the next chunk, and resumed from there.
enum UploadStep { UPLOAD_DONE, UPLOAD_WAIT, UPLOAD_GAVE_UP };
static struct {
  bool active = false;
  int frames = 0;          // frames of the recording being sent
  int chunks = 0;          // chunks it needs
  String sid;              // empty until the session is opened
  int index = 0;           // next chunk to send
  int first = 0;           // its first frame
  int round = 0;           // upload rounds so far (1 = the first one)
  uint32_t startMs = 0;    // recording ended, then session opened: the resume window runs from here
  uint32_t nextMs = 0;     // when the next round may start
} up;

static bool clientError(int code) { return code >= 400 && code < 500; }   // retrying cannot help
static bool windowOver() { return millis() - up.startMs >= UPLOAD_RESUME_WINDOW_MS; }

static String failed(const String& what, int code) {
  return what + " failed " + String(code) + ", round " + String(up.round);
}

static void startUpload(int n) {
  up.active = true;
  up.frames = n;
  up.chunks = 0;
  for (int first = 0; first < n; up.chunks++) {
    int count = framesThatFit(first, n);
    if (count == 0) break;
    first += count;
  }
  up.sid = "";
  up.index = up.first = up.round = 0;
  up.startMs = up.nextMs = millis();
}

// One round: open the session if needed, send the chunks from up.index on, then finish.
static UploadStep uploadRound() {
  up.round++;
  String resp;
  int code;
  if (up.sid.length() == 0) {
    code = postJson("/api/v1/device/sessions", "{\"motion_detected\":true}", &resp);
    String sid = jsonString(resp, "session_id");
    if (code != 201 || sid.length() == 0) {
      lastUpload = failed("open", code);
      Serial.printf("[upload] could not open session (%d)\n", code);
      return clientError(code) ? UPLOAD_GAVE_UP : UPLOAD_WAIT;
    }
    up.sid = sid;
    up.startMs = millis();   // the server's 10 min run from here
  }
  while (up.first < up.frames) {
    if (windowOver()) {                     // the caller gives up
      lastUpload = "chunk " + String(up.index + 1) + "/" + String(up.chunks) + " not sent, round " + String(up.round);
      return UPLOAD_WAIT;
    }
    int count = framesThatFit(up.first, up.frames);
    size_t len = count > 0 ? buildChunk(up.first, count) : 0;
    if (len == 0) {
      lastUpload = "chunk too large for buffer";
      Serial.println("[upload] chunk too large for buffer");
      return UPLOAD_GAVE_UP;
    }
    String path = "/api/v1/device/sessions/" + up.sid + "/frames?index=" + String(up.index);
    uint32_t t0 = millis();
    code = postWithRetry(path, "application/octet-stream", chunkBuf, len, nullptr);
    Serial.printf("[upload] chunk %d/%d: %u KB, %lu ms, %d\n", up.index + 1, up.chunks, (unsigned)(len / 1024),
                  (unsigned long)(millis() - t0), code);
    if (code != 200) {
      lastUpload = failed("chunk " + String(up.index + 1) + "/" + String(up.chunks), code);
      return clientError(code) ? UPLOAD_GAVE_UP : UPLOAD_WAIT;
    }
    up.first += count;
    up.index++;
  }
  code = postJson("/api/v1/device/sessions/" + up.sid + "/finish", "{\"frames\":" + String(up.frames) + "}", &resp);
  Serial.printf("[upload] session %s finished (%d)\n", up.sid.c_str(), code);
  // 409 "already queued/processing/done": an earlier finish reached the server but its answer was lost
  bool finishedBefore = code == 409 && up.round > 1 && resp.indexOf("failed") < 0;
  if (code == 202 || finishedBefore) {
    lastUpload = "done, " + String(up.chunks) + " chunks, " + String(up.round - 1) + " resume";
    return UPLOAD_DONE;
  }
  lastUpload = failed("finish", code);
  return clientError(code) ? UPLOAD_GAVE_UP : UPLOAD_WAIT;
}

// Runs a round when one is due; between rounds the loop goes on (heartbeat, control, BOOT button).
static void serviceUpload() {
  if (!up.active || (int32_t)(millis() - up.nextMs) < 0) return;
  light(UPLOADING);
  UploadStep r = uploadRound();
  if (r == UPLOAD_WAIT && windowOver()) {
    r = UPLOAD_GAVE_UP;
    lastUpload += ", window over";
  }
  if (r == UPLOAD_WAIT) {
    uint32_t wait = (uint32_t)15000 << (up.round < 3 ? up.round - 1 : 2);   // 15 s, 30 s, then the cap
    if (wait > UPLOAD_RESUME_WAIT_MS) wait = UPLOAD_RESUME_WAIT_MS;
    up.nextMs = millis() + wait;
    Serial.printf("[upload] %s; resuming from chunk %d in %lu s\n", lastUpload.c_str(), up.index + 1,
                  (unsigned long)(wait / 1000));
    light(OFF);
    return;
  }
  up.active = false;
  Serial.printf("[upload] %s\n", r == UPLOAD_DONE ? lastUpload.c_str() : (lastUpload + "; burst discarded").c_str());
  if (r == UPLOAD_DONE) {
    light(DONE);
    delay(600);
  }
  light(OFF);
  lastUploadDone = millis();
  sendHeartbeat();  // report the measured frame rate and the upload's outcome straight away
  lastHeartbeat = millis();
}

// ================= Camera standby =================
// The OV5640 gets hot when it runs all the time. It sleeps (software standby, register 0x3008) unless
// detection is on or someone is watching.
static volatile int watchers = 0;
static volatile bool detectionWanted = false;
static bool previewWanted = false;        // the family is watching the live picture in the app
static bool cameraAwake = true;

static void cameraPower() {
  bool wanted = detectionWanted || watchers > 0 || previewWanted;
  if (wanted == cameraAwake || !cameraOk) return;
  sensor_t* s = esp_camera_sensor_get();
  if (s == nullptr) return;
  s->set_reg(s, 0x3008, 0xff, wanted ? 0x02 : 0x42);
  cameraAwake = wanted;
  if (wanted) delay(CAMERA_WAKE_MS);
  Serial.println(wanted ? "[camera] awake" : "[camera] standby");
}

// ================= Web server: detection switch, optional live preview =================
static volatile int switchRequest = -1;   // -1 none, 0 off, 1 on; handled in loop(), as the BOOT button is
static int remoteRequest = -1;            // the same, from the app through the server (docs/camera-control.md)
static bool localChange = false;          // switched on the board (BOOT, /detect): the server takes it as the setting

// GET /detect shows the state; POST /detect?on=1 or ?on=0 sets it. Needs X-Device-Key.
static esp_err_t detect_handler(httpd_req_t* req) {
  char key[128] = "";
  httpd_resp_set_type(req, "application/json");
  if (httpd_req_get_hdr_value_str(req, "X-Device-Key", key, sizeof(key)) != ESP_OK || strcmp(key, cfg.key.c_str()) != 0) {
    httpd_resp_set_status(req, "401 Unauthorized");
    return httpd_resp_sendstr(req, "{\"error\":\"bad_key\"}");
  }
  if (req->method == HTTP_POST) {
    char query[16] = "", value[4] = "";
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) != ESP_OK ||
        httpd_query_key_value(query, "on", value, sizeof(value)) != ESP_OK || (value[0] != '0' && value[0] != '1')) {
      httpd_resp_set_status(req, "400 Bad Request");
      return httpd_resp_sendstr(req, "{\"error\":\"bad_value\"}");
    }
    switchRequest = value[0] - '0';
    detectionWanted = value[0] == '1';
  }
  char out[160];
  snprintf(out, sizeof(out), "{\"on\":%s,\"recording\":%s,\"chip_c\":%.1f,\"empty_room\":%s,\"room_diff\":%d,"
           "\"last_stop\":\"%s\"}", detectionWanted ? "true" : "false", capturing ? "true" : "false",
           temperatureRead(), haveBackground ? "true" : "false", roomDiff, lastStopReason);
  return httpd_resp_sendstr(req, out);
}

#if ENABLE_PREVIEW
// One JPEG per request, so no connection stays open and recording is never blocked.
static esp_err_t jpg_handler(httpd_req_t* req) {
  if (capturing) {  // never take frames from a recording
    httpd_resp_set_status(req, "503 Service Unavailable");
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_sendstr(req, "recording");
  }
  watchers = watchers + 1;
  cameraPower();
  camera_fb_t* fb = esp_camera_fb_get();
  watchers = watchers - 1;
  if (!fb) {
    httpd_resp_send_500(req);
    return ESP_FAIL;
  }
  httpd_resp_set_type(req, "image/jpeg");
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  esp_err_t res = httpd_resp_send(req, (const char*)fb->buf, fb->len);
  esp_camera_fb_return(fb);
  return res;
}

// Live MJPEG for the gait viewer, on its own server so /detect stays free. It ends as soon as a
// recording starts or the viewer leaves, so an abandoned stream can never block a recording
// (the reason 0.8.3 removed the old stream); the viewer starts it again afterwards.
static esp_err_t stream_handler(httpd_req_t* req) {
  static const char* PART = "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n";
  httpd_resp_set_type(req, "multipart/x-mixed-replace;boundary=frame");
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  // ?q= : JPEG quality for this stream only (higher = smaller frames); put back when it ends
  char query[24] = "", value[5] = "";
  sensor_t* sensor = esp_camera_sensor_get();
  int q = 0;
  if (httpd_req_get_url_query_str(req, query, sizeof(query)) == ESP_OK &&
      httpd_query_key_value(query, "q", value, sizeof(value)) == ESP_OK) {
    q = atoi(value);
  }
  bool custom = sensor != nullptr && q >= 10 && q <= 50;
  if (custom) sensor->set_quality(sensor, q);
  // ?e=N : fixed exposure value for this stream, to see what limits the frame rate
  int exposure = 0;
  if (httpd_query_key_value(query, "e", value, sizeof(value)) == ESP_OK) exposure = atoi(value);
  if (sensor != nullptr && exposure > 0) {
    sensor->set_exposure_ctrl(sensor, 0);
    sensor->set_aec_value(sensor, exposure);
  }
  watchers = watchers + 1;
  cameraPower();
  uint32_t start = millis();
  esp_err_t done = ESP_OK;
  while (!capturing && millis() - start < STREAM_MAX_MS) {
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
      done = ESP_FAIL;
      break;
    }
    char head[80];
    int n = snprintf(head, sizeof(head), PART, (unsigned)fb->len);
    esp_err_t res = httpd_resp_send_chunk(req, head, n);
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, (const char*)fb->buf, fb->len);
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, "\r\n", 2);
    esp_camera_fb_return(fb);
    if (res != ESP_OK) break;                 // the viewer left
    delay(1);
  }
  if (custom) sensor->set_quality(sensor, CAMERA_JPEG_QUALITY);
  if (sensor != nullptr && exposure > 0) sensor->set_exposure_ctrl(sensor, 1);
  watchers = watchers - 1;
  if (done == ESP_OK) httpd_resp_send_chunk(req, nullptr, 0);
  return done;
}

static esp_err_t page_handler(httpd_req_t* req) {
  static const char* PAGE =
      "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
      "<title>Papa Go camera</title><body style='margin:0;background:#111;color:#ddd;font:14px sans-serif'>"
      "<p id=s style='padding:8px'>Camera preview (the board keeps recording normally)</p>"
      "<img id=i style='width:100%;max-width:960px;display:block;margin:auto'>"
      "<script>const i=document.getElementById('i'),s=document.getElementById('s');"
      "function next(){fetch('/jpg?t='+Date.now()).then(r=>{if(r.status==503){s.textContent='Recording...';return null}"
      "return r.blob()}).then(b=>{if(b){i.src=URL.createObjectURL(b);s.textContent='Camera preview'}})"
      ".catch(()=>{s.textContent='Board not reachable'}).finally(()=>setTimeout(next,500))}next()</script>";
  httpd_resp_set_type(req, "text/html");
  return httpd_resp_sendstr(req, PAGE);
}

#endif

static void startServer() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.lru_purge_enable = true;   // drop idle connections instead of refusing new ones
  httpd_handle_t server = nullptr;
  if (httpd_start(&server, &config) != ESP_OK) return;
  httpd_uri_t get = {.uri = "/detect", .method = HTTP_GET, .handler = detect_handler, .user_ctx = nullptr};
  httpd_uri_t post = {.uri = "/detect", .method = HTTP_POST, .handler = detect_handler, .user_ctx = nullptr};
  httpd_register_uri_handler(server, &get);
  httpd_register_uri_handler(server, &post);
#if ENABLE_PREVIEW
  httpd_uri_t page = {.uri = "/", .method = HTTP_GET, .handler = page_handler, .user_ctx = nullptr};
  httpd_uri_t jpg = {.uri = "/jpg", .method = HTTP_GET, .handler = jpg_handler, .user_ctx = nullptr};
  httpd_register_uri_handler(server, &page);
  httpd_register_uri_handler(server, &jpg);
  httpd_config_t live = HTTPD_DEFAULT_CONFIG();
  live.server_port = 81;
  live.ctrl_port = 32769;
  live.send_wait_timeout = 3;
  live.lru_purge_enable = true;
  httpd_handle_t streamServer = nullptr;
  httpd_uri_t stream = {.uri = "/stream", .method = HTTP_GET, .handler = stream_handler, .user_ctx = nullptr};
  if (httpd_start(&streamServer, &live) == ESP_OK) httpd_register_uri_handler(streamServer, &stream);
#endif
  Serial.printf("[web] http://%s/\n", WiFi.localIP().toString().c_str());
}

// ================= Setup / loop =================
void setup() {
  Serial.begin(115200);
  delay(500);
#if STATUS_LED_PIN >= 0
  pinMode(STATUS_LED_PIN, OUTPUT);
#endif
  for (int i = 0; i < 3; i++) {   // boot check: 3 white flashes
    light(WHITE);
    delay(150);
    light(OFF);
    delay(150);
  }
  Serial.printf("\n--- Papa Go camera %s ---\n", FIRMWARE_VERSION);
  if (bindingRequested()) runBinding();            // never returns: Bluetooth only, then a restart
  cfg = loadSettings();
  Serial.println(cfg.fromFlash ? "[config] settings bound from the app" : "[config] settings from secrets.h");
  pinMode(PIR_PIN, INPUT);
  pinMode(SWITCH_PIN, INPUT_PULLUP);

  if (!psramFound()) {
    Serial.println("[fatal] PSRAM not found; bursts need PSRAM");
  }
  Serial.printf("[psram] %u KB total, %u KB free\n", (unsigned)(ESP.getPsramSize() / 1024),
                (unsigned)(ESP.getFreePsram() / 1024));
  // camera first: its frame buffers live in PSRAM too
  cameraOk = initCamera();
#if ENABLE_LIVE_FRAMES
  if (cameraOk) startLive();
#endif
  // the largest recording buffer that still leaves BURST_MIN_FREE_PSRAM free (6 MB, then smaller)
  size_t others = BURST_MIN_FREE_PSRAM + CHUNK_BUFFER_BYTES + sizeof(FrameRef) * BURST_MAX_FRAMES +
                  MOTION_W * MOTION_H * 2;
  size_t room = ESP.getFreePsram() > others ? ESP.getFreePsram() - others : 0;
  for (burstBufSize = BURST_BUFFER_BYTES < room ? BURST_BUFFER_BYTES : room; burstBufSize >= 512 * 1024;
       burstBufSize -= 512 * 1024) {
    burstBuf = (uint8_t*)ps_malloc(burstBufSize);
    if (burstBuf) break;
  }
  if (!burstBuf) burstBufSize = 0;
  Serial.printf("[psram] recording buffer %u KB\n", (unsigned)(burstBufSize / 1024));
  motionRgb = (uint8_t*)ps_malloc(MOTION_W * MOTION_H * 2);
  frameRefs = (FrameRef*)ps_malloc(sizeof(FrameRef) * BURST_MAX_FRAMES);
  chunkBufSize = CHUNK_BUFFER_BYTES;           // chunks are packed by size (framesThatFit)
  chunkBuf = (uint8_t*)ps_malloc(chunkBufSize);
  if (!burstBuf || !frameRefs || !chunkBuf) {
    Serial.println("[fatal] could not allocate burst buffers in PSRAM");
  }
  Serial.printf("[psram] after buffers: %u KB free\n", (unsigned)(ESP.getFreePsram() / 1024));
  connectWifi(WIFI_CONNECT_TIMEOUT_MS);
  startServer();
  // New firmware over Wi-Fi (the board can stay where it is mounted); the device key is the password.
  ArduinoOTA.setHostname("papa-go-cam");
  ArduinoOTA.setPassword(cfg.key.c_str());
  ArduinoOTA.onStart([]() {
    detectionWanted = false;
    light(UPLOADING);
    Serial.println("[ota] receiving new firmware");
  });
  ArduinoOTA.begin();
  sendHeartbeat();
  lastHeartbeat = millis();
}

// BOOT button or the viewer's switch (/detect) turn detection on or off. True while on and settled.
static bool detectionOn() {
  static bool on = false;
  static bool wasPressed = false;
  static uint32_t pressedAt = 0;
  static uint32_t onSince = 0;
  uint32_t now = millis();
  bool pressed = digitalRead(SWITCH_PIN) == LOW;
  static uint32_t holdStart = 0;
  if (pressed && !wasPressed) pressedAt = holdStart = now;
  if (!pressed) holdStart = 0;
  if (holdStart != 0 && now - holdStart >= BIND_HOLD_MS) restartIntoBinding();   // B1: hold BOOT for 5 s
  int wanted = switchRequest;
  switchRequest = -1;
  bool local = wanted >= 0;
  if (pressed && pressedAt != 0 && now - pressedAt >= SWITCH_DEBOUNCE_MS) {
    pressedAt = 0;                             // one press, one change, however long it is held
    wanted = on ? 0 : 1;
    local = true;
  }
  if (wanted < 0 && remoteRequest >= 0) wanted = remoteRequest;   // the app's switch, unless the board was just used
  remoteRequest = -1;
  if (local && (wanted == 1) != on) localChange = true;
  if (wanted >= 0 && (wanted == 1) != on) {
    on = wanted == 1;
    onSince = now;
    idleNoiseCount = 0;                        // the idle noise and the empty room are measured again
    haveBackground = false;                    //   after switching on
    roomDiff = -1;
    Serial.println(on ? "[switch] detection ON" : "[switch] detection OFF");
  }
  detectionWanted = on;
  cameraPower();
  wasPressed = pressed;
  bool settled = on && now - onSince >= ARM_DELAY_MS;
  light(!on ? OFF : (settled || (now - onSince) % 1000 < 500) ? DETECTING : OFF);
  return settled;
}

// ================= Camera control from the app (docs/camera-control.md) =================
// Report detection and learn the family's switch and whether they are watching the live picture.
static bool controlCall(bool on) {
  String body = String("{\"detection_on\":") + (on ? "true" : "false") +
                (localChange ? ",\"local_change\":true}" : "}");
  String resp;
  int code = postOnce("/api/v1/device/control", "application/json", (const uint8_t*)body.c_str(), body.length(), &resp);
  if (code != 200) {
    Serial.printf("[control] %d\n", code);
    return false;
  }
  localChange = false;
  bool wanted = jsonBool(resp, "detection_wanted", on);
  if (wanted != on) remoteRequest = wanted ? 1 : 0;
  bool preview = jsonBool(resp, "preview", false);
  if (preview != previewWanted) {
    Serial.println(preview ? "[preview] app watching" : "[preview] app stopped");
    WiFi.setSleep(preview ? false : WIFI_MODEM_SLEEP);   // no modem sleep while frames stream (lower delay)
  }
  previewWanted = preview;
  return true;
}

// One JPEG of the live picture; the reply also says whether to go on and carries the switch. Frames go one after
// another on one kept-alive connection (no new TCP handshake per frame), as fast as camera and network allow.
static void previewFrame(bool on) {
  static HTTPClient http;
  static bool reuseSet = false;
  static uint32_t countSince = 0;
  static int count = 0;
  static uint32_t grabMs = 0, postMs = 0, bytes = 0;
  if (!reuseSet) {
    http.setReuse(true);
    reuseSet = true;
  }
  uint32_t t0 = millis();
  watchers = watchers + 1;
  cameraPower();
  camera_fb_t* fb = esp_camera_fb_get();
  watchers = watchers - 1;
  if (!fb) return;
  uint32_t t1 = millis();
  String resp;
  int code = -1;
  http.setTimeout(CONTROL_TIMEOUT_MS);
  http.setConnectTimeout(CONTROL_TIMEOUT_MS);
  if (http.begin(cfg.api + "/api/v1/device/preview")) {
    http.addHeader("X-Device-Key", cfg.key);
    http.addHeader("Content-Type", "image/jpeg");
    code = http.POST(fb->buf, fb->len);
    lastRadioMs = millis();
    if (code > 0) resp = http.getString();
    http.end();
  }
  bytes += fb->len;
  esp_camera_fb_return(fb);
  grabMs += t1 - t0;
  postMs += millis() - t1;
  if (code == 200 && ++count && millis() - countSince >= 10000) {
    Serial.printf("[preview] %.1f frames/s, per frame: camera %lu ms, upload %lu ms, %lu KB\n",
                  count * 1000.0f / (millis() - countSince), (unsigned long)(grabMs / count),
                  (unsigned long)(postMs / count), (unsigned long)(bytes / count / 1024));
    countSince = millis();
    count = 0;
    grabMs = postMs = bytes = 0;
  }
  if (code == 409) {
    previewWanted = false;
    WiFi.setSleep(WIFI_MODEM_SLEEP);
    Serial.println("[preview] app stopped");
  } else if (code == 200) {
    bool wanted = jsonBool(resp, "detection_wanted", on);
    if (wanted != on) remoteRequest = wanted ? 1 : 0;
  } else {
    Serial.printf("[preview] %d\n", code);
  }
  cameraPower();
}

void loop() {
  ArduinoOTA.handle();
  uint32_t now = millis();
  bool detecting = detectionOn();

  if (WiFi.status() != WL_CONNECTED && now - lastWifiAttempt >= WIFI_RETRY_MS) {
    connectWifi(WIFI_CONNECT_TIMEOUT_MS);
  }
  if (now - lastHeartbeat >= HEARTBEAT_MS) {
    sendHeartbeat();
    lastHeartbeat = millis();
  }
  static uint32_t lastControl = 0, lastPreview = 0;
  static bool controlFailed = false;           // the last call failed: wait CONTROL_RETRY_MS, even for a local change
  bool switchedOn = detectionWanted;
  uint32_t controlEvery = controlFailed ? CONTROL_RETRY_MS : (switchedOn ? CONTROL_DETECTING_MS : CONTROL_IDLE_MS);
  if (!capturing && WiFi.status() == WL_CONNECTED) {
    if ((localChange && !controlFailed) || (!previewWanted && now - lastControl >= controlEvery)) {
      lastControl = now;
      controlFailed = !controlCall(switchedOn);
    } else if (previewWanted && cameraOk && now - lastPreview >= PREVIEW_EVERY_MS) {
      lastPreview = now;
      previewFrame(switchedOn);
    }
  }

  // idle noise: compare two frames IDLE_NOISE_MS apart while nobody is being recorded
  static uint32_t lastIdle = 0;
  if (detecting && cameraOk && now - lastIdle >= IDLE_NOISE_MS && digitalRead(PIR_PIN) == LOW) {
    lastIdle = now;
    camera_fb_t* fb = esp_camera_fb_get();
    if (fb) {
      int pm = motionPermille(fb);
      esp_camera_fb_return(fb);
      if (pm != -1) roomDiff = haveBackground ? changedPermille(motionCur, background, PRESENCE_PIXEL_DELTA) : -1;
#ifdef LUMA_DIAG
      if (pm != -1) {
        long s1 = 0, s2 = 0;
        for (int i = 0; i < MOTION_W * MOTION_H; i++) { s1 += motionCur[i]; s2 += lumaAlt[i]; }
        int alt = lumaAltHave ? changedPermille(lumaAlt, lumaAltPrev) : -1;
        Serial.printf("[diag] noise now %d (alt order %d), mean luma %ld (alt order %ld)\n", pm, alt,
                      s1 / (MOTION_W * MOTION_H), s2 / (MOTION_W * MOTION_H));
        memcpy(lumaAltPrev, lumaAlt, sizeof(lumaAlt));
        lumaAltHave = true;
      }
#endif
      if (pm >= 0 && pm < motionThreshold()) {     // nothing moved for IDLE_NOISE_MS: the empty room
        memcpy(background, motionCur, sizeof(background));
        haveBackground = true;
      }
      if (pm >= 0) {
        idleNoise[idleNoiseNext] = pm;
        idleNoiseNext = (idleNoiseNext + 1) % IDLE_NOISE_SAMPLES;
        if (idleNoiseCount < IDLE_NOISE_SAMPLES) idleNoiseCount++;
        static uint32_t lastIdleLog = 0;
        if (now - lastIdleLog >= 30000) {
          lastIdleLog = now;
          Serial.printf("[idle] noise %d per mille now, median %d, motion threshold %d\n", pm, noiseFloor(),
                        motionThreshold());
        }
      }
    }
  }

  serviceUpload();                           // a waiting upload holds the buffer: no new recording until it ends
  bool ready = detecting && burstBuf && frameRefs && chunkBuf && !up.active &&
               (lastUploadDone == 0 || now - lastUploadDone >= COOLDOWN_MS);
  // A trigger counts only if the PIR's latest rise was not just after this board
  // transmitted (radio interference); it then stays valid while the PIR is HIGH,
  // so a person still in view when the cooldown ends is recorded.
  static int lastPir = LOW;
  static bool validRise = false;
  int pir = digitalRead(PIR_PIN);
  if (pir == HIGH && lastPir == LOW) {
    validRise = now - lastRadioMs >= PIR_IGNORE_AFTER_TX_MS;
    if (!validRise) {
      ignoredPir++;
      Serial.printf("[pir] ignored: %lu ms after a transmission (%lu so far)\n",
                    (unsigned long)(now - lastRadioMs), (unsigned long)ignoredPir);
    }
  }
  if (pir == LOW || !detecting) validRise = false;
  lastPir = pir;
  if (ready && pir == HIGH && validRise) {
    validRise = false;                       // the next burst needs a new rise
    uint32_t t = millis();
    while (digitalRead(PIR_PIN) == HIGH && millis() - t < PIR_CONFIRM_MS) delay(10);
    if (millis() - t >= PIR_CONFIRM_MS) {
      Serial.println("[pir] motion confirmed, recording");
      light(RECORDING);
      int n = captureBurst();
      if (n >= 2) {
        startUpload(n);
        serviceUpload();                     // first round now; a failed one resumes from the loop
      } else {
        light(OFF);
        lastUploadDone = millis();
        sendHeartbeat();  // report the measured frame rate straight away
        lastHeartbeat = millis();
      }
    }
  }
  delay(20);
}
