/// Placeholder content for the design build, copied from the canvas. None of it is measured
/// and the app says so on screen ("Sample data"). The API layer replaces this file later.
library;

import 'package:flutter/material.dart';

import 'language.dart';
import 'tokens.dart';

enum HomeState { green, yellow, red, grey }

enum Day { clear, look, check, tooFew }

Color dayColor(Day d) => switch (d) {
  Day.clear => C.green,
  Day.look => C.yellow,
  Day.check => C.red,
  Day.tooFew => C.grey,
};

/// What made a red day red (docs/app-issues.md U74).
enum RedBy { fall, sway }

class DayRow {
  const DayRow(this.date, this.day, {this.redBy = const {}});
  final String date;
  final Day day;
  final Set<RedBy> redBy;

  String get summary => switch (day) {
    Day.clear => tr.noAlert,
    Day.look => tr.pleaseTakeALook,
    Day.check => say(tr.checkOnHim),
    Day.tooFew => tr.tooFewWalks2,
  };

  String get homeSummary => switch (day) {
    Day.clear => tr.noAlert,
    Day.look => tr.alert,
    Day.check => say(tr.checkOnHim),
    Day.tooFew => tr.tooFewWalks2,
  };
}

const today = 'Fri 30 Oct';

const _earlierDays = [
  DayRow('Thu 29 Oct', Day.clear),
  DayRow('Wed 28 Oct', Day.clear),
  DayRow('Tue 27 Oct', Day.clear),
  DayRow('Mon 26 Oct', Day.tooFew),
  DayRow('Sun 25 Oct', Day.clear),
  DayRow('Sat 24 Oct', Day.clear),
  DayRow('Fri 23 Oct', Day.check),
  DayRow('Thu 22 Oct', Day.clear),
  DayRow('Wed 21 Oct', Day.look),
  DayRow('Tue 20 Oct', Day.look),
];

/// noResult: no measured result (still being analysed, not received, not analysed, or a failed quality check;
/// `Walk.reason` says which, docs/app-issues.md U22).
/// look: a yellow walk, off his usual walking (docs/yellow-walk-plan.md); no "I checked"
enum WalkTag { asUsual, noResult, bigSway, fall, look }

/// A yellow day (docs/yellow-walk-plan.md): `own_range` or `model`, and the app names of the metrics that are off.
class DayLook {
  const DayLook(this.basis, this.metrics);
  final String basis;
  final Set<String> metrics;
}

class Walk {
  const Walk(
    this.time,
    this.towards,
    this.tag, {
    this.strides = 7,
    this.alert,
    this.id,
    this.view,
    this.reason,
    this.note,
    this.offMetrics = const [],
    this.lookBasis,
  });
  final String time;
  final bool towards;
  final WalkTag tag;
  final int strides;
  final String? alert; // id of the alert this walk raised
  final String? id; // the recording, in the connected app
  final String? view; // connected app: 'front' | 'side' | null (no view decided)
  final String? reason; // short label of a walk without a result, e.g. 'Analysing', 'Low frame rate'
  final String? note; // one sentence saying why, from the server where it has one
  final List<String> offMetrics; // a yellow walk: the app names of the metrics that are off
  final String? lookBasis; // a yellow walk: 'own_range' or 'model'

  bool get analysed => tag != WalkTag.noResult;

  String get direction => id == null
      ? (towards ? tr.towardsCamera : tr.awayFromCamera)
      : switch (view) {
          'front' => tr.frontView,
          'side' => tr.sideView,
          _ => '',
        };

  /// Minutes after midnight.
  int get minutes {
    final p = time.split(':');
    return int.parse(p[0]) * 60 + int.parse(p[1]);
  }

  /// Position on the 6 am to midnight line, 0 to 1.
  double get dayPosition {
    final p = time.split(':');
    return ((int.parse(p[0]) + int.parse(p[1]) / 60 - 6) / 18).clamp(0.0, 1.0);
  }
}

const _todayWalks = [
  Walk('10:42', true, WalkTag.asUsual),
  Walk('10:20', false, WalkTag.asUsual),
  Walk('09:51', false, WalkTag.asUsual),
  Walk('09:18', true, WalkTag.noResult, strides: 2),
  Walk('07:50', true, WalkTag.asUsual),
  Walk('07:20', false, WalkTag.asUsual),
];

const _usualDay = [
  Walk('17:10', true, WalkTag.asUsual),
  Walk('11:32', false, WalkTag.asUsual),
  Walk('09:05', true, WalkTag.asUsual),
  Walk('07:41', false, WalkTag.asUsual),
];

