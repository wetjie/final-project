// PIR (HC-SR501) false-trigger check. No camera, no network credentials.
//
// Phase A (WiFi OFF, radio silent) then phase B (WiFi ON, scanning, so the radio
// transmits the way it does when uploading). Each phase lasts PHASE_MS after a
// warm-up. Every HIGH pulse is printed with its length. If phase B has many more
// triggers than phase A, the ESP32's radio is disturbing the PIR (move them apart).
// If both have triggers in an empty, still room, lower the PIR sensitivity / look
// for heat sources or drafts.
#include <Arduino.h>
#include <WiFi.h>

#define PIR_PIN    1          // same as gaitsafe_cam
#define WARMUP_MS  60000      // HC-SR501 settles ~30-60 s after power-up
#define PHASE_MS   120000

static int lastState = LOW;
static uint32_t highSince = 0;
static int pulses = 0;
static uint32_t highTotalMs = 0;

static void watch(uint32_t durationMs, const char* name, bool scanWifi) {
  pulses = 0;
  highTotalMs = 0;
  uint32_t start = millis(), lastScan = 0, lastDot = start;
  Serial.printf("\n=== phase %s: %lu s, keep the room EMPTY and STILL ===\n", name, durationMs / 1000);
  while (millis() - start < durationMs) {
    uint32_t now = millis();
    int s = digitalRead(PIR_PIN);
    if (s != lastState) {
      if (s == HIGH) {
        highSince = now;
        pulses++;
        Serial.printf("[%6.1f s] PIR HIGH  (trigger #%d)\n", (now - start) / 1000.0f, pulses);
      } else {
        highTotalMs += now - highSince;
        Serial.printf("[%6.1f s] PIR low   (was high %.1f s)\n", (now - start) / 1000.0f, (now - highSince) / 1000.0f);
      }
      lastState = s;
    }
    if (scanWifi && now - lastScan > 3000) {   // keep the radio busy
      WiFi.scanNetworks(true);
      lastScan = now;
    }
    if (now - lastDot > 10000) {
      Serial.printf("  ... %lu s, %d triggers so far\n", (now - start) / 1000, pulses);
      lastDot = now;
    }
    delay(5);
  }
  if (lastState == HIGH) highTotalMs += millis() - highSince;
  Serial.printf("=== phase %s done: %d triggers, high %.1f s in total ===\n", name, pulses, highTotalMs / 1000.0f);
}

void setup() {
  Serial.begin(115200);
  delay(500);
  pinMode(PIR_PIN, INPUT);
  WiFi.mode(WIFI_OFF);
  Serial.println("\n--- PIR check ---");
  Serial.printf("warm-up %lu s: leave the room now (PIR reading is ignored)\n", WARMUP_MS / 1000);
  uint32_t t = millis();
  while (millis() - t < WARMUP_MS) {
    delay(5000);
    Serial.printf("  warm-up %lu s, PIR now %s\n", (millis() - t) / 1000, digitalRead(PIR_PIN) ? "HIGH" : "low");
  }
  lastState = digitalRead(PIR_PIN);
  watch(PHASE_MS, "A (WiFi OFF)", false);
  int a = pulses;
  WiFi.mode(WIFI_STA);
  watch(PHASE_MS, "B (WiFi ON, transmitting)", true);
  int b = pulses;
  WiFi.mode(WIFI_OFF);
  Serial.printf("\n##### RESULT: WiFi OFF %d triggers, WiFi ON %d triggers #####\n", a, b);
  if (a == 0 && b == 0) Serial.println("No false triggers in an empty room.");
  else if (b > a + 1) Serial.println("More with WiFi on: radio interference. Move the PIR away from the ESP32 antenna.");
  else Serial.println("Triggers without WiFi too: turn sensitivity down, check heat sources, drafts, power.");
  Serial.println("Then walk past the PIR to check it still detects a person (watch for PIR HIGH).");
}

void loop() {
  int s = digitalRead(PIR_PIN);
  if (s != lastState) {
    Serial.printf("[live] PIR %s\n", s ? "HIGH" : "low");
    lastState = s;
  }
  delay(5);
}
