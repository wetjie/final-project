/// Typed views of the backend JSON (backend/app/models.py `to_dict` / `summary`).
/// Field names follow the API; nothing here invents a value the server did not send.
library;

typedef Json = Map<String, dynamic>;

DateTime? _time(Object? v) => v == null ? null : DateTime.parse(v as String).toLocal();
double? _num(Object? v) => (v as num?)?.toDouble();

class FamilyMember {
  FamilyMember.fromJson(Json j)
    : id = j['id'] as String,
      email = j['email'] as String?,
      fullName = j['full_name'] as String,
      phoneNumber = j['phone_number'] as String?,
      relationship = j['relationship'] as String?;

  final String id;
  final String? email;
  final String fullName;
  final String? phoneNumber;
  final String? relationship;
}

class Elderly {
  Elderly.fromJson(Json j)
    : id = j['id'] as String,
      fullName = j['full_name'] as String,
      age = j['age'] as int?,
      gender = j['gender'] as String?,
      heightCm = j['height_cm'] as int?,
      familyMembers = [for (final m in (j['family_members'] as List? ?? const [])) (m as Json)['full_name'] as String];

  final String id;
  final String fullName;
  final int? age;
  final String? gender;
  final int? heightCm;

  /// Only filled by `GET /elderly/{id}`.
  final List<String> familyMembers;
}

class Device {
  Device.fromJson(Json j)
    : id = j['id'] as String,
      name = j['name'] as String,
      isSimulated = j['is_simulated'] as bool? ?? false,
      status = j['status'] as String,
      lastSeenAt = _time(j['last_seen_at']),
      firmwareVersion = j['firmware_version'] as String?,
      lastHeartbeat = j['last_heartbeat'] as Json?,
      cameraVfovDeg = _num(j['camera_vfov_deg']),
      placedAt = _time(j['placed_at']),
      detectionWanted = j['detection_wanted'] as bool? ?? false,
      detectionOn = j['detection_on'] as bool?,
      activityState = (j['activity'] as Json?)?['state'] as String?,
      activityEstimated = (j['activity'] as Json?)?['estimated'] as bool? ?? false,
      deviceKey = j['device_key'] as String?;

  final String id;
  final String name;
  final bool isSimulated;

  /// What the camera is doing now, worked out by the server from contact times (supervisor's request, 4 Dec 2026):
  /// never_seen, live_picture, uploading, recording (estimated), watching, idle, not_responding, offline.
  final String? activityState;
  final bool activityEstimated;

  /// never_seen | online | offline, computed by the server from real contact only.
  final String status;
  final DateTime? lastSeenAt;
  final String? firmwareVersion;
  final Json? lastHeartbeat;
  final double? cameraVfovDeg;

  /// When the family last said the camera was moved; null = not moved since it was registered.
  final DateTime? placedAt;

  /// The family's detection switch (docs/camera-control.md); the camera follows it within about 5 s.
  final bool detectionWanted;

  /// Whether detection is on, as the camera last reported it; null = it has not reported yet.
  final bool? detectionOn;

  /// Only present in the response that registered the camera.
  final String? deviceKey;
}

class RecordingSummary {
  RecordingSummary.fromJson(Json j)
    : id = j['id'] as String,
      origin = j['origin'] as String,
      status = j['status'] as String,
      capturedAt = _time(j['captured_at'])!,
      finishedAt = _time(j['finished_at']),
      qualityPassed = j['quality_passed'] as bool?,
      view = j['view'] as String?,
      cycles = j['cycles_detected'] as int?,
      swayPeak = _num(j['sway_peak']),
      outcome = j['assessment_outcome'] as String?,
      errorCode = j['error_code'] as String?,
      issueCode = (j['quality_issue'] as Json?)?['code'] as String?,
      issueMessage = (j['quality_issue'] as Json?)?['message'] as String?,
      attentionLevel = (j['attention'] as Json?)?['level'] as String?,
      attentionBasis = (j['attention'] as Json?)?['basis'] as String?,
      attentionMetrics = [for (final m in (j['attention'] as Json?)?['metrics'] as List? ?? const []) m.toString()];

  /// Yellow walk (docs/yellow-walk-plan.md): yellow | none | not_judged, null from an older server or before it was
  /// checked; `own_range` (his usual walking) or `model` (before his own range exists); the server names of the
  /// metrics that are off.
  final String? attentionLevel;
  final String? attentionBasis;
  final List<String> attentionMetrics;

  /// Why there is no result (docs/app-issues.md U22): the failure's code, e.g. `upload_incomplete`, or the first
  /// quality issue of a walk that did not pass, e.g. `low_frame_rate`, with the engine's own sentence.
  final String? errorCode;
  final String? issueCode;
  final String? issueMessage;

  final String id;

  /// device | local_video | simulated
  final String origin;

  /// receiving | queued | processing | done | failed
  final String status;
  final DateTime capturedAt;
  final DateTime? finishedAt;
  final bool? qualityPassed;
  final String? view;
  final int? cycles;
  final double? swayPeak;

