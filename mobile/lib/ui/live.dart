/// Fills the new design with what `/api/v1` returns. Nothing here invents a value: a metric the server has
/// not measured shows as a dash. The model's day result stays out of the alerts (MODEL_FLAG_ALERTS=off).
library;

import 'package:flutter/foundation.dart';
import 'package:intl/intl.dart';

import '../src/api/models.dart' as api;
import '../src/session.dart';
import 'camera_binding.dart';
import 'camera_picture.dart';
import 'sample_data.dart';

/// Set by `main.dart`; null in the sample build.
LiveData? live;

/// The days the person's alerts mark: a sway check outranks a walking change. Simulated alerts (tests, demo devices)
/// stay in the inbox only and never colour a real day (found 20 Nov 2026, after the simulated push test).
Map<String, Day> dayKindsFrom(Iterable<api.AlertItem> inbox) {
  final kinds = <String, Day>{};
  for (final a in inbox.where((a) => !a.isSimulated)) {
    final key = _dayLabel.format(a.createdAt);
    if (a.alertType == 'sway_change') {
      kinds[key] = Day.check;
    } else if (a.alertType == 'gait_change' && kinds[key] != Day.check) {
      kinds[key] = Day.look;
    }
  }
  return kinds;
}

const dash = '–';
final _dayLabel = DateFormat('EEE d MMM');
final _time = DateFormat('HH:mm');

String _fmt(double? v, int digits) => v == null ? dash : v.toStringAsFixed(digits);

class _Source {
  const _Source(this.base, this.apiName, this.digits);
  final Metric base;
  final String apiName;
  final int digits;
}

const _sources = [
  _Source(sampleCadence, 'cadence', 0),
  _Source(sampleStrideTime, 'stride_time', 2),
  _Source(sampleStance, 'stance_pct_left', 0),
  _Source(sampleVariability, 'stride_time_variability', 1),
  _Source(sampleSpeed, 'walking_speed', 2),
  _Source(sampleStrideLength, 'stride_length', 2),
  _Source(sampleStepWidth, 'step_width', 2),
];

class LiveData {
  LiveData(this.session) {
    demo
      ..live = true
      ..onRead = _read
      ..onReadAll = _readAll
      ..loadWalk = _walkValues
      ..onToggle = _toggle;
    demo.toggles['clips'] = false; // alert recordings start off in the connected app
    // A push tapped, or arriving while the app is open: fetch again so the new alert is listed (real phone, 19 Nov 2026).
    session.alertOpened.addListener(_afterPush);
    session.push.received.listen((_) => _afterPush());
  }

  void _afterPush() {
    if (session.state != SessionState.signedIn) return;
    load().catchError((Object e) => debugPrint('reload after push failed: $e'));
  }

  final Session session;
  Set<String> _swaySessions = {};
  bool _opened = false;
  bool _picked = false;

