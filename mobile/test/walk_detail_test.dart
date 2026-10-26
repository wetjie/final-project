import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:papa_go/src/api/api_client.dart';
import 'package:papa_go/src/api/papa_go_api.dart';
import 'package:papa_go/src/api/token_store.dart';
import 'package:papa_go/src/labels.dart';
import 'package:papa_go/src/screens/walk_detail_screen.dart';
import 'package:papa_go/src/session.dart';
import 'package:papa_go/src/theme.dart';

import 'fixtures.dart';

Future<void> pumpDetail(WidgetTester tester, Map<String, dynamic> recording) async {
  final client = ApiClient(
    baseUrl: 'http://test.local/api/v1',
    tokens: MemoryTokenStore(),
    httpClient: MockClient(
      (_) async => http.Response(
        jsonEncode({'data': recording, 'error': null, 'meta': {}}),
        200,
        headers: {'content-type': 'application/json'},
      ),
    ),
  );
  await client.saveTokens({'access_token': 'a', 'refresh_token': 'r'});
  tester.view.physicalSize = const Size(1080, 6000);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    SessionScope(
      session: Session(PapaGoApi(client)),
      child: MaterialApp(
        theme: buildTheme(),
        home: const WalkDetailScreen(recordingId: 'rec-1'),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> openAllMeasurements(WidgetTester tester) async {
  await tester.tap(find.textContaining('Show all'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('side-view walk: outcome, key numbers, labels, server disclaimer; no 999 box without a flag', (
    tester,
  ) async {
    await pumpDetail(tester, recordingJson());
    expect(find.text('No flag raised'), findsOneWidget);
    expect(find.textContaining('does not mean the walk is normal'), findsOneWidget);
    expect(find.text('Test disclaimer from the server.'), findsOneWidget);
    expect(find.text(fastAdvice), findsNothing);
    expect(find.text(frontViewNote), findsNothing);
    expect(find.text('Simulated'), findsNothing);
    expect(find.text('101 steps/min'), findsOneWidget); // cadence key row
    await openAllMeasurements(tester);
    expect(find.text('Measured'), findsWidgets);
    expect(find.text('Estimated'), findsOneWidget);
    expect(find.text('Not available'), findsOneWidget);
    expect(find.text('assumes the height entered in the profile'), findsOneWidget);
    expect(find.textContaining(RegExp(r'^Normal', caseSensitive: false)), findsNothing);
  });

  testWidgets('flagged front-view simulated walk: front note, simulated tag and the 999 advice', (tester) async {
    await pumpDetail(tester, recordingJson(view: 'front', origin: 'simulated', outcome: 'flagged'));
    expect(find.text('Flagged for a closer look'), findsOneWidget);
    expect(find.text(frontViewNote), findsOneWidget);
    expect(find.text('Simulated'), findsOneWidget);
    expect(find.text(fastAdvice), findsOneWidget);
    await openAllMeasurements(tester);
    expect(find.textContaining('front view: experimental event detector'), findsOneWidget); // engine note kept
  });

  testWidgets('unusable video shows the quality reasons and no assessment', (tester) async {
    await pumpDetail(tester, recordingJson(qualityPassed: false));
    expect(find.text('Video not usable'), findsOneWidget);
    expect(find.text('The video is too dark.'), findsOneWidget);
    expect(find.text('About this result'), findsNothing);
    expect(find.text('No measurements or assessment were made from this walk.'), findsOneWidget);
  });
}