/// The usual range is not known yet: too few days of walks (docs/app-issues.md U25: plain words, no "learning").
/// The text sizes in Settings: Standard, Large, Largest (docs/app-issues.md U42).
const textScales = [1.0, 1.15, 1.3];

const notKnownYet = 'Not known yet';
const notKnownYetText = 'Not known yet: his usual range appears after more days of walks.';
bool isLearning(String usual) => usual.startsWith(notKnownYet) || usual.startsWith(tr.notKnownYet);

const _front = 'From the front camera. Front values are a guide: they are not yet checked against a lab measurement.';
const _rough = '$_front Treat this as a rough value.';
const _estimate = 'An estimate from his height and the camera. It is not an exact measurement.';

/// One trend range on a real time scale (docs/app-issues.md U14): a value per slot (day, or week for a year; null =
/// no walks), the slots that get a grid line and their labels.
class TrendSeries {
  const TrendSeries(this.values, this.gridAt, this.labels, {this.dates = const [], this.weekly = false});
  final List<double?> values;
  final List<int> gridAt;
  final List<String> labels;
  final List<DateTime> dates; // the day (or the week's first day) of each slot, for the touch label
  final bool weekly; // a year: one slot per week
}

const _weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/// Week (7 days), month (30 days) or year (52 weeks) ending today, from (local date, value) pairs.
TrendSeries trendSeries(Iterable<(DateTime, double)> daily, DateTime today, int range) {
  final day0 = DateTime(today.year, today.month, today.day);
  int ago(DateTime d) => day0.difference(DateTime(d.year, d.month, d.day)).inDays;
  if (range < 2) {
    final n = range == 0 ? 7 : 30;
    final values = List<double?>.filled(n, null);
    for (final (d, v) in daily) {
      final a = ago(d);
      if (a >= 0 && a < n) values[n - 1 - a] = v;
    }
    DateTime at(int i) => day0.subtract(Duration(days: n - 1 - i));
    final grid = range == 0 ? [for (var i = 0; i < 7; i++) i] : [0, 10, 20, 29];
    final labels = [
      for (final i in grid)
        i == n - 1 ? tr.today : (range == 0 ? weekdayText(_weekdays[at(i).weekday - 1]) : _dayMonth(at(i))),
    ];
    return TrendSeries(values, grid, labels, dates: [for (var i = 0; i < n; i++) at(i)]);
  }
  final sums = List<double>.filled(52, 0), counts = List<int>.filled(52, 0);
  for (final (d, v) in daily) {
    final w = ago(d) ~/ 7;
    if (w >= 0 && w < 52) {
      sums[51 - w] += v;
      counts[51 - w]++;
    }
  }
  const grid = [0, 17, 34, 51];
  DateTime weekStart(int i) => day0.subtract(Duration(days: (51 - i) * 7));
  return TrendSeries(
    [for (var i = 0; i < 52; i++) counts[i] == 0 ? null : sums[i] / counts[i]],
    grid,
    [for (final i in grid) i == 51 ? tr.thisWk : monthText(weekStart(i).month)],
    dates: [for (var i = 0; i < 52; i++) weekStart(i).subtract(const Duration(days: 6))],
    weekly: true,
  );
}

/// How a value sits against the usual range, when it was the reason for a flag.
enum Flag { none, low, high }

enum MetricKind { band, stance, leftRight, estimate, notAccurate }

class Metric {
  const Metric({
    required this.name,
    required this.icon,
    required this.today,
    required this.walk,
    required this.unit,
    required this.longUnit,
    required this.pickerUnit,
    required this.kind,
    required this.meaning,
    required this.usual,
    required this.how,
    required this.week,
    required this.average,
    this.lowWord = 'lower',
    this.highWord = 'higher',
    this.bandStart = 0.35,
    this.bandWidth = 0.3,
    this.approx = false,
    this.note = 'Inside his usual range',
    this.ranges,
    this.series,
    this.usualLow,
    this.usualHigh,
  });

  /// The connected app: the usual range shown in words ("About 96 to 102"), so a value can be judged against it
  /// (docs/app-issues.md U32). Null while the range is not known.
  final double? usualLow;
  final double? usualHigh;

  /// Below, inside or above the usual range shown; null when there is no range or no value.
  Flag? judge(String value) {
    final v = double.tryParse(value.replaceAll('≈', '').replaceAll('about', '').trim());
    if (v == null || usualLow == null || usualHigh == null) return null;
    if (v < usualLow!) return Flag.low;
    if (v > usualHigh!) return Flag.high;
    return Flag.none;
  }
  final String name;
  final IconData icon;
  final String today; // Home tile
  final String walk; // one walk
  final String unit; // tile
  final String longUnit; // detail, trend
  final String pickerUnit;
  final MetricKind kind;
  final String meaning;
  final String usual;
  final String how;
  final List<double> week;
  final String average;
  final String lowWord;
  final String highWord;
  final double bandStart;
  final double bandWidth;
  final bool approx;
  final String note;

