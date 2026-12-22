// docs/app-issues.md U1/U2 (owner's phone, 22 Nov 2026): Home stayed on a day picked long before ("Tue 10 Nov"), so a
// walk just recorded seemed to have no result; and a profile shared with the owner appeared only after restarting.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';

import 'push_session_test.dart' show FakePush, FakeServer, settle;

class CountingLive extends LiveData {
  CountingLive(super.session);
  int loads = 0;

  @override
  Future<void> load() async => loads++;
}

void live(String today) {
  demo.live = true;
  demo.setLive(days: const [], walks: const {}, alerts: const [], metrics: const {}, home: HomeState.green,
      todayLabel: today);
}

void main() {
  setUp(demo.reset);
  tearDown(() => demo.live = false);

  test("Home says when it shows the data kept from last time (28 Nov 2026)", () {
    final now = DateTime(2026, 11, 28, 15, 0);
    expect(keptDataText(DateTime(2026, 11, 28, 9, 5), now, failed: false), 'Updating… showing data from 09:05.');
    expect(keptDataText(DateTime(2026, 11, 27, 21, 30), now, failed: true),
        'Could not update. Showing data from 27 Nov, 21:30.');
  });

  test('a picked day is kept while browsing', () {
    live('Sun 22 Nov');
    demo.selectDay('Tue 10 Nov');
    live('Sun 22 Nov'); // a reload on the same day (e.g. after a push)
    expect(demo.homeDay, 'Tue 10 Nov');
  });

  test('a new day brings Home back to today', () {
    live('Sat 21 Nov');
    demo.selectDay('Tue 10 Nov');
    live('Sun 22 Nov');
    expect(demo.homeDay, 'Sun 22 Nov');
    expect(demo.homeIsToday, isTrue);
  });

  test('pull-to-refresh brings Home back to today and reads the people again', () async {
    final server = FakeServer();
    final session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server.client)),
      push: FakePush(),
    );
    final data = CountingLive(session);
    await session.signIn('a@b.c', 'secret123');
    await settle();
    live('Sun 22 Nov');
    demo.selectDay('Tue 10 Nov');
    final before = server.calls.where((c) => c == 'GET /elderly').length;
    await data.refresh();
    expect(demo.homeIsToday, isTrue);
    expect(server.calls.where((c) => c == 'GET /elderly').length, before + 1);
    expect(data.loads, 1);
  });

  test('coming back to the app refreshes, but not while signed out', () async {
    final session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: FakeServer().client)),
      push: FakePush(),
    );
    final data = CountingLive(session);
    data.resumed();
    await settle();
    expect(data.loads, 0);
    await session.signIn('a@b.c', 'secret123');
    await settle();
    data.resumed();
    await settle();
    expect(data.loads, 1);
  });
}
