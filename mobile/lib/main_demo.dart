import 'dart:ui';

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import 'ui/auth_screens.dart';
import 'ui/sample_data.dart';
import 'ui/tokens.dart';

/// The new design with sample data and no server:
/// `flutter run -t lib/main_demo.dart`. `main.dart` stays the connected app until the two are joined.
void main() => runApp(const DemoApp());

class DemoApp extends StatelessWidget {
  const DemoApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'GaitSafe AI',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorSchemeSeed: const Color(0xFF8E7BE6),
        scaffoldBackgroundColor: const Color(0xFFF8F7FF),
        // the same sliding page and swipe-back on every platform
        pageTransitionsTheme: PageTransitionsTheme(
          builders: {
            for (final p in TargetPlatform.values) p: const CupertinoPageTransitionsBuilder(),
          },
        ),
      ),
      scrollBehavior: const _Bouncy(),
      // a strip above every page for the tag, so it never covers content
      builder: (context, child) {
        final media = MediaQuery.of(context);
        return ListenableBuilder(
          listenable: demo,
          child: child,
          builder: (context, child) => Stack(
            children: [
              MediaQuery(
                data: media.copyWith(
                  padding: media.padding.copyWith(top: media.padding.top + 18),
                  textScaler: TextScaler.linear(demo.textScale),
                ),
                child: child!,
              ),
              const _SampleTag(),
            ],
          ),
        );
      },
      home: const LoginScreen(),
    );
  }
}

class _Bouncy extends MaterialScrollBehavior {
  const _Bouncy();

  @override
  ScrollPhysics getScrollPhysics(BuildContext context) => const BouncingScrollPhysics();

  @override
  Set<PointerDeviceKind> get dragDevices => PointerDeviceKind.values.toSet();
}

/// Everything shown is placeholder data, so the app says so. Tapping steps through the four Home states.
class _SampleTag extends StatelessWidget {
  const _SampleTag();

  @override
  Widget build(BuildContext context) {
    return Positioned(
      top: MediaQuery.paddingOf(context).top + 2,
      left: 0,
      right: 0,
      child: Center(
        child: ListenableBuilder(
          listenable: demo,
          builder: (context, _) => Semantics(
            button: true,
            label: 'Sample data. Change the Home state',
            child: GestureDetector(
              onTap: demo.nextHome,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                decoration: BoxDecoration(color: const Color(0xCCFFFFFF), borderRadius: BorderRadius.circular(999)),
                child: Text(
                  'Sample data',
                  style: body(10, weight: FontWeight.w600, color: C.violetSoft).copyWith(decoration: TextDecoration.none),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
