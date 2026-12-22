// docs/app-issues.md U39 (29 Nov 2026, owner's phone): Create account step 1 went on with every field empty; Edit the
// person showed "300 years" although the server refused it; no form said "Saved".
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/src/api/gaitsafe_api.dart';
import 'package:gaitsafe/src/api/token_store.dart';
import 'package:gaitsafe/src/session.dart';
import 'package:gaitsafe/ui/auth_screens.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto;
import 'push_session_test.dart' show FakePush, settle;

http.Response _ok(Object data, {int status = 200, Map<String, Object> meta = const {}}) => http.Response(
  jsonEncode({'data': data, 'error': null, 'meta': meta}),
  status,
  headers: {'content-type': 'application/json'},
);

http.Response _invalid(String field, String message) => http.Response(
  jsonEncode({
    'data': null,
    'error': {'code': 'validation_error', 'message': 'Invalid input.', 'details': {field: message}},
    'meta': {},
  }),
  422,
  headers: {'content-type': 'application/json'},
);

final passwordChanges = <Map<String, dynamic>>[];

http.Client server({required bool refuse}) => MockClient((req) async {
  final path = req.url.path.replaceFirst('/api/v1', '');
  if (path == '/me/password') {
    passwordChanges.add(jsonDecode(req.body) as Map<String, dynamic>);
    return _ok({'changed': true, 'tokens': {'access_token': 'acc2', 'refresh_token': 'ref2'}});
  }
  if (path == '/elderly/e1' && req.method == 'PATCH') {
    return refuse
        ? _invalid('age', 'Must be between 0 and 130.')
        : _ok({'id': 'e1', 'full_name': 'Papa', 'age': 80, 'family_members': []});
  }
  return switch (path) {
    '/auth/login' => _ok({
      'family_member': {'id': 'm1', 'email': 'a@b.c', 'full_name': 'A', 'phone_number': null, 'relationship': null},
      'tokens': {'access_token': 'acc', 'refresh_token': 'ref'},
    }),
    '/elderly' => _ok([
      {'id': 'e1', 'full_name': 'Papa', 'age': 78},
    ]),
    '/elderly/e1' => _ok({'id': 'e1', 'full_name': 'Papa', 'age': 78, 'family_members': []}),
    '/elderly/e1/recordings' => _ok([], meta: {'total': 0}),
    '/notifications' => _ok([], meta: {'total': 0, 'unread': 0}),
    '/elderly/e1/devices' => _ok([]),
    '/elderly/e1/baseline' => _ok({'view': 'front', 'simulated': false, 'alert_metric': 'cadence', 'metrics': [], 'note': ''}),
    '/me/settings' => _ok({'notification_enabled': true, 'language': 'en'}),
    '/elderly/e1/day-assessments' => _ok({'today': [], 'days': []}),
    '/elderly/e1/trends' => _ok({'metric': 'cadence', 'unit': null, 'days': 90, 'points': [], 'daily': []}),
    _ => _ok({}),
  };
});

Future<void> signedIn({required bool refuse}) async {
  demo.reset();
  final session = Session(
    GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: server(refuse: refuse))),
    push: FakePush(),
  );
  final data = LiveData(session);
  live = data; // as lib/main_live.dart does
  await session.signIn('a@b.c', 'secret123');
  await settle();
  await data.load();
}

Future<void> saveAge(WidgetTester t, String age) async {
  await t.pumpWidget(MaterialApp(home: Scaffold(body: Navigator(onGenerateRoute: (_) => MaterialPageRoute(
    builder: (_) => const EditElderScreen(),
  )))));
  await t.pumpAndSettle();
  await t.enterText(find.byType(TextField).at(1), age); // Name, Age, Height
  await t.tap(find.text('Save'));
  await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
  await t.pumpAndSettle();
}

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);
  tearDown(() {
    demo.live = false;
    live = null;
  });
  changePasswordTests();

  test('create account step 1 needs a name, a real email and 8 characters', () {
    expect(signUpProblem('', 'a@b.co', 'secret123'), 'Enter your name.');
    expect(signUpProblem('Ann', 'abc', 'secret123'), 'Enter a valid email address.');
    expect(signUpProblem('Ann', 'a@b.co', 'short'), 'Use at least 8 characters for the password.');
    expect(signUpProblem('Ann', 'a@b.co', 'secret123'), isNull);
  });

  testWidgets('a value the server refused is not shown as saved', (t) async {
    await t.runAsync(() => signedIn(refuse: true));
    await saveAge(t, '300');
    expect(demo.elderAge, '78'); // back to what the server has
    expect(find.textContaining('Must be between 0 and 130'), findsOneWidget);
  });

  testWidgets('a saved change says Saved', (t) async {
    await t.runAsync(() => signedIn(refuse: false));
    await saveAge(t, '80');
    expect(find.text('Saved'), findsOneWidget);
  });
}

// docs/app-issues.md U49: Change password only said "not available yet".
void changePasswordTests() {
  testWidgets('change password calls the server and says so', (t) async {
    await t.runAsync(() => signedIn(refuse: false));
    await t.pumpWidget(MaterialApp(home: Scaffold(body: Navigator(onGenerateRoute: (_) => MaterialPageRoute(
      builder: (_) => const ChangePasswordScreen(),
    )))));
    await t.pumpAndSettle();
    final fields = find.byType(TextField);
    await t.enterText(fields.at(0), 'secret123');
    await t.enterText(fields.at(1), 'battery-staple');
    await t.enterText(fields.at(2), 'battery-staple');
    await t.tap(find.text('Change password').last);
    await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
    await t.pumpAndSettle();
    expect(passwordChanges, [
      {'current_password': 'secret123', 'new_password': 'battery-staple'},
    ]);
    expect(find.text('Password changed'), findsOneWidget);
  });
}
