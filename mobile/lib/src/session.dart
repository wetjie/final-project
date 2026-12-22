import 'dart:async';

import 'package:flutter/widgets.dart';

import 'api/api_client.dart';
import 'api/models.dart';
import 'api/gaitsafe_api.dart';
import 'push.dart';

enum SessionState { starting, signedOut, signedIn }

/// Who is signed in, the elderly people linked to them, and which one is shown.
class Session extends ChangeNotifier {
  Session(this.api, {this.push = const NoPush()}) {
    api.client.onSessionLost = _lost;
    _subs = [
      push.tokenRefresh.listen((token) {
        if (state == SessionState.signedIn) _registerPush(token);
      }),
      push.received.listen((_) => changed()),
      push.opened.listen((_) => alertOpened.value++),
    ];
  }

  final GaitSafeApi api;

  /// Push notifications for this phone ([NoPush] in tests and on the web).
  final PushService push;

  /// Bumped when a push notification is tapped: the shell then shows the Notifications tab.
  final alertOpened = ValueNotifier<int>(0);

  String? _pushToken;
  late final List<StreamSubscription<void>> _subs;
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
        await _loadMemberAndPeople(api);
        state = SessionState.signedIn;
        unawaited(_enablePush());
      } else {
        state = SessionState.signedOut;
      }
    } on ApiException {
      // offline at start: ask to sign in rather than show stale data
      state = SessionState.signedOut;
    }
    notifyListeners();
  }

  /// Opening with the data kept on the phone (docs/mobile-performance.md): the member and the people as last loaded,
  /// before any request. False when nothing usable was kept. [resume] then checks the sign-in with the server.
  Future<bool> startFromCache(GaitSafeApi kept) async {
    try {
      await _loadMemberAndPeople(kept);
    } on ApiException {
      member = null;
      elderly = const [];
      return false;
    }
    state = SessionState.signedIn;
    notifyListeners();
    return true;
  }

  /// After [startFromCache]: true when the server accepts the sign-in (member and people fresh), false when it no
  /// longer does (signed out, kept data forgotten), null when the server cannot be reached (the kept data stays).
  Future<bool?> resume() async {
    try {
      if (!await api.client.refresh()) {
        _clear();
        return false;
      }
      await _loadMemberAndPeople(api);
    } on ApiException {
      return null;
    }
    notifyListeners();
    unawaited(_enablePush());
    return true;
  }

  /// The member and the people side by side (one round trip less when the app opens).
  Future<void> _loadMemberAndPeople(GaitSafeApi from) async {
    final me = from.me();
    final people = from.elderly();
    await Future.wait<Object>([me, people]);
    member = await me;
    elderly = await people;
  }

  Future<void> signIn(String email, String password) async {
    member = await api.login(email, password);
    await reloadElderly();
    state = SessionState.signedIn;
    notifyListeners();
    unawaited(_enablePush());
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
    unawaited(_enablePush());
  }

  Future<void> signOut() async {
    final token = _pushToken;
    _pushToken = null;
    if (token != null) {
      try {
        await api.removePushToken(token); // this phone stops getting the member's alerts
      } on ApiException catch (e) {
        debugPrint('push token not removed on the server: ${e.code}'); // the phone's token is deleted below
      }
    }
    await _disablePush();
    await api.logout();
    _clear();
  }

  /// Push is optional: without permission, Firebase or a connection the app works as before (in-app alerts).
  Future<void> _enablePush() async {
    try {
      final token = await push.enable();
      if (token != null) await _registerPush(token);
    } catch (e) {
      debugPrint('push not enabled: $e');
    }
  }

  Future<void> _registerPush(String token) async {
    try {
      await api.registerPushToken(token, push.platform);
      _pushToken = token;
    } on ApiException catch (e) {
      debugPrint('push token not registered: ${e.code}');
    }
  }

  Future<void> _disablePush() async {
    try {
      await push.disable();
    } catch (e) {
      debugPrint('push token not deleted: $e');
    }
  }

  Future<void> reloadElderly() async {
    elderly = await api.elderly();
    notifyListeners();
  }

  void select(String elderlyId) {
    _selectedId = elderlyId;
    final m = member;
    if (m != null) {
      api.client.tokens.writeKept('last_person_${m.id}', elderlyId).catchError((Object e) => debugPrint('last person not kept: $e'));
    }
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
    if (state == SessionState.signedIn) {
      // the server can no longer be told; deleting the phone's token makes Firebase report it as unregistered
      _pushToken = null;
      unawaited(_disablePush());
      _clear();
    }
  }

  @override
  void dispose() {
    for (final s in _subs) {
      s.cancel();
    }
    alertOpened.dispose();
    super.dispose();
  }

  void _clear() {
    unawaited(api.client.cache?.clear()); // the next member must not see this one's data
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
