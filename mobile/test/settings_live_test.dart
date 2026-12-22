// docs/app-issues.md U48 and U41 (29 Nov 2026, owner's phone): only "Alerts on this phone" reached the server; the
// switches for each kind of alert changed nothing, and the texts said "No contact for 1 hour" and "Videos are deleted
// after analysis" whatever the server did.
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

class Server {
  final puts = <Map<String, dynamic>>[];
  bool failPut = false;
  Map<String, Object> settings = {
    'notification_enabled': true,
    'language': 'en',
    'alert_sway': true,
    'alert_walking': false,
    'alert_camera': true,
    'camera_offline_after_s': 180,
    'recording_retention_hours': 168,
  };

  late final http.Client client = MockClient((req) async {
    final path = req.url.path.replaceFirst('/api/v1', '');
    if (path == '/me/settings' && req.method == 'PUT') {
      if (failPut) return http.Response('{"data":null,"error":{"code":"x","message":"x"}}', 500);
      final body = jsonDecode(req.body) as Map<String, dynamic>;
      puts.add(body);
      settings = {...settings, ...body.cast<String, Object>()};
      return _ok(settings);
    }
    return switch (path) {
      '/auth/login' => _ok({
        'family_member': {'id': 'm1', 'email': 'a@b.c', 'full_name': 'A', 'phone_number': null, 'relationship': null},
        'tokens': {'access_token': 'acc', 'refresh_token': 'ref'},
      }),
      '/elderly' => _ok([
        {'id': 'e1', 'full_name': 'Papa'},
      ]),
      '/elderly/e1' => _ok({'id': 'e1', 'full_name': 'Papa', 'family_members': []}),
      '/elderly/e1/recordings' => _ok([], meta: {'total': 0}),
      '/notifications' => _ok([], meta: {'total': 0, 'unread': 0}),
      '/elderly/e1/devices' => _ok([]),
      '/elderly/e1/baseline' => _ok({
        'view': 'front',
        'simulated': false,
        'alert_metric': 'cadence',
        'metrics': [],
        'note': '',
      }),
      '/me/settings' => _ok(settings),
      '/elderly/e1/day-assessments' => _ok({'today': [], 'days': []}),
      '/elderly/e1/trends' => _ok({'metric': 'cadence', 'unit': null, 'days': 90, 'points': [], 'daily': []}),
      _ => _ok({}),
    };
  });
}

void main() {
  late Server server;
  late LiveData data;

  setUp(() async {
    demo.reset();
    server = Server();
    final session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)),
      push: FakePush(),
    );
    data = LiveData(session);
    await session.signIn('a@b.c', 'secret123');
    await settle();
    await data.load();
  });
  tearDown(() => demo.live = false);

  test("the switches show the server's settings", () {
    expect(demo.toggles['push'], isTrue);
    expect(demo.toggles['red'], isTrue);
    expect(demo.toggles['yellow'], isFalse);
    expect(demo.toggles['grey'], isTrue);
  });

  test('each switch is saved on the server', () async {
    demo.toggle('grey', false);
    demo.toggle('yellow', true);
    demo.toggle('red', false);
    await settle();
    expect(server.puts, [
      {'alert_camera': false},
      {'alert_walking': true},
      {'alert_sway': false},
    ]);
  });

  test('a switch the server did not save goes back', () async {
    server.failPut = true;
    demo.toggle('grey', false);
    await settle();
    expect(demo.toggles['grey'], isTrue);
  });

  test("the texts say what the server really does", () {
    expect(demo.cameraOffAfterText, 'No contact for 3 minutes');
    expect(demo.retentionText, 'Kept for 7 days, then deleted');
  });
}
