// docs/app-issues.md U25 (owner, 29 Nov 2026, as a user): "I would not understand what I am meant to do". Screens
// showed developer words. U38: the Left / right page showed two step times the camera never measured (the left
// one was fixed at 0.58 s) inside bars a phone reader announced as "80 / 80".
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

const developerWords = ['≈', 'ratio', 'server', 'Model, for information', 'being tested', 'Experimental', 'method', 'Still learning'];

List<String> textsOnScreen(WidgetTester t) => [
  for (final w in t.widgetList<Text>(find.byType(Text))) w.data ?? w.textSpan?.toPlainText() ?? '',
  for (final w in t.widgetList<RichText>(find.byType(RichText))) w.text.toPlainText(),
];

void expectPlain(WidgetTester t, String page) {
  for (final text in textsOnScreen(t)) {
    for (final word in developerWords) {
      expect(text.toLowerCase().contains(word.toLowerCase()), isFalse, reason: '$page shows "$text"');
    }
  }
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });

  testWidgets('Home is in plain words', (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expectPlain(t, 'Home');
  });

  testWidgets('every metric page is in plain words', (t) async {
    for (final m in [...walkMetrics, ...trendMetrics]) {
      await show(t, MetricScreen(m, value: m.walk), size: const Size(390, 2400));
      expectPlain(t, m.name);
    }
  });

  testWidgets('About is in plain words and still says estimates are estimates', (t) async {
    await show(t, const AboutScreen(), size: const Size(390, 1600));
    expectPlain(t, 'About');
    expect(find.textContaining('estimate'), findsWidgets);
    expect(find.textContaining('not a diagnosis'), findsOneWidget);
  });

  testWidgets('Left / right shows no step times the camera did not measure', (t) async {
    await show(t, MetricScreen(leftRight, value: '1.10'), size: const Size(390, 2400));
    expect(find.byType(LinearProgressIndicator), findsNothing);
    expect(find.textContaining(RegExp(r'\d s')), findsNothing); // no step times in seconds
    expect(find.textContaining('10 % longer'), findsOneWidget);
  });
}
