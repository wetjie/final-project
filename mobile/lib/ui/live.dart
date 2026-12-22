/// Fills the new design with what `/api/v1` returns. Nothing here invents a value: a metric the server has
/// not measured shows as a dash. The model's day result stays out of the alerts (MODEL_FLAG_ALERTS=off).
library;

import 'dart:async' show Completer, unawaited;

import 'package:flutter/foundation.dart';
import 'package:intl/intl.dart';

import '../src/api/api_client.dart' show ApiClient, ApiException;
import '../src/api/models.dart' as api;
import '../src/api/gaitsafe_api.dart' show GaitSafeApi;
import '../src/push.dart' show PushMessage;
import '../src/session.dart';
import 'camera_binding.dart';
import 'camera_picture.dart';
import 'walk_player.dart';
import 'language.dart';
import 'sample_data.dart';

/// Set by `main_live.dart`; null in the sample build.
LiveData? live;

/// The days the person's alerts mark: a sway check outranks a walking change. Simulated alerts (tests, demo devices)
/// stay in the inbox only and never colour a real day (found 20 Nov 2026, after the simulated push test).
/// A model day flag (`gait_pattern_flag`, sent with MODEL_FLAG_ALERTS=with_baseline_change when the model and the
/// personal baseline both fire; owner, 29 Nov 2026) is a walking change too; it is sent when the day is finalised,
/// after midnight, so it marks the day it is about (`details.date`).
Map<String, Day> dayKindsFrom(Iterable<api.AlertItem> inbox) {
  final kinds = <String, Day>{};
  for (final a in inbox.where((a) => !a.isSimulated)) {
    final assessed = a.alertType == 'gait_pattern_flag' ? DateTime.tryParse('${a.details?['date'] ?? ''}') : null;
    final key = _dayLabel.format(assessed ?? a.createdAt);
    if (a.alertType == 'sway_change' || a.alertType == 'possible_fall') { // red (possible_fall: 30 Nov 2026)
      kinds[key] = Day.check;
    } else if ((a.alertType == 'gait_change' || a.alertType == 'gait_pattern_flag') && kinds[key] != Day.check) {
      kinds[key] = Day.look;
    }
  }
  return kinds;
}

/// The inbox as the list shows it: a "Fall video ready" whose fall alert is in the list is folded into that alert,
/// which gets the video (docs/app-issues.md U80: each fall showed twice).
List<api.AlertItem> visibleInbox(List<api.AlertItem> inbox) {
  final ids = {for (final a in inbox) a.id};
  return [
    for (final a in inbox)
      if (!(a.alertType == 'fall_video_ready' && ids.contains('${a.details?['live_alert'] ?? ''}'))) a,
  ];
}

/// What made each red day red: a possible fall, a sway alert or both (docs/app-issues.md U74). Same days and same
/// simulated rule as [dayKindsFrom].
Map<String, Set<RedBy>> redReasonsFrom(Iterable<api.AlertItem> inbox) {
  final reasons = <String, Set<RedBy>>{};
  for (final a in inbox.where((a) => !a.isSimulated)) {
    final by = switch (a.alertType) { 'possible_fall' => RedBy.fall, 'sway_change' => RedBy.sway, _ => null };
    if (by != null) reasons.putIfAbsent(_dayLabel.format(a.createdAt), () => {}).add(by);
  }
  return reasons;
}

/// Short labels of the gait engine's quality issue codes; the walk's page shows the engine's own sentence.
Map<String, String> get _issueLabels => {
  'too_short': tr.tooShort,
  'too_long': tr.tooLong,
  'low_frame_rate': tr.lowFrameRate,
  'no_person': tr.noOneSeen,
  'body_not_in_frame': tr.bodyOutOfView,
  'low_pose_coverage': tr.bodyUnclear,
  'low_leg_visibility': tr.legsUnclear,
  'unsupported_view': tr.noClearView,
  'too_dark': tr.tooDark,
  'too_bright': tr.tooBright,
};

