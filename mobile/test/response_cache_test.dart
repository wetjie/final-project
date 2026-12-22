// 28 Nov 2026 (docs/mobile-performance.md, owner: "提升速度 … 别人为什么不卡"): fast apps show what was loaded last time at
// once and refresh behind it. The phone keeps the last answers of the server's GET requests for the signed-in member.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/response_cache.dart';

void main() {
  late Directory dir;
  setUp(() => dir = Directory.systemTemp.createTempSync('cache_test'));
  tearDown(() => dir.deleteSync(recursive: true));

  test('keeps answers by path and query, in any query order, and survives a restart', () async {
    final file = File('${dir.path}/last_data.json');
    final cache = ResponseCache(file);
    cache.put('/elderly/e1/trends', {'metric': 'cadence', 'days': '90'}, ApiResponse({'x': 1}, {'total': 2}));
    expect(cache.get('/elderly/e1/trends', {'days': '90', 'metric': 'cadence'})!.data, {'x': 1});
    expect(cache.get('/elderly/e1/trends', {'days': '365', 'metric': 'cadence'}), isNull);
    await cache.save();

    final again = ResponseCache(file);
    await again.load();
    final r = again.get('/elderly/e1/trends', {'metric': 'cadence', 'days': '90'})!;
    expect(r.data, {'x': 1});
    expect(r.meta, {'total': 2});
    expect(again.savedAt, isNotNull);
  });

  test('a broken file is ignored, and clearing removes the file', () async {
    final file = File('${dir.path}/last_data.json')..writeAsStringSync('{not json');
    final cache = ResponseCache(file);
    await cache.load();
    expect(cache.isEmpty, isTrue);
    cache.put('/me', null, ApiResponse({'id': 'm1'}, const {}));
    await cache.save();
    expect(file.existsSync(), isTrue);
    await cache.clear();
    expect(cache.isEmpty, isTrue);
    expect(file.existsSync(), isFalse);
  });

  test('keeps at most the newest entries', () {
    final cache = ResponseCache(null, maxEntries: 3);
    for (var i = 0; i < 5; i++) {
      cache.put('/recordings/$i', null, ApiResponse(i, const {}));
    }
    expect(cache.get('/recordings/0', null), isNull);
    expect(cache.get('/recordings/4', null)!.data, 4);
  });

  test('a client that answers from the cache never goes to the network', () async {
    final cache = ResponseCache(null)..put('/me', null, ApiResponse({'id': 'm1'}, const {}));
    final client = ApiClient.fromCache(cache);
    expect((await client.get('/me')).data, {'id': 'm1'});
    expect(() => client.get('/elderly'), throwsA(isA<ApiException>().having((e) => e.code, 'code', 'not_cached')));
    expect(() => client.post('/notifications/1/read'), throwsA(isA<ApiException>()));
  });
}