  /// The connected app's points and average for Week, Month and Year.
  final List<(List<double>, String)>? ranges;
  final List<TrendSeries>? series; // the connected app: week, month, year on real dates

  String get prefix => approx ? 'about ' : '';

  // what the screens show, in the chosen language (the fields stay English: they are keys)
  String get label => metricWords(name);
  // say(): these sentences name the elder ("his usual range"), so they follow the gender (docs/app-issues.md U79)
  String get meaningText => say(metricWords(meaning));
  String get usualText => say(metricWords(usual));
  String get howText => say(metricWords(how));
  String get noteText => say(metricWords(note));
  String get unitText => metricWords(unit);
  String get longUnitText => metricWords(longUnit);
  String get pickerUnitText => metricWords(pickerUnit);
  String get lowWordText => metricWords(lowWord);
  String get highWordText => metricWords(highWord);

  /// The same metric with what the server returned; everything explaining it stays.
  Metric withLive({
    required String today,
    required List<double> week,
    required String average,
    required String usual,
    List<(List<double>, String)>? ranges,
    List<TrendSeries>? series,
    double? usualLow,
    double? usualHigh,
  }) =>
      Metric(
        // kept unless given: Demo.metric re-applies the day's value and must not drop the range (owner's phone,
        // 30 Nov 2026: 112 against 96 to 106 said "Usual range")
        usualLow: usualLow ?? this.usualLow,
        usualHigh: usualHigh ?? this.usualHigh,
        name: name,
        icon: icon,
        today: today,
        walk: today,
        unit: unit,
        longUnit: longUnit,
        pickerUnit: pickerUnit,
        kind: kind,
        meaning: meaning,
        usual: usual,
        how: how,
        week: week,
        average: average,
        lowWord: lowWord,
        highWord: highWord,
        bandStart: bandStart,
        bandWidth: bandWidth,
        approx: approx,
        note: isLearning(usual) ? 'His usual range is not known yet' : note,
        ranges: ranges ?? this.ranges,
        series: series ?? this.series,
      );

  @override
  bool operator ==(Object other) => other is Metric && other.name == name;

  @override
  int get hashCode => name.hashCode;
}

const sampleCadence = Metric(
  name: 'Cadence',
  icon: Icons.directions_walk_rounded,
  today: '104',
  walk: '106',
  unit: '/min',
  longUnit: 'steps/min',
  pickerUnit: 'steps/min',
  kind: MetricKind.band,
  meaning: 'How many steps he takes in a minute.',
  usual: '101 to 109 steps a minute.',
  how: _front,
  week: [26, 32, 22, 36, 26, 32, 30],
  average: '103',
  lowWord: 'slower',
  highWord: 'faster',
);
const sampleSway = Metric(
  name: 'Sway',
  icon: Icons.swap_horiz_rounded,
  today: '0.13',
  walk: '0.13',
  unit: '',
  longUnit: '',
  pickerUnit: 'torso lengths',
  kind: MetricKind.band,
  meaning: 'How far his upper body moves from side to side on a walk, in torso lengths. Sway alerts use a separate check '
      'that compares each walk with his own earlier walks.', // two measures, each named (docs/app-issues.md U24)
  usual: '0.12 to 0.15.',
  how: _front,
  week: [30, 26, 32, 28, 30, 26, 28],
  average: '0.13',
  lowWord: 'less',
  highWord: 'more',
  bandStart: 0.4,
  bandWidth: 0.15,
);
const sampleStrideTime = Metric(
  name: 'Stride time',
  icon: Icons.timer_outlined,
  today: '1.15',
  walk: '1.13',
  unit: 's',
  longUnit: 's',
  pickerUnit: 'seconds',
  kind: MetricKind.band,
  meaning: 'The time for two steps, one with each foot.',
  usual: '1.09 to 1.19 seconds.',
  how: _front,
  week: [28, 24, 30, 22, 30, 26, 28],
  average: '1.15',
  lowWord: 'quicker',
  highWord: 'slower',
  note: 'Steady this week',
);
const sampleStance = Metric(
  name: 'Stance left',
  icon: Icons.accessibility_new_rounded,
  today: '62',
  walk: '61',
  unit: '%',
  longUnit: '%',
  pickerUnit: '%',
  kind: MetricKind.stance,
  meaning: 'How long each foot stays on the ground during a step.',
  usual: '60 to 63 percent.',
  how: _rough,
  week: [28, 30, 26, 30, 28, 26, 30],
  average: '62',
  note: 'Share of each step with the foot on the ground',
);
/// The right foot's stance in the connected app (docs/app-issues.md U16: only the left one reached the app).
const sampleStanceRight = Metric(
  name: 'Stance right',
  icon: Icons.accessibility_new_rounded,
  today: '62',
  walk: '61',
  unit: '%',
  longUnit: '%',
  pickerUnit: '%',
  kind: MetricKind.stance,
  meaning: 'How much of each step his right foot stays on the floor.',
  usual: notKnownYetText,
  how: 'From the camera, the time the right foot is still on the floor in each step. Front-view values are '
      'rough (about 6-10 points off in the lab check).',
  week: [30, 28, 26, 30, 32, 28, 28],
  average: '62',
);

