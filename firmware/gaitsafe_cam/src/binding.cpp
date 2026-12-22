// Binding mode (docs/camera-control.md, B1-B6): the app sends the home Wi-Fi, the backend address and the device key
// over Bluetooth Low Energy. The camera tries the Wi-Fi and the backend first and saves the settings only if both
// work; Bluetooth runs only in this separate boot, so it never competes with recording for memory or radio time.

#include "../include/binding.h"

#include <BLE2902.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>

#include "../include/config.h"
#include "../include/secrets.h"

static const char* NS = "gaitsafe";

Settings loadSettings() {
  Preferences p;
  Settings s{WIFI_SSID, WIFI_PASSWORD, API_BASE_URL, DEVICE_KEY, false};
  if (p.begin(NS, true)) {
    if (p.isKey("ssid") && p.isKey("api") && p.isKey("key")) {
      s = {p.getString("ssid"), p.getString("password"), p.getString("api"), p.getString("key"), true};
    }
    p.end();
  }
  return s;
}

bool bindingRequested() {
  Preferences p;
  if (!p.begin(NS, false)) return false;
  bool asked = p.getBool("bind", false);
  if (asked) p.remove("bind");
  p.end();
  return asked;
}

void restartIntoBinding() {
  Preferences p;
  if (p.begin(NS, false)) {
    p.putBool("bind", true);
    p.end();
  }
  Serial.println("[bind] restarting into binding mode");
  delay(200);
  ESP.restart();
  while (true) {}
}

String jsonField(const String& json, const char* key) {
  String needle = String("\"") + key + "\":\"";
  int i = json.indexOf(needle);
  if (i < 0) return String();
  String out;
  for (i += needle.length(); i < (int)json.length(); i++) {
    char c = json[i];
    if (c == '"') return out;
    if (c != '\\' || i + 1 >= (int)json.length()) {
      out += c;
      continue;
    }
    char e = json[++i];
    switch (e) {
      case 'b': out += '\b'; break;
      case 'f': out += '\f'; break;
      case 'n': out += '\n'; break;
      case 'r': out += '\r'; break;
      case 't': out += '\t'; break;
      case 'u':
        if (i + 4 < (int)json.length()) {
          long cp = strtol(json.substring(i + 1, i + 5).c_str(), nullptr, 16);
          if (cp < 0x80) {
            out += (char)cp;
          } else if (cp < 0x800) {                        // UTF-8, as Dart escapes only control characters
            out += (char)(0xC0 | (cp >> 6));
            out += (char)(0x80 | (cp & 0x3F));
          } else {
            out += (char)(0xE0 | (cp >> 12));
            out += (char)(0x80 | ((cp >> 6) & 0x3F));
            out += (char)(0x80 | (cp & 0x3F));
          }
          i += 4;
        }
        break;
      default: out += e; break;                           // \" \\ \/
    }
  }
  return String();                                       // no closing quote: not a value
}

// ---- Bluetooth ----
static BLECharacteristic* statusChar = nullptr;
static volatile bool haveConfig = false;
static String pending;                                   // the JSON the app wrote

static void setStatus(const String& s) {
  Serial.printf("[bind] status %s\n", s.c_str());
  if (statusChar == nullptr) return;
  statusChar->setValue(s.c_str());
  statusChar->notify();
}

class ConfigWrite : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) override {
    pending = String(c->getValue().c_str());
    haveConfig = true;
  }
};

static String escape(const String& s) {
  String out;
  for (char c : s) {
    if (c == '"' || c == '\\') out += '\\';
    if ((uint8_t)c >= 0x20) out += c;
  }
  return out;
}

// The networks the camera can see, strongest first, as {"networks":[{"ssid":..,"rssi":..,"open":..}]}.
static String scanNetworks() {
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  int n = WiFi.scanNetworks();
  String out = "{\"networks\":[";
  int shown = 0;
  for (int i = 0; i < n && shown < BIND_MAX_NETWORKS; i++) {
    String ssid = WiFi.SSID(i);
    if (ssid.isEmpty()) continue;
    bool dup = false;
    for (int j = 0; j < i; j++) dup = dup || WiFi.SSID(j) == ssid;
    if (dup) continue;
    wifi_auth_mode_t auth = WiFi.encryptionType(i);
    bool enterprise = auth == WIFI_AUTH_WPA2_ENTERPRISE || auth == WIFI_AUTH_WPA3_ENT_192;   // needs a user name
    // "open" / "enterprise" only when true (the app reads a missing one as false), so more networks fit
    String item = "{\"ssid\":\"" + escape(ssid) + "\",\"rssi\":" + String(WiFi.RSSI(i)) +
                  (auth == WIFI_AUTH_OPEN ? ",\"open\":true" : "") + (enterprise ? ",\"enterprise\":true" : "") + "}";
    // A Bluetooth value holds at most 512 bytes and a longer one is refused whole (an empty list in the app, seen
    // 23 Nov 2026 at a place with many networks); the strongest come first, so the weakest are left out.
    if (out.length() + item.length() + 3 > BIND_MAX_LIST_BYTES) break;
    if (shown++) out += ",";
    out += item;
  }
  out += "]}";
  WiFi.scanDelete();
  Serial.printf("[bind] %d networks seen\n", shown);
  return out;
}

