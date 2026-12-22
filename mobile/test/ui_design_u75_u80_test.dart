// UI design issues U75, U76, U78, U79 and U80 (docs/app-issues.md, recorded 18 Dec 2026 from the owner's phone
// screenshots of 14 Dec; owner: "Fix those 5").
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;
import 'live_days_test.dart' show alert;

const _fall = AlertItem('f1', 'Possible fall', '18:32', 'Possible fall: the camera saw Papa lying down',
    AlertKind.check, 'Today', sway: '–', swayUsual: '–', fall: true, sessionId: 's1');
const _sway = AlertItem('s1', 'Check on him', '18:40', 'He swayed more than usual', AlertKind.check, 'Today');

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() {
    demo.live = false;
    demo.elderGender = 'Male';
    demo.checked.clear();
  });

  group('U75: the day card says why the day is red', () {
    test('a day red from a possible fall says "Possible fall", not "Check on him"', () {
      expect(assessmentPill(HomeState.green, isToday: false, day: Day.check, red: {RedBy.fall}).$1, 'Possible fall');
      expect(assessmentPill(HomeState.red, isToday: true, red: {RedBy.fall}).$1, 'Possible fall');
    });
    test('a day red from a sway alert says "Big sway"', () {
      expect(assessmentPill(HomeState.green, isToday: false, day: Day.check, red: {RedBy.sway}).$1, 'Big sway');
    });
    test('a fall outranks a sway on the same day', () {
      expect(assessmentPill(HomeState.red, isToday: true, red: {RedBy.fall, RedBy.sway}).$1, 'Possible fall');
    });
  });

  group('U76: "Checked" is not green (green means nothing flagged)', () {
    test('the day card of a checked red day is grey', () {
      final (label, ink, tint) = assessmentPill(HomeState.red, isToday: true, checked: true);
      expect((label, ink, tint), ('Checked', C.greyInk, C.greyTint));
    });
    test('a checked fall walk is grey in the walk list', () {
      demo.checked.add('f1');
      final (label, ink, tint) = walkTag(const Walk('18:32', true, WalkTag.fall, alert: 'f1'));
      expect((label, ink, tint), ('Checked', C.greyInk, C.greyTint));
    });
  });

  group('U78: a fall alert gives fall advice, not the stroke FAST line', () {
    testWidgets('fall alert', (t) async {
      await show(t, const AlertDetailScreen(_fall), size: const Size(390, 2400));
      expect(find.textContaining('Face drooping'), findsNothing);
      expect(find.textContaining('can get up'), findsOneWidget);
      expect(find.textContaining('call 999'), findsOneWidget);
    });
    testWidgets('a sway alert keeps the FAST line', (t) async {
      await show(t, const AlertDetailScreen(_sway), size: const Size(390, 2400));
      expect(find.textContaining('Face drooping'), findsOneWidget);
    });
  });

  group('U79: words follow the elder\'s gender everywhere', () {
    testWidgets('the fall alert of a woman says "she" and "her"', (t) async {
      demo.live = true;
      demo.elderGender = 'Female';
      await show(t, const AlertDetailScreen(_fall), size: const Size(390, 2400));
      expect(find.textContaining('whether she is all right'), findsOneWidget);
      expect(find.textContaining(RegExp(r'\b(he|him|his)\b')), findsNothing);
    });
  });

  group('U80: one item per fall in Notifications', () {
    test('"Fall video ready" of a fall alert in the list is folded into it', () {
      final live = alert('possible_fall', '2026-12-13T10:32:00Z');
      final video = alert('fall_video_ready', '2026-12-13T10:33:00Z', details: {'live_alert': live.id});
      expect(visibleInbox([video, live]).map((a) => a.alertType), ['possible_fall']);
    });
    test('a "Fall video ready" whose fall alert is not in the list stays', () {
      final video = alert('fall_video_ready', '2026-12-13T10:33:00Z', details: {'live_alert': 'gone'});
      expect(visibleInbox([video]).map((a) => a.alertType), ['fall_video_ready']);
    });
  });
}
