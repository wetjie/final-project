// Push notifications in the session (docs/m8-protocol.md, "Push"): a fake push service and a fake server, so no
// Firebase and no network are involved.
import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/push.dart';
import 'package:gaitsafe/src/session.dart';

http.Response envelope(Object? data, {int status = 200}) => http.Response(
  jsonEncode({
    'data': data,
    'error': status >= 400 ? {'code': 'server_error', 'message': 'x'} : null,
    'meta': {'request_id': 'r', 'timestamp': '2026-11-15T00:00:00Z'},
  }),
  status,
  headers: {'content-type': 'application/json'},
);

class FakePush implements PushService {
  FakePush({this.token = 'phone-token'});
  final String? token;
  int disabled = 0;
  final refresh = StreamController<String>.broadcast();
  final incoming = StreamController<PushMessage>.broadcast();
  final taps = StreamController<void>.broadcast();

  @override
  String get platform => 'android';

  @override
  Future<String?> enable() async => token;

  @override
  Future<void> disable() async => disabled++;

  @override
  Stream<String> get tokenRefresh => refresh.stream;

  @override
  Stream<PushMessage> get received => incoming.stream;

  @override
  Stream<void> get opened => taps.stream;
}

/// A server that signs anyone in and records every request.
class FakeServer {
  final calls = <String>[];
  final bodies = <String, Map<String, dynamic>>{};
  int pushStatus = 200;

  late final http.Client client = MockClient((req) async {
    final path = req.url.path.replaceFirst('/api/v1', '');
    calls.add('${req.method} $path');
    if (req.body.isNotEmpty) bodies['${req.method} $path'] = jsonDecode(req.body) as Map<String, dynamic>;
    switch (path) {
      case '/auth/login':
        return envelope({
          'family_member': {'id': 'm1', 'email': 'a@b.c', 'full_name': 'A', 'phone_number': null, 'relationship': null},
          'tokens': {'access_token': 'acc', 'refresh_token': 'ref'},
        });
      case '/elderly':
        return envelope([]);
      case '/me/push-token':
        return envelope({'registered': true}, status: pushStatus);
      default:
        return envelope({});
    }
  });
}

Future<void> settle() => Future<void>.delayed(Duration.zero);

void main() {
  late FakeServer server;
  late FakePush push;
  late Session session;

  setUp(() {
    server = FakeServer();
    push = FakePush();
    session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)),
      push: push,
    );
  });

  test('signing in registers this phone for push', () async {
    await session.signIn('a@b.c', 'secret123');
    await settle();
    expect(server.calls, contains('POST /me/push-token'));
    expect(server.bodies['POST /me/push-token'], {'token': 'phone-token', 'platform': 'android'});
  });

  test('signing out removes the phone from the server, then from Firebase, then signs out', () async {
    await session.signIn('a@b.c', 'secret123');
    await settle();
    await session.signOut();
    final i = server.calls.indexOf('DELETE /me/push-token');
    expect(i, greaterThan(-1));
    expect(server.bodies['DELETE /me/push-token'], {'token': 'phone-token'});
    expect(server.calls.indexOf('POST /auth/logout'), greaterThan(i));
    expect(push.disabled, 1);
    expect(session.state, SessionState.signedOut);
  });

  test('push refused or failing never blocks signing in', () async {
    push = FakePush(token: null);
    server.pushStatus = 503;
    session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)),
      push: push,
    );
    await session.signIn('a@b.c', 'secret123');
    await settle();
    expect(session.state, SessionState.signedIn);
    expect(server.calls, isNot(contains('POST /me/push-token')));       // no permission: nothing registered

    session = Session(                                                   // permission given, server answers 503
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)),
      push: FakePush(),
    );
    await session.signIn('a@b.c', 'secret123');
    await settle();
    expect(server.calls, contains('POST /me/push-token'));
    expect(session.state, SessionState.signedIn);
  });

  test('a new token is registered only while signed in', () async {
    push.refresh.add('early-token');
    await settle();
    expect(server.calls, isNot(contains('POST /me/push-token')));
    await session.signIn('a@b.c', 'secret123');
    await settle();
    push.refresh.add('new-token');
    await settle();
    expect(server.bodies['POST /me/push-token'], {'token': 'new-token', 'platform': 'android'});
  });

  test('a tapped notification asks the shell to show the alerts; one arriving in the app reloads it', () async {
    final rev = session.revision;
    push.taps.add(null);
    push.incoming.add(const PushMessage());
    await settle();
    expect(session.alertOpened.value, 1);
    expect(session.revision, rev + 1);
  });

  test('without Firebase the app runs as before', () async {
    const none = NoPush();
    expect(await none.enable(), isNull);
    expect(none.platform, 'none');
  });
}
