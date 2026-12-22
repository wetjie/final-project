/// The family-side endpoints of docs/api.md. Camera endpoints are not here: the app is never a device.
library;

import 'dart:typed_data';

import 'api_client.dart';
import 'models.dart';

class GaitSafeApi {
  GaitSafeApi(this.client);
  final ApiClient client;

  // ---------------------------------------------------------------- accounts

  Future<FamilyMember> login(String email, String password) async {
    final r = await client.postPublic('/auth/login', {'email': email, 'password': password});
    return _signedIn(r.data as Json);
  }

  Future<FamilyMember> register({
    required String email,
    required String password,
    required String fullName,
    String? phone,
    String? relationship,
  }) async {
    final r = await client.postPublic('/auth/register', {
      'email': email,
      'password': password,
      'full_name': fullName,
      if (phone != null && phone.isNotEmpty) 'phone_number': phone,
      if (relationship != null && relationship.isNotEmpty) 'relationship': relationship,
    });
    return _signedIn(r.data as Json);
  }

  Future<FamilyMember> _signedIn(Json data) async {
    await client.saveTokens(data['tokens'] as Json);
    // a new sign-in starts the kept data afresh, with this member as `/me` (docs/mobile-performance.md)
    await client.cache?.clear();
    client.cache?.put('/me', null, ApiResponse(data['family_member'], const {}));
    return FamilyMember.fromJson(data['family_member'] as Json);
  }

  /// Revokes the refresh token on the server, then forgets it here (even if the server is unreachable).
  Future<void> logout() async {
    final token = await client.tokens.readRefreshToken();
    try {
      if (token != null) await client.post('/auth/logout', {'refresh_token': token});
    } on ApiException {
      // signing out locally still has to work offline
    } finally {
      await client.clearTokens();
    }
  }

  Future<FamilyMember> me() async => FamilyMember.fromJson((await client.get('/me')).data as Json);

  /// This phone receives the signed-in member's push notifications (Firebase Cloud Messaging token).
  Future<void> registerPushToken(String token, String platform) =>
      client.post('/me/push-token', {'token': token, 'platform': platform});

  /// Sign-out: stop pushing to this phone.
  Future<void> removePushToken(String token) => client.delete('/me/push-token', {'token': token});

  Future<FamilyMember> updateMe({String? fullName, String? phone, String? relationship}) async {
    final r = await client.patch('/me', {
      'full_name': ?fullName,
      if (phone != null) 'phone_number': phone.isEmpty ? null : phone,
      if (relationship != null) 'relationship': relationship.isEmpty ? null : relationship,
    });
    client.cache?.put('/me', null, r);
    return FamilyMember.fromJson(r.data as Json);
  }

  Future<bool> notificationsEnabled() async =>
      ((await client.get('/me/settings')).data as Json)['notification_enabled'] as bool;

  /// Forgot password (docs/app-issues.md U86): email a 6-digit code. The server answers the same for every email.
  Future<void> requestPasswordReset(String email) =>
      client.postPublic('/auth/password-reset/request', {'email': email});

  /// Set a new password with the emailed code; every phone of the account must then sign in again.
  Future<void> confirmPasswordReset(String email, String code, String newPassword) => client.postPublic(
    '/auth/password-reset/confirm',
    {'email': email, 'code': code, 'new_password': newPassword},
  );

  /// Change the password (docs/app-issues.md U49); other signed-in phones must sign in again.
  Future<void> changePassword(String current, String next) async {
    final data = (await client.post('/me/password', {'current_password': current, 'new_password': next})).data as Json;
    if (data['tokens'] != null) await client.saveTokens(data['tokens'] as Json); // this phone stays signed in
  }

  /// All of this member's settings, with what the server really does (docs/app-issues.md U41, U48).
  Future<MemberSettings> settings() async => MemberSettings.fromJson((await client.get('/me/settings')).data as Json);

  /// Change some settings (e.g. {'alert_camera': false}); returns all of them as saved.
  Future<MemberSettings> updateSettings(Json changes) async =>
      MemberSettings.fromJson((await client.put('/me/settings', changes)).data as Json);

  Future<bool> setNotificationsEnabled(bool on) async =>
      ((await client.put('/me/settings', {'notification_enabled': on})).data as Json)['notification_enabled'] as bool;

  // ---------------------------------------------------------------- elderly

  Future<List<Elderly>> elderly() async => [
    for (final e in (await client.get('/elderly')).data as List) Elderly.fromJson(e as Json),
  ];

  Future<Elderly> elderlyDetail(String id) async => Elderly.fromJson((await client.get('/elderly/$id')).data as Json);

  Future<Elderly> createElderly({required String fullName, int? age, String? gender, int? heightCm}) async {
    final r = await client.post('/elderly', {
      'full_name': fullName,
      'age': ?age,
      'gender': ?gender,
      'height_cm': ?heightCm,
    });
    return Elderly.fromJson(r.data as Json);
  }

  /// Only the given fields change; pass [clearHeight] to remove the height.
  Future<Elderly> updateElderly(
    String id, {
    String? fullName,
    int? age,
    String? gender,
    int? heightCm,
    bool clearHeight = false,
  }) async {
    final r = await client.patch('/elderly/$id', {
      'full_name': ?fullName,
      'age': ?age,
      'gender': ?gender,
      if (heightCm != null || clearHeight) 'height_cm': heightCm,
    });
    return Elderly.fromJson(r.data as Json);
  }

  Future<void> deleteElderly(String id) => client.delete('/elderly/$id');

  Future<void> shareElderly(String id, String email) => client.post('/elderly/$id/members', {'email': email});

  // ---------------------------------------------------------------- cameras

  Future<List<Device>> devices(String elderlyId) async => [
    for (final d in (await client.get('/elderly/$elderlyId/devices')).data as List) Device.fromJson(d as Json),
  ];

