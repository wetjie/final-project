// docs/app-issues.md U23 (28 Nov 2026): Analysis showed the green "Usual range" pill over a period without walks.
// U55 (7 Dec, owner's phone): the Past days sheet kept today in bold after another day was chosen.
// U34 (29 Nov, owner's phone): on a past day, Home's top card still told today's camera state with nothing saying so.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });

  test('a period without a value gets no pill', () {
    expect(trendPill(sampleCadence, '–'), isNull);
    expect(trendPill(sampleCadence, ''), isNull);
    expect(trendPill(sampleCadence, '104'), isNotNull);
  });

  testWidgets('on today the top card needs no label', (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(find.text('Right now'), findsNothing);
  });

  testWidgets('on a past day the top card says it is about right now', (t) async {
    demo.selectDay(demo.days[1].date);
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(demo.homeIsToday, isFalse);
    expect(find.text('Right now'), findsOneWidget);
  });

  FontWeight? weightOf(WidgetTester t, String date) =>
      t.widget<Text>(find.descendant(of: find.byType(DayTile), matching: find.text(date))).style?.fontWeight;

  testWidgets('the Past days sheet bolds the day Home shows, not always today', (t) async {
    final past = demo.days[1].date;
    demo.selectDay(past);
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    await t.tap(find.byType(DateButton).first);
    await t.pumpAndSettle();
    expect(weightOf(t, past), FontWeight.w700);
    expect(weightOf(t, demo.days[0].date), FontWeight.w500);
  });

  testWidgets('with today shown, today is the bold day', (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    await t.tap(find.byType(DateButton).first);
    await t.pumpAndSettle();
    expect(weightOf(t, demo.days[0].date), FontWeight.w700);
    expect(weightOf(t, demo.days[1].date), FontWeight.w500);
  });
}