  /// Everything the first screens show. Errors reach the caller as ApiException.
  Future<void> load() async {
    final member = session.member;
    final d = demo;
    if (!_picked && session.elderly.length > 1) await _openLatestPerson();
    _picked = true;
    final person = session.selected;
    if (member != null) {
      d.userName = member.fullName;
      d.email = member.email ?? '';
      d.phone = member.phoneNumber ?? '';
      d.relation = member.relationship ?? '';
    }
    final now = DateTime.now();
    if (person == null) {
      d.setLive(days: const [], walks: const {}, alerts: const [], metrics: const {}, home: HomeState.green,
          todayLabel: _dayLabel.format(now));
      return;
    }
    final detail = await session.api.elderlyDetail(person.id);
    final recordingsPage = await session.api.recordings(person.id, limit: 100);
    final inboxPage = await session.api.alerts(limit: 100);
    final devices = await session.api.devices(person.id);
    final baseline = await session.api.baseline(person.id, view: 'front', simulated: false);
    d.toggles['push'] = await session.api.notificationsEnabled();
    final recordings = recordingsPage.items.where((r) => !r.isSimulated).toList();
    final inbox = inboxPage.items.where((a) => a.elderlyId == person.id).toList();
    final trends = await Future.wait([for (final s in _sources) session.api.trend(person.id, s.apiName, 365)]);
    final assessed = await session.api.dayAssessments(person.id, days: 30);

    d
      ..elderName = detail.fullName
      ..elderAge = detail.age?.toString() ?? ''
      ..elderGender = switch (detail.gender?.toLowerCase()) {
        'female' => 'Female',
        'male' => 'Male',
        _ => '',
      }
      ..elderHeight = detail.heightCm?.toString() ?? ''
      ..cameras = [
        for (final c in devices)
          Camera(
          c.name,
          _status(c.status),
          id: c.id,
          vfov: c.cameraVfovDeg,
          detectionWanted: c.detectionWanted,
          detectionOn: c.detectionOn,
          lastSeen: c.lastSeenAt == null ? null : '${_dayLabel.format(c.lastSeenAt!)}, ${_time.format(c.lastSeenAt!)}',
        ),
      ]
      ..family = [
        for (final n in detail.familyMembers)
          if (n != member?.fullName) FamilyMember(n, ''),
      ];

    final alerts = [for (final a in inbox) _alert(a, now)];
    _swaySessions = {
      for (final a in inbox)
        if (a.alertType == 'sway_change' && a.sessionId != null) a.sessionId!,
    };
    final byDay = <String, List<Walk>>{};
    for (final r in recordings) {
      byDay.putIfAbsent(_dayLabel.format(r.capturedAt), () => []).add(_walk(r));
    }
    final dayKinds = dayKindsFrom(inbox);
    final days = <DayRow>[];
    for (var i = 0; i < 30; i++) {
      final date = DateTime(now.year, now.month, now.day - i);
      final key = _dayLabel.format(date);
      final kind = dayKinds[key] ?? (byDay.containsKey(key) ? Day.clear : Day.tooFew);
      days.add(DayRow(i == 0 ? 'Today, $key' : key, kind));
    }

    final metrics = <String, Metric>{};
    final todayKey = DateFormat('yyyy-MM-dd').format(now);
    for (final (i, s) in _sources.indexed) {
      metrics[s.base.name] = _metric(s, trends[i], todayKey, baseline);
    }
    final dayValues = <String, Map<String, String>>{};
    for (final (i, s) in _sources.indexed) {
      for (final d in trends[i].daily) {
        if (d.value != null) (dayValues[_dayLabel.format(d.date)] ??= {})[s.base.name] = _fmt(d.value, s.digits);
      }
    }
    final swayByDay = <String, double>{};
    for (final r in recordings) {
      final key = _dayLabel.format(r.capturedAt);
      final v = r.swayPeak;
      if (v != null && v > (swayByDay[key] ?? 0)) swayByDay[key] = v;
    }
    swayByDay.forEach((k, v) => (dayValues[k] ??= {})[sampleSway.name] = v.toStringAsFixed(2));
    final dayResults = {
      for (final a in [...assessed.days, ...assessed.today])
        if (!a.simulated) _dayLabel.format(a.date): _result(a),
    };
    metrics[sampleSway.name] = sampleSway.withLive(
      today: dash,
      week: const [28, 28],
      average: dash,
      usual: 'Still learning the usual range.',
    );

    final simulatedIds = {for (final a in inbox) if (a.isSimulated) a.id};
    AlertItem? first(AlertKind k) => alerts
        .where((a) => a.group == 'Today' && a.unread && a.kind == k && !simulatedIds.contains(a.id))
        .firstOrNull;
    final red = first(AlertKind.check);
    final look = first(AlertKind.look);
    d.banner = red ?? look;
    d.setLive(
      days: days,
      walks: byDay,
      alerts: alerts,
      metrics: metrics,
      home: red != null
          ? HomeState.red
          : look != null
          ? HomeState.yellow
          : devices.any((c) => c.status == 'offline')
          ? HomeState.grey
          : HomeState.green,
      todayLabel: _dayLabel.format(now),
      dayValues: dayValues,
      dayResults: dayResults,
    );
    if (!_opened) {
      _opened = true;
      // Home opens on the newest day with walks, as today may have none yet
      final newest = recordings.isEmpty ? null : _dayLabel.format(recordings.first.capturedAt);
      if (newest != null) d.selectDay(newest);
    }
  }

  /// With several people on the account, open the one with the newest recording.
  Future<void> _openLatestPerson() async {
    DateTime? best;
    for (final e in session.elderly) {
      final page = await session.api.recordings(e.id, limit: 1);
      final at = page.items.isEmpty ? null : page.items.first.capturedAt;
      if (at != null && (best == null || at.isAfter(best))) {
        best = at;
        session.select(e.id);
      }
    }
  }

