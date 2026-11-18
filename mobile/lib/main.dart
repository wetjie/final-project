import 'package:flutter/material.dart';

import 'src/api/api_client.dart';
import 'src/api/papa_go_api.dart';
import 'src/api/token_store.dart';
import 'src/firebase_push.dart';
import 'src/screens/auth_screens.dart';
import 'src/screens/home_shell.dart';
import 'src/session.dart';
import 'src/theme.dart';

/// Set at build time: `flutter run --dart-define=API_BASE_URL=http://SERVER:5000/api/v1`
const apiBaseUrl = String.fromEnvironment('API_BASE_URL');

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final push = await startPush();
  final session = Session(PapaGoApi(ApiClient(baseUrl: apiBaseUrl, tokens: SecureTokenStore())), push: push);
  runApp(PapaGoApp(session: session));
  if (apiBaseUrl.isNotEmpty) session.start();
}

class PapaGoApp extends StatelessWidget {
  const PapaGoApp({super.key, required this.session});
  final Session session;

  @override
  Widget build(BuildContext context) {
    return SessionScope(
      session: session,
      child: MaterialApp(
        title: 'GaitSafe AI',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(),
        home: const _Root(),
      ),
    );
  }
}

class _Root extends StatelessWidget {
  const _Root();

  @override
  Widget build(BuildContext context) {
    if (apiBaseUrl.isEmpty) {
      return const Scaffold(
        body: SafeArea(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
              'This build has no server address. Build it with '
              '--dart-define=API_BASE_URL=http://<server>:5000/api/v1',
            ),
          ),
        ),
      );
    }
    final session = SessionScope.of(context);
    return switch (session.state) {
      SessionState.starting => const Scaffold(body: Center(child: CircularProgressIndicator())),
      SessionState.signedOut => const SignInScreen(),
      SessionState.signedIn when session.elderly.isEmpty => const AddElderlyScreen(firstRun: true),
      SessionState.signedIn => const HomeShell(),
    };
  }
}
