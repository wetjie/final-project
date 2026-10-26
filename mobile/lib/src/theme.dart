/// Design tokens (mobile/DESIGN.md). The brand (GaitSafe AI blue and logo) comes from the owner's
/// FYP1 prototype; the structure follows well-known health apps (Apple Health summary cards,
/// iOS grouped lists, one focal number per screen as in Oura / Google Fit): a flat grey page,
/// white cards without borders or shadows, four text sizes, one colour per category.
library;

import 'package:flutter/material.dart';

@immutable
class PapaColors extends ThemeExtension<PapaColors> {
  const PapaColors();

  // neutrals
  final Color page = const Color(0xFFF2F4F8);
  final Color card = const Color(0xFFFFFFFF);
  final Color ink = const Color(0xFF0F172A);
  final Color inkSoft = const Color(0xFF475569);
  final Color inkMuted = const Color(0xFF5B6475);
  final Color separator = const Color(0xFFE5E7EB);
  final Color fill = const Color(0xFFF1F3F7); // fields, segmented control track

  // brand (prototype)
  final Color primary = const Color(0xFF003C90);
  final Color onPrimary = const Color(0xFFFFFFFF);

  // one colour per category, each ≥ 4.5:1 on white
  final Color walking = const Color(0xFF0F52BA);
  final Color baseline = const Color(0xFF4F46E5);
  final Color device = const Color(0xFF00695C);
  final Color flag = const Color(0xFFA14A04); // flagged walk, cadence change: "look at this"
  final Color ok = const Color(0xFF166534); // "no alert today" (a fact about alerts)
  final Color urgent = const Color(0xFFB91C1C); // 999 advice and destructive actions only
  final Color simulated = const Color(0xFF6B4FA3);

  /// Neutral on purpose: "no flag raised" is not "normal".
  final Color quiet = const Color(0xFF475569);

  /// 12 % tint of a category colour, for icon backgrounds.
  Color tint(Color c) => Color.alphaBlend(c.withValues(alpha: 0.12), card);

  static const light = PapaColors();

  @override
  PapaColors copyWith() => this;

  @override
  PapaColors lerp(ThemeExtension<PapaColors>? other, double t) => this;
}

extension PapaTheme on BuildContext {
  PapaColors get colors => Theme.of(this).extension<PapaColors>()!;
  TextTheme get text => Theme.of(this).textTheme;
}

const _figures = [FontFeature.tabularFigures()];

/// Four sizes only: 32 large title, 20 section / value, 16 body, 13 caption.
ThemeData buildTheme() {
  const c = PapaColors.light;
  final scheme = ColorScheme.fromSeed(seedColor: c.walking).copyWith(
    primary: c.primary,
    onPrimary: c.onPrimary,
    surface: c.card,
    onSurface: c.ink,
    onSurfaceVariant: c.inkSoft,
    outline: c.separator,
    outlineVariant: c.separator,
    error: c.urgent,
  );
  final text = TextTheme(
    displaySmall: TextStyle(fontSize: 32, height: 1.15, fontWeight: FontWeight.w800, color: c.ink, letterSpacing: -0.8),
    headlineSmall: TextStyle(
      fontSize: 28,
      height: 1.15,
      fontWeight: FontWeight.w700,
      color: c.ink,
      letterSpacing: -0.5,
    ),
    titleLarge: TextStyle(fontSize: 20, height: 1.25, fontWeight: FontWeight.w700, color: c.ink, letterSpacing: -0.3),
    titleMedium: TextStyle(fontSize: 16, height: 1.3, fontWeight: FontWeight.w600, color: c.ink),
    bodyLarge: TextStyle(fontSize: 16, height: 1.4, color: c.ink),
    bodyMedium: TextStyle(fontSize: 15, height: 1.4, color: c.inkSoft),
    bodySmall: TextStyle(fontSize: 13, height: 1.35, color: c.inkMuted),
    labelLarge: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
    labelMedium: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: c.inkMuted),
  );

  OutlineInputBorder border(Color color, [double width = 1]) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(12),
    borderSide: BorderSide(color: color, width: width),
  );

  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: c.page,
    textTheme: text,
    extensions: const [PapaColors.light],
    appBarTheme: AppBarTheme(
      backgroundColor: c.page,
      foregroundColor: c.primary,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: true,
      titleTextStyle: text.titleMedium,
    ),
    dividerTheme: DividerThemeData(color: c.separator, thickness: 0.8, space: 0.8),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: c.primary,
        foregroundColor: c.onPrimary,
        minimumSize: const Size(64, 52),
        textStyle: text.labelLarge,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(64, 50),
        textStyle: text.labelLarge,
        foregroundColor: c.primary,
        side: BorderSide(color: c.separator),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: c.primary,
        minimumSize: const Size(44, 44),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: c.fill,
      hintStyle: const TextStyle(color: Color(0xFF8A93A3), fontSize: 16),
      prefixIconColor: c.inkMuted,
      border: border(Colors.transparent),
      enabledBorder: border(Colors.transparent),
      focusedBorder: border(c.primary, 1.6),
      errorBorder: border(c.urgent),
      focusedErrorBorder: border(c.urgent, 1.6),
      floatingLabelBehavior: FloatingLabelBehavior.never,
      helperStyle: TextStyle(color: c.inkMuted, fontSize: 13),
      helperMaxLines: 3,
      errorMaxLines: 3,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15),
    ),
    switchTheme: SwitchThemeData(
      trackColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? c.ok : null),
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: SegmentedButton.styleFrom(
        backgroundColor: c.fill,
        selectedBackgroundColor: c.card,
        selectedForegroundColor: c.ink,
        foregroundColor: c.inkSoft,
        side: BorderSide.none,
        textStyle: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: c.card,
      surfaceTintColor: Colors.transparent,
      indicatorColor: Colors.transparent,
      height: 64,
      labelTextStyle: WidgetStateProperty.resolveWith(
        (s) => TextStyle(
          fontSize: 11.5,
          fontWeight: FontWeight.w600,
          color: s.contains(WidgetState.selected) ? c.primary : c.inkMuted,
        ),
      ),
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(size: 26, color: s.contains(WidgetState.selected) ? c.primary : c.inkMuted),
      ),
    ),
    snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
    dialogTheme: DialogThemeData(
      backgroundColor: c.card,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
    ),
    bottomSheetTheme: BottomSheetThemeData(backgroundColor: c.card, surfaceTintColor: Colors.transparent),
    popupMenuTheme: PopupMenuThemeData(color: c.card, surfaceTintColor: Colors.transparent),
  );
}

/// Numbers line up (tabular figures).
TextStyle figures(TextStyle? s) => (s ?? const TextStyle()).copyWith(fontFeatures: _figures);
