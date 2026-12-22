import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/main.dart' as plain;
import 'package:gaitsafe/main_live.dart' as live;
import 'package:gaitsafe/src/api/models.dart';

import 'fixtures.dart';

/// The project's medical-safety rules on every English text of the app (the Chinese ones: language_test.dart LG-06).
void main() {
  test('no English text calls a walk normal, gives a risk score or claims to detect a stroke', () {
    final en = jsonDecode(File('lib/l10n/app_en.arb').readAsStringSync()) as Map<String, dynamic>;
    final texts = {for (final e in en.entries) if (!e.key.startsWith('@')) e.key: (e.value as String).toLowerCase()};
    expect(texts.length, greaterThan(100));
    for (final MapEntry(key: k, value: t) in texts.entries) {
      expect(t, isNot(matches(RegExp(r'\bnormal|\brisk|probabilit|stroke detected'))), reason: k);
      if (t.contains('diagnos')) expect(t, contains('not a diagnosis'), reason: k);
      if (t.contains('stroke') || t.contains('predict')) expect(t, contains('cannot detect'), reason: k);
    }
  });

  test('recording JSON parses with metric statuses and assessment', () {
    final r = Recording.fromJson(recordingJson(view: 'front', origin: 'simulated'));
    expect(r.summary.isSimulated, isTrue);
    expect(r.videoStored, isFalse);
    final a = r.analysis!;
    expect(a.view, 'front');
    expect(
      {for (final m in a.metrics) m.name: m.status},
      {'cadence': 'measured', 'stride_length': 'estimated', 'step_width': 'unavailable'},
    );
    expect(a.metrics.first.note, contains('not yet validated'));
    expect(a.assessment!.outcome, 'no_flag_raised');
  });

  test('a plain flutter run opens the connected app', () => expect(plain.main, same(live.main)));
}
