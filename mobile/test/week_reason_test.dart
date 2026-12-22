// docs/app-issues.md U74 (owner's phone, 14 Dec 2026: "首页的big sway this week是不是要改"): This week said
// "Big sway this week" for a red day that came from possible falls only (13 Dec fall tests). The line now names
// what made the week's days red.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;
import 'live_days_test.dart' show alert;

void week(List<DayRow> rows) {
  demo.live = true;
  demo.setLive(
    days: rows,
    walks: const {},
    alerts: const [],
    metrics: const {},
    home: HomeState.green,
    todayLabel: 'Sun 13 Dec',
  );
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  test('a red day knows whether a fall or a sway made it red', () {
    final reasons = redReasonsFrom([
      alert('possible_fall', '2026-12-13T10:32:00Z'),
      alert('possible_fall', '2026-12-13T10:34:00Z'),
      alert('sway_change', '2026-12-12T03:00:00Z'),
      alert('possible_fall', '2026-12-12T04:00:00Z'),
      alert('sway_change', '2026-12-11T03:00:00Z', simulated: true), // simulated never colours a day
      alert('gait_change', '2026-12-10T03:00:00Z'), // yellow, not red
    ]);
    expect(reasons, {
      'Sun 13 Dec': {RedBy.fall},
      'Sat 12 Dec': {RedBy.fall, RedBy.sway},
    });
  });

  test('the line says what made the week red', () {
    expect(weekSummary([Day.check, Day.clear], red: {RedBy.fall}).$2, 'Possible fall this week');
    expect(weekSummary([Day.check], red: {RedBy.sway}).$2, 'Big sway this week');
    expect(weekSummary([Day.check, Day.check], red: {RedBy.fall, RedBy.sway}).$2,
        'Possible fall and big sway this week');
  });

  testWidgets('a week red from falls only does not say big sway', (t) async {
    week([
      const DayRow('Today, Sun 13 Dec', Day.check, redBy: {RedBy.fall}),
      for (var i = 1; i < 7; i++) DayRow('Day $i', Day.clear),
    ]);
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(find.text('Possible fall this week'), findsOneWidget);
    expect(find.text('Big sway this week'), findsNothing);
  });
}
