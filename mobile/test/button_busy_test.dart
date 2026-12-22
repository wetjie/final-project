// docs/app-issues.md U26 (owner, 29 Nov 2026): after tapping Log in nothing showed for 3-5 s, so the user could not
// tell whether the tap worked. Every SoftButton waiting for the server now shows a spinner and ignores more taps.
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/widgets.dart';

import 'demo_ui_test.dart' show loadRoboto;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  testWidgets('a button waiting for the server shows a spinner and ignores more taps', (t) async {
    final done = Completer<void>();
    var taps = 0;
    await t.pumpWidget(MaterialApp(home: Scaffold(body: SoftButton('Log in', onTap: () {
      taps++;
      return done.future;
    }))));
    await t.tap(find.byType(SoftButton));
    await t.pump();
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    await t.tap(find.byType(SoftButton));
    await t.pump();
    expect(taps, 1);
    done.complete();
    await t.pumpAndSettle();
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(find.text('Log in'), findsOneWidget);
  });

  testWidgets('a button with nothing to wait for stays as it is', (t) async {
    var taps = 0;
    await t.pumpWidget(MaterialApp(home: Scaffold(body: SoftButton('Next', onTap: () => taps++))));
    await t.tap(find.byType(SoftButton));
    await t.pump();
    await t.tap(find.byType(SoftButton));
    await t.pump();
    expect(taps, 2);
    expect(find.byType(CircularProgressIndicator), findsNothing);
  });

  testWidgets('a failed wait ends the spinner too', (t) async {
    await t.pumpWidget(MaterialApp(home: Scaffold(body: SoftButton('Save', onTap: () async {
      throw StateError('server down');
    }))));
    await t.tap(find.byType(SoftButton));
    await t.pumpAndSettle();
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(t.takeException(), isNull);
  });
}
