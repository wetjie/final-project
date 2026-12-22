// The Analysis page while the trends are not there: the owner's phone, 22 Dec 2026, turned grey on Month after the
// trends timed out (docs/app-issues.md U98).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);

  Future<void> open(WidgetTester t) async {
    webFonts = false;
    demo.reset();
    demo.live = true;
    demo.yearReady = false;
    addTearDown(() {
      demo
        ..live = false
        ..yearReady = true
        ..trendsFailed = false;
    });
    demo.setLive(
      days: [const DayRow('Today, Tue 22 Dec', Day.tooFew)],
      walks: const {},
      alerts: const [],
      metrics: const {},
      home: HomeState.green,
      todayLabel: 'Tue 22 Dec',
    );
    await show(t, const AnalysisScreen(), size: const Size(390, 2000));
  }

  testWidgets('Week, Month and Year say the trends are loading and never break', (t) async {
    await open(t);
    for (final range in ['Week', 'Month', 'Year']) {
      await t.tap(find.text(range));
      await t.pump(const Duration(milliseconds: 400));
      expect(t.takeException(), isNull, reason: range);
      expect(find.text('Loading the trends…'), findsOneWidget, reason: range);
    }
  });

  testWidgets('trends that did not arrive: says so and how to try again', (t) async {
    await open(t);
    demo
      ..trendsFailed = true
      ..changed();
    await t.pump();
    expect(find.text('Could not load the trends. Pull down to try again.'), findsOneWidget);
    expect(find.text('Loading the trends…'), findsNothing);
  });
}
