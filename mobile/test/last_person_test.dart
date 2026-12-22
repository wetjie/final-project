// docs/app-issues.md U46 (found on the owner's phone, 29 Nov 2026): after signing out on "Sway home test" and in
// again, Home showed "Corridor test". The app now opens on the person this member looked at last.
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';

import 'push_session_test.dart' show FakePush, settle;

http.Response _ok(Object data, {Map<String, Object> meta = const {}}) => http.Response(
  jsonEncode({'data': data, 'error': null, 'meta': meta}),
  200,
  headers: {'content-type': 'application/json'},
);

http.Client server() => MockClient((req) async {
  final path = req.url.path.replaceFirst('/api/v1', '');
  final m = RegExp(r'^/elderly/(e\d)(/.*)?$').firstMatch(path);
  if (m != null) {
    final id = m.group(1)!;
    return switch (m.group(2)) {
      null => _ok({'id': id, 'full_name': id == 'e1' ? 'Sway home test' : 'Corridor test', 'family_members': []}),
      // e2 has the newest walk, so without a remembered choice the app opens e2
      '/recordings' => _ok(id == 'e2'
          ? [{'id': 'r1', 'origin': 'real', 'status': 'completed', 'captured_at': '2026-11-29T10:00:00Z', 'created_at': '2026-11-29T10:00:00Z'}]
          : [], meta: {'total': id == 'e2' ? 1 : 0}),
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
    '/elderly' => _ok([
      {'id': 'e1', 'full_name': 'Sway home test'},
      {'id': 'e2', 'full_name': 'Corridor test'},
    ]),
    '/notifications' => _ok([], meta: {'total': 0, 'unread': 0}),
    '/me/settings' => _ok({'notification_enabled': true, 'language': 'en'}),
    _ => _ok({}),
  };
});

Future<LiveData> signIn(TokenStore store) async {
  demo.reset();
  final session = Session(
    GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: store, httpClient: server())),
    push: FakePush(),
  );
  final data = LiveData(session);
  await session.signIn('a@b.c', 'secret123');
  await settle();
  await data.load();
  return data;
}

void main() {
  tearDown(() => demo.live = false);

  test('with nothing remembered it opens the person with the newest walk', () async {
    final data = await signIn(MemoryTokenStore());
    expect(data.session.selected?.id, 'e2');
  });

  test('after switching, signing out and in again it opens the same person', () async {
    final store = MemoryTokenStore();
    final first = await signIn(store);
    await first.switchTo(first.session.elderly.firstWhere((e) => e.id == 'e1'));
    await first.session.signOut();
    final again = await signIn(store);
    expect(again.session.selected?.id, 'e1');
    expect(demo.elderName, 'Sway home test');
  });

  test('a remembered person no longer on the account is ignored', () async {
    final store = MemoryTokenStore();
    await store.writeKept('last_person_m1', 'gone');
    final data = await signIn(store);
    expect(data.session.selected?.id, 'e2');
  });
}
