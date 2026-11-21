# App drawing speed on the test phone (20 Nov 2026)

Owner: the app felt laggy on the phone ("为什么用app时会卡顿，不顺"), also in a profile build (near release speed).

## Measurement

Phone: OPPO A93 (CPH2121), Android 12, MediaTek MT6779 (PowerVR GPU). Profile build of `lib/main_live.dart`, connected
to the development backend. Per-frame times were read from the app's own VM timeline (`getVMTimeline`, Embedder and Dart
streams): UI thread = `Frame` (build, layout, paint in Dart), raster thread = `Rasterizer::DoDraw` (drawing on the GPU).
A frame has to finish within 16.7 ms for 60 frames per second.

- Free use by the owner, 90 s (Impeller): UI median 0.0 ms, 3 of 656 over 16.7 ms; raster median 47.5 ms, 93 % over.
- Scripted run, same for every renderer: tap the four tabs in turn, 3 rounds, 1.5 s apart, timeline over 22 s.

| Renderer | Raster median | 90th percentile | Raster events over 16.7 ms | Frames drawn |
| --- | --- | --- | --- | --- |
| Impeller (Flutter default; fell back from Vulkan to OpenGLES on this phone) | 42.5 ms | 72.4 ms | 89 % | 110 |
| Skia (`--ez enable-impeller false` at launch) | 16.3 ms | 20.7 ms | 41 % | 207 |
| Skia (`EnableImpeller=false` in the manifest) | 9.9 ms | 15.5 ms | 7 % | 213 |

The UI thread stayed under 7 ms in every run, so the app's Dart code is not the cause; drawing is. The two Skia runs
differ (16.3 vs 9.9 ms), so single runs vary, but both are far below Impeller here.

## Change

`AndroidManifest.xml` sets `io.flutter.embedding.android.EnableImpeller` to `false` (Flutter 3.44 still reads it and logs
that the opt-out is deprecated). `test/android_manifest_test.dart` checks it. When Flutter is upgraded, check the switch
still exists and measure again; when it is removed, Impeller comes back on this phone.

Not measured: other phones, release builds, iOS.
