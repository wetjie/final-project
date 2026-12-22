// docs/app-issues.md U29 (owner, 29 Nov 2026, with a gold-price app as the model): a value showed only when a dot was
// hit, days without walks broke the line, and the last day was cut at the edge. U28: "Last 7 days" on a metric page
// looked like a control and did nothing.
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/trend_chart.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() => demo.live = false);
  final today = DateTime(2026, 11, 22);
  final month = trendSeries(
    [(DateTime(2026, 10, 30), 98.0), (DateTime(2026, 11, 10), 101.0), (DateTime(2026, 11, 21), 100.0), (today, 104.0)],
    today,
    1,
  );

  Future<LineChartData> chart(WidgetTester t) async {
    await show(t, Padding(padding: const EdgeInsets.all(16), child: TrendChart(month, digits: 0, unit: 'steps/min')),
        size: const Size(390, 400));
    return t.widget<LineChart>(find.byType(LineChart)).data;
  }

  testWidgets('a finger anywhere above a day picks that day: only the sideways distance counts', (t) async {
    final d = await chart(t);
    expect(d.lineTouchData.touchSpotThreshold, greaterThanOrEqualTo(1000));
    expect(d.lineTouchData.distanceCalculator(const Offset(100, 0), const Offset(100, 180)), 0);
    expect(d.lineTouchData.distanceCalculator(const Offset(90, 0), const Offset(100, 0)), 10);
  });

  testWidgets('days without walks are bridged by a dashed line; the real line still breaks there', (t) async {
    final d = await chart(t);
    final dashed = d.lineBarsData.where((b) => b.dashArray != null).single;
    expect(dashed.spots.any((s) => s.isNull()), isFalse);
    expect(dashed.spots.length, 4);
    expect(dashed.dotData.show, isFalse);
    // U20: the area follows the continuous bridge, so sparse days are not vertical bands
    expect(dashed.belowBarData.show, isTrue);
    final real = d.lineBarsData.where((b) => b.dashArray == null).single;
    expect(real.spots.where((s) => s.isNull()).length, 26);
    expect(real.belowBarData.show, isFalse);
  });

  testWidgets('the top and bottom scale labels have their own line (U20: they floated)', (t) async {
    final d = await chart(t);
    expect(d.borderData.show, isTrue);
    expect(d.borderData.border.top.width, greaterThan(0));
    expect(d.borderData.border.bottom.width, greaterThan(0));
    expect(d.borderData.border.left.width, 0);
    expect(d.borderData.border.right.width, 0);
  });

  testWidgets('the first and last day sit inside the chart, not on its cut edge', (t) async {
    final d = await chart(t);
    expect(d.minX, lessThan(0));
    expect(d.maxX, greaterThan(29));
  });

  testWidgets('a metric page switches between the last 7 and 30 days', (t) async {
    demo.live = true;
    final now = DateTime.now();
    final m = sampleCadence.withLive(
      today: '104',
      week: const [28, 28],
      average: '104',
      usual: 'About 100 to 108 steps/min.',
      series: [
        trendSeries([(now, 104.0)], now, 0),
        trendSeries([(now, 104.0)], now, 1),
        trendSeries([(now, 104.0)], now, 2),
      ],
    );
    await show(t, MetricScreen(m, value: '104'), size: const Size(390, 2400));
    expect(find.text('Last 7 days'), findsOneWidget);
    expect(t.widget<TrendChart>(find.byType(TrendChart)).series.values.length, 7);
    await t.tap(find.text('30 days'));
    await t.pumpAndSettle();
    expect(find.text('Last 30 days'), findsOneWidget);
    expect(t.widget<TrendChart>(find.byType(TrendChart)).series.values.length, 30);
  });
}
