// docs/app-issues.md U67 (owner, 7 Dec 2026, phone): remove "Last 7 days" from the Sway detail, and the Tue-Today
// week chart from the estimated metrics (step width, speed, stride length): one camera cannot measure them, so a
// day-by-day chart of them says more than they can.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  for (final live in [false, true]) {
    final mode = live ? 'connected' : 'sample';

    testWidgets('$mode: the Sway detail has no Last 7 days', (t) async {
      demo.live = live;
      final now = DateTime.now();
      final m = live
          ? sampleSway.withLive(today: '0.12', week: const [28, 28], average: '0.12', usual: 'About 0.10 to 0.14.',
              series: [for (final r in [0, 1, 2]) trendSeries([(now, 0.12)], now, r)])
          : sampleSway;
      await show(t, MetricScreen(m, value: '0.12'), size: const Size(390, 2400));
      expect(find.text('Last 7 days'), findsNothing);
      expect(find.text('30 days'), findsNothing);
    });

    for (final m in [sampleSpeed, sampleStrideLength, sampleStepWidth]) {
      testWidgets('$mode: ${m.name} has no week chart', (t) async {
        demo.live = live;
        await show(t, MetricScreen(m, value: '0.14'), size: const Size(390, 2400));
        for (final day in ['Sat', 'Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Today']) {
          expect(find.text(day), findsNothing, reason: day);
        }
        expect(find.text('What it means'), findsOneWidget);
      });
    }
  }

  testWidgets('cadence keeps its Last 7 days', (t) async {
    await show(t, MetricScreen(sampleCadence, value: '104'), size: const Size(390, 2400));
    expect(find.text('Last 7 days'), findsOneWidget);
  });
}
