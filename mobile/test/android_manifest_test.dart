import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// firebase_messaging 17 registers the phone with `register()` / `onRegistered` (Firebase Installation ID). On Android
/// that API throws "API disabled" unless the manifest turns it on; found on the first real-phone test (19 Nov 2026),
/// where the phone signed in but never registered for push.
void main() {
  test('the Android manifest enables firebase_messaging installation-ID registration', () {
    final manifest = File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
    expect(
      RegExp(r'android:name="firebase_messaging_installation_id_enabled"\s+android:value="true"').hasMatch(manifest),
      isTrue,
    );
  });

  test('the Android manifest draws with Skia, not Impeller', () {
    // OPPO A93 (PowerVR GPU), 20 Nov 2026: Impeller fell back from Vulkan to OpenGLES and drew a frame in 42.5 ms
    // (median); Skia drew the same tab switching in 16.3 ms (docs/mobile-performance.md).
    final manifest = File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
    expect(
      RegExp(r'android:name="io.flutter.embedding.android.EnableImpeller"\s+android:value="false"').hasMatch(manifest),
      isTrue,
    );
  });

  test('the Android manifest asks for Bluetooth "nearby devices", not location, on Android 12+', () {
    // binding a camera (docs/camera-control.md, B2)
    final manifest = File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
    expect(manifest, contains('android.permission.BLUETOOTH_CONNECT'));
    expect(
      RegExp(r'BLUETOOTH_SCAN"\s+android:usesPermissionFlags="neverForLocation"').hasMatch(manifest),
      isTrue,
    );
    expect(RegExp(r'ACCESS_FINE_LOCATION"\s+android:maxSdkVersion="30"').hasMatch(manifest), isTrue);
  });
}
