// Swiping left/right on the main pages moves between the tabs (owner, 20 Nov 2026: "画面无法滑动左右"; chose "切换页面").
// U57 (owner, 7 Dec 2026: "主页这边把左右滑动去掉，干扰refresh"): Home itself no longer swipes.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/ui/alert_screens.dart';
import 'package:papa_go/ui/analysis_screen.dart';
import 'package:papa_go/ui/home_screen.dart';
import 'package:papa_go/ui/profile_screens.dart';
import 'package:papa_go/ui/sample_data.dart';
import 'package:papa_go/ui/shell.dart';
import 'package:papa_go/ui/tokens.dart';
import 'package:papa_go/ui/widgets.dart' show pullToRefresh;

import 'demo_ui_test.dart' show loadRoboto, show;

Finder shown(Type page) => find.byType(page).hitTestable();

Future<void> tab(WidgetTester t, IconData icon) async {
  await t.tap(find.byIcon(icon)); // the bottom bar; page titles share the words
  await t.pump();
  await t.pump(const Duration(seconds: 1));
}

Future<void> swipe(WidgetTester t, double dx) async {
  await t.flingFrom(const Offset(195, 400), Offset(dx, 0), 1500);
  await t.pump();
  await t.pump(const Duration(seconds: 1)); // pages have looping animations: no pumpAndSettle
}

void main() {
  setUpAll(loadRoboto);

  setUp(() {
    webFonts = false;
    demo.reset();
  });

  testWidgets('away from Home, swiping left goes to the next tab, swiping right back', (t) async {
    await show(t, const Shell());
    await tab(t, Icons.insights_outlined);
    expect(shown(AnalysisScreen), findsOneWidget);
    await swipe(t, -300);
    expect(shown(NotificationsScreen), findsOneWidget);
    await swipe(t, 300);
    expect(shown(AnalysisScreen), findsOneWidget);
    await swipe(t, 300);
    expect(shown(HomeScreen), findsOneWidget);
  });

  testWidgets('swiping on Home does not leave Home, either way', (t) async {
    await show(t, const Shell());
    await swipe(t, -300);
    expect(shown(HomeScreen), findsOneWidget);
    expect(shown(AnalysisScreen), findsNothing);
    await swipe(t, 300);
    expect(shown(HomeScreen), findsOneWidget);
  });

  testWidgets('the bottom bar still works, also across several tabs', (t) async {
    await show(t, const Shell());
    await t.tap(find.byIcon(Icons.person_outline_rounded)); // the bottom bar; page titles share the words
    await t.pump();
    await t.pump(const Duration(seconds: 1));
    expect(shown(ProfileScreen), findsOneWidget);
    await t.tap(find.byIcon(Icons.home_outlined));
    await t.pump();
    await t.pump(const Duration(seconds: 1));
    expect(shown(HomeScreen), findsOneWidget);
  });

  testWidgets('pulling down with a little sideways drift still refreshes', (t) async {
    // owner, 20 Nov 2026: after tab swiping came in, "刷新变得困难"
    var refreshed = 0;
    pullToRefresh = () async => refreshed++;
    addTearDown(() => pullToRefresh = null);
    await show(t, const Shell());
    final g = await t.startGesture(const Offset(195, 300));
    await g.moveBy(const Offset(22, 6)); // the thumb starts a little sideways
    await t.pump();
    for (var i = 0; i < 6; i++) {
      await g.moveBy(const Offset(2, 50));
      await t.pump(const Duration(milliseconds: 16));
    }
    await g.up();
    await t.pump();
    await t.pump(const Duration(seconds: 1));
    await t.pump(const Duration(seconds: 1));
    expect(refreshed, 1);
    expect(shown(HomeScreen), findsOneWidget);
  });

  testWidgets('a tab keeps its state while another is shown', (t) async {
    await show(t, const Shell());
    await tab(t, Icons.insights_outlined);
    final before = t.state(find.byType(AnalysisScreen));
    await swipe(t, -300);
    await swipe(t, -300);
    await swipe(t, 300);
    await swipe(t, 300);
    expect(identical(t.state(find.byType(AnalysisScreen)), before), isTrue);
  });
}
