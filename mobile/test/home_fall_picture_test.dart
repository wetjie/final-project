// Owner, 6 Dec 2026: the red fall alert on Home showed the placeholder drawing (empty corridor, "10:42"), not a real
// picture. With real data Home shows the alert's own picture when it has one, and never the placeholder.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/ui/home_screen.dart';
import 'package:papa_go/ui/sample_data.dart';
import 'package:papa_go/ui/snapshot.dart';
import 'package:papa_go/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() {
    demo.live = false;
    demo.banner = null;
    demo.home = HomeState.green;
  });

  testWidgets('real fall alert without a picture: no placeholder drawing on Home', (t) async {
    demo.live = true;
    demo.home = HomeState.red;
    demo.banner = const AlertItem('n1', 'Possible fall', '02:36', 'Possible fall', AlertKind.check, 'Today',
        sway: '–', swayUsual: '–');
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(find.text('Check on him'), findsWidgets);
    expect(find.byType(Snapshot), findsNothing);
  });

  testWidgets('sample data keeps its drawing', (t) async {
    demo.home = HomeState.red;
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    expect(find.byType(Snapshot), findsOneWidget);
  });
}
