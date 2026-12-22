// docs/app-issues.md U42 (found on the owner's phone, 29 Nov 2026): "Largest" looked like Standard, and the choice was
// gone after reopening the app. The choice now adds to the phone's own text size and is kept on the phone.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/widgets.dart';

import 'push_session_test.dart' show FakePush;

Future<double> scaleUnder(WidgetTester t, double system) async {
  late double seen;
  await t.pumpWidget(MediaQuery(
    data: MediaQueryData(textScaler: TextScaler.linear(system)),
    child: TextSizeScope(child: Builder(builder: (c) {
      seen = MediaQuery.textScalerOf(c).scale(10);
      return const SizedBox();
    })),
  ));
  return seen;
}

LiveData liveOn(TokenStore store) =>
    LiveData(Session(GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: store)), push: FakePush()));

void main() {
  tearDown(demo.reset);

  testWidgets('Largest makes text larger than Standard, on top of the phone setting', (t) async {
    demo.textScale = 1;
    expect(await scaleUnder(t, 1.0), 10);
    demo.update(() => demo.textScale = 1.3);
    expect(await scaleUnder(t, 1.0), closeTo(13, 1e-9));
    expect(await scaleUnder(t, 1.2), closeTo(15.6, 1e-9)); // never smaller than what the phone asks for
  });

  test('the choice is kept on the phone for the next opening', () async {
    final store = MemoryTokenStore();
    demo.textScale = 1.3;
    await liveOn(store).keepTextScale();
    demo.textScale = 1;
    await liveOn(store).restoreTextScale();
    expect(demo.textScale, 1.3);
  });

  test('a kept value that is not one of the sizes is ignored', () async {
    final store = MemoryTokenStore();
    await store.writeKept('text_scale', '9');
    demo.textScale = 1;
    await liveOn(store).restoreTextScale();
    expect(demo.textScale, 1);
  });
}
