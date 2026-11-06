/// Colours and type from the final design canvas (mobile/design/canvas).
library;

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class C {
  // text
  static const ink = Color(0xFF121C2A);
  static const inkSoft = Color(0xFF3D4250);
  static const muted = Color(0xFF5B6474);
  static const violet = Color(0xFF2E2470); // page titles
  static const violetText = Color(0xFF3A2E8C);
  static const violetLink = Color(0xFF4B3BB0);
  static const violetSoft = Color(0xFF4E4B66);
  static const label = Color(0xFF2D2A4A);
  static const brand = Color(0xFF003C90);
  static const teal = Color(0xFF006B5F);
  static const link = Color(0xFF0F52BA);

  // surfaces
  static const line = Color(0xFFE2E8F0);
  static const divider = Color(0xFFEEF0F4);
  static const tile = Color(0xFFF8FAFC);
  static const fieldLine = Color(0xFFDCD3F5);
  static const lilac = Color(0xFFEFEAFD);
  static const skyTint = Color(0xFFE6EEFA);
  static const tealTint = Color(0xFFE0F0EE);
  static const blueChip = Color(0xFFEEF4FD);
  static const blueChipLine = Color(0xFFCFE0F7);
  static const greyChip = Color(0xFFF1F5F9);

  // the four alert colours
  static const green = Color(0xFF7CCB92);
  static const greenTint = Color(0xFFE3F2E6);
  static const greenInk = Color(0xFF1E5A32);
  static const greenSoft = Color(0xFF2F5A3E);
  static const yellow = Color(0xFFF4C542);
  static const yellowTint = Color(0xFFFDF3D1);
  static const yellowInk = Color(0xFF5C4300);
  static const yellowDeep = Color(0xFF3B2A00);
  static const red = Color(0xFFEE8A80);
  static const redTint = Color(0xFFFCE5E2);
  static const redInk = Color(0xFF8E2A23);
  static const redSoft = Color(0xFF7A2620);
  static const redDot = Color(0xFFD9534F);
  static const redAction = Color(0xFFB23A31);
  static const grey = Color(0xFFC3CBD5);
  static const greyLight = Color(0xFFD5DBE3);
  static const greyTint = Color(0xFFECEFF3);
  static const greyInk = Color(0xFF1E293B);
  static const greySoft = Color(0xFF334155);
}

const pageGradient = LinearGradient(
  begin: Alignment(-0.45, -1),
  end: Alignment(0.45, 1),
  colors: [Color(0xFFE4D9FB), Color(0xFFE2EBFD), Color(0xFFF8F7FF)],
  stops: [0, 0.42, 1],
);
const softGradient = LinearGradient(
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
  colors: [Color(0xFFD8CBFA), Color(0xFFCADCFB)],
);
const navGradient = LinearGradient(
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
  colors: [Color(0xFFE2D8FB), Color(0xFFD8E5FC)],
);
const toggleGradient = LinearGradient(colors: [Color(0xFFB9A6F4), Color(0xFF9FBDF5)]);

/// Off in widget tests, where the fonts cannot be fetched.
bool webFonts = true;

/// Figtree: titles and numbers.
TextStyle head(double size, {FontWeight weight = FontWeight.w800, Color color = C.ink}) {
  final s = TextStyle(fontSize: size, fontWeight: weight, color: color, fontFamily: webFonts ? null : 'Roboto');
  return webFonts ? GoogleFonts.figtree(textStyle: s) : s;
}

/// Noto Sans: everything else.
TextStyle body(double size, {FontWeight weight = FontWeight.w400, Color color = C.ink}) {
  final s = TextStyle(
    fontSize: size,
    fontWeight: weight,
    color: color,
    height: 1.35,
    fontFamily: webFonts ? null : 'Roboto',
  );
  return webFonts ? GoogleFonts.notoSans(textStyle: s) : s;
}
