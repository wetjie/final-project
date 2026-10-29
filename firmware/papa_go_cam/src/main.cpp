// Papa Go v2 camera firmware (Milestone 7).
// Based on the owner's original PIR_Test main.cpp: same OV5640 pin map, camera
// tuning and PIR pin. Adds PIR-triggered frame bursts, chunked upload to the
// backend with the device key, heartbeat and frame-rate measurement.
//
// Flow (0.8): PIR HIGH for PIR_CONFIRM_MS -> capture JPEG frames into PSRAM as fast
// as the camera allows -> keep going while the picture moves (80x60 frame difference,
// ~5 times a second) or the PIR is HIGH; stop when both have been quiet for
// STILL_STOP_MS, or after RECORD_MAX_MS, or when the buffer is full -> upload
// (POST session, PGB1 chunks, finish). Uploading after capture keeps the frame rate steady.
//
// Protocol: docs/api.md ("Camera protocol"). Compiled with PlatformIO; not
// tested on hardware by the developer tooling.

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>

#include <utility>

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
static bool cameraOk = false;

// ================= Status light =================
enum Light { OFF, RECORDING, UPLOADING, DONE, WHITE };

static void light(Light l) {
  uint8_t b = STATUS_BRIGHTNESS;
#if STATUS_RGB_PIN >= 0
  switch (l) {
    case RECORDING: neopixelWrite(STATUS_RGB_PIN, b, 0, 0); break;
    case UPLOADING: neopixelWrite(STATUS_RGB_PIN, 0, 0, b); break;
    case DONE:      neopixelWrite(STATUS_RGB_PIN, 0, b, 0); break;
    case WHITE:     neopixelWrite(STATUS_RGB_PIN, b, b, b); break;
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
  config.xclk_freq_hz = 20000000;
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
    // NOTE: vflip without hmirror mirrors the picture left-right if the camera
    // is physically upside down; that swaps the pose model's LEFT/RIGHT labels
    // (stance_pct_left/right). Check the orientation in the preview.
    s->set_vflip(s, 1);
    s->set_hmirror(s, 0);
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
static void connectWifi(uint32_t timeoutMs) {
  if (WiFi.status() == WL_CONNECTED) return;
  lastWifiAttempt = millis();
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("[wifi] connecting");
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) {
    delay(250);
    Serial.print(".");
  }
  lastRadioMs = millis();
  if (WiFi.status() == WL_CONNECTED) {
    WiFi.setTxPower(WIFI_TX_POWER);
    Serial.printf("\n[wifi] connected, IP %s, RSSI %d dBm, tx power %.1f dBm\n", WiFi.localIP().toString().c_str(),
                  WiFi.RSSI(), WiFi.getTxPower() / 4.0f);
  } else {
    Serial.println("\n[wifi] not connected; will retry");
  }
}

// ================= HTTP with retries =================
// Returns the HTTP status (or a negative HTTPClient error) and fills `response`.
static int postWithRetry(const String& path, const char* contentType, const uint8_t* body, size_t len,
                         String* response) {
  int code = -1;
  for (int attempt = 1; attempt <= HTTP_RETRIES; attempt++) {
    if (WiFi.status() != WL_CONNECTED) connectWifi(WIFI_CONNECT_TIMEOUT_MS);
    if (WiFi.status() == WL_CONNECTED) {
      HTTPClient http;
      http.setTimeout(HTTP_TIMEOUT_MS);
      if (http.begin(String(API_BASE_URL) + path)) {
        http.addHeader("X-Device-Key", DEVICE_KEY);
        http.addHeader("Content-Type", contentType);
        code = http.POST(const_cast<uint8_t*>(body), len);
        lastRadioMs = millis();
        if (response != nullptr) *response = code > 0 ? http.getString() : String();
        http.end();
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
    uint8_t hi = motionRgb[2 * i], lo = motionRgb[2 * i + 1];       // big-endian RGB565
    int r = (hi >> 3) << 3, g = (((hi & 0x07) << 3) | (lo >> 5)) << 2, b = (lo & 0x1F) << 3;
    out[i] = (uint8_t)((77 * r + 150 * g + 29 * b) >> 8);
  }
  return true;
}

// Per mille of pixels whose brightness changed by more than MOTION_PIXEL_DELTA since the last
// check, after removing an overall brightness change (auto-exposure, lights). -1: no reference yet.
static int motionPermille(const camera_fb_t* fb) {
  if (motionRgb == nullptr || !lumaOf(fb, motionCur)) return -1;
  int result = -1;
  if (motionHavePrev) {
    long sumCur = 0, sumPrev = 0;
    for (int i = 0; i < MOTION_W * MOTION_H; i++) {
      sumCur += motionCur[i];
      sumPrev += motionPrev[i];
    }
    int shift = (int)((sumCur - sumPrev) / (MOTION_W * MOTION_H));
    int changed = 0;
    for (int i = 0; i < MOTION_W * MOTION_H; i++) {
      if (abs((int)motionCur[i] - (int)motionPrev[i] - shift) > MOTION_PIXEL_DELTA) changed++;
    }
    result = changed * 1000 / (MOTION_W * MOTION_H);
  }
  memcpy(motionPrev, motionCur, sizeof(motionPrev));
  motionHavePrev = true;
  return result;
}

// ================= Burst capture =================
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
  uint32_t lastPirHigh = start, lastMotion = start, lastCheck = 0, lastLog = start;
  motionHavePrev = false;
  lastStopReason = "still";
  const int threshold = motionThreshold();
  Serial.printf("[motion] threshold %d per mille (idle noise %d from %d samples)\n", threshold, noiseFloor(),
                idleNoiseCount);
  while (true) {
    uint32_t now = millis();
    if (digitalRead(PIR_PIN) == HIGH) lastPirHigh = now;
    if (now - start >= RECORD_MAX_MS) {
      lastStopReason = "max_time";
      break;
    }
    if (n >= BURST_MAX_FRAMES) {
      lastStopReason = "max_frames";
      break;
    }
    if (now - start >= RECORD_MIN_MS && now - lastMotion >= STILL_STOP_MS && now - lastPirHigh >= STILL_STOP_MS) break;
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
    frameRefs[n] = {millis() - start, (uint32_t)used, (uint32_t)fb->len};
    used += fb->len;
    n++;
    if (now - lastCheck >= MOTION_CHECK_MS) {
      lastCheck = now;
      uint32_t t0 = millis();
      int pm = motionPermille(fb);
      motionMs += millis() - t0;
      if (pm >= 0) {
        motionChecks++;
        if (pm > motionMax) motionMax = pm;
        if (pm >= threshold) lastMotion = now;
      }
      if (now - lastLog >= 1000) {  // once a second, so the threshold can be tuned from the log
        lastLog = now;
        Serial.printf("[motion] t=%.1fs changed=%d permille (threshold %d, max %d) pir=%d\n",
                      (now - start) / 1000.0f, pm, threshold, motionMax, digitalRead(PIR_PIN));
      }
    }
    esp_camera_fb_return(fb);
  }
  capturing = false;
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

static bool uploadBurst(int n) {
  String resp;
  int code = postJson("/api/v1/device/sessions", "{\"motion_detected\":true}", &resp);
  String sid = jsonString(resp, "session_id");
  if (code != 201 || sid.length() == 0) {
    Serial.printf("[upload] could not open session (%d)\n", code);
    return false;
  }
  int index = 0;
  for (int first = 0; first < n; index++) {
    int count = framesThatFit(first, n);
    size_t len = count > 0 ? buildChunk(first, count) : 0;
    if (len == 0) {
      Serial.println("[upload] chunk too large for buffer");
      return false;
    }
    String path = "/api/v1/device/sessions/" + sid + "/frames?index=" + String(index);
    code = postWithRetry(path, "application/octet-stream", chunkBuf, len, nullptr);
    if (code != 200) {
      // the server marks an unfinished session failed (upload_incomplete) after a timeout
      Serial.printf("[upload] chunk %d failed (%d)\n", index, code);
      return false;
    }
    first += count;
  }
  code = postJson("/api/v1/device/sessions/" + sid + "/finish", "{\"frames\":" + String(n) + "}", &resp);
  Serial.printf("[upload] session %s finished (%d)\n", sid.c_str(), code);
  return code == 202;
}

// ================= Optional live preview (original MJPEG server) =================
#if ENABLE_PREVIEW
// One JPEG per request, so no connection stays open and recording is never blocked.
static esp_err_t jpg_handler(httpd_req_t* req) {
  if (capturing) {  // never take frames from a recording
    httpd_resp_set_status(req, "503 Service Unavailable");
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_sendstr(req, "recording");
  }
  camera_fb_t* fb = esp_camera_fb_get();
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

static void startPreview() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.lru_purge_enable = true;   // drop idle connections instead of refusing new ones
  httpd_handle_t server = nullptr;
  httpd_uri_t page = {.uri = "/", .method = HTTP_GET, .handler = page_handler, .user_ctx = nullptr};
  httpd_uri_t jpg = {.uri = "/jpg", .method = HTTP_GET, .handler = jpg_handler, .user_ctx = nullptr};
  if (httpd_start(&server, &config) == ESP_OK) {
    httpd_register_uri_handler(server, &page);
    httpd_register_uri_handler(server, &jpg);
    Serial.printf("[preview] http://%s/\n", WiFi.localIP().toString().c_str());
  }
}
#endif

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
  pinMode(PIR_PIN, INPUT);

  if (!psramFound()) {
    Serial.println("[fatal] PSRAM not found; bursts need PSRAM");
  }
  Serial.printf("[psram] %u KB total, %u KB free\n", (unsigned)(ESP.getPsramSize() / 1024),
                (unsigned)(ESP.getFreePsram() / 1024));
  // camera first: its frame buffers live in PSRAM too
  cameraOk = initCamera();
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
#if ENABLE_PREVIEW
  startPreview();
#endif
  sendHeartbeat();
  lastHeartbeat = millis();
}

void loop() {
  uint32_t now = millis();

  if (WiFi.status() != WL_CONNECTED && now - lastWifiAttempt >= WIFI_RETRY_MS) {
    connectWifi(WIFI_CONNECT_TIMEOUT_MS);
  }
  if (now - lastHeartbeat >= HEARTBEAT_MS) {
    sendHeartbeat();
    lastHeartbeat = millis();
  }

  // idle noise: compare two frames IDLE_NOISE_MS apart while nobody is being recorded
  static uint32_t lastIdle = 0;
  if (cameraOk && now - lastIdle >= IDLE_NOISE_MS && digitalRead(PIR_PIN) == LOW) {
    lastIdle = now;
    camera_fb_t* fb = esp_camera_fb_get();
    if (fb) {
      int pm = motionPermille(fb);
      esp_camera_fb_return(fb);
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

  bool ready = burstBuf && frameRefs && chunkBuf &&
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
  if (pir == LOW) validRise = false;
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
        light(UPLOADING);
        bool ok = uploadBurst(n);
        Serial.println(ok ? "[upload] done" : "[upload] failed; burst discarded");
        if (ok) {
          light(DONE);
          delay(600);
        }
      }
      light(OFF);
      lastUploadDone = millis();
      sendHeartbeat();  // report the measured frame rate straight away
      lastHeartbeat = millis();
    }
  }
  delay(20);
}