  String _result(api.DayAssessment a) {
    final word = switch (a.outcome) {
      'flagged' => 'Flagged',
      'no_flag_raised' => 'No flag raised',
      _ => 'Not assessed',
    };
    return '$word, ${a.walks} walks${a.isFinal ? '' : ', so far'}';
  }

  String _status(String s) => switch (s) {
    'online' => 'Online',
    'offline' => 'Offline',
    _ => 'Not connected yet',
  };

  Metric _metric(_Source s, api.Trend t, String todayKey, api.BaselineReport report) {
    final isToday = t.daily.where((d) => d.date.toIso8601String().startsWith(todayKey) && d.value != null);
    final mine = report.metrics.where((m) => m.metric == s.apiName).firstOrNull;
    final any = mine ?? report.metrics.firstOrNull;
    final String usual;
    if (mine?.mean != null) {
      final sd = mine!.sd ?? 0;
      usual = 'About ${_fmt(mine.mean! - sd, s.digits)} to ${_fmt(mine.mean! + sd, s.digits)} ${s.base.longUnit}.';
    } else {
      usual = 'Still learning the usual range: ${any?.baselineDays ?? 0} of ${any?.neededDays ?? 7} days.';
    }
    (List<double>, String) range(int days) {
      final since = DateTime.now().subtract(Duration(days: days));
      final v = [
        for (final d in t.daily)
          if (d.value != null && d.date.isAfter(since)) d.value!,
      ];
      return (_sparkline(v), v.isEmpty ? dash : _fmt(v.reduce((a, b) => a + b) / v.length, s.digits));
    }

    final ranges = [range(7), range(30), range(365)];
    return s.base.withLive(
      today: isToday.isEmpty ? dash : _fmt(isToday.last.value, s.digits),
      week: ranges[0].$1,
      average: ranges[0].$2,
      usual: usual,
      ranges: ranges,
    );
  }

  /// Heights for `Sparkline`: small is high on the card.
  List<double> _sparkline(List<double> v) {
    if (v.length < 2) return const [28, 28];
    final lo = v.reduce((a, b) => a < b ? a : b);
    final hi = v.reduce((a, b) => a > b ? a : b);
    if (hi == lo) return [for (final _ in v) 28];
    return [for (final x in v) 44 - (x - lo) / (hi - lo) * 32];
  }

  Walk _walk(api.RecordingSummary r) => Walk(
    _time.format(r.capturedAt),
    true,
    r.qualityPassed != true
        ? WalkTag.tooShort
        : _swaySessions.contains(r.id)
        ? WalkTag.bigSway
        : WalkTag.asUsual,
    strides: r.cycles ?? 0,
    id: r.id,
  );

  AlertItem _alert(api.AlertItem a, DateTime now) {
    final (title, kind) = switch (a.alertType) {
      'sway_change' => ('Check on him', AlertKind.check),
      'gait_change' => ('Walking changed', AlertKind.look),
      'device_offline' => ('Camera off', AlertKind.camera),
      _ => ('Please take a look', AlertKind.look),
    };
    final day = DateTime(a.createdAt.year, a.createdAt.month, a.createdAt.day);
    final age = DateTime(now.year, now.month, now.day).difference(day).inDays;
    return AlertItem(
      a.id,
      title,
      age == 0 ? _time.format(a.createdAt) : _dayLabel.format(a.createdAt),
      a.message,
      kind,
      age == 0 ? 'Today' : (age == 1 ? 'Yesterday' : 'Earlier'),
      unread: !a.isRead,
      sway: dash,
    );
  }

  /// Other people on this account, for Profile.
  List<api.Elderly> get others => [
    for (final e in session.elderly)
      if (e.id != session.selected?.id) e,
  ];

  Future<void> switchTo(api.Elderly e) async {
    session.select(e.id);
    _opened = false;
    await load();
    _opened = true;
  }

  Future<void> _read(String id) => session.api.markAlertRead(id);
  Future<void> _readAll() => session.api.markAllAlertsRead();

  Future<void> _toggle(String key, bool on) async {
    if (key == 'push') await session.api.setNotificationsEnabled(on);
  }

