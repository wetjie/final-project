// docs/app-issues.md U40 (found on the owner's phone, 29 Nov 2026): "Invite by email" sent no email; it only links an
// account that already exists, the Name field was unused and an unknown email gave no clear message. U45: the sign-in
// screen had no way to get help with a forgotten password.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/api_client.dart';
import 'package:gaitsafe/ui/auth_screens.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  testWidgets('the page says what it really does and asks only for the email', (t) async {
    await show(t, const InviteScreen(), size: const Size(390, 1000));
    expect(find.text('Add a family member'), findsOneWidget);
    expect(find.text('Invite by email'), findsNothing);
    expect(find.text('Name'), findsNothing);
    expect(find.textContaining('own account'), findsOneWidget);
  });

  test('an email with no account, or one already added, gets a clear sentence', () {
    expect(addMemberProblem(ApiException(404, 'not_found', 'No registered family member with this email.'), 'b@x.co'),
        contains('b@x.co has no GaitSafe AI account yet'));
    expect(addMemberProblem(ApiException(409, 'conflict', 'Already linked.'), 'b@x.co'), contains('already'));
    expect(addMemberProblem(ApiException(0, 'timeout', 'GaitSafe AI did not answer in time.'), 'b@x.co'),
        'GaitSafe AI did not answer in time.');
  });

  testWidgets('sign-in offers help with a forgotten password', (t) async {
    await show(t, const LoginScreen(), size: const Size(390, 1200));
    await t.tap(find.text('Forgot password?'));
    await t.pumpAndSettle();
    // U86 (19 Dec 2026): a code by email instead of "ask the team" (test/forgot_password_test.dart)
    expect(find.text('Email me a code'), findsOneWidget);
  });
}
