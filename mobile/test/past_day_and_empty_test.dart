// docs/app-issues.md U23 (28 Nov 2026): Analysis showed the green "Usual range" pill over a period without walks.
// U34 (29 Nov, owner's phone): on a past day, Home's top card still told today's camera state with nothing saying so.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/ui/analysis_screen.dart';
import 'package:papa_go/ui/home_screen.dart';
import 'package:papa_go/ui/sample_data.dart';
import 'package:papa_go/ui/tokens.dart';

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
}
