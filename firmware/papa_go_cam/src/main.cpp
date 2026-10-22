// Papa Go v2 camera firmware (Milestone 7).
// Based on the owner's original PIR_Test main.cpp: same OV5640 pin map, camera
// tuning and PIR pin. Adds PIR-triggered frame bursts, chunked upload to the
// backend with the device key, heartbeat and frame-rate measurement.
//
// Flow: PIR HIGH for PIR_CONFIRM_MS -> capture JPEG frames into PSRAM as fast
// as the camera allows -> stop when PIR has been LOW for BURST_TAIL_MS, or after
// BURST_MAX_MS, or when the buffer is full -> upload (POST session, PGB1 chunks,
// finish) -> cooldown. Uploading after capture keeps the frame rate steady.
//
// Protocol: docs/api.md ("Camera protocol"). Compiled with PlatformIO; not
// tested on hardware by the developer tooling.

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>

#include "config.h"
#include "esp_camera.h"
#include "esp_http_server.h"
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
static FrameRef* frameRefs = nullptr;
static uint8_t* chunkBuf = nullptr;
static size_t chunkBufSize = 0;

static volatile bool capturing = false;
static volatile int previewViewers = 0;

static uint32_t lastHeartbeat = 0;
static uint32_t lastUploadDone = 0;
static uint32_t lastWifiAttempt = 0;
static uint32_t lastRadioMs = 0;      // last time this board transmitted (PIR interference)
static uint32_t ignoredPir = 0;
static int lastBurstFrames = 0;
static float lastBurstFps = 0;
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
  json += "}";
  int code = postJson("/api/v1/device/heartbeat", json, nullptr);
  Serial.printf("[heartbeat] %d\n", code);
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
  uint32_t start = millis();
  uint32_t lastPirHigh = start;
  while (true) {
    uint32_t now = millis();
    if (digitalRead(PIR_PIN) == HIGH) lastPirHigh = now;
    if (now - start >= BURST_MAX_MS || n >= BURST_MAX_FRAMES) break;
    if (now - start >= BURST_MIN_MS && now - lastPirHigh >= BURST_TAIL_MS) break;
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
      grabFailures++;
      continue;
    }
    if (used + fb->len > BURST_BUFFER_BYTES) {  // buffer full: stop, keep what we have
      esp_camera_fb_return(fb);
      Serial.println("[burst] buffer full");
      break;
    }
    memcpy(burstBuf + used, fb->buf, fb->len);
    frameRefs[n] = {millis() - start, (uint32_t)used, (uint32_t)fb->len};
    used += fb->len;
    n++;
    esp_camera_fb_return(fb);
  }
  capturing = false;
  float span = n > 1 ? (frameRefs[n - 1].ts_ms - frameRefs[0].ts_ms) / 1000.0f : 0;
  lastBurstFrames = n;
  lastBurstFps = span > 0 ? (n - 1) / span : 0;
  Serial.printf("[burst] %d frames, %.1f s, %.2f fps measured, %u KB (%.1f s elapsed, %d grab failures)\n", n, span,
                lastBurstFps, (unsigned)(used / 1024), (millis() - start) / 1000.0f, grabFailures);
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
static esp_err_t stream_handler(httpd_req_t* req) {
  static const char* CT = "multipart/x-mixed-replace;boundary=123456789000000000000987654321";
  static const char* BOUNDARY = "\r\n--123456789000000000000987654321\r\n";
  static const char* PART = "Content-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n";
  char part[64];
  if (httpd_resp_set_type(req, CT) != ESP_OK) return ESP_FAIL;
  previewViewers++;
  esp_err_t res = ESP_OK;
  while (res == ESP_OK) {
    if (capturing) {  // never compete with a burst for frames
      delay(100);
      continue;
    }
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
      res = ESP_FAIL;
      break;
    }
    size_t hlen = snprintf(part, sizeof(part), PART, fb->len);
    res = httpd_resp_send_chunk(req, part, hlen);
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, (const char*)fb->buf, fb->len);
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, BOUNDARY, strlen(BOUNDARY));
    esp_camera_fb_return(fb);
    delay(40);  // ~20 fps preview, as in the original (limits heat)
  }
  previewViewers--;
  return res;
}

static void startPreview() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  httpd_handle_t server = nullptr;
  httpd_uri_t uri = {.uri = "/", .method = HTTP_GET, .handler = stream_handler, .user_ctx = nullptr};
  if (httpd_start(&server, &config) == ESP_OK) {
    httpd_register_uri_handler(server, &uri);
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
  burstBuf = (uint8_t*)ps_malloc(BURST_BUFFER_BYTES);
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

  bool ready = burstBuf && frameRefs && chunkBuf && previewViewers == 0 &&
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
