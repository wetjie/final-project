// docs/app-issues.md U32 (found 29 Nov 2026 on the owner's phone): the cadence page said 112 steps/min was "Inside his
// usual range" next to "About 96 to 102". The judgement must come from comparing the value with the range shown.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

Metric cadence({double? low = 96, double? high = 102, String usual = 'About 96 to 102 steps/min.'}) =>
    sampleCadence.withLive(today: '112', week: const [28, 28], average: '112', usual: usual, usualLow: low, usualHigh: high);

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
    demo.live = true;
  });
  tearDown(() => demo.live = false);
  usualTextTests();

  test('a value is compared with the range shown', () {
    final m = cadence();
    expect(m.judge('112'), Flag.high);
    expect(m.judge('90'), Flag.low);
    expect(m.judge('100'), Flag.none);
    expect(m.judge('96'), Flag.none); // the edges count as inside
    expect(m.judge('–'), isNull); // no value: no judgement
    expect(cadence(low: null, high: null, usual: 'Not known yet').judge('112'), isNull);
  });

  testWidgets('112 against 96 to 102 says above, never inside', (t) async {
    await show(t, MetricScreen(cadence(), value: '112'), size: const Size(390, 2000));
    expect(find.text('Higher than usual'), findsOneWidget);
    expect(find.text('Above his usual range'), findsOneWidget);
    expect(find.textContaining('Inside his usual range'), findsNothing);
    expect(find.text('Usual range'), findsNothing);
  });

  testWidgets('a value inside the range says so', (t) async {
    await show(t, MetricScreen(cadence(), value: '99'), size: const Size(390, 2000));
    expect(find.text('Usual range'), findsOneWidget);
    expect(find.text('Inside his usual range'), findsOneWidget);
  });

  test('the trend card pill follows the average, not a fixed text', () {
    expect(trendPill(cadence(), '112')!.$1, 'Higher than usual');
    expect(trendPill(cadence(), '100')!.$1, 'Usual range');
    expect(trendPill(cadence(low: null, high: null, usual: 'Not known yet: his usual range appears after more days of walks.'), '100')!.$1, 'Usual range not known yet'); // U83
  });

  testWidgets('a value without a usual range never says it is inside one', (t) async {
    final speed = sampleSpeed.withLive(
        today: '0.58', week: const [28, 28], average: '0.58', usual: 'This is an estimate, so it is not compared with his usual.');
    await show(t, MetricScreen(speed, value: '0.58'), size: const Size(390, 2000));
    expect(find.textContaining('Inside his usual range'), findsNothing);
  });
}

// docs/app-issues.md U37: Speed said "Still learning the usual range: 8 of 7 days" because the baseline has no speed
// entry (an estimate) and the text took another measure's days.
api.BaselineReport report(List<Map<String, Object?>> metrics) => api.BaselineReport.fromJson({
  'view': 'front',
  'simulated': false,
  'alert_metric': 'cadence',
  'metrics': metrics,
  'note': '',
});

Map<String, Object?> entry(String metric, {int days = 8, int needed = 7, double? mean, double? sd}) => {
  'metric': metric,
  'status': mean == null ? 'building_baseline' : 'within_personal_range',
  'baseline_days': days,
  'needed_days': needed,
  'today': null,
  'mean': mean,
  'sd': sd,
  'limit': null,
};

void usualTextTests() {
  test('a measure with a range gets it, with the numbers it is judged against', () {
    final (text, low, high) = usualFrom(report([entry('cadence', mean: 99, sd: 3)]), 'cadence', 'steps/min', 0);
    expect(text, 'About 96 to 102 steps/min.');
    expect((low, high), (96.0, 102.0));
  });

  test('an estimate without a baseline entry never borrows another measure\'s days', () {
    final (text, low, _) = usualFrom(report([entry('cadence', mean: 99, sd: 3)]), 'walking_speed', 'm/s', 2);
    expect(text, isNot(contains('so far')));
    expect(text, isNot(startsWith('Not known yet')));
    expect(low, isNull);
  });

  test('still building: its own days, never more days than needed', () {
    expect(usualFrom(report([entry('cadence', days: 3)]), 'cadence', 'steps/min', 0).$1, contains('after 7 days of walks (3 so far)'));
    expect(usualFrom(report([entry('cadence', days: 8)]), 'cadence', 'steps/min', 0).$1, isNot(contains('8 of 7')));
  });
}
