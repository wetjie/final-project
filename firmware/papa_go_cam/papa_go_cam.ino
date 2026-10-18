// Papa Go v2 camera firmware — Milestone 1 baseline.
// Based on the student's original main.cpp (MJPEG preview + PIR logging).
// Milestone 7 adds PIR-triggered frame bursts, upload to the backend and heartbeat.
// Pin map matches CAMERA_MODEL_ESP32S3_EYE (OV5640 sensor, PSRAM required).

#include "esp_camera.h"
#include <WiFi.h>
#include "esp_http_server.h"

// Wi-Fi 名称和密码放在 secrets.h（复制 secrets.h.example，不要提交到 Git）
#include "secrets.h"
const char* ssid = WIFI_SSID;
const char* password = WIFI_PASSWORD;

// ================= 2. PIR 传感器引脚 =================
const int PIR_PIN = 1;

// ================= 3. ESP32-S3 OV5640 引脚映射 =================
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

// ================= 4. 自适应 Web 网页 (自动撑满屏幕) =================
static const char PROGMEM INDEX_HTML[] = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ESP32-S3 监控系统</title>
  <style>
    body {
      margin: 0;
      padding: 16px;
      background-color: #121212;
      color: #fff;
      font-family: Arial, sans-serif;
      display: flex;
      flex-direction: column;
      align-items: center;
    }
    h2 { margin: 8px 0 16px; font-size: 20px; }
    .stream-container {
      width: 100%;
      max-width: 960px; /* 电脑端最大宽度 */
      background: #000;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 4px 20px rgba(0,0,0,0.6);
      display: flex;
      justify-content: center;
    }
    img {
      width: 100%;
      height: auto;
      display: block;
      object-fit: contain;
    }
    .info {
      margin-top: 12px;
      font-size: 14px;
      color: #888;
    }
  </style>
</head>
<body>
  <h2>ESP32-S3 OV5640 实时监控</h2>
  <div class="stream-container">
    <img src="/stream" alt="监控流加载中...">
  </div>
  <div class="info">VGA (640x480) 自适应放大流 | 控帧温控模式</div>
</body>
</html>
)rawliteral";

// ================= 5. HTTP 处理函数 =================
static esp_err_t index_handler(httpd_req_t *req) {
  httpd_resp_set_type(req, "text/html");
  return httpd_resp_send(req, INDEX_HTML, strlen(INDEX_HTML));
}

static esp_err_t stream_handler(httpd_req_t *req) {
  camera_fb_t * fb = NULL;
  esp_err_t res = ESP_OK;
  char part_buf[64];

  static const char* _STREAM_CONTENT_TYPE = "multipart/x-mixed-replace;boundary=123456789000000000000987654321";
  static const char* _STREAM_BOUNDARY = "\r\n--123456789000000000000987654321\r\n";
  static const char* _STREAM_PART = "Content-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n";

  res = httpd_resp_set_type(req, _STREAM_CONTENT_TYPE);
  if(res != ESP_OK) return res;

  while(true) {
    fb = esp_camera_fb_get();
    if (!fb) {
      Serial.println("❌ 获取画面帧失败");
      res = ESP_FAIL;
    }
    if(res == ESP_OK) {
      size_t hlen = snprintf(part_buf, 64, _STREAM_PART, fb->len);
      res = httpd_resp_send_chunk(req, part_buf, hlen);
    }
    if(res == ESP_OK) {
      res = httpd_resp_send_chunk(req, (const char *)fb->buf, fb->len);
    }
    if(res == ESP_OK) {
      res = httpd_resp_send_chunk(req, _STREAM_BOUNDARY, strlen(_STREAM_BOUNDARY));
    }
    if(fb) {
      esp_camera_fb_return(fb);
      fb = NULL;
    }
    
    // 【温控平衡】：延时 40ms，帧率约 18~20 FPS，既流畅又防发烫
    delay(40);

    if(res != ESP_OK) break;
  }
  return res;
}

void startCameraServer() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.server_port = 80;

  httpd_uri_t index_uri = {
    .uri       = "/",
    .method    = HTTP_GET,
    .handler   = index_handler,
    .user_ctx  = NULL
  };

  httpd_uri_t stream_uri = {
    .uri       = "/stream",
    .method    = HTTP_GET,
    .handler   = stream_handler,
    .user_ctx  = NULL
  };

  httpd_handle_t stream_httpd = NULL;
  if (httpd_start(&stream_httpd, &config) == ESP_OK) {
    httpd_register_uri_handler(stream_httpd, &index_uri);
    httpd_register_uri_handler(stream_httpd, &stream_uri);
    Serial.println("📡 监控网页服务启动就绪 (端口: 80)");
  }
}

// ================= 6. 系统初始化 =================
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n--- ESP32-S3 OV5640 监控系统启动 ---");

  pinMode(PIR_PIN, INPUT);

  // 摄像头配置：提升为 VGA 分辨率，开启 PSRAM 双缓冲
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
  config.frame_size = FRAMESIZE_VGA;    // 👈 升级为 640x480 分辨率（画面大 4 倍且清晰）
  config.jpeg_quality = 16;             // 压缩质量，兼顾清晰度与网络吞吐
  config.fb_count = 2;                  // 双帧缓冲，杜绝取帧失败
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.grab_mode = CAMERA_GRAB_LATEST;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("❌ 摄像头初始化失败: 0x%x\n", err);
    return;
  }
  Serial.println("✅ 摄像头底层初始化完成");

  // OV5640 专用测光、提亮与画面翻正
  sensor_t *s = esp_camera_sensor_get();
  if (s != NULL) {
    s->set_vflip(s, 1);
    s->set_hmirror(s, 0);

    s->set_exposure_ctrl(s, 1);                       // 开启自动曝光
    s->set_aec2(s, 1);                                // 开启 OV5640 专用第二代曝光算法
    s->set_ae_level(s, 2);                            // 提高基准曝光（解决黑画面）
    s->set_gain_ctrl(s, 1);                           // 开启自动增益
    s->set_agc_gain(s, 16);                           // 初始增益
    s->set_brightness(s, 2);                          // 亮度增强
    s->set_gainceiling(s, (gainceiling_t)GAINCEILING_16X);
  }

  // 丢弃前 15 帧等待曝光收敛（解决开机全黑）
  Serial.println("正在等待 OV5640 自动曝光收敛...");
  for (int i = 0; i < 15; i++) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb) esp_camera_fb_return(fb);
    delay(50);
  }
  Serial.println("✅ 曝光收敛完成，画面已就绪！");

  // 联网
  WiFi.begin(ssid, password);
  Serial.print("正在连接 Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\n✅ Wi-Fi 已连接！");

  startCameraServer();

  Serial.println("\n==========================================");
  Serial.print("👉 浏览器访问: http://");
  Serial.println(WiFi.localIP());
  Serial.println("==========================================");
}

void loop() {
  static bool lastState = LOW;
  int currentState = digitalRead(PIR_PIN);

  if (currentState == HIGH && lastState == LOW) {
    Serial.println("[🚨 移动侦测] 前方检测到人体移动！");
    lastState = HIGH;
  } else if (currentState == LOW && lastState == HIGH) {
    Serial.println("[🟢 状态恢复] 区域已恢复静止。");
    lastState = LOW;
  }

  delay(100);
}
