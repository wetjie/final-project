// docs/app-issues.md U5 (owner's phone, 22 Nov 2026): right after a sway alert, "This week" said "No alert", because
// its words followed the unread alerts of today; once the alert was marked checked the week looked clear.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void week(List<Day> kinds) {
  demo.live = true;
  demo.setLive(
    days: [for (final (i, k) in kinds.indexed) DayRow(i == 0 ? 'Today, Sun 22 Nov' : 'Day $i', k)],
    walks: const {},
    alerts: const [],
    metrics: const {},
    home: HomeState.green, // the sway alert was already marked checked
    todayLabel: 'Sun 22 Nov',
  );
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  test('the week says what its days say', () {
    week([Day.check, Day.clear, Day.clear]);
    expect(weekSummary(demo.days.take(7).map((d) => d.day)).$1, '1 day to check on him');
    week([Day.look, Day.clear, Day.look]);
    expect(weekSummary(demo.days.take(7).map((d) => d.day)).$1, '2 days to look at');
    week([Day.clear, Day.tooFew]);
    expect(weekSummary(demo.days.take(7).map((d) => d.day)).$1, 'No alert');
  });

  testWidgets('a checked sway alert still shows in This week', (t) async {
    week([Day.check, Day.clear, Day.clear, Day.clear, Day.clear, Day.clear, Day.clear]);
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(find.text('Big sway this week'), findsOneWidget); // the line since the dots (18 Dec 2026); the chip '1 day to check on him' is gone
    expect(find.text('No alert this week'), findsNothing);
  });
}