// The Wi-Fi driver's reason for the last disconnect (esp_wifi_types.h wifi_err_reason_t), 0 = none yet.
static volatile int lastReason = 0;

// Try the Wi-Fi, then the backend with the new key; "bound" only if both answer.
static String tryConfig(const Settings& s) {
  WiFi.disconnect();
  lastReason = 0;
  WiFi.begin(s.ssid.c_str(), s.password.c_str());
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < BIND_WIFI_TIMEOUT_MS) delay(200);
  if (WiFi.status() != WL_CONNECTED) {
    int reason = lastReason;
    wl_status_t st = WiFi.status();
    WiFi.disconnect();
    Serial.printf("[bind] Wi-Fi failed: status %d, reason %d\n", (int)st, reason);
    // 15 4-way handshake timeout, 202 auth fail, 204 handshake timeout, 210-212 SAE/PMF: a wrong password (or WPA3)
    if (reason == 15 || reason == 202 || reason == 204 || (reason >= 210 && reason <= 212)) return "wifi_failed:password";
    if (reason == 201 || st == WL_NO_SSID_AVAIL) return "wifi_failed:not_found";
    if (reason == 5) return "wifi_failed:full";            // ASSOC_TOOMANY: the router or hotspot has no room
    return "wifi_failed:other:" + String(reason);
  }
  HTTPClient http;
  http.setTimeout(BIND_SERVER_TIMEOUT_MS);
  http.setConnectTimeout(BIND_SERVER_TIMEOUT_MS);
  int code = -1;
  if (http.begin(s.api + "/api/v1/device/heartbeat")) {
    http.addHeader("X-Device-Key", s.key);
    http.addHeader("Content-Type", "application/json");
    code = http.POST(String("{\"firmware_version\":\"") + FIRMWARE_VERSION + "\"}");
    http.end();
  }
  WiFi.disconnect();
  if (code == 200) return "bound";
  return code == 401 ? "server_failed:key" : "server_failed:" + String(code);
}

void runBinding() {
  Serial.println("[bind] binding mode: Bluetooth on, camera off");
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) { lastReason = info.wifi_sta_disconnected.reason; },
               ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  String networks = scanNetworks();
  uint8_t mac[6];
  WiFi.macAddress(mac);
  char name[20];
  snprintf(name, sizeof(name), "GaitSafe-%02X%02X", mac[4], mac[5]);
  BLEDevice::init(name);
  BLEDevice::setMTU(512);
  BLEServer* server = BLEDevice::createServer();
  BLEService* svc = server->createService(BIND_SERVICE_UUID);
  BLECharacteristic* net = svc->createCharacteristic(BIND_NETWORKS_UUID, BLECharacteristic::PROPERTY_READ);
  net->setValue(networks.c_str());
  BLECharacteristic* cfg = svc->createCharacteristic(BIND_CONFIG_UUID, BLECharacteristic::PROPERTY_WRITE);
  cfg->setCallbacks(new ConfigWrite());
  statusChar = svc->createCharacteristic(BIND_STATUS_UUID,
                                         BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  statusChar->addDescriptor(new BLE2902());
  statusChar->setValue("waiting");
  svc->start();
  BLEAdvertising* adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(BIND_SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
  Serial.printf("[bind] advertising as %s for %d s\n", name, BIND_WINDOW_MS / 1000);

  uint32_t start = millis();
  bool blink = false;
  while (millis() - start < BIND_WINDOW_MS) {
    blink = !blink;
#if STATUS_RGB_PIN >= 0
    neopixelWrite(STATUS_RGB_PIN, 0, 0, blink ? STATUS_BRIGHTNESS : 0);   // blinking blue: waiting for the app
#endif
    if (haveConfig) {
      haveConfig = false;
      Settings s{jsonField(pending, "ssid"), jsonField(pending, "password"), jsonField(pending, "api"),
                 jsonField(pending, "key"), true};
      pending = String();
      while (s.api.endsWith("/")) s.api.remove(s.api.length() - 1);
      if (s.ssid.isEmpty() || s.key.isEmpty() || !s.api.startsWith("http")) {
        setStatus("bad_config");
        continue;
      }
      setStatus("trying");
      String result = tryConfig(s);
      if (result == "bound") {
        Preferences p;
        p.begin(NS, false);
        p.putString("ssid", s.ssid);
        p.putString("password", s.password);
        p.putString("api", s.api);
        p.putString("key", s.key);
        p.end();
        setStatus("bound");
#if STATUS_RGB_PIN >= 0
        neopixelWrite(STATUS_RGB_PIN, 0, STATUS_BRIGHTNESS, 0);
#endif
        delay(2000);                                       // time for the app to read "bound"
        ESP.restart();
      }
      setStatus(result);                                 // old settings kept; the app can try again
    }
    delay(500);
  }
  Serial.println("[bind] window over, restarting normally");
  ESP.restart();
  while (true) {}
}
