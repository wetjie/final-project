// docs/app-issues.md U47 (owner, 29 Nov 2026): a person could be added only while creating the account and never
// removed. Profile now adds a person, and Edit removes one: the server unlinks only you while other family members
// look after them, and deletes everything when you were the last.
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto;
import 'push_session_test.dart' show FakePush, settle;

http.Response _ok(Object data, {int status = 200, Map<String, Object> meta = const {}}) => http.Response(
  jsonEncode({'data': data, 'error': null, 'meta': meta}),
  status,
  headers: {'content-type': 'application/json'},
);

final people = <Map<String, Object>>[];
final calls = <String>[];

http.Client server() => MockClient((req) async {
  final path = req.url.path.replaceFirst('/api/v1', '');
  calls.add('${req.method} $path');
  if (path == '/elderly' && req.method == 'POST') {
    final body = jsonDecode(req.body) as Map<String, dynamic>;
    final e = <String, Object>{'id': 'e${people.length + 1}', 'full_name': body['full_name'] as String, 'age': ?body['age']};
    people.add(e);
    return _ok(e, status: 201);
  }
  if (path == '/elderly') return _ok(people);
  final m = RegExp(r'^/elderly/(e\d)(/.*)?$').firstMatch(path);
  if (m != null) {
    final id = m.group(1)!;
    if (req.method == 'DELETE' && m.group(2) == null) {
      people.removeWhere((e) => e['id'] == id);
      return _ok({'deleted': id, 'scope': 'everything'});
    }
    return switch (m.group(2)) {
      null => _ok({...people.firstWhere((e) => e['id'] == id), 'family_members': []}),
      '/recordings' => _ok([], meta: {'total': 0}),
      '/devices' => _ok([]),
      '/baseline' => _ok({'view': 'front', 'simulated': false, 'alert_metric': 'cadence', 'metrics': [], 'note': ''}),
      '/day-assessments' => _ok({'today': [], 'days': []}),
      '/trends' => _ok({'metric': 'cadence', 'unit': null, 'days': 90, 'points': [], 'daily': []}),
      _ => _ok({}),
    };
  }
  return switch (path) {
    '/auth/login' => _ok({
      'family_member': {'id': 'm1', 'email': 'a@b.c', 'full_name': 'A', 'phone_number': null, 'relationship': null},
      'tokens': {'access_token': 'acc', 'refresh_token': 'ref'},
    }),
    '/notifications' => _ok([], meta: {'total': 0, 'unread': 0}),
    '/me/settings' => _ok({'notification_enabled': true, 'language': 'en'}),
    _ => _ok({}),
  };
});

Future<LiveData> signedIn() async {
  demo.reset();
  people
    ..clear()
    ..add({'id': 'e1', 'full_name': 'Papa', 'age': 78});
  calls.clear();
  final session = Session(
    GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server())),
    push: FakePush(),
  );
  final data = LiveData(session);
  live = data;
  await session.signIn('a@b.c', 'secret123');
  await settle();
  await data.load();
  return data;
}

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() {
    demo.live = false;
    live = null;
  });

  test('adding a person saves them and shows them', () async {
    final data = await signedIn();
    await data.addPerson(name: 'Mama', age: 75);
    expect(calls, contains('POST /elderly'));
    expect(data.session.selected?.fullName, 'Mama');
    expect(demo.elderName, 'Mama');
    expect(data.others.map((e) => e.fullName), ['Papa']);
  });

  test('removing the only person leaves nobody shown', () async {
    final data = await signedIn();
    await data.removePerson();
    expect(calls, contains('DELETE /elderly/e1'));
    expect(data.session.elderly, isEmpty);
    expect(demo.elderName, '');
  });

  test('removing one of two shows the other', () async {
    final data = await signedIn();
    await data.addPerson(name: 'Mama');
    await data.removePerson(); // Mama is shown
    expect(data.session.selected?.fullName, 'Papa');
    expect(demo.elderName, 'Papa');
  });

  testWidgets('Edit says what removing does before it happens', (t) async {
    await t.runAsync(signedIn);
    t.view.physicalSize = const Size(390, 2000);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    await t.pumpWidget(const MaterialApp(home: EditElderScreen()));
    await t.pumpAndSettle();
    await t.tap(find.text('Remove from my family'));
    await t.pumpAndSettle();
    expect(find.textContaining('only you are removed'), findsOneWidget);
    expect(find.textContaining('cannot be undone'), findsOneWidget);
    await t.tap(find.text('Cancel'));
    await t.pumpAndSettle();
    expect(calls.where((c) => c.startsWith('DELETE')), isEmpty);
  });

  testWidgets('Profile offers adding a person', (t) async {
    await t.runAsync(signedIn);
    t.view.physicalSize = const Size(390, 2000);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    await t.pumpWidget(const MaterialApp(home: Scaffold(body: ProfileScreen())));
    await t.pump();
    await t.tap(find.text('Add a person'));
    await t.pumpAndSettle();
    expect(find.text('Add a person'), findsWidgets);
    expect(find.text('Remove from my family'), findsNothing);
  });
}
