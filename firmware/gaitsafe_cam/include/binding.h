// Binding the camera from the app over Bluetooth (docs/camera-control.md, B1-B6).
#pragma once

#include <Arduino.h>

// The UUIDs the app looks for (mobile/lib/ui/camera_binding.dart uses the same).
#define BIND_SERVICE_UUID   "b5aaf270-5ea8-45b8-b5f0-521ac6f05ed6"
#define BIND_NETWORKS_UUID  "92e865a1-8278-47bb-9663-835c57f1ba51"   // read: Wi-Fi networks the camera sees (JSON)
#define BIND_CONFIG_UUID    "9d19ce5c-e668-4f40-8e4d-b113faab4378"   // write: {ssid, password, api, key} (JSON)
#define BIND_STATUS_UUID    "a9ff66fd-00f3-4745-a3d4-aad6f9d81c77"   // read + notify: waiting / trying / bound / ...

struct Settings {
  String ssid, password, api, key;
  bool fromFlash;   // false = the secrets.h defaults (a board that was never bound, B5)
};

// Saved settings from flash (NVS), or the secrets.h defaults.
Settings loadSettings();

// True once after the BOOT button asked for binding mode (the flag is cleared when read).
bool bindingRequested();

// Remember that binding mode was asked for, and restart into it.
[[noreturn]] void restartIntoBinding();

// Binding mode: Bluetooth only, the camera is not started. Restarts when bound or after BIND_WINDOW_MS.
[[noreturn]] void runBinding();

// "key":"value" from JSON, with the escapes Dart's jsonEncode writes (\" \\ \/ \b \f \n \r \t \uXXXX).
String jsonField(const String& json, const char* key);
