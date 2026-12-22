// The This week card (owner, 18 Dec 2026): "0/7 天无提醒 感觉有点没用", then the ring designs were "更丑了" / "很丑", and
// the owner chose the dots ("用圆点吧"): seven dots under their weekdays, oldest first, today ringed and bold; a tap
// on a day opens it; the chip that repeated the count is gone; the key shows only the colours the week has.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

const _dates = ['Sun 22 Nov', 'Sat 21 Nov', 'Fri 20 Nov', 'Thu 19 Nov', 'Wed 18 Nov', 'Tue 17 Nov', 'Mon 16 Nov'];

/// A live week, newest first, as the app keeps it.
void week(List<Day> days, {Set<RedBy> red = const {}}) {
  demo.live = true;
  demo.setLive(
    days: [
      for (var i = 0; i < 7; i++)
        DayRow(i == 0 ? 'Today, ${_dates[i]}' : _dates[i], days[i], redBy: days[i] == Day.check ? red : const {}),
    ],
    walks: const {},
    alerts: const [],
    metrics: const {},
    home: HomeState.green,
    todayLabel: _dates[0],
  );
}

Finder inDots(String text) => find.descendant(of: find.byKey(const ValueKey('weekDots')), matching: find.text(text));

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  testWidgets('one line says why; no chip repeats a count', (t) async {
    week([Day.tooFew, Day.check, Day.look, Day.tooFew, Day.clear, Day.tooFew, Day.tooFew], red: {RedBy.fall});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.text('Possible fall this week'), findsOneWidget);
    expect(find.text('2 days to check on him'), findsNothing);
    expect(find.textContaining('/7'), findsNothing);
  });

  testWidgets('seven weekdays, oldest first', (t) async {
    week(List.filled(7, Day.tooFew));
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    final labels = t
        .widgetList<Text>(find.descendant(of: find.byKey(const ValueKey('weekDots')), matching: find.byType(Text)))
        .map((w) => w.data)
        .toList();
    expect(labels, ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']);
  });

  testWidgets('a tap on a day opens it', (t) async {
    week([Day.tooFew, Day.check, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew], red: {RedBy.fall});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    await t.tap(inDots('Sat'));
    await t.pump();
    expect(demo.homeDay, 'Sat 21 Nov');
  });

  testWidgets('the key shows only the colours the week has', (t) async {
    week([Day.tooFew, Day.check, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew], red: {RedBy.fall});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.text('check on him'), findsOneWidget);
    expect(find.text('too few walks'), findsOneWidget);
    expect(find.text('nothing flagged'), findsNothing);
    expect(find.text('take a look'), findsNothing);
  });

  // owner, 18 Dec 2026: "possible fall this week应该加个框"
  testWidgets('the line sits in a box tinted by the week', (t) async {
    Color? tint() => ((t.widget<Container>(find.byKey(const ValueKey('weekLine'))).decoration as BoxDecoration?)?.color);
    week([Day.tooFew, Day.check, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew], red: {RedBy.fall});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.descendant(of: find.byKey(const ValueKey('weekLine')), matching: find.text('Possible fall this week')),
        findsOneWidget);
    expect(tint(), C.redTint);
    week([Day.tooFew, Day.look, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew, Day.tooFew]);
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(tint(), C.yellowTint);
  });
}
