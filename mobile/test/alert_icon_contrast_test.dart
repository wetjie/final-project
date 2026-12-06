// Owner, 7 Dec 2026 (phone, Notifications): the "Camera back on" and "Daily walking check" icons could not be seen;
// the blue one was drawn in the circle's own colour. An icon needs 3:1 against its circle (WCAG 1.4.11).
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/ui/alert_screens.dart';
import 'package:papa_go/ui/sample_data.dart';

import 'contrast_test.dart' show contrast;

void main() {
  test('every alert icon stands out from its circle', () {
    for (final k in AlertKind.values) {
      final (circle, _, icon, _) = alertStyle(k);
      expect(contrast(icon, circle), greaterThanOrEqualTo(3.0), reason: '$k');
    }
  });
}
