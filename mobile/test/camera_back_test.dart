// docs/app-issues.md U44 (found on the owner's phone, 29 Nov 2026): only "Camera off" alerts came, never one saying it
// was back. The server now sends device_online; the app shows it as calm news, with nothing to do.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  test('every server alert type has its own title and kind; back on is not a warning', () {
    expect(alertTitleKind('device_online'), ('Camera back on', AlertKind.cameraBack));
    expect(alertTitleKind('device_offline'), ('Camera off', AlertKind.camera));
    expect(alertTitleKind('sway_change').$2, AlertKind.check);
    // the day's result as plain information (owner, 30 Nov 2026)
    expect(alertTitleKind('day_result'), ('Daily walking check', AlertKind.info));
  });

  testWidgets('a daily walking check is information: nothing to do, no emergency box', (t) async {
    const a = AlertItem('day-1', 'Daily walking check', '00:05', 'no flag raised (7 walks)', AlertKind.info, 'Today');
    await show(t, const AlertDetailScreen(a), size: const Size(390, 1400));
    expect(find.textContaining('information'), findsWidgets);
    expect(find.textContaining('call 999'), findsNothing);
    expect(find.text('See the walks'), findsOneWidget);
  });

  testWidgets('a back-on alert says walks are watched again and asks for nothing', (t) async {
    const a = AlertItem('back-1', 'Camera back on', '09:12', 'Back in contact since 09:12', AlertKind.cameraBack, 'Today');
    await show(t, const AlertDetailScreen(a), size: const Size(390, 1400));
    expect(find.textContaining('watched again'), findsOneWidget);
    expect(find.text('Get the camera back'), findsNothing);
    expect(find.textContaining('call 999'), findsNothing);
  });
}
