// The camera's live picture (docs/camera-control.md, C3-C4): it runs only while its page is open and the app is
// in front, and says "still watching" every 5 s.
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/camera_picture.dart';
import 'package:gaitsafe/ui/tokens.dart';

// a 1 x 1 PNG: a real image the test can decode
final pixel = base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=');

class FakePicture {
  int starts = 0, stops = 0, frames = 0;
  Uint8List? next;
  LivePicture get port => LivePicture(
    start: () async => starts++,
    stop: () async => stops++,
    frame: () async {
      frames++;
      return next;
    },
  );
}

Future<void> openPicture(WidgetTester t, FakePicture f, {bool online = true}) async {
  t.view.physicalSize = const Size(390, 1200);
  t.view.devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      home: Builder(
        builder: (c) => TextButton(
          onPressed: () => Navigator.of(c).push(
            MaterialPageRoute<void>(builder: (_) => LivePictureScreen(title: 'Hall', picture: f.port, cameraOnline: online)),
          ),
          child: const Text('open'),
        ),
      ),
    ),
  );
  await t.tap(find.text('open'));
  await t.pump();
  await t.pump(const Duration(milliseconds: 400)); // the spinner never settles: pump past the page transition
}

void main() {
  setUp(() => webFonts = false);

  // docs/app-issues.md U27: after opening, nothing showed that the camera was being asked
  testWidgets('while it waits for the first picture a spinner says it is turning on', (t) async {
    final f = FakePicture();
    await openPicture(t, f);
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    expect(find.text('Turning on the picture…'), findsOneWidget);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
  });

  testWidgets('with no picture after 20 s it says so and what to check', (t) async {
    final f = FakePicture();
    await openPicture(t, f);
    await t.pump(LivePictureScreen.noPictureAfter + const Duration(seconds: 1));
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(find.textContaining('has not sent a picture'), findsOneWidget);
    f.next = pixel; // a late picture still shows
    await t.pump(const Duration(seconds: 1));
    await t.pump();
    expect(find.bySemanticsLabel('Camera picture'), findsOneWidget);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
  });

  // docs/app-issues.md U43: an offline camera left the page waiting forever
  testWidgets('an offline camera is not asked; the page says it is offline and how to bring it back', (t) async {
    final f = FakePicture();
    await openPicture(t, f, online: false);
    expect(f.starts, 0);
    expect(find.text('The camera is offline'), findsOneWidget);
    expect(find.textContaining('plugged in'), findsOneWidget);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
    expect(f.stops, 0);
  });

  testWidgets('it waits for the camera, then shows its picture', (t) async {
    final f = FakePicture();
    await openPicture(t, f);
    expect(f.starts, 1);
    expect(find.text('Turning on the picture…'), findsOneWidget);
    f.next = pixel;
    await t.pump(const Duration(seconds: 1));
    await t.pump();
    expect(find.bySemanticsLabel('Camera picture'), findsOneWidget);
    expect(f.frames, greaterThanOrEqualTo(2));
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
  });

  testWidgets('it renews every 5 s and stops when the page is left', (t) async {
    final f = FakePicture();
    await openPicture(t, f);
    await t.pump(const Duration(seconds: 11));
    expect(f.starts, 3); // opened, then at 5 s and 10 s
    expect(f.stops, 0);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
    expect(f.stops, 1);
    final frames = f.frames;
    await t.pump(const Duration(seconds: 6));
    expect(f.frames, frames); // nothing is fetched after leaving
  });

  testWidgets('it stops in the background and starts again on return', (t) async {
    final f = FakePicture();
    await openPicture(t, f);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    await t.pump();
    expect(f.stops, 1);
    await t.pump(const Duration(seconds: 6));
    expect(f.starts, 1); // no renewal while in the background
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    t.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await t.pump();
    expect(f.starts, 2);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
    expect(f.stops, 2);
  });

  testWidgets('frames are fetched back to back and the real rate is shown', (t) async {
    final f = FakePicture();
    var n = 0;
    f.next = pixel;
    await openPicture(t, f);
    final port = f.port;
    expect(port, isNotNull);
    for (var i = 0; i < 30; i++) {
      await t.pump(const Duration(milliseconds: 100));
      f.next = Uint8List.fromList([...pixel]..[pixel.length - 20] = n++ % 250); // a different frame each time
    }
    expect(f.frames, greaterThanOrEqualTo(25)); // about every 0.1 s, not once a second
    expect(find.textContaining('LIVE ·'), findsOneWidget);
    await t.tap(find.text('Close'));
    await t.pumpAndSettle();
  });
}
