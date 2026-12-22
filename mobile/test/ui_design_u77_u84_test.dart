// UI design issues U77, U81, U82, U83 and U84 (docs/app-issues.md, recorded 18 Dec 2026 from the owner's phone
// screenshots of 14 Dec; owner: "继续改进").
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

const _day = 'Sun 22 Nov';

void day(Map<String, String> values, {List<Walk> walks = const []}) {
  demo.live = true;
  demo.setLive(
    days: const [DayRow('Today, $_day', Day.clear)],
    walks: {_day: walks},
    alerts: const [],
    metrics: const {},
    home: HomeState.green,
    todayLabel: _day,
    dayValues: {_day: values},
  );
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  group('U77: a walk with few strides says its numbers are rough', () {
    testWidgets('2 strides', (t) async {
      day({});
      await show(t, const WalkDetailScreen(Walk('18:32', true, WalkTag.asUsual, strides: 2, id: 'r1', view: 'front'),
          date: _day), size: const Size(390, 2000));
      expect(find.textContaining('Only 2 strides'), findsOneWidget);
    });
    testWidgets('12 strides: no note', (t) async {
      day({});
      await show(t, const WalkDetailScreen(Walk('18:32', true, WalkTag.asUsual, strides: 12, id: 'r1', view: 'front'),
          date: _day), size: const Size(390, 2000));
      expect(find.textContaining('strides on this walk'), findsNothing);
    });
  });

  group('U81: Home shows only the tiles that have a value', () {
    testWidgets('estimates without a value are left out', (t) async {
      day({sampleCadence.name: '104'});
      await show(t, const HomeScreen(), size: const Size(390, 3000));
      expect(find.text('Speed'), findsNothing);
      expect(find.text('Stride length'), findsNothing);
      expect(find.text('Step width'), findsNothing);
      expect(find.text('Cadence'), findsOneWidget);
    });
  });

  group('U82: the walk list keeps one meaning per pill', () {
    test('a walk without a result says "No result" on its pill', () {
      expect(walkTag(const Walk('10:00', true, WalkTag.noResult, id: 'r1', reason: 'Choppy video')).$1, 'No result');
    });
    testWidgets('the reason is a line under the time, not the pill', (t) async {
      day({}, walks: const [Walk('10:00', true, WalkTag.noResult, id: 'r1', view: 'front', reason: 'Choppy video')]);
      await show(t, const WalksScreen(date: _day));
      expect(find.text('No result'), findsOneWidget);
      expect(find.textContaining('Choppy video'), findsOneWidget);
    });
  });

  group('U83: Analysis says what is not known and when the chart is thin', () {
    test('the trend pill names the usual range', () {
      final m = sampleCadence.withLive(today: '100', week: const [28, 28], average: '100',
          usual: 'Not known yet: his usual range appears after more days of walks.', usualLow: null, usualHigh: null);
      expect(trendPill(m, '100')!.$1, 'Usual range not known yet');
    });
    test('a period with one or two values says so', () {
      expect(fewDaysNote(const TrendSeries([null, 99.0, null], [], [])), 'Only 1 day in this period has a value.');
      expect(fewDaysNote(const TrendSeries([98.0, 99.0, 100.0], [], [])), isNull);
    });
  });
  // U84: see week_dots_test.dart (the dots replaced "no-alert days" and the rings, owner 18 Dec 2026)
}
