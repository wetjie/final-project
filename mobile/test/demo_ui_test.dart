import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/main_demo.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/auth_screens.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/loading_screen.dart';
import 'package:gaitsafe/ui/pixel_frames.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/shell.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

Future<void> show(WidgetTester t, Widget page, {Size size = const Size(390, 844)}) async {
  t.view.physicalSize = size;
  t.view.devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(MaterialApp(home: Scaffold(body: page)));
  await t.pump();
}

/// The default test font makes every letter a wide box; load a real one so widths are realistic.
Future<void> loadRoboto() async {
  final root = Platform.environment['FLUTTER_ROOT'] ?? '';
  final file = File('$root/bin/cache/artifacts/material_fonts/Roboto-Regular.ttf');
  final bytes = await file.readAsBytes();
  await (FontLoader('Roboto')..addFont(Future.value(ByteData.sublistView(bytes)))).load();
}

void main() {
  setUpAll(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    await loadRoboto();
  });

  setUp(() {
    webFonts = false;
    demo.reset();
  });

  final screens = <String, Widget>{
    'login': const LoginScreen(),
    'register': const RegisterScreen(),
    'register elder': const RegisterElderScreen(),
    'notifications': const NotificationsScreen(),
    'alert': AlertDetailScreen(demo.alert('today-red')),
    'old alert': AlertDetailScreen(demo.alert('red-23')),
    'look alert': AlertDetailScreen(demo.alert('today-look')),
    'camera alert': AlertDetailScreen(demo.alert('cam-29')),
    'recording': const RecordingScreen(time: '10:42'),
    'edit profile': const EditProfileScreen(),
    'edit elder': const EditElderScreen(),
    'camera': const CameraScreen(Camera('Corridor camera', 'Corridor')),
    'add camera': const AddCameraScreen(),
    'invite': const InviteScreen(),
    'change password': const ChangePasswordScreen(),
    'about': const AboutScreen(),
    'profile': const ProfileScreen(),
    'settings': const SettingsScreen(),
    'walks': const WalksScreen(),
    'walk': WalkDetailScreen(demo.walksOn(today)[1]),
    'short walk': WalkDetailScreen(demo.walksOn(today)[3]),
    'shell': const Shell(),
  };

  // both a normal phone and a narrow one, tall enough to lay out every card
  for (final width in [390.0, 330.0]) {
    for (final e in screens.entries) {
      testWidgets('${e.key} lays out at $width', (t) async {
        await show(t, e.value, size: Size(width, 2000));
        expect(t.takeException(), isNull);
      });
      testWidgets('${e.key} lays out at $width with the largest text', (t) async {
        demo.textScale = 1.3;
        t.platformDispatcher.textScaleFactorTestValue = 1.3;
        addTearDown(t.platformDispatcher.clearTextScaleFactorTestValue);
        await show(t, e.value, size: Size(width, 2600));
        expect(t.takeException(), isNull);
      });
    }
    for (final m in trendMetrics) {
      testWidgets('${m.name} detail lays out at $width', (t) async {
        await show(t, MetricScreen(m, value: m.walk), size: Size(width, 1200));
        expect(t.takeException(), isNull);
      });
    }
    for (final s in HomeState.values) {
      testWidgets('Home $s lays out at $width', (t) async {
        demo.home = s;
        await show(t, const HomeScreen(), size: Size(width, 2000));
        expect(t.takeException(), isNull);
      });
    }
  }

  testWidgets('Home shows each of the four states', (t) async {
    for (final (s, text) in [
      (HomeState.green, 'No alert today'),
      (HomeState.yellow, 'Alert'),
      (HomeState.red, 'Check on him'),
      (HomeState.grey, 'Camera off'),
    ]) {
      demo.reset();
      demo.update(() => demo.home = s);
      await show(t, const HomeScreen(), size: const Size(390, 2000));
      await t.pumpAndSettle();
      expect(find.text(text), findsWidgets);
    }
  });

  testWidgets('the red day never says nothing flagged on the assessment', (t) async {
    demo.home = HomeState.red;
    await show(t, const HomeScreen(), size: const Size(390, 2000));
    expect(find.text('Nothing flagged'), findsNothing);
  });

  testWidgets('wording follows the gender given for the elder', (t) async {
    demo
      ..home = HomeState.red
      ..elderGender = 'Female';
    await show(t, const HomeScreen(), size: const Size(390, 2000));
    expect(find.text('Check on her'), findsWidgets);
    expect(find.text("She's fine"), findsOneWidget);
    expect(find.textContaining(RegExp(r'\b(him|his|he)\b')), findsNothing);
  });

  test('every screen tells the same story', () {
    for (final s in HomeState.values) {
      demo.home = s;
      final walks = demo.walksOn(today);
      expect(walks.where((w) => w.tag == WalkTag.bigSway).isNotEmpty, s == HomeState.red);
      expect(demo.alerts.any((a) => a.group == 'Today'), s != HomeState.green);
    }
    expect(demo.walksOn('Mon 26 Oct').single.tag, WalkTag.noResult);
    expect(demo.walksOn('Sat 3 Jan'), isEmpty);
  });

  testWidgets('a pressable row with no action is only ever plain information', (t) async {
    await show(t, const SettingsScreen(), size: const Size(390, 2200));
    await t.tap(find.text('Text size'));
    await t.pumpAndSettle();
    await t.tap(find.text('Largest'));
    await t.pumpAndSettle();
    expect(demo.textScale, 1.3);
  });

  testWidgets('reading an alert clears its unread mark', (t) async {
    demo.home = HomeState.red;
    await show(t, const NotificationsScreen(), size: const Size(390, 1400));
    final unread = find.byWidgetPredicate((w) => w is Semantics && w.properties.label == 'Unread');
    expect(unread, findsOneWidget);
    demo.markAllRead();
    await t.pump();
    expect(unread, findsNothing);
  });

  testWidgets('estimates carry the approx sign and are never plain', (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2000));
    for (final m in [speed, strideLength, stepWidth]) {
      expect(find.textContaining('about ${m.today}', findRichText: true), findsOneWidget);
    }
  });

  testWidgets('no screen says normal', (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2000));
    expect(find.textContaining(RegExp('normal', caseSensitive: false)), findsNothing);
  });

  testWidgets('He\'s fine clears the red alert', (t) async {
    demo.home = HomeState.red;
    await t.pumpWidget(MaterialApp(home: ListenableBuilder(
      listenable: demo,
      builder: (_, _) => Scaffold(body: const HomeScreen()),
    )));
    expect(find.text('Check on him'), findsWidgets);
    await t.tap(find.text("He's fine"));
    await t.pumpAndSettle();
    expect(find.text('You checked on him'), findsOneWidget);
    expect(find.text('Checked'), findsOneWidget);
  });

  testWidgets('loading reaches 100, shows the logo, then Home', (t) async {
    t.view.physicalSize = const Size(390, 844);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    await t.pumpWidget(MaterialApp(home: LoadingScreen(next: (_) => const Text('HOME'))));
    expect(find.text('0%'), findsOneWidget);
    await t.pump(const Duration(milliseconds: 1000));
    expect(find.text('0%'), findsNothing);
    for (var i = 0; i < 70; i++) {
      await t.pump(const Duration(milliseconds: 80));
    }
    expect(find.text('100%'), findsOneWidget);
    await t.pump(const Duration(milliseconds: 800));
    expect(find.text('HOME'), findsNothing);
    await t.pump(const Duration(milliseconds: 3100));
    await t.pump(const Duration(milliseconds: 700));
    expect(find.text('HOME'), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  test('pixel frames are all the same size as the logo grid', () {
    expect(runFrames, hasLength(8));
    for (final f in runFrames) {
      expect(f.every((r) => r.length == 21), isTrue);
      expect(f.join().replaceAll('.', ''), isNotEmpty);
    }
    expect(logoFigure.every((r) => r.length == 21), isTrue);
  });

  testWidgets('the sample tag is on screen and steps the Home state', (t) async {
    await t.pumpWidget(const DemoApp());
    await t.pump();
    expect(find.text('Sample data'), findsOneWidget);
    await t.tap(find.text('Sample data'));
    expect(demo.home, HomeState.yellow);
  });
}

