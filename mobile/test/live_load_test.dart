// Owner, 23 Nov 2026, on Azure B1: "整体响应很慢". The app waited for nine year-long trends before showing anything.
// Now the screens come first, the trends follow for 90 days, and the whole year is fetched only for the Year chart.
import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/response_cache.dart';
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

String _day(int ago) {
  final n = DateTime.now();
  final d = DateTime(n.year, n.month, n.day - ago);
  return '${d.year}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';
}

/// One person with a walk today; trends answer only when the test lets them.
class Server {
  final trendDays = <String>[];
  final trendSimulated = <String?>[];
  Completer<void> trendsGo = Completer<void>()..complete();

  late final http.Client client = MockClient((req) async {
    final path = req.url.path.replaceFirst('/api/v1', '');
    final today = _day(0);
    switch (path) {
      case '/auth/login':
        return _ok({
          'family_member': {'id': 'm1', 'email': 'a@b.c', 'full_name': 'A', 'phone_number': null, 'relationship': null},
          'tokens': {'access_token': 'acc', 'refresh_token': 'ref'},
        });
      case '/elderly':
        return _ok([
          {'id': 'e1', 'full_name': 'Papa'},
        ]);
      case '/elderly/e1':
        return _ok({'id': 'e1', 'full_name': 'Papa', 'family_members': []});
      case '/elderly/e1/recordings':
        return _ok([], meta: {'total': 0});
      case '/notifications':
        return _ok([], meta: {'total': 0, 'unread': 0});
      case '/elderly/e1/devices':
        return _ok([]);
      case '/elderly/e1/baseline':
        return _ok({'view': 'front', 'simulated': false, 'alert_metric': 'cadence', 'metrics': [], 'note': ''});
      case '/me/settings':
        return _ok({'notification_enabled': true});
      case '/elderly/e1/day-assessments':
        return _ok({'today': [], 'days': []});
      case '/elderly/e1/trends':
        final days = req.url.queryParameters['days']!;
        trendDays.add(days);
        trendSimulated.add(req.url.queryParameters['simulated']);
        await trendsGo.future;
        return _ok({
          'metric': req.url.queryParameters['metric'],
          'unit': null,
          'days': int.parse(days),
          'points': [],
          'daily': [
            if (days == '365') {'date': _day(200), 'walks': 1, 'value': 90.0, 'reliable': true},
            {'date': today, 'walks': 1, 'value': 100.0, 'reliable': true},
          ],
        });
      default:
        return _ok({});
    }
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
  });
  tearDown(() => demo.live = false);

  test('the screens show before the trends arrive', () async {
    server.trendsGo = Completer<void>();
    await data.showFirst();
    expect(demo.days, hasLength(30));
    expect(demo.elderName, 'Papa');
    expect(cadence.today, '–'); // no trend yet: a dash, never a sample value

    final trends = data.loadTrends();
    await settle();
    server.trendsGo.complete();
    await trends;
    expect(cadence.today, '100');
  });

  test('trends that fail are said to have failed, and a reload clears it (docs/app-issues.md U98)', () async {
    server.trendsGo = Completer<void>()..completeError(http.ClientException('no answer'));
    server.trendsGo.future.ignore();
    await data.open();
    await settle();
    expect(demo.trendsFailed, isTrue);
    expect(cadence.series, isNull);

    server.trendsGo = Completer<void>()..complete();
    await data.load();
    expect(demo.trendsFailed, isFalse);
    expect(cadence.today, '100');
  });

  test('the trends cover 90 days; the year is fetched only when asked for', () async {
    await data.load();
    expect(server.trendDays.toSet(), {'90'});
    expect(demo.yearReady, isFalse);
    expect(cadence.series![2].values.whereType<double>(), isNot(contains(90.0)));

    await demo.loadYear!();
    expect(server.trendDays.where((d) => d == '365'), isNotEmpty);
    expect(demo.yearReady, isTrue);
    expect(cadence.series![2].values.whereType<double>(), contains(90.0));
    expect(cadence.today, '100');
  });

  test('the next opening shows the last loaded data at once, without the network (28 Nov 2026)', () async {
    final cache = ResponseCache(null);
    final client = ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)
      ..cache = cache;
    final first = Session(GaitSafeApi(client), push: FakePush());
    await first.signIn('a@b.c', 'secret123');
    await LiveData(first).load();
    expect(cache.isEmpty, isFalse);

    demo.reset();
    var requests = 0;
    final offline = MockClient((_) async {
      requests++;
      throw http.ClientException('no network');
    });
    final next = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: offline)
        ..cache = cache),
      push: FakePush(),
    );
    final data = LiveData(next);
    expect(await data.openFromCache(), isTrue);
    expect(requests, 0);
    expect(next.state, SessionState.signedIn);
    expect(demo.elderName, 'Papa');
    expect(demo.days, hasLength(30));
    expect(cadence.today, '100');
    expect(demo.cachedAt, isNotNull); // the screens say the data is from last time until it is updated
  });

  test('nothing is shown from the phone when nothing was kept', () async {
    demo.reset();
    final next = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)
        ..cache = ResponseCache(null)),
      push: FakePush(),
    );
    expect(await LiveData(next).openFromCache(), isFalse);
    expect(next.state, isNot(SessionState.signedIn));
  });

  test('signing out forgets the kept data', () async {
    final cache = ResponseCache(null);
    final client = ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)
      ..cache = cache;
    final s = Session(GaitSafeApi(client), push: FakePush());
    await s.signIn('a@b.c', 'secret123');
    await LiveData(s).load();
    await s.signOut();
    expect(cache.isEmpty, isTrue);
  });

  test('the trends ask for real walks only, never simulated ones (docs/app-issues.md F5)', () async {
    await data.load();
    await demo.loadYear!();
    expect(server.trendSimulated, isNotEmpty);
    expect(server.trendSimulated.toSet(), {'false'});
  });

  test('a reload asks for the year again only when it is shown again', () async {
    await data.load();
    await demo.loadYear!();
    server.trendDays.clear();
    await data.load();
    expect(server.trendDays.toSet(), {'90'});
    expect(demo.yearReady, isFalse);
  });
}
