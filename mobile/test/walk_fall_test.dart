// docs/app-issues.md U58 (owner, 7 Dec 2026, phone, Walks: "跌倒没有那边应该有，跌倒记录，如果确认就旁边和通知一样 checked"):
// every walk had a row with its result, but a walk that raised a possible fall did not say so.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';
import 'package:gaitsafe/ui/tokens.dart';
import 'package:gaitsafe/ui/walk_screens.dart';

import 'walk_reason_test.dart' show rec;

void main() {
  setUp(demo.reset);

  test('a walk that raised a possible fall says so, also when its gait could not be measured', () {
    for (final r in [rec(passed: true, cycles: 12), rec(passed: false, issue: {'code': 'no_person'})]) {
      final w = walkFrom(r, fallAlert: 'n1');
      expect(w.tag, WalkTag.fall);
      expect(w.alert, 'n1'); // the row opens the alert, where it can be checked
      expect(walkTag(w).$1, 'Possible fall');
    }
  });

  test('a fall wins over a big sway on the same walk', () {
    expect(walkFrom(rec(passed: true, cycles: 12), sway: true, fallAlert: 'n1').tag, WalkTag.fall);
  });

  test('once the alert is checked, the walk says Checked, as in Notifications', () {
    final w = walkFrom(rec(passed: true, cycles: 12), fallAlert: 'n1');
    expect(walkTag(w).$2, C.redInk);
    demo.checked.add('n1');
    expect(walkTag(w), ('Checked', C.greyInk, C.greyTint)); // grey since U76 (18 Dec 2026): green means nothing flagged
  });

  test('a walk without a fall alert is unchanged', () {
    expect(walkFrom(rec(passed: true, cycles: 12)).tag, WalkTag.asUsual);
  });
}