const sampleLeftRight = Metric(
  name: 'Left / right',
  icon: Icons.compare_arrows_rounded,
  today: '1.02',
  walk: '1.03',
  unit: '',
  longUnit: '',
  pickerUnit: '',
  kind: MetricKind.leftRight,
  meaning: 'Compares the time of his left and right steps: 1.00 means both sides take the same time.',
  usual: '1.00 to 1.04.',
  how: _rough,
  week: [30, 28, 26, 30, 32, 28, 28],
  average: '1.02',
  note: '1.00 means both sides take the same time',
);
const sampleVariability = Metric(
  name: 'Variability',
  icon: Icons.ssid_chart_rounded,
  today: '2.8',
  walk: '2.9',
  unit: '%',
  longUnit: '%',
  pickerUnit: '%',
  kind: MetricKind.band,
  meaning: 'How much the time of each stride changes during a walk.',
  usual: '2.2 to 3.4 percent.',
  how: _rough,
  week: [30, 26, 34, 28, 30, 24, 28],
  average: '2.8',
  lowWord: 'steadier',
  highWord: 'more uneven',
);
const sampleSpeed = Metric(
  name: 'Speed',
  icon: Icons.speed_rounded,
  today: '0.95',
  walk: '0.97',
  unit: 'm/s',
  longUnit: 'm/s',
  pickerUnit: 'm/s, estimate',
  kind: MetricKind.estimate,
  meaning: 'How fast he walks.',
  usual: 'About 0.9 to 1.0 metres a second.',
  how: _estimate,
  week: [30, 26, 32, 24, 30, 26, 28],
  average: '0.95',
  approx: true,
  note: 'Steady this week',
);
const sampleStrideLength = Metric(
  name: 'Stride length',
  icon: Icons.straighten_rounded,
  today: '1.08',
  walk: '1.10',
  unit: 'm',
  longUnit: 'm',
  pickerUnit: 'm, estimate',
  kind: MetricKind.estimate,
  meaning: 'The distance covered in two steps.',
  usual: 'About 1.0 to 1.2 metres.',
  how: _estimate,
  week: [28, 30, 26, 32, 28, 30, 28],
  average: '1.08',
  approx: true,
  note: 'Steady this week',
);
const sampleStepWidth = Metric(
  name: 'Step width',
  icon: Icons.width_normal_outlined,
  today: '0.12',
  walk: '0.13',
  unit: 'm',
  longUnit: 'm',
  pickerUnit: 'm, estimate, not accurate',
  kind: MetricKind.notAccurate,
  meaning: 'How far apart his feet are from side to side.',
  usual: 'Not shown: this value is too rough to compare.',
  how: 'A rough estimate from his height. One camera often gets this wrong.',
  week: [30, 22, 34, 26, 36, 24, 28],
  average: '0.12',
  approx: true,
  note: 'Do not rely on this number',
);

Metric get cadence => demo.metric(sampleCadence);
Metric get sway => demo.metric(sampleSway);
Metric get strideTime => demo.metric(sampleStrideTime);
Metric get stance => demo.metric(sampleStance);
Metric get leftRight => demo.metric(sampleLeftRight);
Metric get stanceRight => demo.metric(sampleStanceRight);
Metric get variability => demo.metric(sampleVariability);
Metric get speed => demo.metric(sampleSpeed);
Metric get strideLength => demo.metric(sampleStrideLength);
Metric get stepWidth => demo.metric(sampleStepWidth);

/// Order of the Walk detail grid. The connected app leaves out left / right: the front view cannot measure it
/// (docs/livegait-protocol.md).
List<Metric> get walkMetrics => [
  cadence,
  sway,
  strideTime,
  stance,
  if (demo.live) stanceRight,
  leftRight,
  variability,
  speed,
  strideLength,
  stepWidth,
];