  /// The returned device carries `deviceKey`, shown once.
  Future<Device> registerDevice(
    String elderlyId, {
    required String name,
    double? vfovDeg,
    bool simulated = false,
  }) async {
    final r = await client.post('/elderly/$elderlyId/devices', {
      'name': name,
      'camera_vfov_deg': ?vfovDeg,
      if (simulated) 'is_simulated': true,
    });
    return Device.fromJson(r.data as Json);
  }

  Future<void> updateDevice(String elderlyId, String deviceId, {required double vfovDeg}) =>
      client.patch('/elderly/$elderlyId/devices/$deviceId', {'camera_vfov_deg': vfovDeg});

  /// Switch the camera's detection; it follows on its next control call (docs/camera-control.md).
  Future<Device> setDetection(String elderlyId, String deviceId, bool on) async => Device.fromJson(
    (await client.patch('/elderly/$elderlyId/devices/$deviceId', {'detection_wanted': on})).data as Json,
  );

  /// Bind the camera again (new Wi-Fi or server): a new device key, returned once; the old one stops working.
  Future<String?> newDeviceKey(String elderlyId, String deviceId) async =>
      Device.fromJson((await client.post('/elderly/$elderlyId/devices/$deviceId/key')).data as Json).deviceKey;

  /// Start or renew the live picture; the server stops it 15 s after the last call.
  Future<void> startPreview(String elderlyId, String deviceId) =>
      client.post('/elderly/$elderlyId/devices/$deviceId/preview');

  /// Stop the live picture; the server deletes its frame.
  Future<void> stopPreview(String elderlyId, String deviceId) =>
      client.delete('/elderly/$elderlyId/devices/$deviceId/preview');

  /// The kept frames of a camera walk (PGB1), or null when the recording is not kept.
  /// The frame that raised a live fall alert (LF-08); null when it is no longer kept.
  Future<Uint8List?> alertSnapshot(String notificationId) =>
      client.getImage('/notifications/$notificationId/snapshot');

  Future<Uint8List?> recordingBurst(String sessionId) =>
      client.getBytes('/recordings/$sessionId/burst', accept: 'application/octet-stream', expect: 'application/octet-stream');

  /// The latest live-picture frame (JPEG), or null when the camera has not sent a recent one.
  Future<Uint8List?> previewFrame(String elderlyId, String deviceId) =>
      client.getImage('/elderly/$elderlyId/devices/$deviceId/preview.jpg');

  /// The camera was moved: walk-by-walk personal baselines (sway) start again from now.
  Future<Device> deviceMoved(String elderlyId, String deviceId) async =>
      Device.fromJson((await client.post('/elderly/$elderlyId/devices/$deviceId/moved')).data as Json);

  Future<void> deleteDevice(String elderlyId, String deviceId) =>
      client.delete('/elderly/$elderlyId/devices/$deviceId');

  // ---------------------------------------------------------------- recordings

  Future<Page<RecordingSummary>> recordings(String elderlyId, {int limit = 20, int offset = 0}) async {
    final r = await client.get('/elderly/$elderlyId/recordings', query: {'limit': '$limit', 'offset': '$offset'});
    return Page([for (final s in r.data as List) RecordingSummary.fromJson(s as Json)], r.meta['total'] as int? ?? 0);
  }

  Future<Recording> recording(String id) async =>
      Recording.fromJson((await client.get('/recordings/$id')).data as Json);

  Future<void> deleteRecording(String id) => client.delete('/recordings/$id');

  Future<RecordingSummary> retryRecording(String id) async =>
      RecordingSummary.fromJson((await client.post('/recordings/$id/retry')).data as Json);

  Future<RecordingSummary> uploadRecording(
    String elderlyId, {
    required List<int> bytes,
    required String filename,
    required bool simulated,
    double? vfovDeg,
  }) async {
    final r = await client.upload(
      '/elderly/$elderlyId/recordings',
      field: 'video',
      bytes: bytes,
      filename: filename,
      fields: {'origin': simulated ? 'simulated' : 'local_video', if (vfovDeg != null) 'camera_vfov_deg': '$vfovDeg'},
    );
    return RecordingSummary.fromJson(r.data as Json);
  }

  // ---------------------------------------------------------------- trends, baseline, alerts

  /// Real walks only: simulated ones never show as a person's values (docs/app-issues.md F5).
  Future<Trend> trend(String elderlyId, String metric, int days) async => Trend.fromJson(
    (await client.get('/elderly/$elderlyId/trends', query: {'metric': metric, 'days': '$days', 'simulated': 'false'}))
            .data
        as Json,
  );

  Future<BaselineReport> baseline(String elderlyId, {required String view, required bool simulated}) async =>
      BaselineReport.fromJson(
        (await client.get(
              '/elderly/$elderlyId/baseline',
              query: {'view': view, 'simulated': simulated ? 'true' : 'false'},
            )).data
            as Json,
      );

  Future<DayAssessments> dayAssessments(String elderlyId, {int days = 14}) async => DayAssessments.fromJson(
    (await client.get('/elderly/$elderlyId/day-assessments', query: {'days': '$days'})).data as Json,
  );

  Future<Page<AlertItem>> alerts({int limit = 20, int offset = 0}) async {
    final r = await client.get('/notifications', query: {'limit': '$limit', 'offset': '$offset'});
    return Page(
      [for (final n in r.data as List) AlertItem.fromJson(n as Json)],
      r.meta['total'] as int? ?? 0,
      unread: r.meta['unread'] as int?,
    );
  }

  Future<void> markAlertRead(String id) => client.post('/notifications/$id/read');

  Future<void> markAllAlertsRead() => client.post('/notifications/read-all');
}
