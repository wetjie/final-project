import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/main_demo.dart';
import 'package:gaitsafe/ui/language.dart';

/// The sample build given to user-testing participants (docs/user-testing-questionnaire.md) follows the
/// chosen language like the connected app: its tag and the Material texts change with it.
void main() {
  testWidgets('sample build shows its tag in English by default', (t) async {
    language.value = 'en';
    await t.pumpWidget(const DemoApp());
    await t.pump();
    expect(find.text('Sample data'), findsOneWidget);
  });

  testWidgets('sample build follows Chinese', (t) async {
    language.value = 'zh';
    addTearDown(() => language.value = 'en');
    await t.pumpWidget(const DemoApp());
    await t.pump();
    expect(find.text('示例数据'), findsOneWidget);
    final ctx = t.element(find.byType(Scaffold).first);
    expect(Localizations.localeOf(ctx).languageCode, 'zh');
  });
}
