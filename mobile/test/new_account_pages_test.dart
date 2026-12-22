// docs/app-issues.md U59-U65 (owner, 7 Dec 2026, phone, a new account with nobody added and no camera:
// "全部有问题你看四个页面"). Home said "No alert today" and "Camera on", Analysis drew a flat line and empty cards,
// Notifications was blank, Profile offered two ways to add the first person, and sign-up took "1" as a phone number.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/auth_screens.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/trend_chart.dart';

import 'add_remove_person_test.dart' show people, signedIn;
import 'demo_ui_test.dart' show loadRoboto, show;

const big = Size(390, 2400);

/// A signed-in account with nobody added (and so no camera), loaded through the app's own code.
Future<void> nobody(WidgetTester t) async {
  await t.runAsync(() async {
    final data = await signedIn();
    await data.session.signOut();
    people.clear(); // the next account has no person yet
    await data.session.signIn('a@b.c', 'secret123');
    await data.load();
  });
  expect(demo.elderName, '');
}

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() {
    demo.live = false;
    live = null;
    demo.reset();
  });

  testWidgets('U59/U60: Home with nobody shows the setup steps, not "No alert" or "Camera on"', (t) async {
    await nobody(t);
    await show(t, const HomeScreen(), size: big);
    expect(find.text('No alert today'), findsNothing);
    expect(find.textContaining('Camera on'), findsNothing);
    expect(find.text('This week'), findsNothing);
    expect(find.text("Today's assessment"), findsNothing);
    expect(find.text('Add the person you look after'), findsOneWidget);
    expect(find.text('Add a camera'), findsOneWidget);
  });

  testWidgets('U59: Home with a person but no camera asks for the camera', (t) async {
    await nobody(t);
    demo.update(() => demo.elderName = 'Papa');
    await show(t, const HomeScreen(), size: big);
    expect(find.text('No alert today'), findsNothing);
    expect(find.textContaining('Camera on'), findsNothing);
    expect(find.text('Add a camera'), findsOneWidget);
  });

  testWidgets('U61/U62: Analysis with nobody says there are no walks yet, with no chart or empty cards', (t) async {
    await nobody(t);
    await show(t, const AnalysisScreen(), size: big);
    expect(find.byType(TrendChart), findsNothing);
    expect(find.text('Last 30 days'), findsNothing);
    expect(find.text('Recent days'), findsNothing);
    expect(find.text('No walks yet'), findsOneWidget);
  });

  testWidgets('U63: Notifications with nothing says so, without Mark all read', (t) async {
    await nobody(t);
    await show(t, const NotificationsScreen(), size: big);
    expect(find.text('No notifications yet'), findsOneWidget);
    expect(find.text('Mark all read'), findsNothing);
  });

  testWidgets('U64: Profile with nobody has one way to add the first person', (t) async {
    await nobody(t);
    await show(t, const ProfileScreen(), size: big);
    expect(find.text('Add the person you look after'), findsOneWidget);
    expect(find.text('More people'), findsNothing);
    expect(find.text('Add a person'), findsNothing);
  });

  test('U65: a phone number needs 7 to 15 digits; it stays optional', () {
    expect(phoneProblem('1'), isNotNull);
    expect(phoneProblem('123456'), isNotNull);
    expect(phoneProblem('12345678901234567'), isNotNull);
    expect(phoneProblem('abc1234567'), isNotNull);
    expect(phoneProblem(''), isNull);
    expect(phoneProblem('+60 12-345 6789'), isNull);
    expect(phoneProblem('(03) 1234 5678'), isNull);
    expect(signUpProblem('Lim', 'a@b.co', 'password1', phone: '1'), isNotNull);
    expect(signUpProblem('Lim', 'a@b.co', 'password1', phone: ''), isNull);
  });
}
