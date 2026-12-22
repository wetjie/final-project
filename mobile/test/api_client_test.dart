import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';

const base = 'http://test.local/api/v1';

http.Response envelope(Object? data, {int status = 200, Map<String, dynamic>? error, Map<String, dynamic>? meta}) =>
    http.Response(
      jsonEncode({
        'data': data,
        'error': error,
        'meta': {'request_id': 'r', 'timestamp': '2026-10-23T00:00:00Z', ...?meta},
      }),
      status,
      headers: {'content-type': 'application/json'},
    );

Map<String, dynamic> tokens(String access, String refresh) => {'access_token': access, 'refresh_token': refresh};

void main() {
  test('login stores the refresh token and sends the access token afterwards', () async {
    final store = MemoryTokenStore();
    String? auth;
    final client = ApiClient(
      baseUrl: base,
      tokens: store,
      httpClient: MockClient((req) async {
        if (req.url.path.endsWith('/auth/login')) {
          return envelope({
            'family_member': {
              'id': 'm1',
              'email': 'a@b.c',
              'full_name': 'A',
              'phone_number': null,
              'relationship': null,
            },
            'tokens': tokens('acc1', 'ref1'),
          });
        }
        auth = req.headers['Authorization'];
        return envelope([]);
      }),
    );
    final api = GaitSafeApi(client);
    final me = await api.login('a@b.c', 'secret123');
    expect(me.fullName, 'A');
    expect(store.token, 'ref1');
    await api.elderly();
    expect(auth, 'Bearer acc1');
  });

  test('error envelope becomes ApiException with code and field details', () async {
    final client = ApiClient(
      baseUrl: base,
      tokens: MemoryTokenStore(),
      httpClient: MockClient(
        (_) async => envelope(
          null,
          status: 422,
          error: {
            'code': 'validation_error',
            'message': 'Invalid input.',
            'details': {'height_cm': 'Must be at most 220.'},
          },
        ),
      ),
    );
    await expectLater(
      client.postPublic('/auth/register', {}),
      throwsA(
        isA<ApiException>()
            .having((e) => e.code, 'code', 'validation_error')
            .having((e) => e.describe(), 'describe', 'height_cm: Must be at most 220.'),
      ),
    );
  });

  test('expired access token: one refresh shared by parallel calls, then each call is repeated', () async {
    final store = MemoryTokenStore()..token = 'ref1';
    var refreshes = 0;
    final client = ApiClient(
      baseUrl: base,
      tokens: store,
      httpClient: MockClient((req) async {
        if (req.url.path.endsWith('/auth/refresh')) {
          refreshes++;
          final sent = (jsonDecode(req.body) as Map)['refresh_token'];
          // refresh tokens work once (backend rotates them)
          if (sent != 'ref$refreshes') {
            return envelope(null, status: 401, error: {'code': 'unauthorized', 'message': 'x'});
          }
          return envelope({'tokens': tokens('acc${refreshes + 1}', 'ref${refreshes + 1}')});
        }
        if (req.headers['Authorization'] != 'Bearer acc2') {
          return envelope(null, status: 401, error: {'code': 'unauthorized', 'message': 'Access token expired.'});
        }
        return envelope({'ok': req.url.path});
      }),
    );
    await client.saveTokens(tokens('acc1', 'ref1'));
    final results = await Future.wait([client.get('/a'), client.get('/b'), client.get('/c')]);
    expect(refreshes, 1);
    expect(results.map((r) => (r.data as Map)['ok']), ['/api/v1/a', '/api/v1/b', '/api/v1/c']);
    expect(store.token, 'ref2');
  });

  test('refresh rejected: tokens cleared and the session is reported lost', () async {
    final store = MemoryTokenStore()..token = 'old';
    var lost = false;
    final client = ApiClient(
      baseUrl: base,
      tokens: store,
      httpClient: MockClient(
        (_) async => envelope(null, status: 401, error: {'code': 'unauthorized', 'message': 'no'}),
      ),
    )..onSessionLost = () => lost = true;
    await expectLater(client.get('/me'), throwsA(isA<ApiException>().having((e) => e.status, 'status', 401)));
    expect(lost, isTrue);
    expect(store.token, isNull);
  });

  test('unreachable server gives a network error, not a crash', () async {
    final client = ApiClient(
      baseUrl: base,
      tokens: MemoryTokenStore(),
      httpClient: MockClient((_) async => throw http.ClientException('refused')),
    );
    await expectLater(
      client.postPublic('/auth/login', {}),
      throwsA(isA<ApiException>().having((e) => e.isNetwork, 'isNetwork', true)),
    );
  });

  test('a reading request that could not connect is tried once more; a change is not (28 Nov 2026)', () async {
    // docs/mobile-performance.md: from the owner's hotspot about 1 in 5 new connections to Azure got no answer
    var calls = 0;
    final client = ApiClient(
      baseUrl: base,
      tokens: MemoryTokenStore(),
      httpClient: MockClient((req) async {
        calls++;
        if (calls == 1) throw http.ClientException('Connection timed out');
        return envelope({'ok': req.method});
      }),
    );
    await client.saveTokens(tokens('a', 'r'));
    expect((await client.get('/me')).data, {'ok': 'GET'});
    expect(calls, 2);

    calls = 0;
    await expectLater(client.post('/notifications/1/read'), throwsA(isA<ApiException>()));
    expect(calls, 1); // a change may have reached the server: never sent twice
  });

  test("a connection gets 5 seconds, not the system's 20 or more", () {
    expect(ApiClient.connectTimeout, const Duration(seconds: 5));
  });

  test('HTML or other non-JSON replies are reported, not parsed', () async {
    final client = ApiClient(
      baseUrl: base,
      tokens: MemoryTokenStore(),
      httpClient: MockClient((_) async => http.Response('<html>502</html>', 502)),
    );
    await expectLater(
      client.postPublic('/auth/login', {}),
      throwsA(isA<ApiException>().having((e) => e.code, 'code', 'bad_response')),
    );
  });

  test('logout forgets the token even when the server is unreachable', () async {
    final store = MemoryTokenStore();
    final client = ApiClient(
      baseUrl: base,
      tokens: store,
      httpClient: MockClient((_) async => throw http.ClientException('offline')),
    );
    await client.saveTokens(tokens('a', 'r'));
    await GaitSafeApi(client).logout();
    expect(store.token, isNull);
    expect(client.hasAccessToken, isFalse);
  });

  test('pagination meta is read (total, unread)', () async {
    final client = ApiClient(
      baseUrl: base,
      tokens: MemoryTokenStore(),
      httpClient: MockClient((req) async {
        expect(req.url.queryParameters, {'limit': '20', 'offset': '40'});
        return envelope([], meta: {'total': 41, 'unread': 3, 'limit': 20, 'offset': 40});
      }),
    );
    await client.saveTokens(tokens('a', 'r'));
    final page = await GaitSafeApi(client).alerts(offset: 40);
    expect(page.total, 41);
    expect(page.unread, 3);
  });
}