  /// flagged | no_flag_raised | not_assessed (null until analysed)
  final String? outcome;

  bool get isSimulated => origin == 'simulated';
  bool get isBusy => status == 'receiving' || status == 'queued' || status == 'processing';
}

class Metric {
  Metric.fromJson(this.name, Json j)
    : value = _num(j['value']),
      unit = j['unit'] as String,
      status = j['status'] as String,
      note = j['note'] as String?;

  final String name;
  final double? value;
  final String unit;

  /// measured | estimated | unavailable
  final String status;
  final String? note;
}

class Assessment {
  Assessment.fromJson(Json j)
    : method = j['method'] as String,
      outcome = j['outcome'] as String,
      reasons = [for (final r in j['reasons'] as List? ?? const []) r.toString()],
      modelVersion = j['model_version'] as String?,
      disclaimer = j['disclaimer'] as String;

  /// experimental_rules | random_forest
  final String method;
  final String outcome;
  final List<String> reasons;
  final String? modelVersion;
  final String disclaimer;
}

class QualityIssue {
  QualityIssue.fromJson(Json j) : code = j['code'] as String, message = j['message'] as String;
  final String code;
  final String message;
}

class Analysis {
  Analysis.fromJson(Json j)
    : qualityPassed = (j['quality'] as Json)['passed'] as bool,
      view = (j['quality'] as Json)['view'] as String?,
      fps = _num((j['quality'] as Json)['fps']),
      durationS = _num((j['quality'] as Json)['duration_s']),
      issues = [
        for (final i in (j['quality'] as Json)['issues'] as List? ?? const []) QualityIssue.fromJson(i as Json),
      ],
      cyclesDetected = j['cycles_detected'] as int? ?? 0,
      swayPeak = _num((j['sway'] as Json?)?['peak']),
      metrics = [for (final e in (j['metrics'] as Json? ?? const {}).entries) Metric.fromJson(e.key, e.value as Json)],
      warnings = [for (final w in j['warnings'] as List? ?? const []) w.toString()],
      assessment = j['assessment'] == null ? null : Assessment.fromJson(j['assessment'] as Json);

  final bool qualityPassed;
  final String? view;
  final double? fps;
  final double? durationS;
  final List<QualityIssue> issues;
  final int cyclesDetected;
  final double? swayPeak;
  final List<Metric> metrics;
  final List<String> warnings;
  final Assessment? assessment;
}

class Recording {
  Recording.fromJson(Json j)
    : summary = RecordingSummary.fromJson(j),
      errorCode = (j['error'] as Json?)?['code'] as String?,
      errorMessage = (j['error'] as Json?)?['message'] as String?,
      videoStored = (j['video'] as Json?)?['stored'] as bool? ?? false,
      analysis = j['analysis'] == null ? null : Analysis.fromJson(j['analysis'] as Json);

  final RecordingSummary summary;
  final String? errorCode;
  final String? errorMessage;
  final bool videoStored;
  final Analysis? analysis;
}

class TrendPoint {
  TrendPoint.fromJson(Json j)
    : sessionId = j['session_id'] as String,
      capturedAt = _time(j['captured_at'])!,
      value = _num(j['value'])!,
      cycles = j['cycles'] as int? ?? 0,
      view = j['view'] as String?,
      origin = j['origin'] as String,
      status = j['status'] as String,
      note = j['note'] as String?;

  final String sessionId;
  final DateTime capturedAt;
  final double value;
  final int cycles;
  final String? view;
  final String origin;
  final String status;
  final String? note;
}

class DailyValue {
  DailyValue.fromJson(Json j)
    : date = DateTime.parse(j['date'] as String),
      walks = j['walks'] as int? ?? 0,
      cycles = j['cycles'] as int?,
      value = _num(j['value']),
      reliable = j['reliable'] as bool? ?? false;

  /// The server's local day (LOCAL_TIMEZONE), not converted.
  final DateTime date;
  final int walks;
  final int? cycles;
  final double? value;
  final bool reliable;
}

class Trend {
  Trend.fromJson(Json j)
    : metric = j['metric'] as String,
      unit = j['unit'] as String?,
      days = j['days'] as int,
      points = [for (final p in j['points'] as List) TrendPoint.fromJson(p as Json)],
      daily = [for (final d in j['daily'] as List) DailyValue.fromJson(d as Json)],
      simulatedPoints = j['simulated_points'] as int? ?? 0;

  final String metric;
  final String? unit;
  final int days;
  final List<TrendPoint> points;
  final List<DailyValue> daily;
  final int simulatedPoints;
}

class BaselineMetric {
  BaselineMetric.fromJson(Json j)
    : metric = j['metric'] as String,
      status = j['status'] as String,
      baselineDays = j['baseline_days'] as int,
      neededDays = j['needed_days'] as int,
      today = j['today'] == null ? null : DailyValue.fromJson(j['today'] as Json),
      mean = _num(j['mean']),
      sd = _num(j['sd']),
      limit = _num(j['limit']);

