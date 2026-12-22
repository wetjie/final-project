/// English / Simplified Chinese (docs/language-protocol.md). Chosen by hand in Settings, English by default; kept on
/// the phone (so the login page has it) and on the account (so alerts and pushes come in it).
library;

import 'package:flutter/widgets.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:intl/intl.dart';

import '../l10n/gen/app_localizations.dart';

export '../l10n/gen/app_localizations.dart';

const languages = {'en': 'English', 'zh': '中文'};

/// The chosen language code ('en' or 'zh').
final language = ValueNotifier<String>('en');

Locale get locale => Locale(language.value);

/// Texts for code that has no BuildContext (data built for the screens). Screens use [L10n.l].
AppLocalizations get tr => lookupAppLocalizations(locale);

extension L10n on BuildContext {
  /// The texts in the chosen language; English where the app's localizations are not set up (tests).
  AppLocalizations get l => Localizations.of<AppLocalizations>(this, AppLocalizations) ?? tr;
}

const _storage = FlutterSecureStorage();
const _key = 'language';

/// The last choice on this phone (before sign-in the account's choice is unknown).
Future<void> loadLanguage() async {
  try {
    final saved = await _storage.read(key: _key);
    if (saved != null && languages.containsKey(saved)) language.value = saved;
  } on Exception {
    // no secure storage (tests, some web browsers): English
  }
}

/// Switches the app at once and keeps the choice on this phone; the caller also saves it on the account.
Future<void> chooseLanguage(String code) async {
  if (!languages.containsKey(code) || code == language.value) return;
  language.value = code;
  _rebuildAll();
  try {
    await _storage.write(key: _key, value: code);
  } on Exception {
    // not kept on this phone; the account still has it
  }
}

/// Every screen builds again, so texts read through [tr] (not only those through [L10n.l]) change at once.
void _rebuildAll() {
  void mark(Element e) {
    e.markNeedsBuild();
    e.visitChildren(mark);
  }

  WidgetsBinding.instance.rootElement?.visitChildren(mark);
}

/// A camera's state as kept ('Online', 'Offline', 'Not connected yet') in the chosen language.
String placeText(String p) => switch (p) {
  'Online' => tr.online,
  'Offline' => tr.offline,
  'Not connected yet' => tr.notConnectedYet,
  _ => p,
};

/// A gender as kept ('Male', 'Female') in the chosen language.
String genderText(String g) => switch (g) {
  'Male' => tr.male,
  'Female' => tr.female,
  _ => g,
};

/// A relation as kept ('Son or daughter', …) in the chosen language.
String relationText(String r) => switch (r) {
  'Son or daughter' => tr.sonOrDaughter,
  'Spouse' => tr.spouse,
  'Caregiver' => tr.caregiver,
  'Other' => tr.other,
  _ => r,
};

