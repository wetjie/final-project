import 'dart:async' show unawaited;
import 'dart:io' show File;

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter/foundation.dart' show LicenseEntryWithLineBreaks, LicenseRegistry;
import 'package:flutter/services.dart' show rootBundle;
import 'package:google_fonts/google_fonts.dart';
import 'package:path_provider/path_provider.dart';
import 'dart:ui' show PointerDeviceKind;

import 'src/api/api_client.dart';
import 'src/api/gaitsafe_api.dart';
import 'src/api/response_cache.dart';
import 'src/api/token_store.dart';
import 'src/firebase_push.dart';
import 'src/push.dart';
import 'src/session.dart';
import 'ui/auth_screens.dart';
import 'ui/language.dart';
import 'ui/live.dart';
import 'ui/sample_data.dart';
import 'ui/shell.dart';
import 'ui/tokens.dart';
import 'ui/widgets.dart';

/// The app joined to the server (`main.dart` opens it too):
/// `flutter run --dart-define=API_BASE_URL=http://SERVER:5000/api/v1`
const apiBaseUrl = String.fromEnvironment('API_BASE_URL');

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // the fonts ship with the app (google_fonts/): no download, no text changing when it arrives
  GoogleFonts.config.allowRuntimeFetching = false;
  LicenseRegistry.addLicense(() async* {
    for (final (family, file) in [('Figtree', 'Figtree-OFL.txt'), ('Noto Sans', 'NotoSans-OFL.txt')]) {
      yield LicenseEntryWithLineBreaks([family], await rootBundle.loadString('google_fonts/$file'));
    }
  });
  final (PushService push, dir) = await (startPush(), getApplicationSupportDirectory()).wait;
  // the last answers of the server, so the next opening shows them at once (docs/mobile-performance.md)
  final client = ApiClient(baseUrl: apiBaseUrl, tokens: SecureTokenStore())
    ..cache = ResponseCache(File('${dir.path}/last_data.json'));
  final session = Session(GaitSafeApi(client), push: push);
  live = LiveData(session);
  pullToRefresh = live!.refresh;
  AppLifecycleListener(onResume: live!.resumed); // lives as long as the app
  await live!.restoreTextScale(); // before the first frame, so the text does not jump (U42)
  await live!.restoreChecked(); // fall alerts already checked stay off Home
  await loadLanguage(); // the last choice on this phone, also for the login page (LG-02)
  runApp(const GaitSafeApp());
}

class GaitSafeApp extends StatelessWidget {
  const GaitSafeApp({super.key});

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<String>(valueListenable: language, builder: (context, code, _) => MaterialApp(
      title: 'GaitSafe AI',
      locale: Locale(code),
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      debugShowCheckedModeBanner: false,
      scrollBehavior: const _AnyPointer(),
      theme: ThemeData(
        useMaterial3: true,
        colorSchemeSeed: const Color(0xFF8E7BE6),
        scaffoldBackgroundColor: const Color(0xFFF8F7FF),
        pageTransitionsTheme: PageTransitionsTheme(
          builders: {for (final p in TargetPlatform.values) p: const CupertinoPageTransitionsBuilder()},
        ),
      ),
      builder: (context, child) => TextSizeScope(child: child!),
      home: const _Start(),
    ));
  }
}

/// Pull down also works with a mouse in the browser.
class _AnyPointer extends MaterialScrollBehavior {
  const _AnyPointer();

  @override
  Set<PointerDeviceKind> get dragDevices => PointerDeviceKind.values.toSet();
}

/// A stored session opens the app, at once with the data kept from last time when there is some (then checked and
/// refreshed behind it); otherwise the login page.
class _Start extends StatefulWidget {
  const _Start();

  @override
  State<_Start> createState() => _StartState();
}

class _StartState extends State<_Start> {
  late Future<bool> _ready = _open();

  Future<bool> _open() async {
    final l = live!;
    final session = l.session;
    final cache = session.api.client.cache;
    if (cache != null && await session.api.client.tokens.readRefreshToken() != null) {
      await cache.load();
      if (await l.openFromCache()) {
        unawaited(_update());
        return true;
      }
    }
    await session.start();
    if (session.state != SessionState.signedIn) return false;
    await live!.open(); // the trends follow behind the first screen
    return true;
  }

  /// Behind the kept data: the sign-in checked with the server, then everything fresh.
  Future<void> _update() async {
    final l = live!;
    final ok = await l.session.resume();
    if (ok == false) {
      if (mounted) setState(() => _ready = Future.value(false)); // no longer signed in: the login page
      return;
    }
    try {
      if (ok == null) throw ApiException(0, 'network_error', 'offline');
      await l.load();
    } on ApiException catch (e) {
      debugPrint('update after the quick start failed: ${e.code}');
      demo
        ..updateFailed = true
        ..changed();
    }
  }

  @override
  Widget build(BuildContext context) {
    if (apiBaseUrl.isEmpty) {
      return Scaffold(
        body: Center(child: Text('Build with --dart-define=API_BASE_URL=...', style: body(14, color: C.muted))),
      );
    }
    return FutureBuilder<bool>(
      future: _ready,
      builder: (context, snap) {
        if (snap.connectionState != ConnectionState.done) {
          return const Scaffold(body: Center(child: CircularProgressIndicator()));
        }
        return snap.data == true ? const Shell() : const LoginScreen();
      },
    );
  }
}