  /// One walk's values for Walk detail, by metric name.
  Future<Map<String, String>> _walkValues(String id) async {
    final analysis = (await session.api.recording(id)).analysis;
    if (analysis == null) return const {};
    double? value(String name) => analysis.metrics.where((m) => m.name == name).firstOrNull?.value;
    return {
      for (final s in _sources) s.base.name: _fmt(value(s.apiName), s.digits),
      if (analysis.swayPeak != null) sampleSway.name: analysis.swayPeak!.toStringAsFixed(2),
    };
  }

  Future<void> saveMember() async {
    session.setMember(
      await session.api.updateMe(fullName: demo.userName, phone: demo.phone, relationship: demo.relation),
    );
  }

  Future<void> saveElder() async {
    final person = session.selected;
    if (person == null) return;
    final height = int.tryParse(demo.elderHeight);
    await session.api.updateElderly(
      person.id,
      fullName: demo.elderName,
      age: int.tryParse(demo.elderAge),
      gender: demo.elderGender.isEmpty ? null : demo.elderGender.toLowerCase(),
      heightCm: height,
      clearHeight: height == null,
    );
    await session.reloadElderly();
    await load();
  }

  Future<void> createElder() async {
    await session.api.createElderly(
      fullName: demo.elderName,
      age: int.tryParse(demo.elderAge),
      gender: demo.elderGender.isEmpty ? null : demo.elderGender.toLowerCase(),
      heightCm: int.tryParse(demo.elderHeight),
    );
    await session.reloadElderly();
  }

  /// Returns the device key, which the server shows only once.
  Future<String?> addCamera(String name) async {
    final person = session.selected;
    if (person == null) return null;
    final key = (await session.api.registerDevice(person.id, name: name)).deviceKey;
    await load();
    return key;
  }

  Future<void> setViewAngle(Camera c, double degrees) async {
    final person = session.selected;
    if (person == null || c.id == null) return;
    await session.api.updateDevice(person.id, c.id!, vfovDeg: degrees);
    await load();
  }

  /// The camera's detection switch (docs/camera-control.md). Returns the camera as the server now has it.
  Future<Camera?> setDetection(Camera c, bool on) async {
    final person = session.selected;
    if (person == null || c.id == null) return null;
    await session.api.setDetection(person.id, c.id!, on);
    await load();
    return demo.cameras.where((x) => x.id == c.id).firstOrNull;
  }

  /// The camera as the server has it now (for the camera page, which waits for the camera's own report).
  Future<Camera?> refreshCamera(Camera c) async {
    final person = session.selected;
    if (person == null || c.id == null) return null;
    final d = (await session.api.devices(person.id)).where((x) => x.id == c.id).firstOrNull;
    if (d == null) return null;
    return Camera(
      d.name,
      _status(d.status),
      id: d.id,
      vfov: d.cameraVfovDeg,
      detectionWanted: d.detectionWanted,
      detectionOn: d.detectionOn,
      lastSeen: d.lastSeenAt == null ? null : '${_dayLabel.format(d.lastSeenAt!)}, ${_time.format(d.lastSeenAt!)}',
    );
  }

  /// The backend address the camera should use: the app's own (docs/camera-control.md, B2).
  String get cameraApi => cameraApiOf(session.api.client.baseUrl);

  /// A new device key for binding the camera again (B4); the old key stops working at once.
  Future<String?> newCameraKey(Camera c) async {
    final person = session.selected;
    if (person == null || c.id == null) return null;
    return session.api.newDeviceKey(person.id, c.id!);
  }

  /// The live picture of one camera (docs/camera-control.md).
  LivePicture picture(Camera c) {
    final person = session.selected!;
    return LivePicture(
      start: () => session.api.startPreview(person.id, c.id!),
      stop: () => session.api.stopPreview(person.id, c.id!),
      frame: () => session.api.previewFrame(person.id, c.id!),
    );
  }

  Future<void> removeCamera(Camera c) async {
    final person = session.selected;
    if (person == null || c.id == null) return;
    await session.api.deleteDevice(person.id, c.id!);
    await load();
  }

  Future<void> share(String email) async {
    final person = session.selected;
    if (person == null) return;
    await session.api.shareElderly(person.id, email);
    await load();
  }
}
