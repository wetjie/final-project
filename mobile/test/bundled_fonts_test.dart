// 28 Nov 2026 (docs/mobile-performance.md, owner: "提升速度"): the fonts were downloaded at run time, so after each
// install the text waited for them, or changed when they arrived, and needed the internet. They now ship with the app.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

void main() {
  // google_fonts looks for "<Family>-<Weight>.ttf" among the app's assets before it would fetch anything
  const files = [
    'Figtree-Regular', 'Figtree-Medium', 'Figtree-SemiBold', 'Figtree-Bold', 'Figtree-ExtraBold', // head()
    'NotoSans-Regular', 'NotoSans-Medium', 'NotoSans-SemiBold', 'NotoSans-Bold', // body()
  ];

  test('every font weight the screens use ships with the app, with its licence', () {
    for (final f in files) {
      expect(File('google_fonts/$f.ttf').existsSync(), isTrue, reason: f);
    }
    for (final l in ['Figtree-OFL.txt', 'NotoSans-OFL.txt']) {
      expect(File('google_fonts/$l').readAsStringSync(), contains('SIL OPEN FONT LICENSE'), reason: l);
    }
    expect(File('pubspec.yaml').readAsStringSync(), contains('    - google_fonts/'));
  });

  test('the connected app never downloads fonts', () {
    final main = File('lib/main_live.dart').readAsStringSync();
    expect(main, contains('GoogleFonts.config.allowRuntimeFetching = false'));
  });
}
