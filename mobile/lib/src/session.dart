import 'package:flutter/widgets.dart';

import 'api/api_client.dart';
import 'api/models.dart';
import 'api/papa_go_api.dart';

enum SessionState { starting, signedOut, signedIn }

/// Who is signed in, the elderly people linked to them, and which one is shown.
class Session extends ChangeNotifier {
  Session(this.api) {
    api.client.onSessionLost = _lost;
  }

  final PapaGoApi api;
  SessionState state = SessionState.starting;
  FamilyMember? member;
  List<Elderly> elderly = const [];
  String? _selectedId;

  /// Bumped after an upload, delete or profile change so open screens reload.
  int revision = 0;

  Elderly? get selected {
    for (final e in elderly) {
      if (e.id == _selectedId) return e;
    }
    return elderly.isEmpty ? null : elderly.first;
  }

  /// Restores a session from the stored refresh token.
  Future<void> start() async {
    try {
      if (await api.client.refresh()) {
        member = await api.me();
        await reloadElderly();
        state = SessionState.signedIn;
      } else {
        state = SessionState.signedOut;
      }
    } on ApiException {
      // offline at start: ask to sign in rather than show stale data
      state = SessionState.signedOut;
    }
    notifyListeners();
  }

  Future<void> signIn(String email, String password) async {
    member = await api.login(email, password);
    await reloadElderly();
    state = SessionState.signedIn;
    notifyListeners();
  }

  Future<void> register({
    required String email,
    required String password,
    required String fullName,
    String? phone,
    String? relationship,
  }) async {
    member = await api.register(
      email: email,
      password: password,
      fullName: fullName,
      phone: phone,
      relationship: relationship,
    );
    elderly = const [];
    state = SessionState.signedIn;
    notifyListeners();
  }

  Future<void> signOut() async {
    await api.logout();
    _clear();
  }

  Future<void> reloadElderly() async {
    elderly = await api.elderly();
    notifyListeners();
  }

  void select(String elderlyId) {
    _selectedId = elderlyId;
    revision++;
    notifyListeners();
  }

  void setMember(FamilyMember m) {
    member = m;
    notifyListeners();
  }

  void changed() {
    revision++;
    notifyListeners();
  }

  void _lost() {
    if (state == SessionState.signedIn) _clear();
  }

  void _clear() {
    member = null;
    elderly = const [];
    _selectedId = null;
    state = SessionState.signedOut;
    notifyListeners();
  }
}

class SessionScope extends InheritedNotifier<Session> {
  const SessionScope({super.key, required Session session, required super.child}) : super(notifier: session);

  static Session of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<SessionScope>()!.notifier!;

  /// Without listening (for callbacks).
  static Session read(BuildContext context) => context.getInheritedWidgetOfExactType<SessionScope>()!.notifier!;
}