/// A fixed metric word or sentence (lib/ui/sample_data.dart keeps them in English, as keys) in the chosen language.
String metricWords(String text) => switch (text) {
  'Cadence' => tr.cadence,
  'Sway' => tr.sway,
  'Stride time' => tr.strideTime,
  'Stance left' => tr.stanceLeft,
  'Stance right' => tr.stanceRight,
  'Left / right' => tr.leftRight,
  'Variability' => tr.variability,
  'Speed' => tr.speed,
  'Stride length' => tr.strideLength,
  'Step width' => tr.stepWidth,
  'Step time' => tr.stepTime,
  '/min' => tr.min,
  'steps/min' => tr.stepsMin,
  's' => tr.mS,
  'seconds' => tr.mSeconds,
  'torso lengths' => tr.torsoLengths,
  'm' => tr.mM,
  'm/s, estimate' => tr.mSEstimate,
  'm, estimate' => tr.mEstimate,
  'm, estimate, not accurate' => tr.mEstimateNotAccurate,
  'lower' => tr.mLower,
  'higher' => tr.mHigher,
  'slower' => tr.mSlower,
  'faster' => tr.mFaster,
  'less' => tr.mLess,
  'more' => tr.mMore,
  'quicker' => tr.mQuicker,
  'steadier' => tr.mSteadier,
  'more uneven' => tr.mMoreUneven,
  'Inside his usual range' => tr.insideHisUsualRange,
  'His usual range is not known yet' => tr.hisUsualRangeIsNotKnown,
  'Steady this week' => tr.steadyThisWeek,
  'Share of each step with the foot on the ground' => tr.shareOfEachStepWithThe,
  '1.00 means both sides take the same time' => tr.t100MeansBothSidesTake,
  'Do not rely on this number' => tr.doNotRelyOnThisNumber,
  'How many steps he takes in a minute.' => tr.howManyStepsHeTakesIn,
  'How far his upper body moves from side to side on a walk, in torso lengths. Sway alerts use a separate check that compares each walk with his own earlier walks.' => tr.howFarHisUpperBodyMoves,
  'The time for two steps, one with each foot.' => tr.theTimeForTwoStepsOne,
  'How long each foot stays on the ground during a step.' => tr.howLongEachFootStaysOn,
  'How much of each step his right foot stays on the floor.' => tr.howMuchOfEachStepHis,
  'From the camera, the time the right foot is still on the floor in each step. Front-view values are rough (about 6-10 points off in the lab check).' => tr.fromTheCameraTheTimeThe,
  'Compares the time of his left and right steps: 1.00 means both sides take the same time.' => tr.comparesTheTimeOfHisLeft,
  'How much the time of each stride changes during a walk.' => tr.howMuchTheTimeOfEach,
  'How fast he walks.' => tr.howFastHeWalks,
  'The distance covered in two steps.' => tr.theDistanceCoveredInTwoSteps,
  'How far apart his feet are from side to side.' => tr.howFarApartHisFeetAre,
  'Not shown: this value is too rough to compare.' => tr.notShownThisValueIsToo,
  'A rough estimate from his height. One camera often gets this wrong.' => tr.aRoughEstimateFromHisHeight,
  'From the front camera. Front values are a guide: they are not yet checked against a lab measurement.' => tr.fromTheFrontCameraFrontValues,
  'From the front camera. Front values are a guide: they are not yet checked against a lab measurement. Treat this as a rough value.' => tr.fromTheFrontCameraFrontValues2,
  'An estimate from his height and the camera. It is not an exact measurement.' => tr.anEstimateFromHisHeightAnd,
  'Not known yet' => tr.notKnownYet,
  'Not known yet: his usual range appears after more days of walks.' => tr.notKnownYetHisUsualRange,
  '101 to 109 steps a minute.' => tr.t101To109StepsAMinute,
  '0.12 to 0.15.' => tr.t012To015,
  '1.09 to 1.19 seconds.' => tr.t109To119Seconds,
  '60 to 63 percent.' => tr.t60To63Percent,
  '1.00 to 1.04.' => tr.t100To104,
  '2.2 to 3.4 percent.' => tr.t22To34Percent,
  'About 0.9 to 1.0 metres a second.' => tr.about09To10,
  'About 1.0 to 1.2 metres.' => tr.about10To12,
  _ => text,
};

// ---------------------------------------------------------------- dates

/// A short weekday kept in English ('Mon' … 'Sun', or 'Today') in the chosen language.
String weekdayText(String d) {
  if (language.value == 'en') return d;
  const zh = {'Mon': '周一', 'Tue': '周二', 'Wed': '周三', 'Thu': '周四', 'Fri': '周五', 'Sat': '周六', 'Sun': '周日'};
  return d == 'Today' ? tr.today : zh[d] ?? d;
}

/// An alert group ('Today', 'Yesterday', 'Earlier' or a day label) in the chosen language; the group itself stays
/// English, since it matches alerts and days.
String groupText(String group) => switch (group) {
  'Today' => tr.today,
  'Yesterday' => tr.yesterday,
  'Earlier' => tr.earlier,
  _ => dayText(group),
};

/// Day labels inside the app stay English ('Thu 19 Nov'): they match days across lists and maps. These show them.
final _dayMonth = DateFormat('d MMM', 'en_US');

/// A day label ('Thu 19 Nov', optionally 'Today, Thu 19 Nov') in the chosen language.
String dayText(String label) {
  if (language.value == 'en') return label;
  final today = label.startsWith('Today, ');
  final date = parseDay(today ? label.substring(7) : label);
  if (date == null) return label;
  const week = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
  final text = '${date.month}月${date.day}日 ${week[date.weekday - 1]}';
  return today ? '今天，$text' : text;
}

/// The date of an English day label, in the year that puts it nearest to today (labels never carry a year).
DateTime? parseDay(String label, {DateTime? now}) {
  final parts = label.trim().split(' ');
  if (parts.length != 3) return null; // 'Thu 19 Nov'
  final DateTime parsed;
  try {
    parsed = _dayMonth.parseStrict('${parts[1]} ${parts[2]}');
  } on FormatException {
    return null;
  }
  final n = now ?? DateTime.now();
  DateTime inYear(int y) => DateTime(y, parsed.month, parsed.day);
  final options = [inYear(n.year - 1), inYear(n.year), inYear(n.year + 1)];
  options.sort((a, b) => a.difference(n).abs().compareTo(b.difference(n).abs()));
  return options.first;
}
