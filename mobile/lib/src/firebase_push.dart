import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';

import 'push.dart';

/// Firebase Cloud Messaging on Android. Firebase reads its settings from android/app/google-services.json
/// (git-ignored; Firebase console > Project settings > Your apps).
class FirebasePush implements PushService {
  FirebasePush._();

  static Future<PushService> create() async {
    await Firebase.initializeApp();
    return FirebasePush._();
  }

  FirebaseMessaging get _fcm => FirebaseMessaging.instance;

  @override
  String get platform => 'android';

  @override
  Future<String?> enable() async {
    final settings = await _fcm.requestPermission(); // the Android 13+ notification permission dialog
    if (settings.authorizationStatus == AuthorizationStatus.denied) return null;
    final token = _fcm.onRegistered.first; // listen before registering, so the answer is not missed
    await _fcm.register();
    return token.timeout(const Duration(seconds: 30));
  }

  @override
  Future<void> disable() => _fcm.unregister();

  /// Every registration, including a new token issued later.
  @override
  Stream<String> get tokenRefresh => _fcm.onRegistered;

  @override
  Stream<PushMessage> get received => FirebaseMessaging.onMessage.map((m) => PushMessage(
    id: m.data['notification_id'] as String?,
    alertType: m.data['alert_type'] as String?,
    text: m.notification?.body,
  ));

  @override
  Stream<void> get opened async* {
    if (await _fcm.getInitialMessage() != null) yield null; // the tap that started the app
    yield* FirebaseMessaging.onMessageOpenedApp.map((_) {});
  }
}

/// Firebase push on Android; elsewhere (web, tests) and if Firebase cannot start, the app works without it.
Future<PushService> startPush() async {
  if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return const NoPush();
  try {
    return await FirebasePush.create();
  } catch (e) {
    debugPrint('Firebase not started, no push notifications: $e');
    return const NoPush();
  }
}
