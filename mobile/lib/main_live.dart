import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'dart:ui' show PointerDeviceKind;

import 'src/api/api_client.dart';
import 'src/api/papa_go_api.dart';
import 'src/api/token_store.dart';
import 'src/firebase_push.dart';
import 'src/push.dart';
import 'src/session.dart';
import 'ui/auth_screens.dart';
import 'ui/live.dart';
import 'ui/sample_data.dart';
import 'ui/shell.dart';
import 'ui/tokens.dart';
import 'ui/widgets.dart';

/// The new design joined to the server. `main.dart` keeps the old screens until this is checked on a phone:
/// `flutter run -t lib/main_live.dart --dart-define=API_BASE_URL=http://SERVER:5000/api/v1`
const apiBaseUrl = String.fromEnvironment('API_BASE_URL');

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final PushService push = await startPush();
  final session = Session(PapaGoApi(ApiClient(baseUrl: apiBaseUrl, tokens: SecureTokenStore())), push: push);
  live = LiveData(session);
  pullToRefresh = live!.load;
  runApp(const GaitSafeApp());
}

class GaitSafeApp extends StatelessWidget {
  const GaitSafeApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'GaitSafe AI',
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
      builder: (context, child) => ListenableBuilder(
        listenable: demo,
        child: child,
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(demo.textScale)),
          child: child!,
        ),
      ),
      home: const _Start(),
    );
  }
}

/// Pull down also works with a mouse in the browser.
class _AnyPointer extends MaterialScrollBehavior {
  const _AnyPointer();

  @override
  Set<PointerDeviceKind> get dragDevices => PointerDeviceKind.values.toSet();
}

/// A stored session opens the app; otherwise the login page.
class _Start extends StatefulWidget {
  const _Start();

  @override
  State<_Start> createState() => _StartState();
}

class _StartState extends State<_Start> {
  late final Future<bool> _ready = _open();

  Future<bool> _open() async {
    final session = live!.session;
    await session.start();
    if (session.state != SessionState.signedIn) return false;
    await live!.load();
    return true;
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
