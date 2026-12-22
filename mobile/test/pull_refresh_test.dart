// Pull-to-refresh with the owner's own flicks (touch recording on the OPPO A93, 20 Nov 2026: quick downward flicks
// of 150-200 dp in about 0.1 s; Flutter's RefreshIndicator only refreshed after about 200-250 dp on that screen).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/shell.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/widgets.dart' show pullToRefresh;

/// The Home tab on a 360 x 800 dp phone (1080 x 2400 px at 3x); returns how often a refresh started.
Future<int> flick(WidgetTester t, double dy, {int ms = 100}) async {
  webFonts = false;
  demo.reset();
  var refreshed = 0;
  pullToRefresh = () async => refreshed++;
  addTearDown(() => pullToRefresh = null);
  t.view.physicalSize = const Size(1080, 2400);
  t.view.devicePixelRatio = 3;
  addTearDown(t.view.reset);
  await t.pumpWidget(const MaterialApp(home: Scaffold(body: Shell())));
  await t.pump();
  final g = await t.startGesture(const Offset(200, 470));
  const steps = 8;
  for (var i = 0; i < steps; i++) {
    await g.moveBy(Offset(0, dy / steps));
    await t.pump(Duration(milliseconds: ms ~/ steps));
  }
  await g.up();
  for (var i = 0; i < 20; i++) {
    await t.pump(const Duration(milliseconds: 100));
  }
  return refreshed;
}

void main() {
  testWidgets('a quick 150 dp flick down refreshes', (t) async => expect(await flick(t, 150), 1));
  testWidgets('a quick 200 dp flick down refreshes', (t) async => expect(await flick(t, 200), 1));
  testWidgets('a slow long pull refreshes once', (t) async => expect(await flick(t, 292, ms: 480), 1));
  testWidgets('a small 60 dp nudge does not refresh', (t) async => expect(await flick(t, 60), 0));
  testWidgets('scrolling up does not refresh', (t) async => expect(await flick(t, -300), 0));
}