/// One recording as a walk of the day. A walk without a measured result says why (docs/app-issues.md U22): still
/// being analysed, not received in full, could not be analysed, or the quality check's own reason. A walk that raised
/// a possible fall says so first and opens that alert (U58).
Walk walkFrom(api.RecordingSummary r, {bool sway = false, String? fallAlert}) {
  final time = _time.format(r.capturedAt);
  if (fallAlert != null) {
    return Walk(time, true, WalkTag.fall, strides: r.cycles ?? 0, id: r.id, view: r.view, alert: fallAlert);
  }
  if (r.qualityPassed == true && !sway && r.attentionLevel == 'yellow') {
    // docs/yellow-walk-plan.md: off his usual walking (or, before his own range exists, the model's flag)
    return Walk(time, true, WalkTag.look, strides: r.cycles ?? 0, id: r.id, view: r.view,
        offMetrics: [for (final m in r.attentionMetrics) metricName(m)], lookBasis: r.attentionBasis);
  }
  if (r.qualityPassed == true) {
    return Walk(time, true, sway ? WalkTag.bigSway : WalkTag.asUsual, strides: r.cycles ?? 0, id: r.id, view: r.view);
  }
  final (reason, note) = switch (r.status) {
    'receiving' || 'queued' || 'processing' => (tr.analysing, tr.thisWalkIsStillBeingReceived),
    'failed' when r.errorCode == 'upload_incomplete' => (
      tr.notReceived,
      tr.theCameraDidNotSendThis,
    ),
    'failed' => (tr.notAnalysed, tr.thisWalkCouldNotBeAnalysed),
    _ => (_issueLabels[r.issueCode] ?? tr.notMeasured, r.issueMessage ?? tr.thisWalkDidNotPassThe),
  };
  return Walk(time, true, WalkTag.noResult, strides: 0, id: r.id, reason: reason, note: note);
}

/// The app's name of a server metric (the metrics a yellow walk or day can name).
String metricName(String apiName) => switch (apiName) {
      'step_time' => 'Step time',
      'step_time_symmetry_ratio' => sampleLeftRight.name,
      _ => _sources.where((s) => s.apiName == apiName).firstOrNull?.base.name ?? apiName,
    };

/// Why a walk is yellow, in one sentence (docs/yellow-walk-plan.md).
String lookWhy(Walk w) => w.lookBasis == 'model'
    ? say(tr.differsFromTheWalkingOfHealthy)
    : say(tr.differentFromHisUsualWalking) + (w.offMetrics.isEmpty ? tr.fullStop : tr.colonMetrics(w.offMetrics.map(metricWords).join(tr.listSep)) + tr.fullStop);

/// The yellow days of the day results (docs/yellow-walk-plan.md): Home's yellow comes from these, not from a
/// notification. Simulated days never colour a real day.
Map<String, DayLook> dayLooksFrom(api.DayAssessments assessed) {
  final looks = <String, DayLook>{};
  for (final a in [...assessed.days, ...assessed.today]) {
    if (a.simulated || a.attentionLevel != 'yellow') continue;
    final key = _dayLabel.format(a.date);
    final before = looks[key];
    looks[key] = DayLook(a.attentionBasis ?? before?.basis ?? 'own_range',
        {...?before?.metrics, for (final m in a.attentionMetrics) metricName(m)});
  }
  return looks;
}

/// A day's colour: its alerts first; otherwise "No alert" only when at least one walk was analysed, else too few
/// (docs/app-issues.md U33: a day of failed uploads said "No alert").
/// The app's title and kind for a server alert type (docs/app-issues.md U44: device_online is calm news).
(String, AlertKind) alertTitleKind(String type) => switch (type) {
      'sway_change' => (tr.checkOnHim, AlertKind.check),
      'possible_fall' => (tr.possibleFall, AlertKind.check), // experimental (owner's decision, 30 Nov 2026)
      'fall_video_ready' => (tr.fallVideoReady, AlertKind.check), // the live alert's walk is in (LF-09)
      'gait_change' => (tr.walkingChanged, AlertKind.look),
      'device_offline' => (tr.cameraOff, AlertKind.camera),
      'device_online' => (tr.cameraBackOn, AlertKind.cameraBack),
      'day_result' => (tr.dailyWalkingCheck, AlertKind.info),
      _ => (tr.pleaseTakeALook, AlertKind.look),
    };

Day dayKind(String key, Map<String, Day> alertKinds, Map<String, List<Walk>> walksByDay,
        {Map<String, DayLook> looks = const {}}) =>
    alertKinds[key] ??
    (looks.containsKey(key)
        ? Day.look
        : (walksByDay[key] ?? const []).any((w) => w.analysed)
            ? Day.clear
            : Day.tooFew);

