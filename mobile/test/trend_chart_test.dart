// The trend chart the owner pointed to (23 Nov 2026): a value scale, the filled area, the first and last date, and a
// touch that tells the value and date.
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/trend_chart.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  final today = DateTime(2026, 11, 22);

  testWidgets('a month shows its first date, today, a scale and a broken line', (t) async {
    final s = trendSeries([(DateTime(2026, 10, 30), 98.0), (DateTime(2026, 11, 21), 100.0), (today, 104.0)], today, 1);
    await show(t, Padding(padding: const EdgeInsets.all(16), child: TrendChart(s, digits: 0, unit: 'steps/min')),
        size: const Size(390, 400));
    expect(find.text('24 Oct 2026'), findsOneWidget);
    expect(find.text('Today'), findsOneWidget);
    final chart = t.widget<LineChart>(find.byType(LineChart));
    final spots = chart.data.lineBarsData.last.spots; // the real line; the first is the dashed gap bridge
    expect(spots.length, 30);
    expect(spots.where((p) => p.isNull()).length, 27); // days without walks stay empty
    expect(chart.data.lineBarsData.first.belowBarData.show, isTrue); // the area lies under the gap bridge (U20)
  });

  testWidgets('a period without walks says so', (t) async {
    final s = trendSeries(const [], today, 0);
    await show(t, TrendChart(s, digits: 0, unit: ''), size: const Size(390, 400));
    expect(find.text('No walks in this period yet.'), findsOneWidget);
  });

  test('the touch label names the day, or the week in a year', () {
    expect(dayMonthYear(DateTime(2026, 3, 30)), '30 Mar 2026');
    final y = trendSeries([(today, 1.0)], today, 2);
    expect(y.weekly, isTrue);
    expect(y.dates.last, DateTime(2026, 11, 16)); // the last week: 16-22 Nov
  });

  test('the scale has round, distinct labels around the data (owner: 刻度有问题, labels read 4 4 4 3 3)', () {
    final s = niceScale(3.1, 3.9); // variability, %
    expect(s.step, 0.5);
    expect(s.digits, 1);
    final labels = <String>{};
    for (var v = s.min; v <= s.max + 1e-9; v += s.step) {
      labels.add(v.toStringAsFixed(s.digits));
    }
    expect(labels.length, ((s.max - s.min) / s.step).round() + 1); // all different
    expect(s.min, lessThan(3.1));
    expect(s.max, greaterThan(3.9));
    final c = niceScale(96, 106); // cadence
    expect(c.step, 5);
    expect(c.digits, 0);
    final r = niceScale(1.004, 1.03); // left/right ratio
    expect(r.digits, greaterThanOrEqualTo(2));
    final flat = niceScale(104, 104); // one value
    expect(flat.max, greaterThan(flat.min));
  });

  // Owner, 21 Dec 2026 (docs/app-issues.md U95: "这个trend，起伏太大"): 99 to 112 steps/min filled the whole chart.
  test('small changes do not fill the chart', () {
    // his real last 30 days: cadence, stride time, stance left and right, left/right, speed, stride length, step width
    for (final (lo, hi) in [(98.8, 112.1), (1.07, 1.22), (54.4, 74.4), (59.1, 70.8), (1.04, 1.15), (0.195, 0.512),
        (0.232, 0.558), (0.104, 0.218), (3.1, 6.2)]) {
      final s = calmScale(lo, hi);
      expect(s.min, lessThanOrEqualTo(lo));
      expect(s.max, greaterThanOrEqualTo(hi));
      expect((hi - lo) / (s.max - s.min), lessThan(0.5), reason: '$lo to $hi on ${s.min} to ${s.max}');
      expect((s.max - s.min) / s.step, lessThan(6.5)); // not too many lines
    }
  });

  test('a large change is still seen, and the scale never goes below zero', () {
    final s = calmScale(70, 120);
    expect((120 - 70) / (s.max - s.min), greaterThan(0.3));
    expect(calmScale(0.1, 0.6).min, 0);
    expect(calmScale(0, 0).max, greaterThan(0));
  });
}
