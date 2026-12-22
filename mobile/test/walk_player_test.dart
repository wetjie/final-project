// Watching an alert's walk (owner, 23 Nov 2026: "当出现异常时应该可以看到视频，确认老人有没有事").
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_player.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

final pixel = base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=');

Uint8List pgb1(List<int> times) {
  final b = BytesBuilder()..add('PGB1'.codeUnits);
  for (final t in times) {
    final h = ByteData(8)
      ..setUint32(0, t, Endian.little)
      ..setUint32(4, pixel.length, Endian.little);
    b
      ..add(h.buffer.asUint8List())
      ..add(pixel);
  }
  return b.toBytes();
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  test('PGB1 frames keep their real times', () {
    final f = parsePgb1(pgb1([0, 90, 181]));
    expect(f.map((x) => x.$1), [0, 90, 181]);
    expect(f.first.$2, pixel);
    expect(() => parsePgb1(Uint8List.fromList('JUNK'.codeUnits)), throwsFormatException);
  });

  testWidgets('it plays at the camera\'s own pace and can be paused', (t) async {
    final frames = parsePgb1(pgb1([for (var i = 0; i < 11; i++) i * 100])); // 1 s at 10 fps
    await show(t, WalkPlayerScreen(title: 'Walk at 02:12', load: () async => frames), size: const Size(390, 1400));
    await t.pump();
    expect(find.text('0.0 s of 1.0 s, as filmed by the camera'), findsOneWidget);
    await t.pump(const Duration(milliseconds: 100));
    await t.pump(const Duration(milliseconds: 100));
    await t.pump(const Duration(milliseconds: 100));
    expect(find.text('0.3 s of 1.0 s, as filmed by the camera'), findsOneWidget);
    await t.tap(find.text('Pause'));
    await t.pump(const Duration(seconds: 1));
    expect(find.text('0.3 s of 1.0 s, as filmed by the camera'), findsOneWidget);
  });

  testWidgets('a walk that is not kept says so', (t) async {
    await show(t, WalkPlayerScreen(title: 'Walk', load: () async => null), size: const Size(390, 1400));
    await t.pump();
    expect(find.text('The recording of this walk is not kept.'), findsOneWidget);
  });

  testWidgets('an alert in the connected app offers its walk', (t) async {
    demo.live = true;
    const a = AlertItem('a', 'Check on him', '02:13', 'm', AlertKind.check, 'Today', sessionId: 's1');
    await show(t, const AlertDetailScreen(a), size: const Size(390, 2400));
    expect(find.text('Watch'), findsOneWidget);
  });
}
