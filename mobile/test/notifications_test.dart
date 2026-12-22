// docs/app-issues.md U6/U7/U13 (owner's phone, 22 Nov 2026): the list showed every alert in full (several sentences
// each), dates ran together under "Earlier", and the sway card showed the sample "His usual 0.12 to 0.15".
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

const longSway = 'On a walk at 22 Nov 02:12, Grandpa moved from side to side much more than in their own usual walks '
    '(experimental measure: score 18.7, their usual walks reach up to 18.7, over 60 earlier walks). Many things can '
    'cause this, such as tiredness, dizziness, pain or carrying something. Consider checking in now. This is not a '
    'diagnosis. If you ever notice sudden face drooping, arm weakness or speech difficulty, call 999 at once.';

api.AlertItem sway() => api.AlertItem.fromJson({
  'id': 's1', 'elderly_id': 'e1', 'session_id': 'x', 'alert_type': 'sway_change', 'message': longSway,
  'is_simulated': false, 'push_status': 'sent', 'is_read': false, 'created_at': '2026-11-21T18:13:35Z',
  'details': {'sway_anomaly': {'score': 18.73, 'limit': 18.71, 'at_s': 10.0, 'walks': 60}},
});

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
  });
  tearDown(() => demo.live = false);

  test('a sway alert has a short line with its real numbers', () {
    expect(alertSummary(sway()), 'Swayed more than usual on a walk (score 18.73, usual up to 18.71)');
  });

  test('other alerts show their first sentence only', () {
    final a = api.AlertItem.fromJson({
      'id': 'c1', 'elderly_id': 'e1', 'session_id': null, 'alert_type': 'device_offline',
      'message': "The camera 'Hall' has not been in contact since 22 Nov 02:07. Walks are not being monitored.",
      'is_simulated': false, 'push_status': 'sent', 'is_read': true, 'created_at': '2026-11-21T18:16:46Z',
    });
    expect(alertSummary(a), "The camera 'Hall' has not been in contact since 22 Nov 02:07.");
  });

  testWidgets('the list keeps each alert short and gives every day its own header', (t) async {
    demo.live = true;
    demo.setLive(
      days: const [], walks: const {}, metrics: const {}, home: HomeState.green, todayLabel: 'Sun 22 Nov',
      alerts: const [
        AlertItem('a', 'Check on him', '02:13', longSway, AlertKind.check, 'Today', summary: 'Swayed more than usual'),
        AlertItem('b', 'Camera off', 'Fri 20 Nov', 'Long text. More.', AlertKind.camera, 'Fri 20 Nov'),
        AlertItem('c', 'Camera off', 'Thu 19 Nov', 'Long text. More.', AlertKind.camera, 'Thu 19 Nov'),
      ],
    );
    await show(t, const NotificationsScreen(), size: const Size(390, 1600));
    expect(find.text('Swayed more than usual'), findsOneWidget);
    expect(find.textContaining('call 999'), findsNothing); // the full text only in the detail
    expect(find.text('Fri 20 Nov'), findsWidgets);
    expect(find.text('Thu 19 Nov'), findsWidgets);
    expect(find.text('Earlier'), findsNothing);
  });

  testWidgets('the detail has the full text and the real sway numbers', (t) async {
    demo.live = true;
    const a = AlertItem('a', 'Check on him', '02:13', longSway, AlertKind.check, 'Today',
        sway: '18.73', swayUsual: 'up to 18.71', swayNote: 'Experimental sway score at 10 s into the walk.');
    await show(t, const AlertDetailScreen(a), size: const Size(390, 2400));
    expect(find.textContaining('call 999'), findsWidgets);
    expect(find.text('18.73'), findsOneWidget);
    expect(find.text('18.71'), findsOneWidget); // under "His highest before" (U24)
    expect(find.text('0.12 to 0.15'), findsNothing);
  });

  // Owner, 6 Dec 2026: "太多下面最显示more，然后才加载" — the list shows the newest few, then "More" for the rest.
  testWidgets('the list shows the newest 15, then More shows 15 more', (t) async {
    demo.live = true;
    demo.setLive(
      days: const [], walks: const {}, metrics: const {}, home: HomeState.green, todayLabel: 'Sun 6 Dec',
      alerts: [
        for (var i = 0; i < 40; i++)
          AlertItem('n$i', 'Camera off', '${10 + i ~/ 4}:00', 'Alert number $i.', AlertKind.camera, 'Today',
              summary: 'Alert number $i'),
      ],
    );
    await show(t, const NotificationsScreen(), size: const Size(390, 9000));
    expect(find.text('Alert number 0'), findsOneWidget);
    expect(find.text('Alert number 14'), findsOneWidget);
    expect(find.text('Alert number 15'), findsNothing);
    await t.tap(find.text('More'));
    await t.pumpAndSettle();
    expect(find.text('Alert number 29'), findsOneWidget);
    expect(find.text('Alert number 30'), findsNothing);
    await t.tap(find.text('More'));
    await t.pumpAndSettle();
    expect(find.text('Alert number 39'), findsOneWidget);
    expect(find.text('More'), findsNothing);                 // nothing left to show
  });
}
