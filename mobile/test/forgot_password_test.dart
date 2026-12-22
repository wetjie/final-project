// docs/app-issues.md U86 (owner, 19 Dec 2026): "Forgot password?" only said to ask the team. Now the sign-in screen
// opens a reset page: a 6-digit code is emailed (Azure Communication Services), then the code and a new password
// set it. The server's reply to "send me a code" is the same for every email, so the page never says whether the
// email has an account.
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
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto;
import 'push_session_test.dart' show FakePush;

http.Response _reply(Object? data, {int status = 200, String? code, String message = ''}) => http.Response(
  jsonEncode({'data': data, 'error': code == null ? null : {'code': code, 'message': message}, 'meta': {}}),
  status,
  headers: {'content-type': 'application/json'},
);

final calls = <(String, Map<String, dynamic>)>[];
http.Response Function(String path)? answer;

void signedOutLive() {
  calls.clear();
  answer = null;
  final client = MockClient((req) async {
    final path = req.url.path.replaceFirst('/api/v1', '');
    calls.add((path, req.body.isEmpty ? <String, dynamic>{} : jsonDecode(req.body) as Map<String, dynamic>));
    final a = answer;
    if (a != null) return a(path);
    return switch (path) {
      '/auth/password-reset/request' => _reply({'sent': true}),
      '/auth/password-reset/confirm' => _reply({'reset': true}),
      _ => _reply({}),
    };
  });
  live = LiveData(Session(
    GaitSafeApi(ApiClient(baseUrl: 'http://test.local/api/v1', tokens: MemoryTokenStore(), httpClient: client)),
    push: FakePush(),
  ));
}

Future<void> openLogin(WidgetTester t) async {
  t.view.physicalSize = const Size(390, 1400);
  t.view.devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(const MaterialApp(home: LoginScreen()));
  await t.pump();
  await t.tap(find.text('Forgot password?'));
  await t.pumpAndSettle();
}

Future<void> typeInto(WidgetTester t, String label, String text) async {
  await t.enterText(find.widgetWithText(TextField, label).first, text);
  await t.pump();
}

Finder field(String hint) => find.byWidgetPredicate((w) => w is TextField && w.decoration?.hintText == hint);

Future<void> tapText(WidgetTester t, String text) async {
  await t.ensureVisible(find.text(text).last);
  await t.tap(find.text(text).last);
  await t.pumpAndSettle();
}

Future<void> askForCode(WidgetTester t, {String email = 'a@b.co'}) async {
  await t.enterText(field('name@example.com'), email);
  await tapText(t, 'Email me a code');
}

Future<void> fillCode(WidgetTester t, String code, String pass, String again) async {
  await t.enterText(field('6-digit code'), code);
  await t.enterText(field('At least 8 characters'), pass);
  await t.enterText(field('Type it again'), again);
  await t.pump();
}

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
    signedOutLive();
  });
  tearDown(() {
    demo.live = false;
    live = null;
  });

  testWidgets('"Forgot password?" opens a page that asks for the email', (t) async {
    await openLogin(t);
    expect(find.text('Reset password'), findsWidgets);
    expect(find.text('Email me a code'), findsOneWidget);
    expect(find.textContaining('not available yet'), findsNothing);
    expect(calls, isEmpty);
  });

  // owner, 20 Dec 2026, on the phone: the email typed in step 1 was still there, in the Code field of step 2 (U88)
  testWidgets('the Code field starts empty: the email is not carried over', (t) async {
    await openLogin(t);
    await askForCode(t, email: 'a@b.co');
    final code = t.widget<TextField>(field('6-digit code'));
    expect(code.controller!.text, isEmpty);
    expect(code.keyboardType, TextInputType.number);
  });

  testWidgets('a code is asked for, and the page then asks for it and a new password', (t) async {
    await openLogin(t);
    await askForCode(t, email: ' A@B.co ');
    expect(calls.single.$1, '/auth/password-reset/request');
    expect(calls.single.$2, {'email': 'a@b.co'});
    // never says whether the email has an account
    expect(find.textContaining('If a@b.co has an account'), findsOneWidget);
    expect(find.textContaining('spam'), findsOneWidget);
    expect(field('6-digit code'), findsOneWidget);
  });

  testWidgets('the right code and a new password reset it and go back to sign-in', (t) async {
    await openLogin(t);
    await askForCode(t);
    await fillCode(t, '123456', 'brand-new-pass', 'brand-new-pass');
    await tapText(t, 'Set new password');
    expect(calls.last.$1, '/auth/password-reset/confirm');
    expect(calls.last.$2, {'email': 'a@b.co', 'code': '123456', 'new_password': 'brand-new-pass'});
    expect(find.textContaining('Password changed'), findsOneWidget);
    expect(find.text('Email me a code'), findsNothing);
    expect(find.text('Forgot password?'), findsOneWidget);
  });

  testWidgets('a wrong or expired code is said plainly, and the page stays', (t) async {
    await openLogin(t);
    await askForCode(t);
    answer = (_) => _reply(null, status: 400, code: 'bad_request', message: 'The code is wrong or has expired.');
    await fillCode(t, '000000', 'brand-new-pass', 'brand-new-pass');
    await tapText(t, 'Set new password');
    expect(find.textContaining('code is wrong or has expired'), findsOneWidget);
    expect(field('6-digit code'), findsOneWidget);
  });

  testWidgets('when no email can be sent, the page says to try again later', (t) async {
    answer = (_) => _reply(null, status: 503, code: 'email_unavailable', message: 'x');
    await openLogin(t);
    await askForCode(t);
    expect(find.textContaining('cannot be emailed right now'), findsOneWidget);
    expect(field('6-digit code'), findsNothing);
  });

  testWidgets('the page checks what it can before asking the server', (t) async {
    await openLogin(t);
    await askForCode(t, email: 'not-an-email');
    expect(find.text('Enter a valid email address.'), findsOneWidget);
    expect(calls, isEmpty);

    await askForCode(t);
    final sent = calls.length;
    await fillCode(t, '12345', 'brand-new-pass', 'brand-new-pass');
    await tapText(t, 'Set new password');
    expect(find.textContaining('6-digit code from the email'), findsOneWidget);
    await fillCode(t, '123456', 'short', 'short');
    await tapText(t, 'Set new password');
    expect(find.textContaining('at least 8 characters'), findsOneWidget);
    await fillCode(t, '123456', 'brand-new-pass', 'brand-new-pazz');
    await tapText(t, 'Set new password');
    expect(find.textContaining('do not match'), findsOneWidget);
    expect(calls.length, sent);
  });

  testWidgets('a new code can be asked for from the second step', (t) async {
    await openLogin(t);
    await askForCode(t);
    await tapText(t, 'Send a new code');
    expect(calls.where((c) => c.$1 == '/auth/password-reset/request').length, 2);
  });

  testWidgets('the sample app, which has no server, says so', (t) async {
    live = null;
    await openLogin(t);
    await askForCode(t);
    expect(find.textContaining('sample'), findsOneWidget);
    expect(field('6-digit code'), findsNothing);
  });

  test('server problems become plain sentences', () {
    expect(resetProblem(ApiException(400, 'bad_request', 'x')), contains('code is wrong or has expired'));
    expect(resetProblem(ApiException(503, 'email_unavailable', 'x')), contains('cannot be emailed right now'));
    expect(resetProblem(ApiException(0, 'timeout', 'GaitSafe AI did not answer in time.')),
        'GaitSafe AI did not answer in time.');
  });
}