/// Order of the Analysis picker.
List<Metric> get trendMetrics => [
  cadence,
  strideTime,
  stance,
  if (demo.live) stanceRight,
  leftRight,
  variability,
  if (!demo.live) sway,
  speed,
  strideLength,
  stepWidth,
];

// cameraBack: the camera is in contact again (U44); info: the day's walking check, information only (30 Nov 2026)
enum AlertKind { check, look, camera, cameraBack, info }

class AlertItem {
  const AlertItem(
    this.id,
    this.title,
    this.when,
    this.text,
    this.kind,
    this.group, {
    this.walk,
    this.recording = false,
    this.unread = false,
    this.sway = '0.31',
    this.swayUsual = '0.12 to 0.15',
    this.swayNote,
    this.summary,
    this.sessionId,
    this.snapshot = false,
    this.live = false,
    this.fall = false,
    this.age = 0,
  });
  final String id;
  final String title;
  final String when;
  final String text;
  final AlertKind kind;
  final String group;
  final String? walk;
  final bool recording; // false once it is past the 7 days
  final bool snapshot; // a live fall alert's picture, seen in the app only (docs/live-fall-protocol.md LF-08)
  final bool live; // raised by the live check, before the walk was uploaded
  final bool fall; // a possible fall: its page gives fall advice, not the stroke FAST line (docs/app-issues.md U78)
  final int age; // days since it was raised (connected app)
  final bool unread;
  final String sway;
  final String swayUsual; // "His usual" on the sway card; the real limit in the connected app
  final String? swayNote; // how the score was found (connected app)
  final String? summary; // the one short line in the list; the full text is in the detail (docs/app-issues.md U6)
  String get line => summary ?? text;
  final String? sessionId; // the walk behind the alert (connected app), to watch it
}

const _redToday = AlertItem(
  'today-red',
  'Check on him',
  '10:43',
  'Big sway on the 10:42 walk',
  AlertKind.check,
  'Today',
  walk: '10:42',
  recording: true,
  unread: true,
);
const _lookToday = AlertItem(
  'today-look',
  'Walking changed',
  '11:00',
  'Walking slower than usual today',
  AlertKind.look,
  'Today',
  unread: true,
);
const _cameraToday = AlertItem(
  'today-camera',
  'Camera off',
  '11:50',
  'No contact since 10:50',
  AlertKind.camera,
  'Today',
  unread: true,
);
const _olderAlerts = [
  AlertItem('cam-29', 'Camera off', '16:12', 'No contact since 15:10', AlertKind.camera, 'Yesterday'),
  AlertItem('cam-26', 'Camera off', 'Mon 26 Oct', 'No contact since 02:40', AlertKind.camera, 'Earlier'),
  AlertItem(
    'red-23',
    'Check on him',
    'Fri 23 Oct',
    'Big sway on the 16:05 walk',
    AlertKind.check,
    'Earlier',
    walk: '16:05',
    sway: '0.29',
  ),
  AlertItem('look-21', 'Please take a look', 'Wed 21 Oct', 'Flagged on 2 days this week', AlertKind.look, 'Earlier'),
  AlertItem('look-20', 'Walking changed', 'Tue 20 Oct', 'Slower than usual', AlertKind.look, 'Earlier'),
];

class Camera {
  const Camera(this.name, this.place,
      {this.id, this.vfov, this.lastSeen, this.lastSeenAt, this.detectionWanted = false, this.detectionOn,
      this.activity, this.activityEstimated = false});
  final String name;
  final String place; // the connection state, in the connected app
  final DateTime? lastSeenAt; // the camera's real last contact (connected app)
  bool get online => place == 'Online';
  final String? id;
  final double? vfov; // vertical view angle in degrees
  final String? lastSeen;
  final bool detectionWanted; // the family's switch (docs/camera-control.md)
  final bool? detectionOn; // as the camera last reported it; null = not reported yet
  final String? activity; // what it is doing now, from the server (connected app); see activityLabel
  final bool activityEstimated; // the server guessed it (older firmware without live frames; docs/app-issues.md U53)
}

/// The camera's activity in plain words (supervisor's request, 4 Dec 2026); null when the server sent none.
String? activityLabel(String? state) => switch (state) {
      'watching' => tr.watchingForWalks,
      'idle' => tr.idle,
      'recording' => tr.recordingAWalk,
      'uploading' => tr.uploadingAWalk,
      'live_picture' => tr.showingTheLivePicture,
      'not_responding' => tr.notResponding,
      'offline' => tr.offline,
      'never_seen' => tr.notConnectedYet,
      _ => null,
    };