/// The model's day result in words; a day not assessed says why (docs/app-issues.md U10: one walk gave too few
/// whole steps per foot and too few steady strides, and the app only said "Not assessed").
String dayResultText(String outcome, int walks, {required bool isFinal}) {
  return switch (outcome) {
    'flagged' => isFinal ? tr.dayFlagged(walks) : tr.dayFlaggedSoFar(walks),
    'no_flag_raised' => isFinal ? tr.dayNoFlag(walks) : tr.dayNoFlagSoFar(walks),
    _ => isFinal ? tr.dayNotAssessed(walks) : tr.dayNotAssessedYet(walks),
  };
}

/// The sway alert's sentence: when in the walk, and against how many earlier walks.
String _swayNote(String? atS, int? walks) => switch ((atS, walks)) {
      (null, null) => say(tr.swayNoteEarlier),
      (final s?, null) => say(tr.swayNoteEarlierAt(s)),
      (null, final n?) => say(tr.swayNoteLast(n)),
      (final s?, final n?) => say(tr.swayNoteLastAt(s, n)),
    };

/// A camera's last contact for the screens: its day and time in the chosen language.
String _seen(DateTime t) => language.value == 'zh'
    ? '${dayText(_dayLabel.format(t))} ${_time.format(t)}'
    : '${_dayLabel.format(t)}, ${_time.format(t)}';

/// The one short line of an alert in the list (docs/app-issues.md U6); the full message is in the detail.
String alertSummary(api.AlertItem a) {
  final score = a.swayScore, limit = a.swayLimit;
  if (a.alertType == 'sway_change' && score != null && limit != null) {
    return tr.swayedMoreSummary(score.toStringAsFixed(2), limit.toStringAsFixed(2));
  }
  final m = a.message.trim();
  final end = m.indexOf('. ');
  return end < 0 ? m : m.substring(0, end + 1);
}

/// Home's state: unread alerts first; tr.cameraOff only when no camera of the person is online and at least one has
/// dropped out (docs/app-issues.md U4: a leftover camera entry offline made Home grey while the board worked).
/// The red and the yellow alert shown on Home. A red one (possible fall, big sway) stays until the family presses
/// "I checked", not just until it is read (owner, 6 Dec 2026: "首页没看见"); a yellow one goes once read.
/// A possible fall nobody checked stays past midnight, for the week the card below shows (docs/app-issues.md U93).
(AlertItem?, AlertItem?) homeBanners(List<AlertItem> alerts, {required Set<String> checked,
    Set<String> simulated = const {}}) {
  bool today(AlertItem a) => a.group == 'Today' && !simulated.contains(a.id);
  bool openFall(AlertItem a) => a.fall && a.age < 7 && !simulated.contains(a.id);
  final red = alerts.where((a) => (today(a) || openFall(a)) && a.kind == AlertKind.check && !checked.contains(a.id)).firstOrNull;
  final look = alerts.where((a) => today(a) && a.kind == AlertKind.look && a.unread).firstOrNull;
  return (red, look);
}

HomeState homeStateFor({required bool red, required bool look, bool dayLook = false,
    required List<String> cameras}) {
  if (red) return HomeState.red;
  // dayLook: today is yellow, without a notification (docs/yellow-walk-plan.md)
  if (look || dayLook) return HomeState.yellow;
  if (cameras.contains('offline') && !cameras.contains('online')) return HomeState.grey;
  return HomeState.green;
}

const dash = '–';
final _dayLabel = DateFormat('EEE d MMM', 'en_US'); // day keys stay English (LG-04)
final _time = DateFormat('HH:mm', 'en_US');

String _fmt(double? v, int digits) => v == null ? dash : v.toStringAsFixed(digits);

