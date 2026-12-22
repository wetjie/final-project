// docs/live-fall-protocol.md LF-08 / LF-09 (owner, 5 Dec 2026, option A): the picture that raised a live fall alert and
// the walk's video are seen inside the app only; the push stays text. "Fall video ready" follows once it is uploaded.
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

final pixel = base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=');

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() => demo.live = false);

  test('a live alert says it has a picture; the video-ready notice is its own kind', () {
    final a = api.AlertItem.fromJson({
      'id': 'n1', 'elderly_id': 'e1', 'session_id': null, 'alert_type': 'possible_fall', 'message': 'm',
      'is_simulated': false, 'push_status': 'sent', 'is_read': false, 'created_at': '2026-12-05T02:00:00Z',
      'details': {'live': true, 'device_id': 'd1', 'snapshot': 'ev1'},
    });
    expect(a.hasSnapshot, isTrue);
    expect(a.isLive, isTrue);
    expect(alertTitleKind('fall_video_ready'), ('Fall video ready', AlertKind.check));
  });

  testWidgets('the picture is shown from the app, signed in', (t) async {
    await show(t, AlertSnapshot(load: () async => pixel), size: const Size(390, 600));
    await t.pump();
    expect(find.bySemanticsLabel('Picture when the fall was seen'), findsOneWidget);
  });

  testWidgets('no picture says so plainly', (t) async {
    await show(t, AlertSnapshot(load: () async => null), size: const Size(390, 600));
    await t.pump();
    expect(find.textContaining('picture is no longer kept'), findsOneWidget);
  });

  testWidgets('a live alert without its video yet says it is on its way', (t) async {
    demo.live = true;
    const a = AlertItem('n1', 'Possible fall', '10:42', 'Possible fall, seen live', AlertKind.check, 'Today',
        sway: '–', swayUsual: '–', live: true);
    await show(t, const AlertDetailScreen(a), size: const Size(390, 2400));
    expect(find.textContaining('video will appear here'), findsOneWidget);
  });
}