class FamilyMember {
  const FamilyMember(this.name, this.email, {this.invited = false});
  final String name;
  final String email;
  final bool invited;
}

String _two(int n) => n.toString().padLeft(2, '0');
const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// A clock time, with the date when it is not today ("02:07", "14 Nov, 00:53").
/// "30 Mar 2026"
String dayMonthYear(DateTime t) => language.value == 'zh' ? '${t.year}年${t.month}月${t.day}日' : '${t.day} ${_months[t.month - 1]} ${t.year}';

/// "14 Nov" ("11月14日" in Chinese), for the screens only.
String _dayMonth(DateTime t) => language.value == 'zh' ? '${t.month}月${t.day}日' : '${t.day} ${_months[t.month - 1]}';

/// A month (1-12) for the screens: "Nov" or "11月".
String monthText(int m) => language.value == 'zh' ? '$m月' : _months[m - 1];

String clockOrDate(DateTime t, DateTime now) {
  final clock = '${_two(t.hour)}:${_two(t.minute)}';
  final sameDay = t.year == now.year && t.month == now.month && t.day == now.day;
  return sameDay ? clock : (language.value == 'zh' ? '${_dayMonth(t)} $clock' : '${_dayMonth(t)}, $clock');
}

/// Home's line while it shows the data kept on the phone (docs/mobile-performance.md): alerts may be newer than this.
String keptDataText(DateTime at, DateTime now, {required bool failed}) => failed
    ? tr.couldNotUpdate(clockOrDate(at, now))
    : tr.updatingShowing(clockOrDate(at, now));

/// How long ago a camera was last in contact, from the real time (docs/app-issues.md U13).
String contactAgo(DateTime? t, DateTime now) {
  if (t == null) return tr.never2;
  final d = now.difference(t);
  if (d.inMinutes < 1) return tr.justNow;
  if (d.inMinutes < 60) return tr.minAgo(d.inMinutes);
  if (d.inHours < 24) return tr.hoursAgo(d.inHours);
  return clockOrDate(t, now);
}

/// Everything that can change in this build. It stays in memory and never leaves the phone.
class Demo extends ChangeNotifier {
  HomeState home = HomeState.green;

  // the connected app: lib/ui/live.dart fills these and the getters below use them
  bool live = false;
  List<DayRow> _liveDays = const [];
  Map<String, List<Walk>> _liveWalks = const {};
  List<AlertItem> _liveAlerts = const [];
  Map<String, Metric> _liveMetrics = const {};
  String _liveToday = '';
  Map<String, Map<String, String>> _liveDayValues = const {};
  Map<String, String> _liveDayResults = const {};

  /// Yellow days of the connected app by day label (docs/yellow-walk-plan.md); Home's yellow without a notification.
  Map<String, DayLook> dayLooks = const {};
  String? _homeDay; // the day Home shows; null is today
  AlertItem? banner;
  Future<void> Function(String id)? onRead;
  Future<void> Function(String id)? onCheck; // kept on the phone (live app)
  Future<void> Function()? onReadAll;
  Future<void> Function(String key, bool on)? onToggle;
  Future<Map<String, String>> Function(String id)? loadWalk;

  /// The connected app fetches 90 days of trends; the whole year only for the Year chart (owner, 23 Nov 2026).
  bool yearReady = true;
  Future<void> Function()? loadYear;

  /// The trends did not arrive (slow or no internet); Analysis says so until they do (docs/app-issues.md U98).
  bool trendsFailed = false;

  /// Set while the screens show the data kept on the phone from last time (docs/mobile-performance.md): when it was
  /// loaded. [updateFailed] when the server could not be reached to replace it.
  DateTime? cachedAt;
  bool updateFailed = false;

  void changed() => notifyListeners();

  void setLive({
    required List<DayRow> days,
    required Map<String, List<Walk>> walks,
    required List<AlertItem> alerts,
    required Map<String, Metric> metrics,
    required HomeState home,
    required String todayLabel,
    Map<String, Map<String, String>> dayValues = const {},
    Map<String, String> dayResults = const {},
    Map<String, DayLook> dayLooks = const {},
  }) {
    this.dayLooks = dayLooks;
    _liveDayValues = dayValues;
    _liveDayResults = dayResults;
    _liveDays = days;
    _liveWalks = walks;
    _liveAlerts = alerts;
    _liveMetrics = metrics;
    if (todayLabel != _liveToday) _homeDay = null; // a new day: Home shows today again (docs/app-issues.md U1)
    _liveToday = todayLabel;
    this.home = home;
    notifyListeners();
  }