  final String metric;

  /// building_baseline | no_data_today | too_few_cycles_today | within_personal_range | changed | outside_personal_range_info
  final String status;
  final int baselineDays;
  final int neededDays;
  final DailyValue? today;
  final double? mean;
  final double? sd;
  final double? limit;
}

class BaselineReport {
  BaselineReport.fromJson(Json j)
    : view = j['view'] as String,
      simulated = j['simulated'] as bool,
      alertMetric = j['alert_metric'] as String,
      metrics = [for (final m in j['metrics'] as List) BaselineMetric.fromJson(m as Json)],
      note = j['note'] as String;

  final String view;
  final bool simulated;
  final String alertMetric;
  final List<BaselineMetric> metrics;
  final String note;
}

/// GET/PUT /me/settings: the member's switches, and the server's real camera-offline time and recording retention.
class MemberSettings {
  MemberSettings.fromJson(Json j)
    : pushOn = j['notification_enabled'] as bool,
      sway = j['alert_sway'] as bool? ?? true,
      walking = j['alert_walking'] as bool? ?? true,
      camera = j['alert_camera'] as bool? ?? true,
      cameraOfflineAfterS = (j['camera_offline_after_s'] as num?)?.toInt(),
      retentionHours = (j['recording_retention_hours'] as num?)?.toInt(),
      language = j['language'] as String? ?? 'en';

  final bool pushOn, sway, walking, camera;
  /// en | zh: the app's language and the language of this member's alerts and pushes (docs/language-protocol.md).
  final String language;
  final int? cameraOfflineAfterS;
  final int? retentionHours;
}

class AlertItem {
  AlertItem.fromJson(Json j)
    : id = j['id'] as String,
      elderlyId = j['elderly_id'] as String?,
      sessionId = j['session_id'] as String?,
      alertType = j['alert_type'] as String,
      message = j['message'] as String,
      isSimulated = j['is_simulated'] as bool? ?? false,
      pushStatus = j['push_status'] as String,
      isRead = j['is_read'] as bool,
      createdAt = _time(j['created_at'])!,
      details = j['details'] as Json?;

  /// What the alert was based on (e.g. `sway_anomaly`: score, limit, at_s, walks); may be absent.
  final Json? details;
  Json? get _sway => details?['sway_anomaly'] as Json?;

  /// A live fall alert keeps the frame that raised it, seen in the app only (docs/live-fall-protocol.md LF-08).
  bool get hasSnapshot => details?['snapshot'] != null;
  bool get isLive => details?['live'] == true;
  double? get swayScore => _num(_sway?['score']);
  double? get swayLimit => _num(_sway?['limit']);
  double? get swayAtS => _num(_sway?['at_s']);
  int? get swayWalks => (_sway?['walks'] as num?)?.toInt();

  final String id;
  final String? elderlyId;
  final String? sessionId;
  final String alertType;
  final String message;
  final bool isSimulated;
  final String pushStatus;
  final bool isRead;
  final DateTime createdAt;
}

class Page<T> {
  Page(this.items, this.total, {this.unread});
  final List<T> items;
  final int total;
  final int? unread;
}

/// Daily pooled assessment (docs/m4-daily-protocol.md): `isFinal` false is "today so far" and never alerts.
class DayAssessment {
  DayAssessment.fromJson(Json j)
    : date = DateTime.parse(j['date'] as String),
      view = j['view'] as String,
      simulated = j['simulated'] as bool? ?? false,
      isFinal = j['final'] as bool? ?? false,
      walks = j['walks'] as int? ?? 0,
      strides = j['strides'] as int? ?? 0,
      method = j['method'] as String,
      outcome = j['outcome'] as String,
      reasons = [for (final r in j['reasons'] as List? ?? const []) r.toString()],
      modelVersion = j['model_version'] as String?,
      disclaimer = j['disclaimer'] as String,
      attentionLevel = (j['attention'] as Json?)?['level'] as String?,
      attentionBasis = (j['attention'] as Json?)?['basis'] as String?,
      attentionMetrics = [for (final m in (j['attention'] as Json?)?['metrics'] as List? ?? const []) m.toString()];

  /// The day's yellow level (docs/yellow-walk-plan.md), as on [RecordingSummary].
  final String? attentionLevel;
  final String? attentionBasis;
  final List<String> attentionMetrics;

  /// The server's local day.
  final DateTime date;
  final String view;
  final bool simulated;
  final bool isFinal;
  final int walks;
  final int strides;
  final String method;
  final String outcome;
  final List<String> reasons;
  final String? modelVersion;
  final String disclaimer;
}

class DayAssessments {
  DayAssessments.fromJson(Json j)
    : today = [for (final d in j['today'] as List) DayAssessment.fromJson(d as Json)],
      days = [for (final d in j['days'] as List) DayAssessment.fromJson(d as Json)];
  final List<DayAssessment> today;
  final List<DayAssessment> days;
}
