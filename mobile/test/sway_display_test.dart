// docs/app-issues.md U24 (owner's question, 29 Nov 2026): two sway measures appeared without saying which. The tile
// and walk values are the per-walk sway size (algorithm 1); alerts come from a separate check against his own earlier
// walks (algorithm 2). Each now says what it is.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';

import 'demo_ui_test.dart' show loadRoboto, show;

void main() {
  setUpAll(loadRoboto);
  setUp(() => webFonts = false);

  test('the sway tile says it is not what alerts use', () {
    expect(sampleSway.meaning, contains('torso lengths'));
    expect(sampleSway.meaning, contains('Sway alerts use a separate check'));
  });

  testWidgets('a sway alert leads with a sentence and names its numbers', (t) async {
    const a = AlertItem('s1', 'Check on him', '10:42', 'More sway than usual', AlertKind.check, 'Today',
        sway: '18.73',
        swayUsual: 'up to 18.71',
        swayNote: 'He swayed more on this walk than on any of his last 20 walks. The sway check is new and can be '
            'wrong. This is not a diagnosis.');
    await show(t, const AlertDetailScreen(a), size: const Size(390, 2400));
    expect(find.text('Sway check, this walk'), findsOneWidget);
    expect(find.text('His highest before'), findsOneWidget);
    expect(find.textContaining('more on this walk than on any of his last 20 walks'), findsOneWidget);
  });
}