  /// The trends arrived after the rest (lib/ui/live.dart `loadTrends`): only the values that come from them.
  void setTrends({required Map<String, Metric> metrics, required Map<String, Map<String, String>> dayValues}) {
    _liveMetrics = metrics;
    _liveDayValues = dayValues;
    notifyListeners();
  }

  String get todayLabel => live ? _liveToday : today;
  String get homeDay => _homeDay ?? todayLabel;

  /// The connected app before setup: nobody added yet, or no camera yet. Home then shows the setup steps instead of
  /// a monitoring state it does not have (owner, 7 Dec 2026; docs/app-issues.md U59-U62).
  bool get needsPerson => live && elderName.isEmpty;
  bool get needsSetup => needsPerson || (live && cameras.isEmpty);
  bool get homeIsToday => homeDay == todayLabel;

  /// The server's assessment of the day Home shows: information only, it raises no alert.
  String? get homeResult => _liveDayResults[homeDay];

  void selectDay(String label) {
    _homeDay = label == todayLabel ? null : label;
    notifyListeners();
  }

  /// Home shows today again (pull-to-refresh, reopening the app; docs/app-issues.md U1).
  void backToToday() {
    if (_homeDay == null) return;
    _homeDay = null;
    notifyListeners();
  }

  /// Sample values in the sample build; a missing live value shows as a dash, never as a sample.
  Metric metric(Metric sample) {
    if (!live) return sample;
    final m =
        _liveMetrics[sample.name] ??
        sample.withLive(today: '–', week: const [28, 28], average: '–', usual: notKnownYetText);
    return m.withLive(today: _liveDayValues[homeDay]?[sample.name] ?? '–', week: m.week, average: m.average, usual: m.usual);
  }

  final Set<String> read = {};
  final Set<String> checked = {};
  double textScale = 1; // one of [textScales]

  String userName = 'Your name';
  String email = 'name@example.com';
  String phone = '+60 12-345 6789';
  String relation = 'Son or daughter';
  String elderName = 'Papa';
  String elderAge = '72';
  String elderGender = 'Male';
  String elderHeight = '165';
  List<Camera> cameras = const [Camera('Corridor camera', 'Corridor')];
  List<FamilyMember> family = const [FamilyMember('Family member', 'sibling@example.com')];

  // alert recordings are on here so the whole flow can be seen; the connected app starts with them off
  final Map<String, bool> toggles = {'push': true, 'red': true, 'yellow': true, 'grey': true, 'clips': true};

  bool get female => elderGender == 'Female';
  bool get unknownGender => live && elderGender.isEmpty;
  bool get cameraOn => home != HomeState.grey;

  DateTime? _latest(Iterable<Camera> cs) => cs
      .map((c) => c.lastSeenAt)
      .whereType<DateTime>()
      .fold<DateTime?>(null, (a, b) => a == null || b.isAfter(a) ? b : a);

  /// Home's green line: the newest contact of a camera that is online (sample text in the sample build).
  String cameraOnText(DateTime now) {
    if (!live) return 'Camera on, last seen 2 min ago';
    final t = _latest(cameras.where((c) => c.online));
    return t == null ? tr.cameraOn : tr.cameraOnLastSeen(contactAgo(t, now));
  }

  /// Home's grey line: since when no camera has been in contact.
  String cameraOffText(DateTime now) {
    if (!live) return 'Since 10:50. Walks after that are not seen.';
    final t = _latest(cameras);
    return t == null
        ? tr.walksAreNotSeenUntilA
        : tr.sinceNotSeen(clockOrDate(t, now));
  }
  bool get clipsOn => toggles['clips']!;

  /// What the server really does (docs/app-issues.md U41); the sample design uses the same values as Azure.
  int? cameraOfflineAfterS = 180;
  int? retentionHours = 168;

  String get cameraOffAfterText {
    final s = cameraOfflineAfterS;
    if (s == null) return tr.whenTheCameraStopsSending;
    final m = (s / 60).round();
    return s < 60 ? tr.noContactSeconds(s) : tr.noContactMinutes(m);
  }

  String get retentionText {
    final h = retentionHours;
    if (h == null) return tr.keptForAShortTimeThen;
    if (h == 0) return tr.deletedAfterEachWalkIsAnalysed;
    final d = (h / 24).round();
    return h < 48 ? tr.keptHours(h) : tr.keptDays(d);
  }
  bool get redChecked => checked.contains(bannerId);
  String get bannerId => live ? (banner?.id ?? '') : 'today-red';