/// A measure's usual range in words and the numbers it is judged against (docs/app-issues.md U32, U37). Only the
/// measure's own baseline entry counts: an estimate has none and is never given another measure's days.
(String, double?, double?) usualFrom(api.BaselineReport report, String apiName, String unit, int digits) {
  final mine = report.metrics.where((m) => m.metric == apiName).firstOrNull;
  if (mine == null) return (tr.thisIsAnEstimateSoIt, null, null);
  if (mine.mean != null) {
    final sd = mine.sd ?? 0;
    final (lo, hi) = (_fmt(mine.mean! - sd, digits), _fmt(mine.mean! + sd, digits));
    return (tr.aboutRange(lo, hi, metricWords(unit)), double.tryParse(lo), double.tryParse(hi));
  }
  if (mine.baselineDays < mine.neededDays) {
    return (tr.notKnownYetDays(mine.neededDays, mine.baselineDays), null, null);
  }
  return (notKnownYetText, null, null);
}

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
  _Source(sampleStanceRight, 'stance_pct_right', 0), // docs/app-issues.md U16
  _Source(sampleLeftRight, 'step_time_symmetry_ratio', 2),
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
      ..onCheck = _keepChecked
      ..onReadAll = _readAll
      ..loadWalk = _walkValues
      ..loadYear = loadYear
      ..onToggle = _toggle;
    demo.toggles['clips'] = false; // alert recordings start off in the connected app
    // A push tapped, or arriving while the app is open: fetch again so the new alert is listed (real phone, 19 Nov 2026).
    session.alertOpened.addListener(_afterPush);
    session.push.received.listen((m) {
      _afterPush();
      if (m.isFall && session.state == SessionState.signedIn) fallPushed.value = m;
    });
  }

  /// The newest possible fall pushed while the app is open; the shell shows it as a red window (docs/app-issues.md U89).
  final fallPushed = ValueNotifier<PushMessage?>(null);

  /// This alert once it is listed: the push comes before the alerts are fetched. Null when it does not come in time.
  Future<AlertItem?> listedAlert(String? id) async {
    AlertItem? find() => demo.alerts.where((a) => a.id == id).firstOrNull;
    final found = Completer<AlertItem?>();
    void look() {
      final a = find();
      if (a != null && !found.isCompleted) found.complete(a);
    }

    look();
    demo.addListener(look);
    try {
      return await found.future.timeout(const Duration(seconds: 6), onTimeout: () => null);
    } finally {
      demo.removeListener(look);
    }
  }

  /// The app is back in front (screen unlocked, from another app): Home shows today with fresh data (U1).
  void resumed() {
    if (session.state != SessionState.signedIn) return;
    refresh().catchError((Object e) => debugPrint('refresh on resume failed: $e'));
  }

  void _afterPush() {
    if (session.state != SessionState.signedIn) return;
    load().catchError((Object e) => debugPrint('reload after push failed: $e'));
  }

  final Session session;
  Set<String> _swaySessions = {};
  Map<String, String> _fallSessions = {}; // recording id -> its possible-fall alert (U58)
  bool _opened = false;
  bool _picked = false;

  /// Pull-to-refresh and reopening the app: the people again (a profile may have been shared), Home back to today,
  /// then everything else (docs/app-issues.md U1, U2).
  Future<void> refresh() async {
    if (session.state == SessionState.signedIn) await session.reloadElderly();
    demo.backToToday();
    await load();
  }

  // The trends come after the rest (owner, 23 Nov 2026: slow on Azure): whose they are, and what they need.
  int _generation = 0;
  String? _person;
  api.BaselineReport? _baseline;
  String? _trendPerson;
  List<api.Trend>? _recent;
  Map<String, Metric> _trendMetrics = const {};
  Map<String, Map<String, String>> _trendValues = const {};
  Map<String, Map<String, String>> _swayValues = const {};
  Future<void>? _yearLoading;

  // While the app opens, the loader reads the answers kept on the phone (docs/mobile-performance.md, 28 Nov 2026).
  GaitSafeApi? _kept;
  GaitSafeApi get _api => _kept ?? session.api;

  /// Everything, trends included. Errors reach the caller as ApiException.
  Future<void> load() async {
    await showFirst();
    await loadTrends();
    await _saved();
  }

  /// Opening the app or signing in: the screens as soon as their data is in, the trends behind them.
  Future<void> open() async {
    await showFirst();
    loadTrends().then((_) => _saved()).catchError((Object e) => debugPrint('trends failed: $e'));
  }

  /// The screens at once from the answers kept on the phone, before any request; false when nothing was kept. The
  /// screens say the data is from last time ([Demo.cachedAt]) until [load] has replaced it.
  Future<bool> openFromCache() async {
    final cache = session.api.client.cache;
    if (cache == null || cache.isEmpty) return false;
    final kept = GaitSafeApi(ApiClient.fromCache(cache));
    if (!await session.startFromCache(kept)) return false;
    _kept = kept;
    try {
      await showFirst();
      await loadTrends();
    } on ApiException catch (e) {
      debugPrint('kept data incomplete: ${e.code}'); // what was kept is shown; the rest follows from the server
    } finally {
      _kept = null;
    }
    demo
      ..cachedAt = cache.savedAt ?? DateTime.now()
      ..updateFailed = false
      ..changed();
    return true;
  }

  /// After a full load from the server: kept for the next opening, and the screens no longer say "from last time".
  Future<void> _saved() async {
    demo
      ..cachedAt = null
      ..updateFailed = false
      ..changed();
    try {
      await session.api.client.cache?.save();
    } catch (e) {
      debugPrint('could not keep the data: $e'); // only the next quick start is lost
    }
  }

  /// Everything but the trends, fetched side by side. Values from the trends stay as last loaded for this person
  /// (a dash for another person) until [loadTrends] replaces them.
  Future<void> showFirst() async {
    final generation = ++_generation;
    final member = session.member;
    final d = demo;
    if (!_picked && session.elderly.length > 1) await _openLastPerson();
    _picked = true;
    final person = session.selected;
    if (member != null) {
      d.userName = member.fullName;
      d.email = member.email ?? '';
      d.phone = member.phoneNumber ?? '';
      d.relation = member.relationship ?? '';
    }
    final now = DateTime.now();
    _person = person?.id;
    if (person == null) {
      // nobody in this account: nothing of the account shown before (owner, 7 Dec 2026: after Skip for now at
      // sign-up, the previous account's person was shown)
      d
        ..elderName = ''
        ..elderAge = ''
        ..elderGender = ''
        ..elderHeight = ''
        ..cameras = const []
        ..family = const []
        ..banner = null;
      d.setLive(days: const [], walks: const {}, alerts: const [], metrics: const {}, home: HomeState.green,
          todayLabel: _dayLabel.format(now));
      return;
    }
    final detailF = _api.elderlyDetail(person.id);
    final recordingsF = _api.recordings(person.id, limit: 100);
    final inboxF = _api.alerts(limit: 100);
    final devicesF = _api.devices(person.id);
    final baselineF = _api.baseline(person.id, view: 'front', simulated: false);
    final settingsF = _api.settings();
    final assessedF = _api.dayAssessments(person.id, days: 30);
    await Future.wait<Object>([detailF, recordingsF, inboxF, devicesF, baselineF, settingsF, assessedF]);
    if (generation != _generation) return; // a newer load is on its way
    final detail = await detailF;
    final devices = await devicesF;
    final assessed = await assessedF;
    _baseline = await baselineF;
    _applySettings(await settingsF);
    final recordings = (await recordingsF).items.where((r) => !r.isSimulated).toList();
    final inbox = (await inboxF).items.where((a) => a.elderlyId == person.id).toList();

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
          activity: c.activityState,
          activityEstimated: c.activityEstimated,
          lastSeenAt: c.lastSeenAt,
          lastSeen: c.lastSeenAt == null ? null : _seen(c.lastSeenAt!),
        ),
      ]
      ..family = [
        for (final n in detail.familyMembers)
          if (n != member?.fullName) FamilyMember(n, ''),
      ];

    final alerts = [for (final a in visibleInbox(inbox)) _alert(a, now)];
    _swaySessions = {
      for (final a in inbox)
        if (a.alertType == 'sway_change' && a.sessionId != null) a.sessionId!,
    };
    _fallSessions = {
      for (final a in inbox.reversed) // oldest first, so the earliest alert of a recording wins
        if (a.alertType == 'possible_fall' && a.sessionId != null) a.sessionId!: a.id,
    };
    final byDay = <String, List<Walk>>{};
    for (final r in recordings) {
      byDay.putIfAbsent(_dayLabel.format(r.capturedAt), () => []).add(_walk(r));
    }
    final dayKinds = dayKindsFrom(inbox);
    final redReasons = redReasonsFrom(inbox);
    final looks = dayLooksFrom(assessed);
    final days = <DayRow>[];
    for (var i = 0; i < 30; i++) {
      final date = DateTime(now.year, now.month, now.day - i);
      final key = _dayLabel.format(date);
      final kind = dayKind(key, dayKinds, byDay, looks: looks);
      days.add(DayRow(i == 0 ? 'Today, $key' : key, kind,
          redBy: kind == Day.check ? redReasons[key] ?? const {} : const {}));
    }

    final swayByDay = <String, double>{};
    for (final r in recordings) {
      final key = _dayLabel.format(r.capturedAt);
      final v = r.swayPeak;
      if (v != null && v > (swayByDay[key] ?? 0)) swayByDay[key] = v;
    }
    _swayValues = {
      for (final MapEntry(:key, :value) in swayByDay.entries) key: {sampleSway.name: value.toStringAsFixed(2)},
    };
    if (_trendPerson != person.id) {
      // another person: nothing of the previous one's trends stays on screen
      _trendPerson = null;
      _recent = null;
      _trendMetrics = const {};
      _trendValues = const {};
      demo.yearReady = false;
    }
    final dayResults = {
      for (final a in [...assessed.days, ...assessed.today])
        if (!a.simulated) _dayLabel.format(a.date): _result(a),
    };

    final simulatedIds = {for (final a in inbox) if (a.isSimulated) a.id};
    final (red, look) = homeBanners(alerts, checked: d.checked, simulated: simulatedIds);
    d.banner = red ?? look;
    d.setLive(
      days: days,
      walks: byDay,
      alerts: alerts,
      metrics: _withSway(_trendMetrics),
      home: homeStateFor(red: red != null, look: look != null, dayLook: looks.containsKey(_dayLabel.format(now)),
          cameras: [for (final c in devices) c.status]),
      todayLabel: _dayLabel.format(now),
      dayValues: _dayValues(),
      dayResults: dayResults,
      dayLooks: looks,
    );
    if (!_opened) {
      _opened = true;
      // Home opens on the newest day with walks, as today may have none yet
      final newest = recordings.isEmpty ? null : _dayLabel.format(recordings.first.capturedAt);
      if (newest != null) d.selectDay(newest);
    }
  }

  /// The trends of the last 90 days, side by side. The Year chart asks for the whole year again ([loadYear]).
  Future<void> loadTrends() async {
    final generation = _generation, person = _person;
    if (person == null) return;
    demo.trendsFailed = false;
    final List<api.Trend> recent;
    try {
      recent = await Future.wait([for (final s in _sources) _api.trend(person, s.apiName, 90)]);
    } catch (_) {
      if (generation == _generation) {
        demo
          ..trendsFailed = true
          ..changed();
      }
      rethrow;
    }
    if (generation != _generation) return; // a newer load is on its way
    _trendPerson = person;
    _recent = recent;
    _applyTrends(null);
  }

  /// The whole year for the Year chart; one request at a time.
  Future<void> loadYear() => _yearLoading ??= _loadYear().whenComplete(() => _yearLoading = null);

  Future<void> _loadYear() async {
    final person = _trendPerson;
    if (person == null || demo.yearReady) return;
    final year = await Future.wait([for (final s in _sources) session.api.trend(person, s.apiName, 365)]);
    if (person != _trendPerson || _recent == null) return; // another person since
    _applyTrends(year);
  }

  void _applyTrends(List<api.Trend>? year) {
    final recent = _recent!;
    final todayKey = DateFormat('yyyy-MM-dd').format(DateTime.now());
    final metrics = <String, Metric>{};
    final values = <String, Map<String, String>>{};
    for (final (i, s) in _sources.indexed) {
      metrics[s.base.name] = _metric(s, recent[i], year?[i], todayKey, _baseline!);
      for (final d in recent[i].daily) {
        if (d.value != null) (values[_dayLabel.format(d.date)] ??= {})[s.base.name] = _fmt(d.value, s.digits);
      }
    }
    _trendMetrics = metrics;
    _trendValues = values;
    demo.yearReady = year != null;
    demo.setTrends(metrics: _withSway(metrics), dayValues: _dayValues());
  }

  Map<String, Metric> _withSway(Map<String, Metric> metrics) => {
    ...metrics,
    sampleSway.name: sampleSway.withLive(
      today: dash,
      week: const [28, 28],
      average: dash,
      usual: notKnownYetText,
    ),
  };

  Map<String, Map<String, String>> _dayValues() => {
    for (final k in {..._trendValues.keys, ..._swayValues.keys}) k: {...?_trendValues[k], ...?_swayValues[k]},
  };

  /// With several people on the account, open the one with the newest recording.
  /// The person this member looked at last, if still on the account; else the one with the newest walk (U46).
  Future<void> _openLastPerson() async {
    final member = session.member;
    final last = member == null
        ? null
        : await session.api.client.tokens.readKept('last_person_${member.id}').catchError((Object _) => null);
    if (last != null && session.elderly.any((e) => e.id == last)) return session.select(last);
    await _openLatestPerson();
  }

  Future<void> _openLatestPerson() async {
    DateTime? best;
    for (final e in session.elderly) {
      final page = await _api.recordings(e.id, limit: 1);
      final at = page.items.isEmpty ? null : page.items.first.capturedAt;
      if (at != null && (best == null || at.isAfter(best))) {
        best = at;
        session.select(e.id);
      }
    }
  }

  String _result(api.DayAssessment a) => dayResultText(a.outcome, a.walks, isFinal: a.isFinal);

  String _status(String s) => switch (s) {
    'online' => 'Online',
    'offline' => 'Offline',
    _ => 'Not connected yet',
  };

  /// [t] covers 90 days; [year] the whole year once the Year chart asked for it.
  Metric _metric(_Source s, api.Trend t, api.Trend? year, String todayKey, api.BaselineReport report) {
    final isToday = t.daily.where((d) => d.date.toIso8601String().startsWith(todayKey) && d.value != null);
    final (usual, low, high) = usualFrom(report, s.apiName, s.base.longUnit, s.digits);
    (List<double>, String) range(int days, api.Trend t) {
      final since = DateTime.now().subtract(Duration(days: days));
      final v = [
        for (final d in t.daily)
          if (d.value != null && d.date.isAfter(since)) d.value!,
      ];
      return (_sparkline(v), v.isEmpty ? dash : _fmt(v.reduce((a, b) => a + b) / v.length, s.digits));
    }

    final ranges = [range(7, t), range(30, t), range(365, year ?? t)];
    List<(DateTime, double)> points(api.Trend t) => [for (final d in t.daily) if (d.value != null) (d.date, d.value!)];
    final now = DateTime.now();
    return s.base.withLive(
      today: isToday.isEmpty ? dash : _fmt(isToday.last.value, s.digits),
      week: ranges[0].$1,
      average: ranges[0].$2,
      usual: usual,
      ranges: ranges,
      series: [for (var r = 0; r < 3; r++) trendSeries(points(r == 2 ? year ?? t : t), now, r)],
      usualLow: low,
      usualHigh: high,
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

  Walk _walk(api.RecordingSummary r) =>
      walkFrom(r, sway: _swaySessions.contains(r.id), fallAlert: _fallSessions[r.id]);

  AlertItem _alert(api.AlertItem a, DateTime now) {
    final (title, kind) = alertTitleKind(a.alertType);
    final day = DateTime(a.createdAt.year, a.createdAt.month, a.createdAt.day);
    final age = DateTime(now.year, now.month, now.day).difference(day).inDays;
    final score = a.swayScore, limit = a.swayLimit;
    return AlertItem(
      a.id,
      title,
      age <= 1 ? _time.format(a.createdAt) : dayText(_dayLabel.format(a.createdAt)),
      a.message,
      kind,
      age == 0 ? 'Today' : (age == 1 ? 'Yesterday' : _dayLabel.format(a.createdAt)), // one header per day (U7)
      unread: !a.isRead,
      sway: score == null ? dash : score.toStringAsFixed(2),
      swayUsual: limit == null ? dash : tr.upTo(limit.toStringAsFixed(2)),
      swayNote: score == null
          ? null
          : _swayNote(a.swayAtS?.toStringAsFixed(0), a.swayWalks),
      summary: alertSummary(a),
      sessionId: a.sessionId,
      snapshot: a.hasSnapshot,
      live: a.isLive,
      fall: a.alertType == 'possible_fall' || a.alertType == 'fall_video_ready',
      age: age,
    );
  }

  /// The frame that raised a live fall alert (docs/live-fall-protocol.md LF-08).
  Future<Uint8List?> alertSnapshot(String notificationId) => session.api.alertSnapshot(notificationId);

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

  /// Settings switch -> the server's field (docs/app-issues.md U48).
  static const _switchFields = {
    'push': 'notification_enabled',
    'red': 'alert_sway',
    'yellow': 'alert_walking',
    'grey': 'alert_camera',
  };

  void _applySettings(api.MemberSettings s) {
    demo.toggles
      ..['push'] = s.pushOn
      ..['red'] = s.sway
      ..['yellow'] = s.walking
      ..['grey'] = s.camera
      // recordings are kept on the server for retentionHours: the alert's recording can be watched (U41)
      ..['clips'] = (s.retentionHours ?? 0) > 0;
    demo
      ..cameraOfflineAfterS = s.cameraOfflineAfterS
      ..retentionHours = s.retentionHours;
    if (s.language != language.value) unawaited(chooseLanguage(s.language)); // the account's choice (LG-02)
  }

  /// The language chosen in Settings: the app switches at once, and the account keeps it for alerts and pushes.
  Future<void> setLanguage(String code) async {
    await chooseLanguage(code);
    try {
      await session.api.updateSettings({'language': code});
      await load(); // the walks and days are written again in the new language
      demo.changed();
    } catch (_) {
      // kept on this phone; the account gets it with the next choice
    }
  }

  Future<void> _toggle(String key, bool on) async {
    final field = _switchFields[key];
    if (field == null) return;
    try {
      _applySettings(await session.api.updateSettings({field: on}));
      demo.update(() {});
    } catch (_) {
      demo.update(() => demo.toggles[key] = !on); // not saved: the switch goes back
    }
  }

  /// One walk's values for Walk detail, by metric name.
  Future<Map<String, String>> _walkValues(String id) async {
    // a walk opened before shows at once from the phone (a finished walk's values do not change)
    final cache = session.api.client.cache;
    api.Recording? kept;
    if (cache != null) {
      try {
        kept = await GaitSafeApi(ApiClient.fromCache(cache)).recording(id);
      } on ApiException {
        kept = null;
      }
    }
    final analysis = (kept != null && kept.analysis != null ? kept : await session.api.recording(id)).analysis;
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
    if (person == null) {
      // nobody on this account yet: Save adds the first person (docs/app-issues.md U66: it said "Saved" and kept
      // nothing)
      final e = await session.api.createElderly(
        fullName: demo.elderName,
        age: int.tryParse(demo.elderAge),
        gender: demo.elderGender.isEmpty ? null : demo.elderGender.toLowerCase(),
        heightCm: int.tryParse(demo.elderHeight),
      );
      await session.reloadElderly();
      await switchTo(e);
      return;
    }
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

  /// Alerts the family marked "I checked", kept on the phone so a fall alert does not come back on Home after the
  /// app is reopened (owner, 6 Dec 2026). The newest 200 are kept.
  Future<void> _keepChecked(String id) =>
      session.api.client.tokens.writeKept('checked_alerts', demo.checked.toList().reversed.take(200).join(','));

  Future<void> restoreChecked() async {
    final kept = await session.api.client.tokens.readKept('checked_alerts').catchError((Object _) => null);
    if (kept != null && kept.isNotEmpty) demo.update(() => demo.checked.addAll(kept.split(',')));
  }

  /// The text size the family member picked, kept on the phone (docs/app-issues.md U42).
  Future<void> keepTextScale() => session.api.client.tokens.writeKept('text_scale', '${demo.textScale}');

  Future<void> restoreTextScale() async {
    final kept = double.tryParse(await session.api.client.tokens.readKept('text_scale').catchError((Object _) => null) ?? '');
    if (kept != null && textScales.contains(kept)) demo.update(() => demo.textScale = kept);
  }

  /// Another person to look after, shown at once (docs/app-issues.md U47).
  Future<void> addPerson({required String name, int? age, String? gender, int? heightCm}) async {
    final e = await session.api.createElderly(fullName: name, age: age, gender: gender, heightCm: heightCm);
    await session.reloadElderly();
    await switchTo(e);
  }

  /// Removes the shown person from this family member's list. The server unlinks only this member while others
  /// look after them, and deletes everything when this member was the last (U47).
  Future<void> removePerson() async {
    final person = session.selected;
    if (person == null) return;
    await session.api.deleteElderly(person.id);
    await session.reloadElderly();
    if (session.selected == null) {
      demo
        ..elderName = ''
        ..elderAge = ''
        ..elderGender = ''
        ..elderHeight = '';
    }
    _opened = false;
    await load();
    _opened = true;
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
      activity: d.activityState,
      activityEstimated: d.activityEstimated,
      lastSeenAt: d.lastSeenAt,
      lastSeen: d.lastSeenAt == null ? null : _seen(d.lastSeenAt!),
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

  /// The frames of the walk behind an alert, or null when its recording is not kept.
  Future<List<WalkFrame>?> walkFrames(String sessionId) async {
    final bytes = await session.api.recordingBurst(sessionId);
    return bytes == null ? null : parsePgb1(bytes);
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
