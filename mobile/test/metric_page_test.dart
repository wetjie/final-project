// docs/app-issues.md U18 (owner's phone, 23 Nov 2026): the trend picker had no right stance or left/right ratio, and
// the metric page showed the design's band, "Usual range" and "Sat ... Today" whatever the data.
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

  test('the trend picker has both stances and the left/right ratio', () {
    demo.live = true;
    final names = trendMetrics.map((m) => m.name).toList();
    expect(names, containsAll(['Stance left', 'Stance right', 'Left / right']));
  });

  testWidgets('the metric page shows real days and no sample range', (t) async {
    demo.live = true;
    final today = DateTime.now();
    final m = sampleCadence.withLive(
      today: '104',
      week: const [28, 28],
      average: '104',
      usual: 'Not known yet: his usual range appears after 7 days of walks (2 so far).',
      series: [
        trendSeries([(today, 104.0)], today, 0),
        trendSeries([(today, 104.0)], today, 1),
        trendSeries([(today, 104.0)], today, 2),
      ],
    );
    await show(t, MetricScreen(m, value: '104'), size: const Size(390, 2000));
    expect(find.text('Usual range'), findsNothing);
    expect(find.text('Not known yet'), findsOneWidget);
    expect(find.text('Today'), findsOneWidget);
  });
}