  Day get todayDay => switch (home) {
    HomeState.yellow => Day.look,
    HomeState.red => Day.check,
    _ => Day.clear,
  };

  /// Newest first; the first seven are this week.
  List<DayRow> get days => live ? _liveDays : [DayRow('Today, $today', todayDay), ..._earlierDays];

  /// The result of one day of the list ("Mon 23 Nov" or "Today, Sun 29 Nov"); null when it is not in the list.
  Day? dayKindOn(String label) {
    final d = label.replaceFirst('Today, ', '');
    return days.where((r) => r.date.replaceFirst('Today, ', '') == d).firstOrNull?.day;
  }

  /// What made a red day red, for its day card (docs/app-issues.md U75).
  Set<RedBy> redByOn(String label) {
    final d = label.replaceFirst('Today, ', '');
    return days.where((r) => r.date.replaceFirst('Today, ', '') == d).firstOrNull?.redBy ?? const {};
  }

  List<AlertItem> get alerts => live ? _liveAlerts : _sampleAlerts;

  List<AlertItem> get _sampleAlerts => [
    if (home == HomeState.red) _redToday,
    if (home == HomeState.yellow) _lookToday,
    if (home == HomeState.grey) _cameraToday,
    ..._olderAlerts,
  ];

  int get unread => alerts.where((a) => a.unread && !read.contains(a.id)).length;

  AlertItem alert(String id) => (live ? _liveAlerts : [_redToday, _lookToday, _cameraToday, ..._olderAlerts])
      .firstWhere((a) => a.id == id);

  List<Walk> walksOn(String date) {
    final d = date.replaceFirst('Today, ', '');
    if (live) return _liveWalks[d] ?? const [];
    if (d == today) {
      if (home != HomeState.red) return _todayWalks;
      return [const Walk('10:42', true, WalkTag.bigSway, alert: 'today-red'), ..._todayWalks.skip(1)];
    }
    if (d == 'Mon 26 Oct') return const [Walk('08:12', true, WalkTag.noResult, strides: 2)];
    if (d == 'Fri 23 Oct') return const [Walk('16:05', true, WalkTag.bigSway, alert: 'red-23'), ..._usualDay];
    return _earlierDays.any((r) => r.date == d) ? _usualDay : const [];
  }

  void nextHome() {
    home = HomeState.values[(home.index + 1) % HomeState.values.length];
    notifyListeners();
  }

  void markRead(String id) {
    if (read.add(id)) {
      onRead?.call(id);
      notifyListeners();
    }
  }

  void markAllRead() {
    read.addAll(alerts.map((a) => a.id));
    onReadAll?.call();
    notifyListeners();
  }

  void check(String id) {
    checked.add(id);
    onCheck?.call(id);
    if (read.add(id)) onRead?.call(id);
    notifyListeners();
  }

  void toggle(String key, bool on) {
    toggles[key] = on;
    onToggle?.call(key, on);
    notifyListeners();
  }

  void update(VoidCallback change) {
    change();
    notifyListeners();
  }

  void reset() {
    _homeDay = null;
    dayLooks = const {};
    cachedAt = null;
    updateFailed = false;
    home = HomeState.green;
    read.clear();
    checked.clear();
    elderGender = 'Male';
    textScale = 1;
    toggles['clips'] = true;
    cameras = const [Camera('Corridor camera', 'Corridor')];
    family = const [FamilyMember('Family member', 'sibling@example.com')];
    notifyListeners();
  }
}

final demo = Demo();

final _cjk = RegExp(r'[一-鿿]');
final _ta = RegExp(r'(?<!其)他(?!们)'); // 他 the elder, not 其他 (other) or 他们 (they)
final _pronouns = RegExp(r"\b(He's|he's|He|he|His|his|him)\b");

/// The sample wording is written for a man; this follows the gender given for the elder.
String say(String text) {
  if (_cjk.hasMatch(text)) {
    if (demo.unknownGender) return text.replaceAll(_ta, 'TA');
    return demo.female ? text.replaceAll(_ta, '她') : text;
  }
  if (demo.unknownGender) {
    return text.replaceAllMapped(_pronouns, (m) {
      return switch (m[0]) {
        "He's" => "They're",
        "he's" => "they're",
        'He' => 'They',
        'he' => 'they',
        'His' => 'Their',
        'his' => 'their',
        _ => 'them',
      };
    });
  }
  if (!demo.female) return text;
  return text.replaceAllMapped(_pronouns, (m) {
    return switch (m[0]) {
      "He's" => "She's",
      "he's" => "she's",
      'He' => 'She',
      'he' => 'she',
      'His' => 'Her',
      _ => 'her',
    };
  });
}
