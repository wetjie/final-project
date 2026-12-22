// docs/app-issues.md U52 (owner, 7 Dec 2026: "state是什么为什么online"): the camera page showed "State: Online" under
// "Status: Online". U53: "Recording a walk" is now measured from the camera's live frames, so it is marked as an
// estimate only when the server says it is one.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

Camera cam({bool estimated = false}) =>
    Camera('Corridor camera', 'Online', id: 'c1', activity: 'recording', activityEstimated: estimated);

void main() {
  setUpAll(loadRoboto);
  setUp(() {
    webFonts = false;
    demo.reset();
    demo.live = true;
  });
  tearDown(() => demo.live = false);

  testWidgets('the connected camera page has no State row repeating Status', (t) async {
    await show(t, CameraScreen(cam()), size: const Size(390, 2400));
    expect(find.text('Status'), findsOneWidget);
    expect(find.text('State'), findsNothing);
  });

  testWidgets('a measured recording is not called an estimate', (t) async {
    await show(t, CameraScreen(cam()), size: const Size(390, 2400));
    expect(find.text('Recording a walk'), findsOneWidget);
    expect(find.text('Estimated from when it last called'), findsNothing);
  });

  testWidgets('an estimated recording (older firmware) still says so', (t) async {
    await show(t, CameraScreen(cam(estimated: true)), size: const Size(390, 2400));
    expect(find.text('Estimated from when it last called'), findsOneWidget);
  });
}
