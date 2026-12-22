// Owner, 7 Dec 2026 (serious): after creating an account and pressing Skip for now, the app showed the previous
// account's person. The person's details, cameras and family list are kept for the screens and were not cleared
// when the shown account had nobody.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/auth_screens.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'add_remove_person_test.dart' show calls, people, signedIn;
import 'demo_ui_test.dart' show loadRoboto;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() {
    demo.live = false;
    live = null;
  });

  test('an account with nobody shows nothing of the account before it', () async {
    final data = await signedIn();
    expect(demo.elderName, 'Papa');
    await data.session.signOut();
    people.clear(); // the next account has no person yet
    await data.session.signIn('a@b.c', 'secret123');
    await data.load();
    expect(demo.elderName, '');
    expect(demo.elderAge, '');
    expect(demo.elderGender, '');
    expect(demo.elderHeight, '');
    expect(demo.cameras, isEmpty);
    expect(demo.family, isEmpty);
    expect(demo.banner, isNull);
  });

  test('signing up creates the account unless that same account is already signed in', () {
    final other = api.FamilyMember.fromJson({'id': 'm1', 'email': 'old@test.com', 'full_name': 'Old'});
    expect(createsAccount(null, 'new@test.com'), isTrue);
    expect(createsAccount(other, 'new@test.com'), isTrue);
    expect(createsAccount(other, ' OLD@test.com '), isFalse); // a retry after the person could not be added
  });

  test('U66: saving the first person on an account with nobody creates them on the server', () async {
    // owner, 7 Dec 2026, account 2: "add person 然后显示saved了刷新后没有了"
    final data = await signedIn();
    await data.session.signOut();
    people.clear();
    await data.session.signIn('a@b.c', 'secret123');
    await data.load();
    demo
      ..elderName = 'Mama'
      ..elderAge = '75';
    calls.clear();
    await data.saveElder();
    expect(calls, contains('POST /elderly'));
    expect(people.map((e) => e['full_name']), ['Mama']);
    await data.load(); // the refresh
    expect(demo.elderName, 'Mama');
    expect(data.session.selected?.fullName, 'Mama');
  });
}
