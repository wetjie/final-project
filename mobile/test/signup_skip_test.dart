// docs/app-issues.md U50 (owner, 6 Dec 2026): at sign-up the person's details can be skipped. The skip is a clear
// button, the details other than the name are marked optional, and an empty name never tries to add a person.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/auth_screens.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  testWidgets('the person step has a clear Skip for now button', (t) async {
    await show(t, const RegisterElderScreen(), size: const Size(390, 1400));
    expect(find.text('Skip for now'), findsOneWidget);
    expect(find.text('Add later'), findsNothing);
    expect(find.textContaining('add the person later in Profile'), findsOneWidget);
  });

  testWidgets('age, gender and height are marked optional', (t) async {
    await show(t, const RegisterElderScreen(), size: const Size(390, 1400));
    expect(find.text('Age (optional)'), findsOneWidget);
    expect(find.text('Gender (optional)'), findsOneWidget);
    expect(find.text('Height (cm, optional)'), findsOneWidget);
  });

  test('a person is added only when a name is given', () {
    expect(addsPerson(''), isFalse);
    expect(addsPerson('   '), isFalse);
    expect(addsPerson('Papa'), isTrue);
  });
}
