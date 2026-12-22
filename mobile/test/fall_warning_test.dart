// docs/app-issues.md U89 (owner, 20 Dec 2026: "跌倒通知app开着的时候还会通知吗" → "加上警告"): Android shows no
// notification while the app is in front, so a possible fall pushed then opens a red window over any page, with sound
// and vibration. Other alerts stay quiet: they only reload the screens, as before.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/push.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/fall_warning.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/shell.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;
import 'push_session_test.dart' show FakePush, FakeServer;

const fall = PushMessage(id: 'n1', alertType: 'possible_fall', text: 'Possible fall: check on Papa now.');
const listed = AlertItem('n1', 'Possible fall', '2:20 am', 'Full text of the alert', AlertKind.check, 'Today', fall: true);

class QuietLive extends LiveData {
  QuietLive(super.session);
  List<AlertItem> afterLoad = const [];

  @override
  Future<void> load() async => fill(afterLoad);
}

void fill(List<AlertItem> alerts) => demo.setLive(
  days: const [], walks: const {}, alerts: alerts, metrics: const {}, home: HomeState.green, todayLabel: 'Sun 20 Dec');

void main() {
  late FakePush push;
  late Session session;
  late QuietLive data;
  final played = <String>[];

  setUpAll(loadRoboto);

  setUp(() {
    webFonts = false;
    demo.reset();
    played.clear();
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(alertChannel, (c) async => played.add(c.method));
    push = FakePush();
    session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: FakeServer().client)),
      push: push,
    );
    live = data = QuietLive(session);
  });
  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(alertChannel, null);
    demo.live = false;
    live = null;
  });

  Future<void> wait(WidgetTester t) async {
    for (var i = 0; i < 5; i++) {
      await t.pump(const Duration(milliseconds: 200)); // pages have looping animations: no pumpAndSettle
    }
  }

  Future<void> openApp(WidgetTester t, {bool signedIn = true}) async {
    if (signedIn) await t.runAsync(() => session.signIn('a@b.c', 'secret123'));
    fill(const []);
    await show(t, const Shell());
    await wait(t);
  }

  final window = find.byType(FallWarning);

  testWidgets('a possible fall opens the red window, with sound', (t) async {
    await openApp(t);
    push.incoming.add(fall);
    await wait(t);
    expect(window, findsOneWidget);
    expect(find.descendant(of: window, matching: find.text('Possible fall')), findsOneWidget);
    expect(find.text('Possible fall: check on Papa now.'), findsOneWidget);
    expect(played, ['play']);
    expect(t.takeException(), isNull);
  });

  testWidgets('it also comes over a page opened from a tab', (t) async {
    await openApp(t);
    t.state<NavigatorState>(find.byType(Navigator)).push(
        MaterialPageRoute<void>(builder: (_) => const Scaffold(body: Text('a deeper page'))));
    await wait(t);
    push.incoming.add(fall);
    await wait(t);
    expect(window.hitTestable(), findsOneWidget);
  });

  testWidgets('other alerts open no window and make no sound', (t) async {
    await openApp(t);
    for (final type in ['sway_change', 'gait_change', 'fall_video_ready', 'device_offline', 'day_result']) {
      push.incoming.add(PushMessage(id: type, alertType: type, text: 'x'));
      await wait(t);
    }
    expect(window, findsNothing);
    expect(played, isEmpty);
  });

  testWidgets('nothing while signed out', (t) async {
    await openApp(t, signedIn: false);
    push.incoming.add(fall);
    await wait(t);
    expect(window, findsNothing);
    expect(played, isEmpty);
  });

  testWidgets('"Open alert" shows that alert', (t) async {
    await openApp(t);
    data.afterLoad = const [listed];
    push.incoming.add(fall);
    await wait(t);
    await t.tap(find.text('Open alert'));
    await wait(t);
    expect(window, findsNothing);
    expect(find.byType(AlertDetailScreen), findsOneWidget);
    expect(find.text('Full text of the alert'), findsOneWidget);
  });

  testWidgets('"Open alert" waits for an alert still being fetched', (t) async {
    await openApp(t);
    push.incoming.add(fall);
    await wait(t);
    await t.tap(find.text('Open alert'));
    await wait(t);
    expect(find.byType(AlertDetailScreen), findsNothing);
    fill(const [listed]); // the server's answer
    await wait(t);
    expect(find.byType(AlertDetailScreen), findsOneWidget);
  });

  testWidgets('an alert that cannot be fetched opens the Notifications tab', (t) async {
    await openApp(t);
    push.incoming.add(fall);
    await wait(t);
    await t.tap(find.text('Open alert'));
    await t.pump(const Duration(seconds: 7));
    await wait(t);
    expect(window, findsNothing);
    expect(find.byType(NotificationsScreen).hitTestable(), findsOneWidget);
  });

  testWidgets('a tap beside the window does not close it; "Close" does', (t) async {
    await openApp(t);
    push.incoming.add(fall);
    await wait(t);
    await t.tapAt(const Offset(10, 10));
    await wait(t);
    expect(window, findsOneWidget);
    await t.tap(find.text('Close'));
    await wait(t);
    expect(window, findsNothing);
  });

  testWidgets('a second fall sounds again and shows in the same window', (t) async {
    await openApp(t);
    push.incoming.add(fall);
    await wait(t);
    push.incoming.add(const PushMessage(id: 'n2', alertType: 'possible_fall', text: 'Second fall'));
    await wait(t);
    expect(window, findsOneWidget);
    expect(find.text('Second fall'), findsOneWidget);
    expect(played, ['play', 'play']);
    await t.tap(find.text('Close'));
    await wait(t);
    expect(window, findsNothing);
  });

  test('the phone side answers the same channel and may vibrate', () {
    final activity = File('android/app/src/main/kotlin/com/gaitsafe/app/MainActivity.kt').readAsStringSync();
    expect(activity, contains('"${alertChannel.name}"'));
    expect(activity, contains('"play"'));
    final manifest = File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
    expect(manifest, contains('android.permission.VIBRATE'));
  });
}
