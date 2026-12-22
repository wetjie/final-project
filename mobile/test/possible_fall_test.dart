// Owner's decision, 30 Nov 2026: the experimental fall alert ships. It is a red "check on him" alert with the walk's
// replay, it colours its day red, and it never shows the sway card (it has no sway numbers).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;
import 'live_days_test.dart' show alert;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() => demo.live = false);

  test('a possible fall is a red check-on-him alert', () {
    expect(alertTitleKind('possible_fall'), ('Possible fall', AlertKind.check));
  });

  test('a possible fall colours its day red; a simulated one does not', () {
    expect(dayKindsFrom([alert('possible_fall', '2026-11-30T02:00:00Z')]).values, [Day.check]);
    expect(dayKindsFrom([alert('possible_fall', '2026-11-30T02:00:00Z', simulated: true)]), isEmpty);
  });

  testWidgets('the fall alert page has no sway card', (t) async {
    demo.live = true;
    const a = AlertItem('f1', 'Possible fall', '10:42', 'Possible fall: the camera saw Papa lying down',
        AlertKind.check, 'Today', sway: '–', swayUsual: '–');
    await show(t, const AlertDetailScreen(a), size: const Size(390, 2400));
    expect(find.text('Sideways sway'), findsNothing);
    expect(find.textContaining('call 999'), findsOneWidget);
  });
}
