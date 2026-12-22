// docs/yellow-walk-plan.md (owner, 7 Dec 2026): a walk far off his usual walking is yellow with the metric that is
// off; the day turns yellow the same way, without a notification; a yellow walk has no "I checked".
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

api.RecordingSummary yellowRec({String basis = 'own_range', List<String> metrics = const ['cadence', 'stride_time'],
    String level = 'yellow'}) => api.RecordingSummary.fromJson({
  'id': 'r1',
  'origin': 'device',
  'status': 'done',
  'captured_at': '2026-12-07T09:07:00Z',
  'finished_at': null,
  'quality_passed': true,
  'view': 'front',
  'cycles_detected': 14,
  'sway_peak': null,
  'assessment_outcome': 'flagged',
  'error_code': null,
  'quality_issue': null,
  'attention': {'level': level, 'basis': basis, 'metrics': metrics, 'baseline_days': 7, 'needed_days': 7},
});

api.DayAssessments days(List<Map<String, Object?>> today, [List<Map<String, Object?>> past = const []]) {
  Map<String, Object?> row(Map<String, Object?> a, bool isFinal) => {
        'date': '2026-12-07', 'view': 'front', 'simulated': false, 'final': isFinal, 'walks': 3, 'strides': 30,
        'method': 'random_forest', 'outcome': 'no_flag_raised', 'reasons': [], 'disclaimer': 'x', ...a};
  return api.DayAssessments.fromJson({
    'today': [for (final a in today) row(a, false)],
    'days': [for (final a in past) row(a, true)],
  });
}

void main() {
  setUp(demo.reset);

  test('a walk off his usual walking is yellow and names the metrics that are off', () {
    final w = walkFrom(yellowRec());
    expect(w.tag, WalkTag.look);
    expect(walkTag(w), ('Take a look', C.yellowInk, C.yellowTint));
    expect(w.offMetrics, ['Cadence', 'Stride time']);
    expect(lookWhy(w), contains('his usual walking'));
    expect(lookWhy(w), contains('Cadence'));
  });

  test('before his own range exists the yellow comes from the model and says so', () {
    final w = walkFrom(yellowRec(basis: 'model', metrics: const []));
    expect(w.tag, WalkTag.look);
    expect(lookWhy(w), contains('not compared with his own walking yet'));
  });

  test('a walk that is not yellow stays as it was; sway and falls still win', () {
    expect(walkFrom(yellowRec(level: 'none')).tag, WalkTag.asUsual);
    expect(walkFrom(yellowRec(), sway: true).tag, WalkTag.bigSway);
    expect(walkFrom(yellowRec(), fallAlert: 'n1').tag, WalkTag.fall);
  });

  test('a yellow day comes from the day result, not from a notification', () {
    final looks = dayLooksFrom(days([
      {'attention': {'level': 'yellow', 'basis': 'own_range', 'metrics': ['cadence']}},
    ]));
    expect(looks.keys, ['Mon 7 Dec']);
    expect(looks['Mon 7 Dec']!.metrics, {'Cadence'});
    expect(dayKind('Mon 7 Dec', const {}, const {}, looks: looks), Day.look);
    expect(dayKind('Mon 7 Dec', const {'Mon 7 Dec': Day.check}, const {}, looks: looks), Day.check); // red wins
    expect(homeStateFor(red: false, look: false, dayLook: true, cameras: const ['online']), HomeState.yellow);
  });

  test('days that are not yellow, or simulated, do not colour anything', () {
    final looks = dayLooksFrom(days([
      {'attention': {'level': 'none', 'basis': 'own_range', 'metrics': []}},
      {'simulated': true, 'view': 'side', 'attention': {'level': 'yellow', 'basis': 'model', 'metrics': []}},
      {'view': 'side'}, // older server: no attention
    ]));
    expect(looks, isEmpty);
  });

  testWidgets('the yellow walk page says why and has no I checked', (tester) async {
    final w = walkFrom(yellowRec());
    await tester.pumpWidget(MaterialApp(home: WalkDetailScreen(w, date: 'Mon 7 Dec')));
    await tester.pump();
    expect(find.text('Take a look'), findsOneWidget);
    expect(find.textContaining('his usual walking'), findsOneWidget);
    expect(find.text('I checked'), findsNothing);
  });

  test('only a yellow walk offers its video (owner, 7 Dec 2026: "Yellow only")', () {
    expect(canWatch(walkFrom(yellowRec())), isTrue);
    expect(canWatch(walkFrom(yellowRec(level: 'none'))), isFalse); // green: no video button
    expect(canWatch(Walk('09:00', true, WalkTag.look)), isFalse); // no recording id
  });

  testWidgets('Home turns yellow for a yellow day and its pill asks to take a look', (tester) async {
    expect(assessmentPill(HomeState.yellow, isToday: true), ('Please take a look', C.yellowInk, C.yellowTint));
  });
}
