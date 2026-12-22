/// Push notifications for the signed-in family member (docs/m8-protocol.md, "Push").
///
/// The app only registers the phone and reacts to a tapped notification; the server decides what is sent.
/// Tests and the web build use [NoPush], so nothing here needs Firebase to run.
library;

/// What a push says about itself: the server's `data` (backend/app/push_fcm.py) and the words the phone would show.
class PushMessage {
  const PushMessage({this.id, this.alertType, this.text});
  final String? id; // the notification's id on the server
  final String? alertType;
  final String? text;

  bool get isFall => alertType == 'possible_fall';
}

abstract class PushService {
  /// Platform name the server stores with the token ('android' or 'ios').
  String get platform;

  /// Asks for permission if needed and returns this phone's token, or null when push is unavailable or refused.
  Future<String?> enable();

  /// Forgets this phone's token (sign-out), so a later sign-in gets a fresh one.
  Future<void> disable();

  /// New tokens issued while the app runs.
  Stream<String> get tokenRefresh;

  /// A notification arrived while the app was open (the phone shows nothing then): reload what is on screen, and
  /// warn of a possible fall (docs/app-issues.md U89).
  Stream<PushMessage> get received;

  /// The user tapped a notification (also the one that started the app).
  Stream<void> get opened;
}

class NoPush implements PushService {
  const NoPush();

  @override
  String get platform => 'none';

  @override
  Future<String?> enable() async => null;

  @override
  Future<void> disable() async {}

  @override
  Stream<String> get tokenRefresh => const Stream.empty();

  @override
  Stream<PushMessage> get received => const Stream.empty();

  @override
  Stream<void> get opened => const Stream.empty();
}
