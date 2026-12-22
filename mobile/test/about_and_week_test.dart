// Owner, 30 Nov 2026 on the phone: "about" was as large as the number, and the This week card did nothing when tapped.
// "about" is now small and grey before the number and never before a metric's name; This week opens the past days.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

/// The font sizes of the "about " span and of the number right after it, in the first rich text holding "about ".
(double, double) sizes(WidgetTester t) {
  for (final r in t.widgetList<RichText>(find.byType(RichText))) {
    final spans = <TextSpan>[];
    r.text.visitChildren((s) {
      if (s is TextSpan) spans.add(s);
      return true;
    });
    final i = spans.indexWhere((s) => s.text == 'about ');
    if (i >= 0) {
      double size(int j) {
        for (var k = j; k >= 0; k--) {
          final f = spans[k].style?.fontSize;
          if (f != null) return f;
        }
        return 14;
      }
      return (size(i), size(i + 1));
    }
  }
  throw StateError('no "about " span');
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });

  testWidgets('"about" is smaller than the number it qualifies', (t) async {
    final m = walkMetrics.firstWhere((m) => m.approx);
    await show(t, MetricScreen(m, value: m.walk), size: const Size(390, 2400));
    final (about, number) = sizes(t);
    expect(about, lessThan(number));
  });

  testWidgets('a metric name never starts with "about"', (t) async {
    await show(t, const AnalysisScreen(), size: const Size(390, 2400));
    for (final r in t.widgetList<RichText>(find.byType(RichText))) {
      for (final m in trendMetrics) {
        expect(r.text.toPlainText().startsWith('about ${m.name}'), isFalse);
      }
    }
  });

  testWidgets('tapping This week opens the past days', (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    await t.tap(find.text('This week'));
    await t.pumpAndSettle();
    expect(find.text('Past days'), findsOneWidget);
  });
}
