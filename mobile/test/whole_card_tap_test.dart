// docs/app-issues.md U35 (found on the owner's phone, 29 Nov 2026): only the small buttons on these cards worked,
// so tapping the card itself did nothing. The whole card now opens the same page.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  testWidgets("tapping the Today's walks card opens the walk list", (t) async {
    await show(t, const HomeScreen(), size: const Size(390, 2400));
    await t.tap(find.text("Today's walks"));
    await t.pumpAndSettle();
    expect(find.byType(WalksScreen), findsOneWidget);
  });

  testWidgets('tapping the profile card opens Edit profile', (t) async {
    await show(t, const ProfileScreen(), size: const Size(390, 1600));
    await t.tap(find.text(demo.email));
    await t.pumpAndSettle();
    expect(find.byType(EditProfileScreen), findsOneWidget);
  });
}
