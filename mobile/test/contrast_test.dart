import 'dart:math';

import 'package:flutter/painting.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/src/theme.dart';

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
  const c = PapaColors.light;

  test('every text and category colour reaches 4.5:1 on the page, cards and fields', () {
    final text = {
      'ink': c.ink,
      'inkSoft': c.inkSoft,
      'inkMuted': c.inkMuted,
      'primary': c.primary,
      'walking': c.walking,
      'baseline': c.baseline,
      'device': c.device,
      'flag': c.flag,
      'ok': c.ok,
      'urgent': c.urgent,
      'simulated': c.simulated,
      'quiet': c.quiet,
    };
    final backgrounds = {'page': c.page, 'card': c.card, 'fill': c.fill};
    for (final bg in backgrounds.entries) {
      for (final fg in text.entries) {
        expect(contrast(fg.value, bg.value), greaterThanOrEqualTo(4.5), reason: '${fg.key} on ${bg.key}');
      }
    }
  });

  test('text on tinted notes and white on filled icons and buttons', () {
    for (final tone in {'flag': c.flag, 'urgent': c.urgent, 'walking': c.walking, 'device': c.device}.entries) {
      expect(contrast(c.ink, c.tint(tone.value)), greaterThanOrEqualTo(4.5), reason: 'ink on ${tone.key} tint');
      expect(contrast(tone.value, c.tint(tone.value)), greaterThanOrEqualTo(4.5), reason: '${tone.key} on its tint');
    }
    expect(contrast(c.onPrimary, c.primary), greaterThanOrEqualTo(4.5), reason: 'button text');
    // filled icon badges: white glyph on the category colour (icons need 3:1, WCAG 1.4.11)
    for (final fill in [c.walking, c.baseline, c.device, c.flag, c.inkMuted]) {
      expect(contrast(const Color(0xFFFFFFFF), fill), greaterThanOrEqualTo(3));
    }
  });
}
