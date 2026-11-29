// docs/app-issues.md U31 (owner, 29 Nov 2026, with U8): the Today's walks timeline was too crowded: numbered dots and
// five time labels on one bar. It is now four parts of the day, each with its number of walks.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/ui/home_screen.dart';
import 'package:papa_go/ui/sample_data.dart';
import 'package:papa_go/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  test('walks fall into night, morning, afternoon and evening', () {
    final parts = dayParts(const [
      Walk('05:59', true, WalkTag.asUsual),
      Walk('06:00', true, WalkTag.asUsual),
      Walk('11:59', true, WalkTag.bigSway),
      Walk('12:00', true, WalkTag.noResult),
      Walk('18:00', true, WalkTag.asUsual),
      Walk('23:59', true, WalkTag.asUsual),
    ]);
    expect([for (final p in parts) p.name], ['Night', 'Morning', 'Afternoon', 'Evening']);
    expect([for (final p in parts) p.walks.length], [1, 2, 1, 2]);
    expect(parts[1].sway, isTrue);
    expect(parts[2].sway, isFalse);
  });

  testWidgets('the card shows the four parts with their counts and no clock labels', (t) async {
    await show(t, DayParts(dayParts(const [Walk('07:41', true, WalkTag.asUsual), Walk('09:05', true, WalkTag.asUsual)])),
        size: const Size(390, 300));
    for (final name in ['Night', 'Morning', 'Afternoon', 'Evening']) {
      expect(find.text(name), findsOneWidget);
    }
    expect(find.text('2'), findsOneWidget);
    expect(find.text('–'), findsNWidgets(3));
    expect(find.text('Noon'), findsNothing);
    expect(find.text('12 am'), findsNothing);
  });
}
