// The connected app fetches again after a push (docs/m8-protocol.md, real-phone push test, 19 Nov 2026): tapping the
// notification opened the Notifications tab without the new alert, because nothing reloaded.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/push.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/live.dart';

import 'push_session_test.dart' show FakePush, FakeServer, settle;

class CountingLive extends LiveData {
  CountingLive(super.session);
  int loads = 0;

  @override
  Future<void> load() async => loads++;
}

void main() {
  late FakePush push;
  late Session session;
  late CountingLive data;

  setUp(() {
    push = FakePush();
    session = Session(
      GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: FakeServer().client)),
      push: push,
    );
    data = CountingLive(session);
  });

  test('a tapped notification fetches the alerts again', () async {
    await session.signIn('a@b.c', 'secret123');
    await settle();
    push.taps.add(null);
    await settle();
    expect(data.loads, 1);
  });

  test('a notification arriving while the app is open fetches again', () async {
    await session.signIn('a@b.c', 'secret123');
    await settle();
    push.incoming.add(const PushMessage());
    await settle();
    expect(data.loads, 1);
  });

  test('nothing is fetched while signed out', () async {
    push.taps.add(null);
    push.incoming.add(const PushMessage());
    await settle();
    expect(data.loads, 0);
  });
}
