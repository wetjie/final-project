// docs/app-issues.md U15/U16 (owner's phone, 22 Nov 2026): Sway check said "Not enough data" on days with sway values,
// and the right stance and the left/right ratio never reached Home in the connected app.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/language.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void day(Map<String, String> values) {
  demo.live = true;
  demo.setLive(
    days: const [DayRow('Today, Sun 22 Nov', Day.clear)],
    walks: const {},
    alerts: const [],
    metrics: const {},
    home: HomeState.green,
    todayLabel: 'Sun 22 Nov',
    dayValues: {'Sun 22 Nov': values},
  );
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  testWidgets('a day with a sway value shows it', (t) async {
    day({sampleSway.name: '0.72'});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.textContaining('0.72', findRichText: true), findsWidgets);
    expect(find.text('Not enough data'), findsNothing);
  });

  testWidgets('a day without sway still says so', (t) async {
    day({});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.text('Not enough data'), findsOneWidget);
  });

  // docs/app-issues.md U94: a possible fall turned the Sway tile red with no value.
  testWidgets('a fall does not turn the Sway tile red', (t) async {
    day(const {});
    demo.home = HomeState.red;
    demo.banner = const AlertItem('n1', 'Possible fall', '22:41', 'text', AlertKind.check, 'Yesterday', fall: true, age: 1);
    addTearDown(() {
      demo.home = HomeState.green;
      demo.banner = null;
    });
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(find.text('Sway'), findsNothing);
    expect(find.text('Sway check'), findsOneWidget);
  });

  testWidgets('both stances and the left/right ratio are on Home', (t) async {
    day({sampleStance.name: '68', sampleStanceRight.name: '66', sampleLeftRight.name: '1.03'});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.text('Stance left'), findsOneWidget);
    expect(find.text('Stance right'), findsOneWidget);
    expect(find.textContaining('68', findRichText: true), findsWidgets);
    expect(find.textContaining('66', findRichText: true), findsWidgets);
    expect(find.textContaining('1.03', findRichText: true), findsWidgets);
  });

  // owner, 7 Dec 2026: "为什么cadence那些不变" (Home's tiles kept the English metric names in Chinese)
  testWidgets('in Chinese the tiles show the Chinese metric names', (t) async {
    language.value = 'zh'; // as chooseLanguage does at once (no phone storage in a widget test)
    addTearDown(() => language.value = 'en');
    day({sampleCadence.name: '104', sampleStrideTime.name: '1.15'});
    await show(t, const HomeScreen(), size: const Size(390, 3000));
    expect(find.text('步频'), findsOneWidget);
    expect(find.text('跨步时间'), findsOneWidget);
    expect(find.text('Cadence'), findsNothing);
  });
}
