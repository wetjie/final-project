// docs/app-issues.md U56 (owner, 7 Dec 2026, phone, Analysis with Sun 6 Dec chosen on Home: "trend为什么会有detail删掉"):
// the Trend card showed a Details button that opened the value of the day chosen on Home, not the trend.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/trend_chart.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  testWidgets('the Trend card has no Details button, even when the chosen day has a value', (t) async {
    demo.live = true;
    final now = DateTime.now();
    final m = sampleCadence.withLive(
      today: '–',
      week: const [28, 28],
      average: '104',
      usual: 'About 100 to 108 steps/min.',
      series: [for (final r in [0, 1, 2]) trendSeries([(now, 104.0)], now, r)],
    );
    demo.setTrends(metrics: {sampleCadence.name: m}, dayValues: {'Sun 6 Dec': {sampleCadence.name: '104'}});
    demo.selectDay('Sun 6 Dec');
    await show(t, const AnalysisScreen(), size: const Size(390, 2400));
    expect(find.byType(TrendChart), findsOneWidget);
    expect(find.text('Details'), findsNothing);
  });
}
