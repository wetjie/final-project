// Owner, 7 Dec 2026 (phone, Notifications): the "Camera back on" and "Daily walking check" icons could not be seen;
// the blue one was drawn in the circle's own colour. An icon needs 3:1 against its circle (WCAG 1.4.11).
import 'dart:math';

import 'package:flutter/painting.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/alert_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';

/// WCAG 2.x contrast ratio.
double contrast(Color a, Color b) {
  double lum(Color c) {
    double ch(double v) => v <= 0.04045 ? v / 12.92 : pow((v + 0.055) / 1.055, 2.4).toDouble();
    return 0.2126 * ch(c.r) + 0.7152 * ch(c.g) + 0.0722 * ch(c.b);
  }

  final x = lum(a), y = lum(b);
  return (max(x, y) + 0.05) / (min(x, y) + 0.05);
}

void main() {
  test('every alert icon stands out from its circle', () {
    for (final k in AlertKind.values) {
      final (circle, _, icon, _) = alertStyle(k);
      expect(contrast(icon, circle), greaterThanOrEqualTo(3.0), reason: '$k');
    }
  });
}
