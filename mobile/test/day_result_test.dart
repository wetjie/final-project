// docs/app-issues.md U10 (owner's phone, 22 Nov 2026): after one walk the day was "Not assessed" with no reason.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/live.dart';

void main() {
  test('a day not assessed yet says why and what helps', () {
    expect(dayResultText('not_assessed', 1, isFinal: false),
        'Not assessed yet: too few usable steps (1 walk so far). A few more walks towards the camera are needed');
  });

  test('a finished day not assessed says why', () {
    expect(dayResultText('not_assessed', 2, isFinal: true), 'Not assessed: too few usable steps that day (2 walks)');
  });

  test('assessed days keep their words, with correct plurals', () {
    expect(dayResultText('no_flag_raised', 5, isFinal: false), 'No flag raised, 5 walks so far');
    expect(dayResultText('flagged', 1, isFinal: true), 'Flagged, 1 walk');
  });
}
