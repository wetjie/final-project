// "Last 30 days" counts the real days (found 20 Nov 2026: the card showed fixed sample numbers 23 / 2 / 1 / 4 in the
// connected app, whatever the person's days were).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);

  testWidgets('the 30-day card counts the days it is given', (t) async {
    webFonts = false;
    demo.reset();
    demo.live = true;
    addTearDown(() => demo.live = false);
    demo.setLive(
      days: [
        const DayRow('Today, Fri 20 Nov', Day.tooFew),
        for (var i = 0; i < 5; i++) DayRow('Day $i', Day.clear),
        const DayRow('Wed 11 Nov', Day.look),
        const DayRow('Tue 10 Nov', Day.check),
        const DayRow('Mon 9 Nov', Day.check),
      ],
      walks: const {},
      alerts: const [],
      metrics: const {},
      home: HomeState.green,
      todayLabel: 'Fri 20 Nov',
    );
    await show(t, const AnalysisScreen(), size: const Size(390, 2000));
    String keyText(String words) => t
        .widgetList<RichText>(find.byType(RichText))
        .map((r) => r.text.toPlainText())
        .firstWhere((s) => s.endsWith(words), orElse: () => '');
    expect(keyText('nothing flagged'), '5 nothing flagged');
    expect(keyText('take a look'), '1 take a look');
    expect(keyText('check on him'), '2 check on him');
    expect(keyText('too few'), '1 too few');
  });
}
