// PIR (HC-SR501) range test. No camera, no recording, Wi-Fi off.
//
// Red light = PIR HIGH. Walk towards the PIR and note where the red light comes on.
// Blue blink = warming up (stay out of the PIR's view); 3 green flashes = ready.
// Works from a power bank; a serial monitor is optional.
#include <Arduino.h>
#include <WiFi.h>

#define PIR_PIN         1      // same as gaitsafe_cam
#define STATUS_RGB_PIN  48     // same as gaitsafe_cam
#define STATUS_LED_PIN  2      // same as gaitsafe_cam
#define BRIGHTNESS      120    // brighter than gaitsafe_cam, to be seen from several metres
#define WARMUP_MS       60000  // HC-SR501 settles ~30-60 s after power-up

static void light(uint8_t r, uint8_t g, uint8_t b) {
  neopixelWrite(STATUS_RGB_PIN, r, g, b);
  digitalWrite(STATUS_LED_PIN, (r || g || b) ? HIGH : LOW);
}

static int lastState = LOW;
static int triggers = 0;
static uint32_t highSince = 0;

void setup() {
  Serial.begin(115200);
  pinMode(PIR_PIN, INPUT);
  pinMode(STATUS_LED_PIN, OUTPUT);
  WiFi.mode(WIFI_OFF);
  Serial.println("\n--- PIR range test: red = PIR HIGH ---");
  uint32_t start = millis();
  while (millis() - start < WARMUP_MS) {
    light(0, 0, BRIGHTNESS);
    delay(200);
    light(0, 0, 0);
    delay(800);
  }
  for (int i = 0; i < 3; i++) {
    light(0, BRIGHTNESS, 0);
    delay(250);
    light(0, 0, 0);
    delay(250);
  }
  lastState = digitalRead(PIR_PIN);
  Serial.println("ready");
}

void loop() {
  int s = digitalRead(PIR_PIN);
  if (s != lastState) {
    uint32_t now = millis();
    if (s == HIGH) {
      highSince = now;
      Serial.printf("[%7.1f s] HIGH (trigger #%d)\n", now / 1000.0f, ++triggers);
      light(BRIGHTNESS, 0, 0);
    } else {
      Serial.printf("[%7.1f s] low  (was high %.1f s)\n", now / 1000.0f, (now - highSince) / 1000.0f);
      light(0, 0, 0);
    }
    lastState = s;
  }
  delay(5);
}
