// English / Simplified Chinese (docs/language-protocol.md LG-01 to LG-04, LG-06; owner, 7 Dec 2026: "翻中文").
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/language.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/profile_screens.dart';
import 'package:gaitsafe/ui/sample_data.dart';

Map<String, dynamic> _arb(String code) =>
    jsonDecode(File('lib/l10n/app_$code.arb').readAsStringSync()) as Map<String, dynamic>;

Iterable<String> _keys(Map<String, dynamic> arb) => arb.keys.where((k) => !k.startsWith('@'));

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  tearDown(() async {
    await chooseLanguage('en');
    demo.reset();
  });

  test('LG-03: both language files have the same keys, none of them empty', () {
    final en = _arb('en'), zh = _arb('zh');
    expect(_keys(zh).toSet(), _keys(en).toSet());
    for (final k in _keys(zh)) {
      expect((zh[k] as String).trim(), isNotEmpty, reason: k);
    }
  });

  test('LG-06: the Chinese texts never say normal, diagnose or stroke risk; the not-a-diagnosis line stays', () {
    final zh = _arb('zh'), en = _arb('en');
    for (final k in _keys(zh)) {
      final text = zh[k] as String;
      expect(text, isNot(matches(RegExp('正常|诊断为|中风风险'))), reason: k);
      if ((en[k] as String).contains('not a diagnosis')) expect(text, contains('这不是诊断'), reason: k);
      if ((en[k] as String).contains('999')) expect(text, contains('999'), reason: k);
    }
  });

  test('LG-01: English by default; choosing Chinese changes the texts at once', () async {
    expect(language.value, 'en');
    expect(tr.notifications, 'Notifications');
    await chooseLanguage('zh');
    expect(tr.notifications, '通知');
    expect(tr.nWalks(3), '3 次步行');
    expect(metricWords('Cadence'), '步频');
    expect(groupText('Today'), '今天');
    expect(placeText('Online'), '在线');
    expect(genderText('Female'), '女');
    // owner's phone, 7 Dec 10:37: "约- m/s 黏太紧": the word before an estimate keeps a space, as "about " does
    expect(tr.aboutWord, '约 ');
  });

  test('LG-04: days show as Chinese dates, while the day keys stay English', () async {
    await chooseLanguage('zh');
    expect(dayText('Thu 19 Nov'), '11月19日 周四');
    expect(dayText('Today, Thu 19 Nov'), '今天，11月19日 周四');
    final recording = api.RecordingSummary.fromJson({
      'id': 'r1',
      'origin': 'device',
      'status': 'completed',
      'captured_at': '2026-11-19T02:05:00Z',
      'quality_passed': true,
      'cycles_detected': 12,
    });
    expect(walkFrom(recording).tag, WalkTag.asUsual);
    expect(walkFrom(recording).time, matches(RegExp(r'^\d\d:\d\d$')));
    final flag = api.AlertItem.fromJson({
      'id': 'a1',
      'elderly_id': 'e1',
      'session_id': null,
      'alert_type': 'gait_pattern_flag',
      'message': 'm',
      'is_simulated': false,
      'push_status': 'sent',
      'is_read': false,
      'created_at': '2026-11-20T16:30:00Z',
      'details': {'date': '2026-11-20'},
    });
    expect(dayKindsFrom([flag]), {'Fri 20 Nov': Day.look}); // the same key as in English
  });

  test("the elder's pronoun follows the gender in Chinese, and 其他 is left alone", () async {
    await chooseLanguage('zh');
    demo.elderGender = 'Female';
    expect(say('问问他今天感觉怎么样。'), '问问她今天感觉怎么样。');
    expect(say('其他'), '其他');
    demo
      ..live = true // the connected app: a person with no gender given
      ..elderGender = '';
    expect(say('关心他'), '关心TA');
    demo.live = false;
  });

  testWidgets('LG-01: Settings switches the language, and the screen follows', (tester) async {
    await tester.pumpWidget(ValueListenableBuilder<String>(
      valueListenable: language,
      builder: (context, code, _) => MaterialApp(locale: Locale(code), home: const SettingsScreen()),
    ));
    expect(find.text('Settings'), findsOneWidget);
    await tester.tap(find.text('Language'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('中文'));
    await tester.pumpAndSettle();
    expect(find.text('设置'), findsOneWidget);
    expect(find.text('语言'), findsOneWidget);
  });
}
