// Against a running backend, skipped otherwise:
//   LIVE_API=http://localhost:5000/api/v1 LIVE_EMAIL=... LIVE_PASSWORD=... LIVE_PERSON=... flutter test test/live_smoke_test.dart
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/analysis_screen.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

void main() {
  final env = Platform.environment;
  final url = env['LIVE_API'];

  testWidgets('the app shows what the server returns', (t) async {
    HttpOverrides.global = null;
    webFonts = false;
    await t.runAsync(() async {
      final font = File('${env['FLUTTER_ROOT'] ?? ''}/bin/cache/artifacts/material_fonts/Roboto-Regular.ttf');
      final bytes = await font.readAsBytes();
      await (FontLoader('Roboto')..addFont(Future.value(ByteData.sublistView(bytes)))).load();
    });
    t.view.physicalSize = const Size(390, 2000);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    final session = Session(GaitSafeApi(ApiClient(baseUrl: url!, tokens: MemoryTokenStore())));
    live = LiveData(session);
    await t.runAsync(() async {
      await session.signIn(env['LIVE_EMAIL']!, env['LIVE_PASSWORD']!);
      session.select(session.elderly.firstWhere((e) => e.fullName.startsWith(env['LIVE_PERSON']!)).id);
      await live!.load();
    });

    stdout.writeln('person ${demo.elderName}, today ${demo.todayLabel}, home ${demo.home}, unread ${demo.unread}');
    stdout.writeln('days ${[for (final d in demo.days.take(5)) '${d.date}:${d.summary}']}');
    stdout.writeln('alerts ${[for (final a in demo.alerts) '${a.title}/${a.group}']}');
    for (final m in walkMetrics) {
      stdout.writeln('${m.name}: today ${m.today}, average ${m.average}, usual ${m.usual}');
    }
    final walks = demo.walksOn('Sun 1 Nov');
    stdout.writeln('walks 1 Nov ${walks.length}, first ${walks.isEmpty ? '' : '${walks.first.time} ${walks.first.strides}'}');
    expect(demo.days, hasLength(30));
    expect(walks, isNotEmpty);
    expect(walkMetrics.any((m) => m.name == 'Left / right'), isFalse);

    demo.selectDay('Sun 1 Nov');
    stdout.writeln('home day ${demo.homeDay}: ${demo.homeResult}, cadence ${cadence.today}, variability ${variability.today}, walks ${demo.walksOn(demo.homeDay).length}');
    expect(cadence.today, isNot('–'));
    final values = await t.runAsync(() => demo.loadWalk!(walks.first.id!));
    stdout.writeln('walk values $values');
    demo.loadWalk = (_) async => values!;

    for (final page in <Widget>[
      const HomeScreen(),
      const AnalysisScreen(),
      const NotificationsScreen(),
      const ProfileScreen(),
      WalksScreen(date: 'Sun 1 Nov'),
      if (walks.isNotEmpty) WalkDetailScreen(walks.first, date: 'Sun 1 Nov'),
    ]) {
      await t.pumpWidget(MaterialApp(home: Scaffold(body: page)));
      await t.pump();
      await t.pump(const Duration(milliseconds: 50));
      expect(t.takeException(), isNull, reason: page.runtimeType.toString());
    }
    await t.pumpWidget(const MaterialApp(home: Scaffold(body: AnalysisScreen())));
    await t.pump();
    for (final range in ['Month', 'Year', 'Week']) {
      await t.tap(find.text(range));
      await t.pump(const Duration(milliseconds: 300));
      expect(t.takeException(), isNull, reason: range);
      stdout.writeln('range $range: ${find.textContaining('average').evaluate().length} average line');
    }
    await t.pumpWidget(MaterialApp(home: Scaffold(body: WalkDetailScreen(walks.first, date: 'Sun 1 Nov'))));
    await t.pump();
    await t.pump(const Duration(milliseconds: 50));
    final text = find.byType(Text).evaluate().map((e) => (e.widget as Text).data ?? '').join(' | ');
    stdout.writeln('walk detail: $text');
  }, skip: url == null);
}
