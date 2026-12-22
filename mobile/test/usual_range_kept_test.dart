// Owner's phone, 30 Nov 2026: Cadence 112 with "About 96 to 106 steps/min" said "Usual range" and "Inside his usual
// range". Home re-applied the day's value (Demo.metric -> withLive) and dropped the range's numbers, so nothing could
// be judged and the page fell back to "inside".
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

Metric cadence() => sampleCadence
    .withLive(today: '104', week: const [28, 28], average: '104', usual: 'About 96 to 106 steps/min.',
        usualLow: 96, usualHigh: 106)
    // what Demo.metric does for the day Home shows
    .withLive(today: '112', week: const [28, 28], average: '104', usual: 'About 96 to 106 steps/min.');

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() => demo.live = false);

  test('setting the day\'s value keeps the usual range numbers', () {
    expect(cadence().usualLow, 96);
    expect(cadence().usualHigh, 106);
    expect(cadence().judge('112'), Flag.high);
  });

  testWidgets('112 against 96 to 106 says higher than usual', (t) async {
    demo.live = true;
    await show(t, MetricScreen(cadence(), value: '112'), size: const Size(390, 2400));
    expect(find.text('Higher than usual'), findsOneWidget);
    expect(find.text('Usual range'), findsNothing);
    expect(find.textContaining('Inside his usual range'), findsNothing);
  });
}
